from datetime import date, datetime
from typing import Literal, TypedDict, Unpack

InputReason = Literal[
    'unknown_type',
    'only_purchases_are_company_equity',
    'scrip_is_received',
    'shares_missing',
    'date_in_the_future',
    'date_too_early',
    'price_negative',
    'number_too_large',
    'identity_incomplete',
    'symbol_missing',
    'price_missing',
    'price_missing_in_file',
    'split_always_counts',
    'unknown_dividend_kind',
    'not_followed',
    'nothing_to_export',
    'wrong_currency',
]
UnreadableReason = Literal[
    'digits_lost',
    'not_a_number',
    'number_in_two_ways',
    'number_out_of_range',
    'not_a_date',
    'date_in_two_ways',
    'date_is_a_number',
    'date_missing',
    'type_missing',
    'not_a_type',
    'received_as_missing',
    'not_received_as',
    'ticker_missing',
    'not_a_ticker',
    'currency_missing',
    'amount_without_price',
    'amount_missing',
    'amount_wrong',
    'dividend_with_figures',
]
FileReason = Literal[
    'file_too_large',
    'file_damaged',
    'file_without_rows',
    'file_with_too_many_rows',
    'file_with_too_many_columns',
    'file_with_too_many_tickers',
    'excel_too_large',
    'excel_too_old',
    'pdf_not_imported',
    'columns_missing',
    'columns_repeated',
    'sheet_missing',
    'sheets_repeated',
    'numbers_mixed',
    'dates_mixed',
]
RowReason = Literal[InputReason, UnreadableReason, 'oversold', 'without_transactions', 'opposite_dividend']


class Written(TypedDict):
    """A value of a file, and where it is."""

    text: str
    row: int
    sheet: str | None


class Values(TypedDict, total=False):
    """What goes in the sentence of a reason. Each one has only those that it needs."""

    symbol: str
    date: date
    until: datetime
    sold: float
    held: float
    count: int
    most: float
    fields: list[str]
    detail: str
    currency: str
    written: str  # by the customer, perhaps shortened
    column: str  # where it is written, as the file calls it
    with_decimals: str  # how to write it if it has them, and if it doesn't
    without_decimals: str
    dates: list[date]  # the two that it can be
    amount: float
    shares: float
    price: float
    columns: list[str]  # by their keys those that are missing, and as the file calls them those repeated
    sheet: str | None  # by its key the one that is missing, and else as the file calls it
    sheets: list[str]  # as the file calls them
    row: int
    found: list[Written]


class WithReason[R: str](Exception):
    """An error that the customer is told about: the client writes the sentence of its reason, in their language."""

    def __init__(self, reason: R, **values: Unpack[Values]):
        super().__init__(reason)
        self.reason = reason
        self.values = values

    def __str__(self):
        """For the log."""
        return ' '.join([self.reason, *(f'{name}={value}' for name, value in self.values.items())])


class InvalidInput(WithReason[InputReason], ValueError):
    """What the customer entered can't be accepted."""


class Unreadable(WithReason[UnreadableReason], ValueError):
    """A value of a file that can't be read, or that can be read in two ways."""


class FileRejected(WithReason[FileReason]):
    """A file that can't be imported as a whole: the same one would be rejected again."""


class ImportChanged(Exception):
    """Importing the file would no longer do what the customer agreed to."""


class PortfolioChanged(Exception):
    """The customer's transactions are no longer those with which a change was checked: it has to be checked again."""


class ChangesBusy(Exception):
    """Too many changes of the same customer are being made at this moment."""


class FilesBusy(Exception):
    """Too many files are being exported or imported at this moment."""


class TransactionsChanged(Exception):
    """A ticker has other transactions than those the customer agreed to delete with it."""

    def __init__(self, symbol, count):
        super().__init__(f'{symbol} now has {count} recorded transaction{"" if count == 1 else "s"}')
        self.symbol = symbol
        self.count = count


class TransactionNotFound(Exception):
    """The customer has no such transaction: they may have deleted it in another tab."""


class TickerNotFound(Exception):
    """The market data provider has no prices for this symbol."""

    def __init__(self, symbol, reason=None):
        super().__init__(f'no data returned for {symbol}' + (f' ({reason})' if reason else ''))
        self.symbol = symbol


class SplitNotFound(Exception):
    """There is no such split of shares that the customer held."""


class QuestionChanged(Exception):
    """The purchase that the customer was asked about no longer looks like the shares of the split."""


class TickerNotLoaded(TickerNotFound):
    """The ticker is not in the database yet; the loader (update_db.py) has to download it first."""

    def __init__(self, symbol):
        super().__init__(symbol)
        self.args = (f'{symbol} has not been loaded into the database yet; run: uv run python update_db.py {symbol}',)


class MarketDataUnavailable(Exception):
    """The market data provider gave no useful answer about a symbol, which may well exist: asking again can work."""

    def __init__(self, symbol, reason: Literal['limit', 'refused', 'no_answer', 'incomplete']):
        super().__init__(f'market data of {symbol} not available: {reason}')
        self.symbol = symbol
        self.reason = reason


class ExchangeRateNotLoaded(Exception):
    """The daily rates needed to convert to the base currency are not in the database, so amounts can't be valued."""

    def __init__(self, symbol):
        super().__init__(
            f'the exchange rate {symbol} has not been loaded into the database yet; '
            f'run: uv run python update_db.py {symbol}'
        )
        self.symbol = symbol


class StorageUnavailable(Exception):
    """The repository cannot be reached (e.g. the database is not running)."""


class CopilotNotConfigured(Exception):
    """There is no key for the language model, or it is rejected."""


class CopilotLimitReached(Exception):
    """The key can't make more requests for now, or has nothing left to spend."""

    def __init__(self, until=None, spent=False):
        super().__init__(f'{"spending " if spent else ""}limit reached until {until or "an unknown time"}')
        self.until = until  # an aware datetime, or None if not known
        self.spent = spent  # its credit or budget, rather than its requests


class CopilotRejected(Exception):
    """The language model will never answer this request: repeating it fails again."""

    def __init__(self, reason: Literal['too_long', 'too_expensive', 'model', 'not_allowed', 'refused']):
        super().__init__(f'request rejected: {reason}')
        self.reason = reason


class CopilotUnavailable(Exception):
    """The language model doesn't answer, or its answer makes no sense."""

    def __init__(self, detail='', no_provider=False):
        super().__init__(detail)
        self.no_provider = no_provider  # nobody offers the model now: it is busy, or it can't use tools
