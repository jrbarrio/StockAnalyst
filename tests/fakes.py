"""In-memory adapters for the application's ports, so the core can be tested without Postgres or Yahoo."""

from copy import deepcopy
from dataclasses import replace
from datetime import UTC, datetime
from functools import lru_cache
from itertools import count

import pandas as pd

from stockanalyst.domain.chat import Reply
from stockanalyst.domain.customers import Customer, WatchlistEntry
from stockanalyst.domain.errors import ImportChanged, PortfolioChanged
from stockanalyst.domain.models import PRICE_COLUMNS, CompanyInfo, Identity, MarketData, TickerSnapshot
from stockanalyst.domain.portfolio import CASH, Recorded


def daily_prices(start='2024-01-01', end='2026-09-25', close=10.0):
    return _built_prices(start, end, close).copy()


@lru_cache(maxsize=None, typed=True)  # building them took most of the time of the tests; 10 and 10.0 give other columns
def _built_prices(start, end, close):
    index = pd.bdate_range(start, end, name='date')
    data = pd.DataFrame(0.0, index=index, columns=PRICE_COLUMNS)
    data[['open', 'high', 'low', 'close', 'adj_close']] = close
    data['volume'] = 1000.0
    return data


def snapshot(symbol, prices=None):
    return TickerSnapshot(
        symbol=symbol,
        prices=daily_prices() if prices is None else prices,
        info=CompanyInfo(identity=Identity(long_name=f'{symbol} Inc.'), market_data=MarketData(current_price=10.0)),
    )


class FakeProvider:
    def __init__(self, snapshots=None, error=None):
        self.snapshots = snapshots or {}
        self.error = error
        self.fetched = []

    def fetch(self, symbol):
        self.fetched.append(symbol)
        if self.error:
            raise self.error
        return self.snapshots.get(symbol) or TickerSnapshot(symbol, pd.DataFrame(columns=PRICE_COLUMNS))


class FakeRepository:
    def __init__(self, clock=lambda: datetime.now(UTC)):
        self.clock = clock
        self.saved = {}
        self.updated = {}

    def save(self, snapshot):
        self.saved[snapshot.symbol] = snapshot
        self.updated[snapshot.symbol] = self.clock()

    def last_updated(self, symbol):
        return self.updated.get(symbol)

    def last_price_date(self, symbol):
        snapshot = self.saved.get(symbol)
        return snapshot.prices.index[-1].date() if snapshot is not None and not snapshot.prices.empty else None

    def prices(self, symbol):
        return self._prices(symbol)

    def closes(self, symbol):
        return self._prices(symbol)['close']

    def splits(self, symbol):
        splits = self._prices(symbol)['stock_splits']
        return splits[splits > 0]

    def _prices(self, symbol):  # separate, so that a test can make only prices() fail
        if symbol not in self.saved:  # like the database: no rows
            return pd.DataFrame(columns=PRICE_COLUMNS, index=pd.DatetimeIndex([]), dtype=float)
        return self.saved[symbol].prices

    def dividends(self, symbol):
        return self.saved[symbol].dividends

    def company_info(self, symbol):
        snap = self.saved.get(symbol)
        return snap.info if snap else None

    def statement(self, symbol, statement, frequency):
        without_data = pd.DataFrame(columns=['line_item', 'period_end', 'value'])  # as in Postgres
        return self.saved[symbol].statements.get((statement, frequency), without_data)

    def recommendations(self, symbol):
        return self.saved[symbol].recommendations

    def price_targets(self, symbol):
        return self.saved[symbol].price_targets

    def major_holders(self, symbol):
        return self.saved[symbol].major_holders

    def institutional_holders(self, symbol):
        return self.saved[symbol].institutional_holders

    def news(self, symbol, limit):
        return self.saved[symbol].news[:limit]


class FakeCustomerRepository:
    def __init__(self, clock=lambda: datetime.now(UTC)):
        self.clock = clock
        self.transaction_ids = count(1)
        self.customers = {}  # (provider, subject) -> Customer
        self.watchlists = {}  # customer id -> [symbols]
        self.trades = {}  # customer id -> [Transaction]
        self.kinds = {}  # customer id -> {(symbol, ex_date): kind}
        self.splits = {}  # customer id -> {(symbol, split date): whether it counts}

    def sign_in(self, identity, language=None):
        key = (identity.provider, identity.subject)
        existing = self.customers.get(key)
        now = self.clock()
        customer = Customer(
            existing.id if existing else len(self.customers) + 1,
            identity.email,
            identity.name,
            created_at=existing.created_at if existing else now,
            last_login_at=now,
            language=language or (existing.language if existing else None),
        )
        self.customers[key] = customer
        return customer

    def find(self, provider, subject):
        return self.customers.get((provider, subject))

    def set_language(self, customer_id, language):
        for key, customer in self.customers.items():
            if customer.id == customer_id:
                self.customers[key] = replace(customer, language=language)

    def watchlist(self, customer_id):
        trades = self.trades.get(customer_id, [])
        return [
            WatchlistEntry(s, shares=sum(t.signed_shares for t in trades if t.symbol == s))
            for s in self.watchlists.get(customer_id, [])
        ]

    def add_to_watchlist(self, customer_id, symbol):
        symbols = self.watchlists.setdefault(customer_id, [])
        if symbol not in symbols:
            symbols.append(symbol)

    def recorded(self, customer_id):
        return Recorded.of(
            self.trades.get(customer_id, []), self.dividend_kinds(customer_id), self.split_choices(customer_id)
        )

    def check_unchanged(self, customer_id, checked):
        if self.recorded(customer_id) != checked:
            raise PortfolioChanged

    def remove_from_watchlist(self, customer_id, symbol, checked):
        self.check_unchanged(customer_id, checked)
        if symbol in self.watchlists.get(customer_id, []):
            self.watchlists[customer_id].remove(symbol)
            self.trades[customer_id] = [t for t in self.trades.get(customer_id, []) if t.symbol != symbol]
            for choices in (self.kinds, self.splits):
                choices[customer_id] = {k: v for k, v in choices.get(customer_id, {}).items() if k[0] != symbol}

    def transactions(self, customer_id):
        return sorted(self.trades.get(customer_id, []), key=lambda t: (t.trade_date, t.id))

    def add_transaction(self, customer_id, transaction, checked):
        self.check_unchanged(customer_id, checked)
        assert transaction.symbol in self.watchlists.get(customer_id, [])  # like the database foreign key
        transaction_id = next(self.transaction_ids)
        self.trades.setdefault(customer_id, []).append(replace(transaction, id=transaction_id))
        return transaction_id

    def delete_transaction(self, customer_id, transaction_id, checked):
        self.check_unchanged(customer_id, checked)
        self.trades[customer_id] = [t for t in self.trades.get(customer_id, []) if t.id != transaction_id]

    def change_type(self, customer_id, transaction, cash_dividend, checked):
        self.check_unchanged(customer_id, checked)
        self.trades[customer_id] = [transaction if t.id == transaction.id else t for t in self.trades[customer_id]]
        if cash_dividend is not None:
            self.set_dividend_kind(customer_id, transaction.symbol, cash_dividend, CASH)

    def dividend_kinds(self, customer_id):
        return dict(self.kinds.get(customer_id, {}))

    def set_dividend_kind(self, customer_id, symbol, ex_date, kind):
        assert symbol in self.watchlists.get(customer_id, [])  # like the database foreign key
        self.kinds.setdefault(customer_id, {})[symbol, ex_date] = kind

    def split_choices(self, customer_id):
        return dict(self.splits.get(customer_id, {}))

    def set_split_counted(self, customer_id, symbol, split_date, counted, checked):
        self.check_unchanged(customer_id, checked)
        assert symbol in self.watchlists.get(customer_id, [])  # like the database foreign key
        self.splits.setdefault(customer_id, {})[symbol, split_date] = counted

    def add_import(self, customer_id, expected, symbols, transactions, kinds):
        if self.recorded(customer_id) != expected:
            raise ImportChanged
        before = [deepcopy(kept.get(customer_id)) for kept in (self.watchlists, self.trades, self.kinds)]
        try:
            for symbol in symbols:
                self.add_to_watchlist(customer_id, symbol)
            for transaction in transactions:
                self.add_transaction(customer_id, transaction, self.recorded(customer_id))
            for (symbol, ex_date), kind in kinds.items():
                self.set_dividend_kind(customer_id, symbol, ex_date, kind)
        except Exception:  # like a database transaction
            self.watchlists[customer_id], self.trades[customer_id], self.kinds[customer_id] = (
                kept or empty for kept, empty in zip(before, ([], [], {}), strict=True)
            )
            raise

    def watched_symbols(self):
        return list({s for symbols in self.watchlists.values() for s in symbols})


class FakeChatModel:
    """Answers with each of `replies` in turn, or raises it. `asked` has the messages and the tools of each request."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.asked = []

    def reply(self, messages, tools):
        self.asked.append((messages, tools))
        reply = self.replies.pop(0) if self.replies else Reply('Nothing else to say.')
        if isinstance(reply, Exception):
            raise reply
        return reply
