"""From the cells of a file to the transactions and dividends that it says, or what is wrong with each row."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from stockanalyst.domain.customers import LONGEST_SYMBOL, normalize_symbol
from stockanalyst.domain.errors import (
    FileReason,
    FileRejected,
    InvalidInput,
    RowReason,
    Unreadable,
    UnreadableReason,
    Values,
    Written,
)
from stockanalyst.domain.portfolio import LARGEST_QUANTITY, check_transaction, rounded_as_stored
from stockanalyst.domain.portfolio_file import KINDS, RowType, side_of
from stockanalyst.domain.written_values import (
    Style,
    date_order_of,
    decimal_mark_of,
    is_product,
    read_date,
    read_number,
    shortened,
    trimmed,
)

# The columns, by a key: each language has its own names for them.
DATE, TICKER, NAME, TYPE = 'date', 'ticker', 'name', 'type'
SHARES, PRICE, CURRENCY, AMOUNT = 'shares', 'price', 'currency', 'amount'
RECEIVED_AS = 'received_as'  # of the dividends, in the files that have them apart
SAME_CURRENCY = {'GBX': 'GBp'}  # two names for pence


@dataclass(frozen=True)
class Place:
    """Where a row is, as a spreadsheet shows it."""

    row: int
    sheet: str | None = None  # None in a file without sheets


@dataclass(frozen=True)
class WrittenRow:
    """A transaction, or a dividend that says how it was received: in RECEIVED_AS or, with the transactions, in TYPE."""

    place: Place
    # By column: text, a number or a date as a spreadsheet stores them, or None. In TYPE and RECEIVED_AS, a RowType if the
    # name is known.
    cells: dict[str, object]
    titles: dict[str, str]  # by column: how the file calls it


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
    reason: RowReason
    values: Values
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
        is_dividend = RECEIVED_AS in row.cells or known_type(row, TYPE) in KINDS
        try:
            if is_dividend:
                read.choices.append(read_choice(row, style))
            else:
                read.transactions.append(read_transaction(row, style, file.has_amounts, today))
        except (Unreadable, InvalidInput) as error:
            read.problems.append(Problem(error.reason, error.values, row.place))
            if not is_dividend:
                read.troubled.add(normalize_symbol(text_in(row, TICKER)))
    return read


# --- How the file writes its values ---------------------------------------------


def style_of(file):
    numbers = (SHARES, PRICE, AMOUNT) if file.has_amounts else (SHARES, PRICE)
    return Style(
        decimal_mark=the_only_one(file.rows, numbers, decimal_mark_of, 'numbers_mixed'),
        date_order=the_only_one(file.rows, (DATE,), date_order_of, 'dates_mixed'),
    )


def the_only_one(rows, columns, proven_by, mixture: FileReason):
    """What every value that proves something agrees on; None if none does."""
    first = {}
    for row in rows:
        for column in columns:
            text = row.cells.get(column)
            if isinstance(text, str) and (style := proven_by(text)):
                first.setdefault(style, (text, row.place))
    if len(first) > 1:
        found = [Written(text=shortened(text), row=place.row, sheet=place.sheet) for text, place in first.values()]
        raise FileRejected(mixture, found=found)
    return next(iter(first), None)


# --- Rows ------------------------------------------------------------------------


def text_in(row, column):
    value = row.cells.get(column)
    return '' if value is None else trimmed(str(value))


def known_type(row, column):
    value = row.cells.get(column)
    return value if isinstance(value, RowType) else None


def row_type(row, column, missing: UnreadableReason, unknown: UnreadableReason):
    type_, written = known_type(row, column), text_in(row, column)
    if type_ is None:
        raise Unreadable(unknown, written=shortened(written)) if written else Unreadable(missing)
    return type_


def read_symbol(row):
    symbol = normalize_symbol(text_in(row, TICKER))
    if not symbol:
        raise Unreadable('ticker_missing')
    if len(symbol) > LONGEST_SYMBOL or not all('!' <= character <= '~' for character in symbol):
        raise Unreadable('not_a_ticker', written=shortened(symbol))
    return symbol


def read_day(row, style):
    value = row.cells.get(DATE)
    if isinstance(value, date):
        return value
    if not text_in(row, DATE):
        raise Unreadable('date_missing')
    if not isinstance(value, str):
        raise Unreadable('date_is_a_number', written=str(value))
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
            error.values['column'] = row.titles[column]
            raise
    else:
        raise Unreadable('not_a_number', written=shortened(str(value)), column=row.titles[column])
    if not number.is_finite() or abs(number) > LARGEST_QUANTITY**2:
        raise Unreadable('number_out_of_range', written=shortened(str(value)), column=row.titles[column])
    return number


def read_transaction(row, style, has_amounts, today):
    type_ = row_type(row, TYPE, 'type_missing', 'not_a_type')
    symbol, day = read_symbol(row), read_day(row, style)
    shares, price = read_quantity(row, SHARES, style), read_quantity(row, PRICE, style)
    if has_amounts:
        check_amount(shares, price, read_quantity(row, AMOUNT, style))
    shares = rounded_as_stored(float(shares or 0))
    price = None if price is None else rounded_as_stored(float(price))
    check_transaction(side_of(type_), shares, day, price, today)
    currency = text_in(row, CURRENCY)
    if not currency:
        raise Unreadable('currency_missing')
    return FileTransaction(row.place, type_, symbol, day, shares, price, SAME_CURRENCY.get(currency, currency))


def check_amount(shares, price, amount):
    """A spreadsheet in another language can turn 1727,325 into 1727325 without a warning: then the amount, which it also
    has, no longer fits."""
    if price is None:
        if amount:
            raise Unreadable('amount_without_price')
    elif amount is None:
        raise Unreadable('amount_missing')
    elif not is_product(amount, shares or 0, price):
        raise Unreadable('amount_wrong', amount=float(amount), shares=float(shares or 0), price=float(price))


def read_choice(row, style):
    if RECEIVED_AS in row.cells:
        type_ = row_type(row, RECEIVED_AS, 'received_as_missing', 'not_received_as')
    else:
        type_ = row_type(row, TYPE, 'type_missing', 'not_a_type')
    symbol, ex_date = read_symbol(row), read_day(row, style)
    if any(text_in(row, column) for column in (SHARES, PRICE, AMOUNT)):
        raise Unreadable('dividend_with_figures')
    return FileChoice(row.place, symbol, ex_date, KINDS[type_])
