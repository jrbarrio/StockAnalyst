"""Customer use cases: signing in, the tickers each customer follows, and their purchases and sales."""

from dataclasses import replace
from functools import partial

from stockanalyst.application.loader import TickerLoader
from stockanalyst.application.ports import CustomerRepository
from stockanalyst.application.service import TickerService
from stockanalyst.application.turns import CustomerTurns
from stockanalyst.domain import portfolio, screening
from stockanalyst.domain.customers import Customer, VerifiedIdentity, WatchlistItem, normalize_symbol
from stockanalyst.domain.errors import (
    ChangesBusy,
    InvalidInput,
    PortfolioChanged,
    TickerNotLoaded,
    TransactionNotFound,
    TransactionsChanged,
)
from stockanalyst.domain.portfolio import Recorded, Transaction, TransactionType, TypeChange

MOST_ATTEMPTS = 5


class CustomerService:
    def __init__(self, repository: CustomerRepository, tickers: TickerService, loader: TickerLoader | None = None):
        self.repository = repository
        self.tickers = tickers
        self.turns = CustomerTurns()
        self.loader = loader  # downloads a ticker the first time it is added; without one, only stored tickers can be

    def sign_in(self, identity: VerifiedIdentity) -> Customer:
        """Registers the customer the first time they sign in."""
        if not identity.subject or not identity.email:
            raise InvalidInput('identity provider did not return a subject and email')
        return self.repository.sign_in(identity)

    def find(self, provider, subject) -> Customer | None:
        """A customer who has signed in before; None if there is none."""
        return self.repository.find(provider, subject)

    def watchlist(self, customer: Customer) -> list[str]:
        """Symbols the customer follows, in the order they were added."""
        return [entry.symbol for entry in self.repository.watchlist(customer.id)]

    def watchlist_items(self, customer: Customer) -> list[WatchlistItem]:
        """The customer's tickers with their stored name and latest prices (no downloads)."""
        items = []
        held = {}  # shares owned, splits included
        for t in self.transactions(customer):
            held[t.symbol] = held.get(t.symbol, 0.0) + t.signed_shares
        held = {s: n if abs(n) > 1e-9 else 0.0 for s, n in held.items()}
        for entry in self.repository.watchlist(customer.id):
            info = self.tickers.company_info(entry.symbol)
            shares = held.get(entry.symbol, 0.0)
            items.append(
                WatchlistItem(entry.symbol, entry.added_at, shares=shares)
                if info is None
                else WatchlistItem(
                    entry.symbol,
                    entry.added_at,
                    name=info.display_name(entry.symbol),
                    currency=info.identity.currency,
                    price=info.market_data.price,
                    previous_close=info.market_data.last_close,
                    shares=shares,
                )
            )
        return items

    def alerts(self, customer: Customer) -> list[screening.Alert]:
        """The customer's tickers (owned and under observation) ranked by how well they match the entry criteria
        (see domain.screening.rank). Tickers without stored data are left out."""
        alerts = []
        for item in self.watchlist_items(customer):
            if (result := self.tickers.dividend_screen(item.symbol)) is not None:
                alerts.append(screening.Alert(item.symbol, result, item.name, item.owned))
        return screening.rank(alerts)

    def portfolio(self, customer: Customer) -> list[WatchlistItem]:
        """Tickers the customer owns (their transactions add up to more than 0 shares)."""
        return [item for item in self.watchlist_items(customer) if item.owned]

    def observation(self, customer: Customer) -> list[WatchlistItem]:
        """Tickers the customer watches as possible future investments (no shares held)."""
        return [item for item in self.watchlist_items(customer) if not item.owned]

    def watch(self, customer: Customer, symbol) -> str:
        """Add a ticker to the customer's observation list (if they don't follow it yet), downloading it first if it
        isn't stored: this is the only time the app downloads data. A ticker already in the portfolio stays there.

        Returns the normalized symbol. Raises TickerNotFound if the provider doesn't know it, or TickerNotLoaded if
        it isn't stored and there is no loader to download it.
        """
        symbol = normalize_symbol(symbol)
        if not symbol:
            raise InvalidInput('empty ticker symbol')
        if self.loader is not None:
            self.loader.load_new(symbol)
        elif self.tickers.last_updated(symbol) is None:
            raise TickerNotLoaded(symbol)
        self.repository.add_to_watchlist(customer.id, symbol)
        return symbol

    def unwatch(self, customer: Customer, symbol, agreed) -> None:
        """Stop following a ticker. Its transactions are deleted too: `agreed` is how many the customer was told, and
        with any other number it raises TransactionsChanged."""
        symbol = normalize_symbol(symbol)

        def prepare(recorded, _):
            count = sum(t.symbol == symbol for t in recorded)
            if count != agreed:
                raise TransactionsChanged(symbol, count)
            return partial(self.repository.remove_from_watchlist, customer.id, symbol)

        self._change(customer, prepare)

    # --- Transactions --------------------------------------------------------

    def transactions(self, customer: Customer, symbol=None) -> list[Transaction]:
        """The customer's purchases and sales (of one ticker, if given), with the shares added or removed by stock
        splits since they were bought (see domain.portfolio.split_transactions), oldest first."""
        transactions = self.with_splits(self.repository.transactions(customer.id))
        return [t for t in transactions if symbol is None or t.symbol == normalize_symbol(symbol)]

    def with_splits(self, recorded) -> list[Transaction]:
        """The recorded transactions plus the ones their tickers' stock splits make, oldest first."""
        symbols = sorted({t.symbol for t in recorded})
        splits = {s: self.tickers.splits(s) for s in symbols if self.tickers.last_updated(s) is not None}
        return portfolio.chronological([*recorded, *portfolio.split_transactions(recorded, splits)])

    def positions(self, customer: Customer) -> dict:
        """{symbol: Position} for every ticker the customer has traded."""
        return portfolio.positions(self.transactions(customer))

    def record(
        self,
        customer: Customer,
        symbol,
        side,
        shares,
        trade_date,
        price=None,
        company_equity=False,
        scrip_dividend=False,
    ) -> Transaction:
        """Record a purchase or sale. Without a price, the ticker's close on that day is used. `company_equity`
        marks a purchase made through a company equity plan; `scrip_dividend` marks shares received as a scrip
        dividend (they cost nothing: the price is what each share was worth).

        The ticker is added to the customer's tickers if needed. Raises InvalidInput, OversoldError for a sale of
        more shares than held at that date, TickerNotFound for an unknown symbol.
        """
        shares, price = float(shares or 0), None if price is None else float(price)
        today = self.tickers.clock().date()
        portfolio.check_transaction(side, shares, trade_date, price, today, company_equity, scrip_dividend)
        symbol = self.watch(customer, symbol)
        if price is None:
            price = self.tickers.close_on(symbol, trade_date)
            if price is None:
                raise InvalidInput(f'there is no {symbol} price on or before {trade_date}; enter the price you paid')
        transaction = Transaction(
            symbol,
            trade_date,
            side,
            shares,
            price,
            company_equity=bool(company_equity),
            scrip_dividend=bool(scrip_dividend),
        )

        def prepare(recorded, _):
            own = [t for t in recorded if t.symbol == symbol]
            portfolio.position(symbol, self.with_splits([*own, transaction]))  # raises if oversold
            return partial(self.repository.add_transaction, customer.id, transaction)

        return replace(transaction, id=self._change(customer, prepare))

    def sell_all(self, customer: Customer, symbol, trade_date, price=None) -> Transaction | None:
        """Sell every share held (the ticker moves to the observation list). None if nothing is held."""
        held = self.positions(customer).get(normalize_symbol(symbol))
        if held is None or not held.shares:
            return None
        return self.record(customer, symbol, portfolio.SELL, held.shares, trade_date, price)

    def delete_transaction(self, customer: Customer, transaction_id) -> None:
        """Delete a transaction, unless that would leave a later sale selling shares that were never bought."""

        def prepare(recorded, _):
            if any(t.id == transaction_id for t in recorded):
                portfolio.positions(self.with_splits([t for t in recorded if t.id != transaction_id]))
            return partial(self.repository.delete_transaction, customer.id, transaction_id)

        self._change(customer, prepare)

    def change_type(self, customer: Customer, transaction_id, type_: TransactionType) -> TypeChange:
        """Change only the type of a transaction. A scrip dividend that becomes a normal purchase can leave its dividend
        marked as cash (see domain.portfolio.type_change). Raises TransactionNotFound, or OversoldError if a sale would
        lack shares."""

        def prepare(recorded, kinds):
            current = next((t for t in recorded if t.id == transaction_id), None)
            if current is None:
                raise TransactionNotFound
            symbol, changed = current.symbol, current.with_type(type_)
            own = [changed if t.id == transaction_id else t for t in recorded if t.symbol == symbol]
            with_splits = self.with_splits(own)
            # Any type can leave a sale without shares: rounding down after a split, more shares can become fewer.
            portfolio.position(symbol, with_splits)
            dividends = {symbol: self.tickers.paid_dividends(symbol)}
            effect = portfolio.type_change(changed, current.type, with_splits, dividends, kinds)

            def save(checked):
                if changed != current:
                    self.repository.change_type(customer.id, changed, effect.marked_as_cash, checked)
                return effect

            return save

        return self._change(customer, prepare)

    def _change(self, customer, prepare):
        """Make the change that `prepare` gives for the transactions and dividend choices recorded, unless it raises. If
        they change meanwhile, by an import or another process, it is prepared again with the new ones. Raises ChangesBusy
        if they don't stop changing."""
        with self.turns.turn(customer.id):
            for _ in range(MOST_ATTEMPTS):
                recorded = self.repository.transactions(customer.id)
                kinds = self.repository.dividend_kinds(customer.id)
                change = prepare(recorded, kinds)
                try:
                    return change(checked=Recorded.of(recorded, kinds))
                except PortfolioChanged:
                    continue
            raise ChangesBusy

    # --- Dividends -------------------------------------------------------------

    def dividend_kinds(self, customer: Customer) -> dict:
        """{(symbol, ex_date): 'cash' | 'scrip'} as set by the customer; other payments were received in cash (or
        are suggested as scrip)."""
        return self.repository.dividend_kinds(customer.id)

    def set_dividend_kind(self, customer: Customer, symbol, ex_date, kind) -> None:
        """Record how a dividend payment was received: in cash or as shares (scrip)."""
        if kind not in portfolio.DIVIDEND_KINDS:
            raise InvalidInput(f'unknown dividend type {kind!r}')
        symbol = normalize_symbol(symbol)
        if symbol not in self.watchlist(customer):
            raise InvalidInput(f'{symbol} is not one of your tickers')
        with self.turns.turn(customer.id):  # it makes a change being prepared start again
            self.repository.set_dividend_kind(customer.id, symbol, ex_date, kind)

    def symbols_to_load(self) -> list[str]:
        """What the loader refreshes by default: every ticker at least one customer follows."""
        return sorted(self.repository.watched_symbols())
