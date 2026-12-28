"""Opens an Excel file in a process of its own: `python -m stockanalyst.adapters.files.excel_tables`.

The file comes from outside, and a tiny one can take all the memory or hours of work: python-calamine keeps room for every
cell up to the last one, and a copy of each text for every cell that has it. The size once uncompressed and the extent of
the sheets are checked before it opens the file, which tells the customer what to do. But that reads the XML in another
way than python-calamine does, so a file made for it could pass: then the limits of the process stop it, and not the app.
"""

import io
import logging
import pickle
import re
import resource
import subprocess
import sys
import zipfile
from pathlib import Path
from posixpath import join, normpath
from threading import BoundedSemaphore
from xml.parsers.expat import ParserCreate

from python_calamine import CalamineWorkbook

from stockanalyst.adapters.files.sheets import SHEET_KEYS, SHEETS
from stockanalyst.domain.errors import FileRejected

log = logging.getLogger(__name__)

LARGEST_CONTENTS = 20 * 1024 * 1024  # bytes, once uncompressed
MOST_CELLS = 1_000_000  # of a sheet, counting the empty ones up to the last one
MOST_MEMORY = 1024**3  # bytes, of the process
MOST_SECONDS = 20
AT_ONCE = BoundedSemaphore(2)  # processes; the other files wait
PROJECT = Path(__file__).parents[3]
WORKBOOK = 'xl/workbook.xml'
WORKBOOK_LINKS = 'xl/_rels/workbook.xml.rels'
LINK_IDS = (  # the second one, in the files that Excel calls Strict Open XML
    'http://schemas.openxmlformats.org/officeDocument/2006/relationships id',
    'http://purl.oclc.org/ooxml/officeDocument/relationships id',
)
TEXTS = 'xl/sharedstrings.xml'  # in lower case
CELL_REFERENCE = re.compile('([A-Z]{1,3})([0-9]{1,7})')


def open_excel(content):
    """{sheet, by its key: (its name in the file, its rows of cells, the (row, column) of the cells without a value)}"""
    with AT_ONCE:
        try:
            process = subprocess.run(
                [sys.executable, '-m', 'stockanalyst.adapters.files.excel_tables'],
                check=False,
                input=content,
                capture_output=True,
                timeout=MOST_SECONDS,
                cwd=PROJECT,
                env={},  # it needs nothing, such as the address of the database
            )
        except subprocess.TimeoutExpired as error:
            log.warning('An Excel file took too long to open')
            raise FileRejected('excel_too_large') from error
    if process.stderr:
        log.warning('An Excel file could not be opened: %s', process.stderr.decode(errors='replace')[-2000:])
    if process.returncode < 0:  # stopped by the system: python-calamine can't go on without memory
        raise FileRejected('excel_too_large')
    process.check_returncode()
    tables, rejection = pickle.loads(process.stdout)
    if rejection:
        reason, values = rejection
        raise FileRejected(reason, **values)
    return tables


def main():
    _, most = resource.getrlimit(resource.RLIMIT_AS)
    resource.setrlimit(resource.RLIMIT_AS, (MOST_MEMORY if most < 0 else min(MOST_MEMORY, most), most))
    tables, rejection = None, None
    try:
        tables = read_tables(sys.stdin.buffer.read())
    except FileRejected as error:
        rejection = error.reason, error.values
    except MemoryError:
        rejection = 'excel_too_large', {}
    except Exception:  # the libraries raise anything with a file that is damaged on purpose
        log.warning('It could not be read', exc_info=True)
        rejection = 'file_damaged', {}
    pickle.dump((tables, rejection), sys.stdout.buffer)


def read_tables(content):
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        if sum(entry.file_size for entry in archive.infolist()) > LARGEST_CONTENTS:
            raise FileRejected('excel_too_large')
        entries = [entry.casefold() for entry in archive.namelist()]
        if len(set(entries)) < len(entries):  # each library could read a different one
            raise FileRejected('file_damaged')
        paths, lengths = sheet_paths(archive), text_lengths(archive)
        names = {sheet: the_sheet(sheet, paths) for sheet in SHEETS}
        scans = {sheet: SheetScan(archive.read(paths[name]), lengths) for sheet, name in names.items()}
    with CalamineWorkbook.from_filelike(io.BytesIO(content)) as workbook:
        return {
            sheet: (
                name.strip(),
                workbook.get_sheet_by_name(name).to_python(skip_empty_area=False),
                scans[sheet].without_value,
            )
            for sheet, name in names.items()
        }


def the_sheet(wanted, paths):
    names = [name for name in paths if SHEET_KEYS.get(name.strip().casefold()) == wanted]
    if not names:
        raise FileRejected('sheet_missing', sheet=wanted)
    if len(names) > 1:  # nobody knows which one is right, or whether both are
        raise FileRejected('sheets_repeated', sheets=[name.strip() for name in names])
    return names[0]


# --- The XML of the file ---------------------------------------------------------


def parse(xml, start, end=None, text=None):
    """Calls start(name, attributes), end(name) and text(characters). The names of the elements come without their
    namespace; those of the attributes with it, if they have one, as python-calamine ignores `z:r` and reads `r`."""
    parser = ParserCreate(namespace_separator=' ')
    parser.buffer_text = True
    parser.StartElementHandler = lambda name, attributes: start(local(name), attributes)
    if end:
        parser.EndElementHandler = lambda name: end(local(name))
    if text:
        parser.CharacterDataHandler = text
    parser.StartDoctypeDeclHandler = refuse_doctype  # Excel never writes one, and its entities can grow without limit
    parser.Parse(xml, True)


def local(name):
    return name.rpartition(' ')[2]


def refuse_doctype(*_):
    raise FileRejected('file_damaged')


def sheet_paths(archive):
    """{name of the sheet: its path in the archive}"""
    links, sheets = {}, {}

    def link(name, attributes):
        if name == 'Relationship':
            links[attributes['Id']] = normpath(join('xl', attributes['Target'])).lstrip('/')

    def sheet(name, attributes):
        if name == 'sheet':
            if attributes['name'] in sheets:
                raise FileRejected('file_damaged')  # each library could read a different one
            sheets[attributes['name']] = links[next(attributes[key] for key in LINK_IDS if key in attributes)]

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
                raise FileRejected('excel_too_large')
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
                    raise FileRejected('excel_too_large')


def position_of(reference):
    """B3 -> (3, 2)"""
    match = CELL_REFERENCE.fullmatch(reference)
    if not match:  # one of millions of letters would take hours
        raise FileRejected('file_damaged')
    letters, row = match.groups()
    column = 0
    for letter in letters:
        column = column * 26 + ord(letter) - ord('A') + 1
    return int(row), column


if __name__ == '__main__':
    main()
