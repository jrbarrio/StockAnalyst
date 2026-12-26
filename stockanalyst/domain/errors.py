from typing import Literal


class InvalidInput(ValueError):
    """What the customer entered can't be accepted. The message is written for them."""


class FileRejected(Exception):
    """A file that can't be imported as a whole: the same one would be rejected again. The message is written for the
    customer."""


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
