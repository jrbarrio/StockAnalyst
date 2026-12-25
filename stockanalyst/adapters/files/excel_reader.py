"""Reads the sheets Transactions and Dividends of an Excel file. The others are calculated from them.

The file comes from outside, so its size once uncompressed and the extent of its sheets are checked before python-calamine
opens it: it keeps room for every cell up to the last one, which a tiny file can put very far, and a copy of each text for
every cell that has it."""

import io
import logging
import zipfile
from datetime import datetime
from posixpath import join, normpath
from xml.parsers.expat import ParserCreate

from python_calamine import CalamineWorkbook

from stockanalyst.adapters.files.tables import UNREADABLE, WITHOUT_ROWS, Header, check_number_of_rows
from stockanalyst.domain.errors import FileRejected
from stockanalyst.domain.file_reading import (
    AMOUNT,
    CURRENCY,
    DATE,
    NAME,
    PRICE,
    RECEIVED_AS,
    SHARES,
    TICKER,
    TYPE,
    Place,
    WrittenFile,
    WrittenRow,
)

log = logging.getLogger(__name__)

TRANSACTIONS, DIVIDENDS = 'Transactions', 'Dividends'
EX_DATE = 'Ex-dividend date'
NOT_READ = (NAME, AMOUNT)
NEEDED = {
    TRANSACTIONS: (DATE, TICKER, TYPE, SHARES, PRICE, CURRENCY),
    DIVIDENDS: (EX_DATE, TICKER, RECEIVED_AS),
}
LARGEST_CONTENTS = 20 * 1024 * 1024  # bytes, once uncompressed
MOST_CELLS = 1_000_000  # of a sheet, counting the empty ones up to the last one
WORKBOOK = 'xl/workbook.xml'
WORKBOOK_LINKS = 'xl/_rels/workbook.xml.rels'
TEXTS = 'xl/sharedstrings.xml'  # in lower case
WITHOUT_VALUE = 'a formula without a value'
TOO_LARGE = 'The Excel file is too large inside. Divide it into several files, and import the oldest rows first.'


def read_excel(content):
    try:
        return written_file(content)
    except FileRejected:
        raise
    except Exception as error:  # the libraries raise anything with a file that is damaged on purpose
        log.warning('An Excel file could not be read', exc_info=True)
        raise FileRejected(UNREADABLE) from error


def written_file(content):
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        if sum(entry.file_size for entry in archive.infolist()) > LARGEST_CONTENTS:
            raise FileRejected(TOO_LARGE)
        entries = [entry.casefold() for entry in archive.namelist()]
        if len(set(entries)) < len(entries):  # each library could read a different one
            raise FileRejected(UNREADABLE)
        paths, lengths = sheet_paths(archive), text_lengths(archive)
        names = {sheet: the_sheet(sheet, paths) for sheet in NEEDED}
        scans = {sheet: SheetScan(archive.read(paths[name]), lengths) for sheet, name in names.items()}
    rows, unused = [], []
    with CalamineWorkbook.from_filelike(io.BytesIO(content)) as workbook:
        for sheet, name in names.items():
            table = workbook.get_sheet_by_name(name).to_python(skip_empty_area=False)
            header, sheet_rows = read_sheet(sheet, table, scans[sheet].without_value)
            unused += header.unused
            rows += sheet_rows
            check_number_of_rows(len(rows))
    if not rows:
        raise FileRejected(WITHOUT_ROWS)
    return WrittenFile(rows, unused, has_amounts=False)  # they are formulas, which always fit


def the_sheet(wanted, paths):
    for name in paths:
        if name.strip().casefold() == wanted.casefold():
            return name
    raise FileRejected(
        f'The file has no sheet called {wanted}. Only Excel files with the sheets of the export can be imported: '
        f'{" and ".join(NEEDED)}, even if one is empty.'
    )


def read_sheet(sheet, table, without_value):
    header, rows = None, []
    for row, values in enumerate(table, start=1):
        if not any(filled(value) for value in values) and header is None:
            continue
        if header is None:
            header = Header(values, NEEDED[sheet], NOT_READ, table=f'The sheet {sheet}')
            continue
        values = [WITHOUT_VALUE if (row, column) in without_value else v for column, v in enumerate(values, start=1)]
        cells = {column: cell(value) for column, value in header.cells(values).items() if column not in NOT_READ}
        if any(value is not None for value in cells.values()):  # one with only an amount is a row left empty
            if EX_DATE in cells:
                cells[DATE] = cells.pop(EX_DATE)
            rows.append(WrittenRow(Place(row, sheet), cells))
    return header or Header([], NEEDED[sheet], table=f'The sheet {sheet}'), rows


def filled(value):
    return not isinstance(value, str) or bool(value.strip())


def cell(value):
    """As WrittenRow has it: text, a float or a date."""
    if not filled(value):
        return None
    if isinstance(value, bool):  # TRUE is also a ticker
        return str(value).upper()
    if isinstance(value, datetime):
        return value.date()
    return float(value) if isinstance(value, int) else value


# --- The XML of the file ---------------------------------------------------------


def parse(xml, start, end=None, text=None):
    """Calls start(name, attributes), end(name) and text(characters), without the namespaces."""
    parser = ParserCreate(namespace_separator=' ')
    parser.buffer_text = True
    parser.StartElementHandler = lambda name, attributes: start(
        local(name), {local(key): value for key, value in attributes.items()}
    )
    if end:
        parser.EndElementHandler = lambda name: end(local(name))
    if text:
        parser.CharacterDataHandler = text
    parser.StartDoctypeDeclHandler = refuse_doctype  # Excel never writes one, and its entities can grow without limit
    parser.Parse(xml, True)


def local(name):
    return name.rpartition(' ')[2]


def refuse_doctype(*_):
    raise FileRejected(UNREADABLE)


def sheet_paths(archive):
    """{name of the sheet: its path in the archive}"""
    links, sheets = {}, {}

    def link(name, attributes):
        if name == 'Relationship':
            links[attributes['Id']] = normpath(join('xl', attributes['Target'])).lstrip('/')

    def sheet(name, attributes):
        if name == 'sheet':
            sheets[attributes['name']] = links[attributes['id']]

    parse(archive.read(WORKBOOK_LINKS), link)
    parse(archive.read(WORKBOOK), sheet)
    return sheets


def text_lengths(archive):
    """The length of each text that the cells share, by its number."""
    lengths = []

    def start(name, _):
        if name == 'si':
            lengths.append(0)

    def text(characters):
        if lengths:
            lengths[-1] += len(characters)

    for entry in archive.namelist():
        if entry.casefold() == TEXTS:
            parse(archive.read(entry), start, text=text)
    return lengths


class SheetScan:
    """What python-calamine doesn't tell: `without_value` has the (row, column) of the formulas that nobody has calculated
    and of the errors, which it gives as empty cells. An empty price would be taken as the close of the day."""

    def __init__(self, xml, text_lengths):
        self.without_value = set()
        self._text_lengths = text_lengths
        self._characters = 0  # of the shared texts, each as many times as it is used
        self._row = self._column = self._last_row = self._last_column = 0
        self._cell_type = None
        self._formula, self._value = False, ''
        parse(xml, self._start, self._end, self._text)

    def _start(self, name, attributes):
        if name == 'row':
            self._row, self._column = int(attributes.get('r', self._row + 1)), 0
        elif name == 'c':
            self._column += 1
            if 'r' in attributes:
                self._row, self._column = position_of(attributes['r'])
            self._cell_type = attributes.get('t')
            self._formula, self._value = False, ''
        elif name in ('v', 'is', 'f'):
            self._last_row, self._last_column = max(self._last_row, self._row), max(self._last_column, self._column)
            if self._last_row * self._last_column > MOST_CELLS:
                raise FileRejected(TOO_LARGE)
            self._formula |= name == 'f'

    def _text(self, characters):
        self._value += characters

    def _end(self, name):
        if name == 'f':
            self._value = ''  # its text was the formula
        elif name == 'c':
            if self._cell_type == 'e' or (self._formula and not self._value and self._cell_type != 'str'):
                self.without_value.add((self._row, self._column))
            if self._cell_type == 's':
                self._characters += self._text_lengths[int(self._value)]
                if self._characters > LARGEST_CONTENTS:
                    raise FileRejected(TOO_LARGE)


def position_of(reference):
    """B3 -> (3, 2)"""
    letters = reference.rstrip('0123456789')
    column = 0
    for letter in letters:
        column = column * 26 + ord(letter) - ord('A') + 1
    return int(reference[len(letters) :]), column
