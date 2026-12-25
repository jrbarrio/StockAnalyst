"""Import use case: the transactions and marked dividends of a file, all of them or none."""

from dataclasses import dataclass

from stockanalyst.application.customers import CustomerService
from stockanalyst.application.loader import TickerLoader
from stockanalyst.application.portfolio import PortfolioService
from stockanalyst.application.ports import PortfolioFileReader
from stockanalyst.domain.customers import Customer, normalize_symbol
from stockanalyst.domain.errors import FileRejected, ImportChanged, InvalidInput
from stockanalyst.domain.file_reading import ReadFile, read_rows
from stockanalyst.domain.importing import ImportPlan, StoredStock, plan_import
from stockanalyst.domain.portfolio import Recorded

MOST_NEW_TICKERS = 50


@dataclass(frozen=True)
class ImportPreview:
    plan: ImportPlan
    unused_columns: list[str]
    missing_rates: list[str]  # the exchange rates without which the portfolio couldn't be valued


class ImportService:
    def __init__(
        self,
        customers: CustomerService,
        portfolio: PortfolioService,
        loader: TickerLoader,
        reader: PortfolioFileReader,
    ):
        self.customers = customers
        self.tickers = customers.tickers
        self.portfolio = portfolio
        self.loader = loader
        self.reader = reader

    def check(self, customer: Customer, content: bytes) -> ImportPreview:
        """What importing the file would do. It records nothing. Raises FileRejected if it can't be imported at all."""
        file = self.reader.read(content)
        read = read_rows(file, self.tickers.clock().date())
        plan = plan_import(
            read,
            self._stored_stocks(read),
            [t for t in self.customers.transactions(customer) if not t.split],
            self.customers.dividend_kinds(customer),
        )
        if len(plan.missing) > MOST_NEW_TICKERS:
            raise FileRejected(
                f'The file has {len(plan.missing)} tickers whose data has to be downloaded, and at most '
                f'{MOST_NEW_TICKERS} can be at once. Divide it into several files, and import the oldest rows first.'
            )
        return ImportPreview(plan, file.unused_columns, self._missing_rates(plan))

    def download(self, symbol) -> str:
        """Store a ticker that a file needs, and its exchange rate. The customer doesn't follow it yet. Raises
        TickerNotFound, or MarketDataUnavailable also if its currency isn't known: taking it for the base one would reject
        the right one."""
        symbol = normalize_symbol(symbol)
        if not symbol:
            raise InvalidInput('empty ticker symbol')
        self.loader.load_new(symbol, needs_currency=True)
        return symbol

    def record(self, customer: Customer, content: bytes, agreed) -> ImportPlan:
        """Record what the file adds, all of it or nothing. `agreed` is the fingerprint of the plan that the customer was
        shown: with any other, or if what is recorded changes meanwhile, it raises ImportChanged."""
        recorded = self._recorded(customer)
        plan = self.check(customer, content).plan
        if not plan.ready or plan.fingerprint != agreed:
            raise ImportChanged
        self.customers.repository.add_import(
            customer.id,
            recorded,
            plan.symbols,
            [new.transaction for new in plan.added],
            {(new.written.symbol, new.written.ex_date): new.written.kind for new in plan.choices_added},
        )
        return plan

    def _recorded(self, customer):
        repository = self.customers.repository
        ids = frozenset(t.id for t in repository.transactions(customer.id))
        return Recorded(ids, repository.dividend_kinds(customer.id))

    def _stored_stocks(self, read: ReadFile):
        symbols = {row.symbol for row in [*read.transactions, *read.choices]}
        without_price = {t.symbol for t in read.transactions if t.price is None}
        stored = [symbol for symbol in sorted(symbols) if self.tickers.last_updated(symbol) is not None]
        return {
            symbol: StoredStock(
                stock.currency,
                self.tickers.dividends(symbol),
                self.tickers.splits(symbol),
                self.tickers.quoted_closes(symbol) if symbol in without_price else None,
            )
            for symbol, stock in self.portfolio.stocks(stored).items()
        }

    def _missing_rates(self, plan):
        stocks = self.portfolio.stocks({new.transaction.symbol for new in plan.added})
        rates = {self.portfolio.fx_symbol(stock.currency) for stock in stocks.values()} - {None}
        return sorted(rate for rate in rates if self.tickers.last_updated(rate) is None)
