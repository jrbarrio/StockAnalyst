"""Domain model for one ticker. Adapters translate to and from these types; nothing here does I/O.

Tabular data stays in pandas:
- prices: DataFrame indexed by trade date (naive DatetimeIndex) with columns PRICE_COLUMNS
- dividends / splits: Series indexed by date
- financial statements: DataFrame with line items as rows and period-end dates (datetime.date) as columns,
  most recent first
"""
from dataclasses import dataclass, field, fields
from datetime import date, datetime
from enum import StrEnum

import pandas as pd

PRICE_COLUMNS = ['open', 'high', 'low', 'close', 'adj_close', 'volume', 'dividends', 'stock_splits']


class Statement(StrEnum):
    INCOME = 'income_stmt'
    BALANCE_SHEET = 'balance_sheet'
    CASH_FLOW = 'cashflow'


class Frequency(StrEnum):
    ANNUAL = 'annual'
    QUARTERLY = 'quarterly'


# ---------------------------------------------------------------------------
# Company information, grouped by topic. Every field is optional because the
# provider only returns what applies (crypto has no valuation ratios, etc.).
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Section:
    def is_empty(self):
        return all(getattr(self, f.name) is None for f in fields(self))


@dataclass(frozen=True)
class Identity(Section):
    long_name: str | None = None
    short_name: str | None = None
    quote_type: str | None = None  # EQUITY, CRYPTOCURRENCY, ETF...
    currency: str | None = None
    exchange: str | None = None
    full_exchange_name: str | None = None

    @property
    def exchange_name(self):
        return self.full_exchange_name or self.exchange


@dataclass(frozen=True)
class Profile(Section):
    sector: str | None = None
    industry: str | None = None
    country: str | None = None
    city: str | None = None
    website: str | None = None
    full_time_employees: int | None = None
    long_business_summary: str | None = None


@dataclass(frozen=True)
class MarketData(Section):
    current_price: float | None = None
    regular_market_price: float | None = None
    previous_close: float | None = None
    regular_market_previous_close: float | None = None
    volume: float | None = None
    regular_market_volume: float | None = None
    average_volume: float | None = None
    fifty_two_week_low: float | None = None
    fifty_two_week_high: float | None = None
    beta: float | None = None

    @property
    def price(self):
        return self.current_price or self.regular_market_price

    @property
    def last_close(self):
        return self.previous_close or self.regular_market_previous_close

    @property
    def change(self):
        """Of the price since the last close, in the ticker's currency."""
        return self.price - self.last_close if self.price is not None and self.last_close else None

    @property
    def change_rate(self):
        """The same as a fraction, e.g. 0.025 = +2.5%."""
        return self.change / self.last_close if self.change is not None else None

    @property
    def last_volume(self):
        return self.volume or self.regular_market_volume


@dataclass(frozen=True)
class Valuation(Section):
    market_cap: float | None = None
    enterprise_value: float | None = None
    trailing_pe: float | None = None
    forward_pe: float | None = None
    trailing_eps: float | None = None
    price_to_book: float | None = None
    price_to_sales_trailing_12m: float | None = None
    enterprise_to_ebitda: float | None = None
    enterprise_to_revenue: float | None = None
    trailing_peg_ratio: float | None = None


@dataclass(frozen=True)
class Profitability(Section):
    """Fractions, 0.12 = 12%."""
    profit_margins: float | None = None
    operating_margins: float | None = None
    return_on_assets: float | None = None
    return_on_equity: float | None = None
    revenue_growth: float | None = None


@dataclass(frozen=True)
class BalanceSheet(Section):
    total_cash: float | None = None
    total_debt: float | None = None
    debt_to_equity: float | None = None
    current_ratio: float | None = None
    free_cashflow: float | None = None


@dataclass(frozen=True)
class DividendStats(Section):
    """Yields are already percentages (4.35 = 4.35%); payout ratio is a fraction."""
    dividend_rate: float | None = None
    dividend_yield: float | None = None
    five_year_avg_dividend_yield: float | None = None
    payout_ratio: float | None = None
    ex_dividend_date: date | None = None       # latest announced ex-dividend date (may be past or upcoming)
    dividend_date: date | None = None          # payment date of that dividend, when announced
    last_dividend_value: float | None = None   # per share, of the dividend on last_dividend_date
    last_dividend_date: date | None = None


@dataclass(frozen=True)
class AnalystConsensus(Section):
    recommendation_key: str | None = None  # strong_buy, buy, hold, sell...
    number_of_analyst_opinions: int | None = None


@dataclass(frozen=True)
class CompanyInfo:
    identity: Identity = field(default_factory=Identity)
    profile: Profile = field(default_factory=Profile)
    market_data: MarketData = field(default_factory=MarketData)
    valuation: Valuation = field(default_factory=Valuation)
    profitability: Profitability = field(default_factory=Profitability)
    balance_sheet: BalanceSheet = field(default_factory=BalanceSheet)
    dividend_stats: DividendStats = field(default_factory=DividendStats)
    analyst_consensus: AnalystConsensus = field(default_factory=AnalystConsensus)

    def display_name(self, symbol):
        return self.identity.long_name or self.identity.short_name or symbol

    def is_known(self):
        """True when there is enough to show a ticker page (a price or a name)."""
        return bool(self.market_data.price or self.identity.long_name)


def section_types():
    """{CompanyInfo field name: Section subclass}, in declaration order."""
    return {f.name: f.type for f in fields(CompanyInfo)}


# ---------------------------------------------------------------------------
# Analysts, holders and news
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class RecommendationTrend:
    period: str  # '0m' = current month, '-1m' = one month earlier...
    strong_buy: int = 0
    buy: int = 0
    hold: int = 0
    sell: int = 0
    strong_sell: int = 0

    @property
    def months_ago(self):
        return -int(self.period.removesuffix('m'))


@dataclass(frozen=True)
class PriceTargets:
    current: float | None = None  # price when the targets were fetched
    low: float | None = None
    high: float | None = None
    mean: float | None = None
    median: float | None = None

    @property
    def upside(self):
        """Mean target relative to the current price, e.g. 0.146 = +14.6%."""
        return self.mean / self.current - 1 if self.mean and self.current else None


@dataclass(frozen=True)
class InstitutionalHolder:
    holder: str
    date_reported: date | None = None
    pct_held: float | None = None  # fraction of shares outstanding
    shares: int | None = None
    value: float | None = None
    pct_change: float | None = None


@dataclass(frozen=True)
class NewsArticle:
    id: str
    title: str
    url: str | None = None
    provider: str | None = None
    published_at: datetime | None = None
    summary: str | None = None


# ---------------------------------------------------------------------------
# Everything the provider returns for one ticker
# ---------------------------------------------------------------------------

@dataclass
class TickerSnapshot:
    symbol: str
    prices: pd.DataFrame
    info: CompanyInfo | None = None  # None: not available, leave stored info as it is
    statements: dict[tuple[Statement, Frequency], pd.DataFrame] = field(default_factory=dict)
    recommendations: list[RecommendationTrend] = field(default_factory=list)
    price_targets: PriceTargets | None = None  # None: not available, leave stored targets as they are
    major_holders: dict[str, float] = field(default_factory=dict)
    institutional_holders: list[InstitutionalHolder] = field(default_factory=list)
    news: list[NewsArticle] = field(default_factory=list)

    @property
    def dividends(self):
        return self.prices['dividends'][self.prices['dividends'] > 0]
