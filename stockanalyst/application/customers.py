"""Customer use cases: signing in, the tickers each customer follows, and their purchases and sales."""

from dataclasses import replace

from stockanalyst.application.loader import TickerLoader
from stockanalyst.application.ports import CustomerRepository
from stockanalyst.application.service import TickerService
from stockanalyst.domain import portfolio, screening
from stockanalyst.domain.customers import Customer, VerifiedIdentity, WatchlistItem, normalize_symbol
from stockanalyst.domain.errors import InvalidInput, TickerNotLoaded, TransactionsChanged
from stockanalyst.domain.portfolio import Transaction


class CustomerService:
    def __init__(self, repository: CustomerRepository, tickers: TickerService, loader: TickerLoader | None = None):
        self.repository = repository
        self.tickers = tickers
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
        recorded = sum(t.symbol == symbol for t in self.repository.transactions(customer.id))
        if recorded != agreed:
            raise TransactionsChanged(symbol, recorded)
        self.repository.remove_from_watchlist(customer.id, symbol)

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
        if side not in (portfolio.BUY, portfolio.SELL):
            raise InvalidInput(f'unknown transaction type {side!r}')
        if company_equity and side != portfolio.BUY:
            raise InvalidInput('only purchases can be company equity')
        if scrip_dividend and (side != portfolio.BUY or company_equity):
            raise InvalidInput('a scrip dividend is shares received, not a sale or a company equity purchase')
        shares = float(shares or 0)
        if not shares > 0:
            raise InvalidInput('enter how many shares (more than 0)')
        if trade_date > self.tickers.clock().date():
            raise InvalidInput("the date can't be in the future")
        if trade_date < portfolio.EARLIEST_TRADE_DATE:
            raise InvalidInput(f"the date can't be before {portfolio.EARLIEST_TRADE_DATE:%d %b %Y}")
        if price is not None and not float(price) >= 0:
            raise InvalidInput("the price can't be negative")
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
            float(price),
            company_equity=bool(company_equity),
            scrip_dividend=bool(scrip_dividend),
        )
        recorded = [t for t in self.repository.transactions(customer.id) if t.symbol == symbol]
        portfolio.position(symbol, self.with_splits([*recorded, transaction]))  # raises if oversold
        transaction_id = self.repository.add_transaction(customer.id, transaction)
        return replace(transaction, id=transaction_id)

    def sell_all(self, customer: Customer, symbol, trade_date, price=None) -> Transaction | None:
        """Sell every share held (the ticker moves to the observation list). None if nothing is held."""
        held = self.positions(customer).get(normalize_symbol(symbol))
        if held is None or not held.shares:
            return None
        return self.record(customer, symbol, portfolio.SELL, held.shares, trade_date, price)

    def delete_transaction(self, customer: Customer, transaction_id) -> None:
        """Delete a transaction, unless that would leave a later sale selling shares that were never bought."""
        transactions = self.repository.transactions(customer.id)
        remaining = [t for t in transactions if t.id != transaction_id]
        if len(remaining) == len(transactions):
            return
        portfolio.positions(self.with_splits(remaining))  # raises OversoldError
        self.repository.delete_transaction(customer.id, transaction_id)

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
        self.repository.set_dividend_kind(customer.id, symbol, ex_date, kind)

    def symbols_to_load(self) -> list[str]:
        """What the loader refreshes by default: every ticker at least one customer follows."""
        return sorted(self.repository.watched_symbols())
