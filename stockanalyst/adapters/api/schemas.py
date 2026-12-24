"""What the API receives and returns. Figures are values, not text: the client formats them. Rates are fractions unless
their name ends in `_pct`. A missing value, also a NaN, is sent as null."""
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints


class Model(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Error(Model):
    code: Literal['not_signed_in', 'forbidden_origin', 'not_found', 'ticker_not_found', 'oversold',
                  'exchange_rate_not_loaded', 'invalid_input', 'storage_unavailable', 'internal']
    message: str


# ---------------------------------------------------------------------------
# Session
# ---------------------------------------------------------------------------

class Account(Model):
    display_name: str
    name: str | None
    email: str
    created_at: datetime | None
    last_login_at: datetime | None


class SessionState(Model):
    sign_in_configured: bool
    customer: Account | None  # None: nobody is signed in


# ---------------------------------------------------------------------------
# Alerts
# ---------------------------------------------------------------------------

class Criterion(Model):
    name: str
    group: Literal['fundamental', 'timing']
    met: bool | None  # None: not enough data to tell
    detail: str


class Screen(Model):
    verdict: Literal['all criteria met', 'fundamentals met, timing signals pending', 'fundamentals not met']
    criteria: list[Criterion]
    fundamentals_met: int
    fundamentals: int  # how many there are
    timing_met: int
    timing: int
    min_timing: int    # how many timing signals are needed


class Alert(Model):
    symbol: str
    name: str | None
    owned: bool
    entry_signal: bool
    screen: Screen


class AlertTotals(Model):
    all_met: int
    entry_signals: int
    checked: int


class Alerts(Model):
    alerts: list[Alert]
    totals: AlertTotals


# ---------------------------------------------------------------------------
# Followed tickers
# ---------------------------------------------------------------------------

Symbol = Annotated[str, StringConstraints(strip_whitespace=True, max_length=30, pattern=r'^[!-~]*$')]


class FollowedTicker(Model):
    symbol: str
    name: str | None
    owned: bool
    change: float | None  # since the previous close
    transactions: int     # recorded ones, which are deleted with it


class NewTicker(Model):
    symbol: Symbol


class AddedTicker(Model):
    symbol: str


# ---------------------------------------------------------------------------
# One ticker
# ---------------------------------------------------------------------------

class NextDividend(Model):
    per_share: float | None
    ex_date: date | None
    pay_date: date | None
    estimated: bool


class KeyFigures(Model):
    price: float | None
    change: float | None
    change_rate: float | None
    fifty_two_week_low: float | None
    fifty_two_week_high: float | None
    volume: float | None
    average_volume: float | None
    market_cap: float | None
    dividend_yield_pct: float | None
    trailing_pe: float | None
    forward_pe: float | None
    trailing_eps: float | None
    price_to_book: float | None
    beta: float | None


class AtAGlance(Model):
    """Each part is null if it couldn't be worked out."""
    screen: Screen | None
    trend: str | None
    rsi: float | None
    rsi_zone: str | None
    target: float | None
    target_change: float | None
    next_dividend: NextDividend | None
    shares: float
    value: float | None  # in the ticker's currency


class Profile(Model):
    long_business_summary: str | None
    website: str | None
    sector: str | None
    industry: str | None
    country: str | None
    city: str | None
    full_time_employees: int | None


class Statistics(Model):
    enterprise_value: float | None
    enterprise_to_ebitda: float | None
    enterprise_to_revenue: float | None
    price_to_sales_trailing_12m: float | None
    trailing_peg_ratio: float | None
    profit_margins: float | None
    operating_margins: float | None
    return_on_assets: float | None
    return_on_equity: float | None
    revenue_growth: float | None
    total_cash: float | None
    total_debt: float | None
    debt_to_equity: float | None
    current_ratio: float | None
    free_cashflow: float | None


class TickerDetails(Model):
    name: str
    exchange: str | None
    currency: str | None
    figures: KeyFigures
    glance: AtAGlance
    profile: Profile
    statistics: Statistics


class Ticker(Model):
    symbol: str
    loaded_at: datetime
    price_date: date | None
    details: TickerDetails | None  # None: Yahoo gave neither its price nor its name


class PeriodSummary(Model):
    change: float | None
    high: float | None
    low: float | None
    last: float | None
    last_date: date


class MovingAverage(Model):
    window: int
    values: list[float | None]


class MovingAverages(Model):
    dates: list[date]  # daily, even if the bars are weekly
    lines: list[MovingAverage]


class Prices(Model):
    dates: list[date]
    open: list[float | None]
    high: list[float | None]
    low: list[float | None]
    close: list[float | None]
    adj_close: list[float | None]
    volume: list[float | None]
    averages: MovingAverages
    summary: PeriodSummary


class Signals(Model):
    as_of: date
    price: float
    sma50: float | None
    sma200: float | None
    trend: str
    rsi: float | None
    rsi_zone: str
    adx: float | None
    adx_strength: str
    bb_upper: float | None
    bb_middle: float | None
    bb_lower: float | None
    bb_position: str
    ema_signal: str
    ema_cross_days: int | None
    year_low: float | None
    year_high: float | None
    target: float | None
    target_change: float | None


class Risk(Model):
    annual_return: float | None
    volatility: float | None
    sharpe: float | None
    sortino: float | None
    max_drawdown: float | None
    avg_drawdown_days: float | None


class Technical(Model):
    signals: Signals
    risk: Risk | None
    summary: str
    key_risk: str | None
    catalyst: str | None
    screen: Screen | None


class Indicators(Model):
    dates: list[date]
    close: list[float | None]
    ema12: list[float | None]
    ema26: list[float | None]
    sma50: list[float | None]
    sma200: list[float | None]
    bb_upper: list[float | None]
    bb_lower: list[float | None]
    rsi: list[float | None]
    adx: list[float | None]


class StatementLine(Model):
    name: str
    values: list[float | None]  # one per period


class FinancialStatement(Model):
    periods: list[date]  # newest first
    lines: list[StatementLine]


class DatedValue(Model):
    date: date
    value: float


class YearlyDividend(Model):
    year: int
    per_share: float


class TickerDividends(Model):
    payments: list[DatedValue]  # per share, by ex-dividend date, oldest first
    last_year: list[DatedValue]
    last_two_years: list[DatedValue]
    per_year: list[YearlyDividend]
    this_year: int              # usually incomplete
    annual_rate: float | None
    five_year_avg_yield_pct: float | None
    payout_ratio: float | None
    ex_dividend_date: date | None
    next_dividend: NextDividend | None
    splits: list[DatedValue]    # shares after each one per share before, oldest first


class PriceTargets(Model):
    mean: float | None
    low: float | None
    high: float | None
    upside: float | None


class RecommendationTrend(Model):
    period: str
    months_ago: int
    strong_buy: int
    buy: int
    hold: int
    sell: int
    strong_sell: int


class Analysts(Model):
    consensus: str | None
    opinions: int | None
    targets: PriceTargets | None
    trends: list[RecommendationTrend]  # oldest first


class MajorHolder(Model):
    name: str
    value: float | None


class InstitutionalHolder(Model):
    holder: str
    date_reported: date | None
    pct_held: float | None    # fractions, both
    shares: int | None
    value: float | None
    pct_change: float | None


class Holders(Model):
    major: list[MajorHolder]
    institutional: list[InstitutionalHolder]


class NewsArticle(Model):
    id: str
    title: str
    url: str | None
    provider: str | None
    published_at: datetime | None
