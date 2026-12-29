"""Customer use cases: signing in, the tickers each customer follows, and their purchases and sales."""

from dataclasses import replace
from functools import partial

from stockanalyst.application.loader import TickerLoader
from stockanalyst.application.ports import CustomerRepository
from stockanalyst.application.service import TickerService
from stockanalyst.application.turns import CustomerTurns
from stockanalyst.domain import portfolio, screening
from stockanalyst.domain.customers import Customer, Language, VerifiedIdentity, WatchlistItem, normalize_symbol
from stockanalyst.domain.errors import (
    ChangesBusy,
    InvalidInput,
    PortfolioChanged,
    QuestionChanged,
    SplitNotFound,
    TickerNotLoaded,
    TransactionNotFound,
    TransactionsChanged,
)
from stockanalyst.domain.portfolio import Recorded, Split, Transaction, TransactionType, TypeChange

MOST_ATTEMPTS = 5


class CustomerService:
    def __init__(self, repository: CustomerRepository, tickers: TickerService, loader: TickerLoader | None = None):
        self.repository = repository
        self.tickers = tickers
        self.turns = CustomerTurns()
        self.loader = loader  # downloads a ticker the first time it is added; without one, only stored tickers can be

    def sign_in(self, identity: VerifiedIdentity, language: Language | None = None) -> Customer:
        """Registers the customer the first time they sign in. `language` is the one chosen before signing in, if any."""
        if not identity.subject or not identity.email:
            raise InvalidInput('identity_incomplete')
        return self.repository.sign_in(identity, language)

    def choose_language(self, customer: Customer, language: Language):
        self.repository.set_language(customer.id, language)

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
            raise InvalidInput('symbol_missing')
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

        def prepare(recorded, *_):
            count = sum(t.symbol == symbol for t in recorded)
            if count != agreed:
                raise TransactionsChanged(symbol, count)
            return partial(self.repository.remove_from_watchlist, customer.id, symbol)

        self._change(customer, prepare)

    # --- Transactions --------------------------------------------------------

    def transactions(self, customer: Customer, symbol=None) -> list[Transaction]:
        """The customer's purchases and sales (of one ticker, if given), with the shares added or removed by stock
        splits since they were bought (see domain.portfolio.split_transactions), oldest first."""
        recorded = self.repository.transactions(customer.id)
        transactions = self.with_splits(recorded, self.repository.split_choices(customer.id))
        return [t for t in transactions if symbol is None or t.symbol == normalize_symbol(symbol)]

    def recorded_and_splits(self, customer: Customer) -> tuple[list[Transaction], list[Split]]:
        """What the customer has recorded, and the splits of those shares, also the ones that don't count for them."""
        recorded = self.repository.transactions(customer.id)
        return recorded, self._splits(recorded, self.repository.split_choices(customer.id))

    def _splits(self, recorded, split_choices):
        symbols = sorted({t.symbol for t in recorded})
        ratios = {s: self.tickers.splits(s) for s in symbols if self.tickers.last_updated(s) is not None}
        return portfolio.customer_splits(recorded, ratios, split_choices)

    def with_splits(self, recorded, split_choices) -> list[Transaction]:
        """The recorded transactions plus the ones that the splits that count make, oldest first."""
        splits = self._splits(recorded, split_choices)
        return portfolio.chronological([*recorded, *(s.transaction for s in splits if s.counts)])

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
                raise InvalidInput('price_missing', symbol=symbol, date=trade_date)
        transaction = Transaction(
            symbol,
            trade_date,
            side,
            shares,
            price,
            company_equity=bool(company_equity),
            scrip_dividend=bool(scrip_dividend),
        )

        def prepare(recorded, _, split_choices):
            own = [t for t in recorded if t.symbol == symbol]
            portfolio.position(symbol, self.with_splits([*own, transaction], split_choices))  # raises if oversold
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

        def prepare(recorded, _, split_choices):
            if any(t.id == transaction_id for t in recorded):
                left = [t for t in recorded if t.id != transaction_id]
                portfolio.positions(self.with_splits(left, split_choices))
            return partial(self.repository.delete_transaction, customer.id, transaction_id)

        self._change(customer, prepare)

    def change_type(self, customer: Customer, transaction_id, type_: TransactionType) -> TypeChange:
        """Change only the type of a transaction. A scrip dividend that becomes a normal purchase can leave its dividend
        marked as cash (see domain.portfolio.type_change). Raises TransactionNotFound, or OversoldError if a sale would
        lack shares."""

        def prepare(recorded, kinds, split_choices):
            current = next((t for t in recorded if t.id == transaction_id), None)
            if current is None:
                raise TransactionNotFound
            symbol, changed = current.symbol, current.with_type(type_)
            own = [changed if t.id == transaction_id else t for t in recorded if t.symbol == symbol]
            with_splits = self.with_splits(own, split_choices)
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

    def count_split(self, customer: Customer, symbol, split_date, counted: bool, purchase_id=None) -> Split:
        """Choose whether a split that adds shares counts for the customer. `purchase_id` is the purchase that they were
        asked about, if any: raises QuestionChanged if it no longer looks like the shares of the split. Raises
        SplitNotFound, or OversoldError if a sale would lack shares."""
        symbol = normalize_symbol(symbol)
        key = symbol, split_date

        def prepare(recorded, _, split_choices):
            own = [t for t in recorded if t.symbol == symbol]
            splits = self._splits(own, split_choices)
            split = next((s for s in splits if s.key == key), None)
            if split is None:
                raise SplitNotFound
            if not split.adds:
                raise InvalidInput('split_always_counts')
            if purchase_id is not None:
                asked = portfolio.split_questions(own, splits).get(key)
                if asked is None or asked.id != purchase_id:
                    raise QuestionChanged
            portfolio.position(symbol, self.with_splits(own, {**split_choices, key: counted}))

            def save(checked):
                self.repository.set_split_counted(customer.id, symbol, split_date, counted, checked)
                return replace(split, choice=counted)

            return save

        return self._change(customer, prepare)

    def _change(self, customer, prepare):
        """Make the change that `prepare` gives for the transactions and choices recorded, unless it raises. If
        they change meanwhile, by an import or another process, it is prepared again with the new ones. Raises ChangesBusy
        if they don't stop changing."""
        with self.turns.turn(customer.id):
            for _ in range(MOST_ATTEMPTS):
                recorded = self.repository.transactions(customer.id)
                kinds = self.repository.dividend_kinds(customer.id)
                split_choices = self.repository.split_choices(customer.id)
                change = prepare(recorded, kinds, split_choices)
                try:
                    return change(checked=Recorded.of(recorded, kinds, split_choices))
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
            raise InvalidInput('unknown_dividend_kind', written=str(kind))
        symbol = normalize_symbol(symbol)
        if symbol not in self.watchlist(customer):
            raise InvalidInput('not_followed', symbol=symbol)
        with self.turns.turn(customer.id):  # it makes a change being prepared start again
            self.repository.set_dividend_kind(customer.id, symbol, ex_date, kind)

    def symbols_to_load(self) -> list[str]:
        """What the loader refreshes by default: every ticker at least one customer follows."""
        return sorted(self.repository.watched_symbols())
