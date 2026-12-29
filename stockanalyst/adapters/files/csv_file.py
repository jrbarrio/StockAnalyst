"""The portfolio as a table of text. It is written for spreadsheets set to Spanish, with `;` between columns and decimal
commas, and read as any of them saves it."""

import csv
import io
from decimal import Context, Decimal

from stockanalyst.adapters.files.names import NAMES
from stockanalyst.adapters.files.tables import Header, check_number_of_rows
from stockanalyst.domain.errors import FileRejected
from stockanalyst.domain.file_reading import (
    AMOUNT,
    CURRENCY,
    DATE,
    NAME,
    PRICE,
    SHARES,
    TICKER,
    TYPE,
    Place,
    WrittenFile,
    WrittenRow,
)
from stockanalyst.domain.portfolio_file import CHOICE_TYPES, type_of

COLUMNS = (DATE, TICKER, NAME, TYPE, SHARES, PRICE, CURRENCY, AMOUNT)
DELIMITERS = ';,\t'
FORMULA_STARTS = ('=', '+', '-', '@', '\t', '\r', '\n')
DECIMALS = Decimal('1e-8')  # those that are stored
EXACT = Context(prec=60)  # more digits than any amount has


class CsvWriter:
    shows_value = False

    def write(self, portfolio, language):
        names = NAMES[language]
        rows = [
            *((t.trade_date, transaction_row(t, portfolio.stocks[t.symbol], names)) for t in portfolio.transactions),
            *((d.ex_date, dividend_row(d, portfolio.stocks[d.symbol], names)) for d in portfolio.dividends),
        ]
        text = io.StringIO()
        writer = csv.writer(text, delimiter=';')
        writer.writerow([names.columns[column] for column in COLUMNS])
        writer.writerows(row for _, row in sorted(rows, key=lambda dated: dated[0]))
        return text.getvalue().encode('utf-8-sig')  # without the mark, Excel doesn't read it as UTF-8


def transaction_row(transaction, stock, names):
    shares, price = Decimal(str(transaction.shares)), Decimal(str(transaction.price))
    return [
        transaction.trade_date.isoformat(),
        as_text(stock.symbol),
        as_text(stock.name),
        names.types[type_of(transaction)],
        number(shares),
        number(price),
        as_text(stock.currency),
        number(amount(shares, price)),
    ]


def dividend_row(dividend, stock, names):
    type_ = names.types[CHOICE_TYPES[dividend.kind]]
    return [dividend.ex_date.isoformat(), as_text(stock.symbol), as_text(stock.name), type_, '', '', '', '']


def amount(shares, price):
    exact = EXACT.multiply(shares, price)
    return (
        exact.quantize(DECIMALS, context=EXACT) or exact
    )  # a tiny one keeps every decimal: as 0, it couldn't be imported


def number(value):
    whole, _, decimals = f'{value:f}'.partition('.')
    decimals = decimals.rstrip('0')
    if len(decimals) == 3:
        decimals += '0'  # 1,727 could also be read as 1727
    return f'{whole},{decimals}' if decimals else whole


def as_text(value):
    """A spreadsheet would run a name such as =1+1 as a formula."""
    return f"'{value}" if value.startswith(FORMULA_STARTS) else value


# --- Reading -------------------------------------------------------------------


def read_csv(content):
    text = decoded(content)
    lines = csv.reader(io.StringIO(text, newline=''), delimiter=delimiter_of(text), strict=True)
    header, rows = None, []
    try:
        for row, cells in enumerate(lines, start=1):
            if not any(cell.strip() for cell in cells):
                continue
            if header is None:
                header = Header(cells, needed=[column for column in COLUMNS if column != NAME], optional=[NAME])
                continue
            check_number_of_rows(len(rows) + 1)
            rows.append(WrittenRow(Place(row), header.cells([without_mark(cell) for cell in cells]), header.titles))
    except csv.Error as error:
        raise FileRejected('file_damaged') from error
    if header is None or not rows:
        raise FileRejected('file_without_rows')
    return WrittenFile(rows, header.unused, has_amounts=True)


def decoded(content):
    for encoding in ('utf-8-sig', 'cp1252'):  # Excel saves CSV files in the second one, in Western Europe
        try:
            text = content.decode(encoding)
        except UnicodeDecodeError:
            continue
        if not any(character < ' ' and character not in '\t\r\n' for character in set(text)):
            return text
    raise FileRejected('file_damaged')


def delimiter_of(text):
    titles = text.lstrip().partition('\n')[0]
    return max(DELIMITERS, key=titles.count)


def without_mark(value):
    """Undoes as_text."""
    return value[1:] if value.startswith("'") and value[1:].startswith(FORMULA_STARTS) else value
