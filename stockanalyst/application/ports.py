"""Ports: the interfaces the application core needs from the outside world. Adapters implement them."""

from collections.abc import Sequence
from datetime import date, datetime
from typing import Protocol

import pandas as pd

from stockanalyst.domain.chat import Message, Reply, Tool
from stockanalyst.domain.customers import Customer, Language, VerifiedIdentity, WatchlistEntry
from stockanalyst.domain.file_reading import WrittenFile
from stockanalyst.domain.models import (
    CompanyInfo,
    Frequency,
    InstitutionalHolder,
    NewsArticle,
    PriceTargets,
    RecommendationTrend,
    Statement,
    TickerSnapshot,
)
from stockanalyst.domain.portfolio import Recorded, Transaction
from stockanalyst.domain.portfolio_file import ExportedPortfolio


class MarketDataProvider(Protocol):
    """Where ticker data comes from (Yahoo Finance)."""

    def fetch(self, symbol: str) -> TickerSnapshot:
        """Everything available for `symbol`. An unknown symbol returns a snapshot with empty prices. Raises
        MarketDataUnavailable if it can't tell."""


class TickerRepository(Protocol):
    """Where ticker data is stored and read back (Postgres). Raises StorageUnavailable if it can't be reached."""

    def save(self, snapshot: TickerSnapshot) -> None:
        """Store a snapshot atomically and mark the ticker as updated now."""

    def last_updated(self, symbol: str) -> datetime | None:
        """When `symbol` was last saved, or None if it has never been fully saved."""

    def last_price_date(self, symbol: str) -> date | None:
        """Trading day of the latest stored price, or None if there are no prices."""

    def prices(self, symbol: str) -> pd.DataFrame:
        """Daily prices, oldest first (see models.PRICE_COLUMNS)."""

    def closes(self, symbol: str) -> pd.Series:
        """Daily closing price by date, oldest first: the `close` column of prices(), without reading the rest."""

    def splits(self, symbol: str) -> pd.Series:
        """Split ratio by date, oldest first: the `stock_splits` column of prices(), only on days with a split."""

    def dividends(self, symbol: str) -> pd.Series:
        """Dividend per share indexed by ex-dividend date, oldest first."""

    def company_info(self, symbol: str) -> CompanyInfo | None:
        """None if the ticker is not stored."""

    def statement(self, symbol: str, statement: Statement, frequency: Frequency) -> pd.DataFrame: ...

    def recommendations(self, symbol: str) -> list[RecommendationTrend]:
        """Most recent month first."""

    def price_targets(self, symbol: str) -> PriceTargets | None: ...

    def major_holders(self, symbol: str) -> dict[str, float]: ...

    def institutional_holders(self, symbol: str) -> list[InstitutionalHolder]:
        """Largest holding first."""

    def news(self, symbol: str, limit: int) -> list[NewsArticle]:
        """Newest first."""


class CustomerRepository(Protocol):
    """Where customers and their watchlists are stored. Raises StorageUnavailable if it can't be reached."""

    def sign_in(self, identity: VerifiedIdentity, language: Language | None = None) -> Customer:
        """Register the customer on first sign-in (update email/name otherwise) and record the login. Without a language,
        theirs stays as it is."""

    def set_language(self, customer_id: int, language: Language) -> None: ...

    def find(self, provider: str, subject: str) -> Customer | None:
        """The customer an identity provider knows by `subject`, or None if they never signed in."""

    def watchlist(self, customer_id: int) -> list[WatchlistEntry]:
        """Tickers the customer follows, in the order they were added, with the net shares of their transactions."""

    def add_to_watchlist(self, customer_id: int, symbol: str) -> None:
        """Follow a ticker that is already stored. Adding it twice is a no-op."""

    # The changes that depend on what is recorded say with what they were checked. If it is no longer that, they raise
    # PortfolioChanged. Changes of the same customer at the same time wait for each other.

    def remove_from_watchlist(self, customer_id: int, symbol: str, checked: Recorded) -> None:
        """Stop following a ticker; its transactions are removed too."""

    def transactions(self, customer_id: int) -> list[Transaction]:
        """All the customer's transactions, oldest first."""

    def add_transaction(self, customer_id: int, transaction: Transaction, checked: Recorded) -> int:
        """Store a transaction for a ticker the customer follows. Returns its id."""

    def delete_transaction(self, customer_id: int, transaction_id: int, checked: Recorded) -> None: ...

    def change_type(
        self, customer_id: int, transaction: Transaction, cash_dividend: date | None, checked: Recorded
    ) -> None:
        """Store the type of `transaction`, and mark as cash the dividend of its ticker with the ex-dividend date
        `cash_dividend`, if any: both, or nothing."""

    def dividend_kinds(self, customer_id: int) -> dict:
        """{(symbol, ex_date): 'cash' | 'scrip'} for the payments whose type the customer has set."""

    def set_dividend_kind(self, customer_id: int, symbol: str, ex_date, kind: str) -> None:
        """Record how a dividend payment was received (the ticker must be one the customer follows)."""

    def split_choices(self, customer_id: int) -> dict:
        """{(symbol, split date): whether it counts} for the splits about which the customer has chosen."""

    def set_split_counted(
        self, customer_id: int, symbol: str, split_date: date, counted: bool, checked: Recorded
    ) -> None:
        """Record whether a split counts for the customer (the ticker must be one they follow)."""

    def add_import(self, customer_id: int, expected: Recorded, symbols, transactions, kinds) -> None:
        """Follow `symbols` and store `transactions` and `kinds`, {(symbol, ex_date): kind}: all of it, or nothing.
        Raises ImportChanged if what the customer has isn't `expected`."""

    def watched_symbols(self) -> list[str]:
        """Every ticker followed by at least one customer."""


class PortfolioFileWriter(Protocol):
    """One of the formats in which a portfolio can be exported."""

    @property
    def shows_value(self) -> bool:
        """Whether the file needs the portfolio valued, with its exchange rates."""

    def write(self, portfolio: ExportedPortfolio, language: Language) -> bytes: ...


class PortfolioFileReader(Protocol):
    """Reads the files that can be imported."""

    def read(self, content: bytes) -> WrittenFile:
        """Its rows, without checking their values. Raises FileRejected if it isn't such a file, or is too large."""


class ChatModel(Protocol):
    """The language model behind the Copilot (OpenRouter)."""

    def reply(self, messages: Sequence[Message], tools: Sequence[Tool]) -> Reply:
        """The next step of the conversation, with text, calls or both. Raises CopilotNotConfigured,
        CopilotLimitReached, CopilotRejected or CopilotUnavailable."""
