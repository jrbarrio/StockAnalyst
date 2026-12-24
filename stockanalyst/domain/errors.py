class InvalidInput(ValueError):
    """What the customer entered can't be accepted. The message is written for them."""


class TransactionsChanged(Exception):
    """A ticker has other transactions than those the customer agreed to delete with it."""

    def __init__(self, symbol, count):
        super().__init__(f'{symbol} now has {count} recorded transaction{"" if count == 1 else "s"}')


class TickerNotFound(Exception):
    """The market data provider has no prices for this symbol."""

    def __init__(self, symbol, reason=None):
        super().__init__(f'no data returned for {symbol}' + (f' ({reason})' if reason else ''))
        self.symbol = symbol


class TickerNotLoaded(TickerNotFound):
    """The ticker is not in the database yet; the loader (update_db.py) has to download it first."""

    def __init__(self, symbol):
        super().__init__(symbol)
        self.args = (f'{symbol} has not been loaded into the database yet; '
                     f'run: uv run python update_db.py {symbol}',)


class ExchangeRateNotLoaded(Exception):
    """The daily rates needed to convert to the base currency are not in the database, so amounts can't be valued."""

    def __init__(self, symbol):
        super().__init__(f'the exchange rate {symbol} has not been loaded into the database yet; '
                         f'run: uv run python update_db.py {symbol}')
        self.symbol = symbol


class StorageUnavailable(Exception):
    """The repository cannot be reached (e.g. the database is not running)."""
