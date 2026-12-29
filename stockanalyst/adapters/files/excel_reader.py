"""Reads the transactions and the dividends of an Excel file. Its other sheets are calculated from them."""

from datetime import datetime

from stockanalyst.adapters.files.excel_tables import open_excel
from stockanalyst.adapters.files.names import EX_DATE
from stockanalyst.adapters.files.sheets import DIVIDENDS, TRANSACTIONS
from stockanalyst.adapters.files.tables import Header, check_number_of_rows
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

NOT_READ = (NAME, AMOUNT)
NEEDED = {
    TRANSACTIONS: (DATE, TICKER, TYPE, SHARES, PRICE, CURRENCY),
    DIVIDENDS: (EX_DATE, TICKER, RECEIVED_AS),
}
WITHOUT_VALUE = 'an error, or a formula without a value'


def read_excel(content):
    rows, unused = [], []
    for sheet, (name, table, without_value) in open_excel(content).items():
        header, sheet_rows = read_sheet(NEEDED[sheet], name, table, without_value)
        unused += header.unused
        rows += sheet_rows
        check_number_of_rows(len(rows))
    if not rows:
        raise FileRejected('file_without_rows')
    return WrittenFile(rows, unused, has_amounts=False)  # they are formulas, which always fit


def read_sheet(needed, sheet, table, without_value):
    header, rows = None, []
    # python-calamine leaves out the last rows if they are empty, and to it a cell without a value is.
    left_out = sorted({row for row, _ in without_value if row > len(table)})
    empty = [''] * (len(table[0]) if table else 0)
    for row, values in [*enumerate(table, start=1), *((row, empty) for row in left_out)]:
        if not any(filled(value) for value in values) and header is None:
            continue
        if header is None:
            header = Header(values, needed, NOT_READ, sheet=sheet)
            continue
        values = [WITHOUT_VALUE if (row, column) in without_value else v for column, v in enumerate(values, start=1)]
        cells = {column: cell(value) for column, value in header.cells(values).items() if column not in NOT_READ}
        if any(value is not None for value in cells.values()):  # one with only an amount is a row left empty
            if EX_DATE in cells:
                cells[DATE] = cells.pop(EX_DATE)
            rows.append(WrittenRow(Place(row, sheet), cells, header.titles))
    return header or Header([], needed, sheet=sheet), rows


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
