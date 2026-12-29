"""Customers and the tickers they follow.

A customer's followed tickers form two lists: the portfolio (tickers they own, shares > 0) and the observation
list (tickers they watch as possible future investments, shares = 0). The shares come from the customer's
purchases and sales (see domain/portfolio.py).
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, get_args

Language = Literal['en', 'es']
LANGUAGES = get_args(Language)


@dataclass(frozen=True)
class VerifiedIdentity:
    """Who signed in, as asserted by an identity provider (e.g. Google OpenID Connect claims)."""

    provider: str  # 'google'
    subject: str  # provider's stable user id ("sub" claim)
    email: str
    name: str | None = None


@dataclass(frozen=True)
class Customer:
    id: int
    email: str
    name: str | None = None
    created_at: datetime | None = None  # first sign-in
    last_login_at: datetime | None = None
    language: Language | None = None  # None: not chosen, so the page follows the browser

    @property
    def display_name(self):
        return self.name or self.email


@dataclass(frozen=True)
class WatchlistEntry:
    symbol: str
    added_at: datetime | None = None
    shares: float = 0.0  # how many the customer owns; 0 = just watching


@dataclass(frozen=True)
class WatchlistItem:
    """A watchlist entry with the ticker's stored name and latest prices, for showing the list."""

    symbol: str
    added_at: datetime | None = None
    name: str | None = None
    currency: str | None = None
    price: float | None = None
    previous_close: float | None = None
    shares: float = 0.0

    @property
    def owned(self):
        """True for portfolio tickers, False for observation tickers."""
        return self.shares > 0

    @property
    def value(self):
        """What the customer's shares are worth at the latest price, in the ticker's currency."""
        return self.shares * self.price if self.shares and self.price else None

    @property
    def change(self):
        """Change since the previous close as a fraction, e.g. 0.0241 = +2.41%."""
        return self.price / self.previous_close - 1 if self.price and self.previous_close else None


LONGEST_SYMBOL = 30
SYMBOL_CHARACTERS = r'[!-~]*'


def normalize_symbol(symbol):
    """Ticker symbols are stored upper-case without surrounding spaces, e.g. ' tef.mc ' -> 'TEF.MC'."""
    return (symbol or '').strip().upper()
