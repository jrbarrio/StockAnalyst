"""From the cells of a file to the transactions and dividends that it says, or what is wrong with each row."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from stockanalyst.domain.customers import LONGEST_SYMBOL, normalize_symbol
from stockanalyst.domain.errors import FileRejected, InvalidInput
from stockanalyst.domain.portfolio import LARGEST_QUANTITY, check_transaction, rounded_as_stored
from stockanalyst.domain.portfolio_file import KINDS, RECEIVED, RowType, side_of
from stockanalyst.domain.written_values import (
    Style,
    Unreadable,
    date_order_of,
    decimal_mark_of,
    is_product,
    quoted,
    read_date,
    read_number,
    trimmed,
)

DATE, TICKER, NAME, TYPE = 'Date', 'Ticker', 'Name', 'Type'
SHARES, PRICE, CURRENCY, AMOUNT = 'Shares', 'Price', 'Currency', 'Amount'
RECEIVED_AS = 'Received as'  # of the dividends, in the files that have them apart
TYPES = {type_.value.casefold(): type_ for type_ in RowType}
SAME_CURRENCY = {'GBX': 'GBp'}  # two names for pence


@dataclass(frozen=True)
class Place:
    """Where a row is, as a spreadsheet shows it."""

    row: int
    sheet: str | None = None  # None in a file without sheets

    def __str__(self):
        return f'row {self.row} of {self.sheet}' if self.sheet else f'row {self.row}'


@dataclass(frozen=True)
class WrittenRow:
    """A transaction, or a dividend that says how it was received: in RECEIVED_AS or, with the transactions, in TYPE."""

    place: Place
    cells: dict[str, object]  # by column: text, a number or a date as a spreadsheet stores them, or None


@dataclass(frozen=True)
class WrittenFile:
    rows: list[WrittenRow]
    unused_columns: list[str]
    has_amounts: bool  # as they were written, to check the numbers with


@dataclass(frozen=True)
class FileTransaction:
    place: Place
    type: RowType
    symbol: str
    date: date
    shares: float
    price: float | None  # None: the close of that day
    currency: str


@dataclass(frozen=True)
class FileChoice:
    """A dividend that the file marks as received in cash or in shares."""

    place: Place
    symbol: str
    ex_date: date
    kind: str


@dataclass(frozen=True)
class Problem:
    message: str
    place: Place | None = None  # None: it isn't of one row


@dataclass(frozen=True)
class ReadFile:
    transactions: list[FileTransaction]
    choices: list[FileChoice]
    problems: list[Problem]
    troubled: set[str]  # the tickers of the transactions that are wrong

    @property
    def traded(self):
        return self.troubled | {t.symbol for t in self.transactions}


def read_rows(file: WrittenFile, today) -> ReadFile:
    """Raises FileRejected if its rows contradict each other in how they write numbers or dates."""
    style = style_of(file)
    read = ReadFile([], [], [], set())
    for row in file.rows:
        is_dividend = RECEIVED_AS in row.cells or TYPES.get(text_in(row, TYPE).casefold()) in KINDS
        try:
            if is_dividend:
                read.choices.append(read_choice(row, style))
            else:
                read.transactions.append(read_transaction(row, style, file.has_amounts, today))
        except (Unreadable, InvalidInput) as error:
            read.problems.append(Problem(str(error), row.place))
            if not is_dividend:
                read.troubled.add(normalize_symbol(text_in(row, TICKER)))
    return read


# --- How the file writes its values ---------------------------------------------


def style_of(file):
    numbers = (SHARES, PRICE, AMOUNT) if file.has_amounts else (SHARES, PRICE)
    return Style(
        decimal_mark=the_only_one(file.rows, numbers, decimal_mark_of, 'numbers with a decimal comma and with a point'),
        date_order=the_only_one(file.rows, (DATE,), date_order_of, 'dates with the day first and with the month first'),
    )


def the_only_one(rows, columns, proven_by, mixture):
    """What every value that proves something agrees on; None if none does."""
    first = {}
    for row in rows:
        for column in columns:
            text = row.cells.get(column)
            if isinstance(text, str) and (style := proven_by(text)):
                first.setdefault(style, (text, row.place))
    if len(first) > 1:
        (one, there), (other, elsewhere) = first.values()
        raise FileRejected(
            f'The file mixes {mixture}: {quoted(one)} in {there} and {quoted(other)} in {elsewhere}. '
            'Write all of them in the same way.'
        )
    return next(iter(first), None)


# --- Rows ------------------------------------------------------------------------


def text_in(row, column):
    value = row.cells.get(column)
    return '' if value is None else trimmed(str(value))


def row_type(row):
    written = text_in(row, TYPE)
    if not written:
        raise Unreadable('the type is missing')
    if written.casefold() not in TYPES:
        raise Unreadable(f'{quoted(written)} is not a type: use {", ".join(RowType)}')
    return TYPES[written.casefold()]


def received_as(row):
    written = text_in(row, RECEIVED_AS)
    kinds = {name.casefold(): kind for kind, name in RECEIVED.items()}
    if not written:
        raise Unreadable('how the dividend was received is missing')
    if written.casefold() not in kinds:
        raise Unreadable(f'{quoted(written)} is not how a dividend is received: use {" or ".join(RECEIVED.values())}')
    return kinds[written.casefold()]


def read_symbol(row):
    symbol = normalize_symbol(text_in(row, TICKER))
    if not symbol:
        raise Unreadable('the ticker is missing')
    if len(symbol) > LONGEST_SYMBOL or not all('!' <= character <= '~' for character in symbol):
        raise Unreadable(f'{quoted(symbol)} is not a ticker')
    return symbol


def read_day(row, style):
    value = row.cells.get(DATE)
    if isinstance(value, date):
        return value
    if not text_in(row, DATE):
        raise Unreadable('the date is missing')
    if not isinstance(value, str):
        raise Unreadable(f'the date is the number {value}: give the cell the format of a date')
    return read_date(value, style)


def read_quantity(row, column, style):
    """The number in a column, or None if it is empty."""
    value = row.cells.get(column)
    if not text_in(row, column):
        return None
    if isinstance(value, float):
        number = Decimal(str(value))
    elif isinstance(value, str):
        try:
            number = read_number(value, style)
        except Unreadable as error:
            raise Unreadable(f'{column}: {error}') from error
    else:
        raise Unreadable(f'{column}: {quoted(str(value))} is not a number')
    if not number.is_finite() or abs(number) > LARGEST_QUANTITY**2:
        raise Unreadable(f'{column}: {quoted(str(value))} is out of range')
    return number


def read_transaction(row, style, has_amounts, today):
    type_, symbol, day = row_type(row), read_symbol(row), read_day(row, style)
    shares, price = read_quantity(row, SHARES, style), read_quantity(row, PRICE, style)
    if has_amounts:
        check_amount(shares, price, read_quantity(row, AMOUNT, style))
    shares = rounded_as_stored(float(shares or 0))
    price = None if price is None else rounded_as_stored(float(price))
    check_transaction(side_of(type_), shares, day, price, today)
    currency = text_in(row, CURRENCY)
    if not currency:
        raise Unreadable('the currency is missing')
    return FileTransaction(row.place, type_, symbol, day, shares, price, SAME_CURRENCY.get(currency, currency))


def check_amount(shares, price, amount):
    """A spreadsheet in another language can turn 1727,325 into 1727325 without a warning: then the amount, which it also
    has, no longer fits."""
    if price is None:
        if amount:
            raise Unreadable('there is an amount but no price')
    elif amount is None:
        raise Unreadable('the amount is missing: write shares × price')
    elif not is_product(amount, shares or 0, price):
        raise Unreadable(f"the amount {amount} isn't {shares} shares × {price}: correct the one that is wrong")


def read_choice(row, style):
    kind = received_as(row) if RECEIVED_AS in row.cells else KINDS[row_type(row)]
    symbol, ex_date = read_symbol(row), read_day(row, style)
    if any(text_in(row, column) for column in (SHARES, PRICE, AMOUNT)):
        raise Unreadable('a dividend in cash or in shares has only a date and a ticker')
    return FileChoice(row.place, symbol, ex_date, kind)
