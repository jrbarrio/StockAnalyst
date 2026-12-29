"""What the API receives and returns. Figures are values, not text: the client formats them. Rates are fractions unless
their name ends in `_pct`. A missing value, also a NaN, is sent as null."""

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from stockanalyst.domain.customers import LONGEST_SYMBOL, SYMBOL_CHARACTERS, Language
from stockanalyst.domain.errors import FileReason, InputReason, RowReason, Values
from stockanalyst.domain.portfolio import LARGEST_QUANTITY, rounded_as_stored
from stockanalyst.domain.screening import CriterionKey, CriterionValues, Verdict
from stockanalyst.domain.technical import AdxStrength, BollingerPosition, Catalyst, KeyRisk, RsiZone, Trend


class Model(BaseModel):
    model_config = ConfigDict(from_attributes=True)


ErrorCode = Literal[
    'not_signed_in',
    'customer_changed',
    'forbidden_origin',
    'not_found',
    'ticker_not_found',
    'transaction_not_found',
    'split_not_found',
    'question_changed',
    'oversold',
    'transactions_changed',
    'exchange_rate_not_loaded',
    'invalid_input',
    'file_rejected',
    'import_changed',
    'files_busy',
    'changes_busy',
    'market_data_unavailable',
    'copilot_not_configured',
    'copilot_limit',
    'copilot_spent',
    'copilot_rejected',
    'copilot_unavailable',
    'storage_unavailable',
    'internal',
]
Reason = Literal[
    InputReason,
    FileReason,
    'not_signed_in',
    'customer_changed',
    'wrong_address',
    'foreign_request',
    'not_found',
    'not_accepted',
    'wrong_fields',
    'ticker_not_found',
    'ticker_not_loaded',
    'transaction_not_found',
    'transactions_changed',
    'split_not_found',
    'question_changed',
    'oversold',
    'cannot_delete',
    'cannot_change_type',
    'cannot_choose_split',
    'exchange_rate_not_loaded',
    'import_changed',
    'files_busy',
    'changes_busy',
    'yahoo_limit',
    'yahoo_refused',
    'yahoo_no_answer',
    'yahoo_incomplete',
    'copilot_not_configured',
    'copilot_limit',
    'copilot_limit_until',
    'copilot_spent',
    'copilot_spent_until',
    'copilot_too_long',
    'copilot_too_expensive',
    'copilot_model',
    'copilot_not_allowed',
    'copilot_refused',
    'copilot_no_provider',
    'copilot_unavailable',
    'storage_unavailable',
    'internal',
]


class Error(Model):
    """`code` is what the page has to do, `reason` the sentence that the client writes, and `values` what goes in it."""

    code: ErrorCode
    reason: Reason
    values: Values


# ---------------------------------------------------------------------------
# Session
# ---------------------------------------------------------------------------


class Account(Model):
    id: int  # to send in X-Customer
    display_name: str
    name: str | None
    email: str
    created_at: datetime | None
    last_login_at: datetime | None
    language: Language | None  # None: not chosen, so the page follows the browser


class ChosenLanguage(Model):
    language: Language


class SessionState(Model):
    sign_in_configured: bool
    copilot_configured: bool
    customer: Account | None  # None: nobody is signed in


# ---------------------------------------------------------------------------
# Alerts
# ---------------------------------------------------------------------------


class Criterion(Model):
    key: CriterionKey
    group: Literal['fundamental', 'timing']
    met: bool | None  # None: not enough data to tell
    values: CriterionValues


class Screen(Model):
    verdict: Verdict
    criteria: list[Criterion]
    fundamentals_met: int
    fundamentals: int  # how many there are
    timing_met: int
    timing: int
    min_timing: int  # how many timing signals are needed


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

Symbol = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=LONGEST_SYMBOL, pattern=f'^{SYMBOL_CHARACTERS}$')
]


class FollowedTicker(Model):
    symbol: str
    name: str | None
    owned: bool
    change: float | None  # since the previous close
    transactions: int  # recorded ones, which are deleted with it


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
    trend: Trend | None
    rsi: float | None
    rsi_zone: RsiZone | None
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
    debt_to_equity: float | None  # a percentage, in spite of its name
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
    trend: Trend
    rsi: float | None
    rsi_zone: RsiZone
    adx: float | None
    adx_strength: AdxStrength
    bb_upper: float | None
    bb_middle: float | None
    bb_lower: float | None
    bb_position: BollingerPosition | None
    ema_signal: Trend
    ema_cross_days: int | None
    ma_cross_days: int | None  # trading days since the average of 50 days crossed that of 200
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
    key_risk: KeyRisk | None
    catalyst: Catalyst | None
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
    this_year: int  # usually incomplete
    annual_rate: float | None
    five_year_avg_yield_pct: float | None
    payout_ratio: float | None
    ex_dividend_date: date | None
    next_dividend: NextDividend | None
    splits: list[DatedValue]  # shares after each one per share before, oldest first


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
    pct_held: float | None  # fractions, both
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


# ---------------------------------------------------------------------------
# Portfolio. Amounts are in the base currency unless they say otherwise.
# ---------------------------------------------------------------------------

Period = Literal['1mo', '3mo', '6mo', 'ytd', '1y', '2y', '5y', '10y', 'max']


class PortfolioFigures(Model):
    value: float
    day_change: float
    day_return: float | None
    period_gain: float | None
    period_return: float | None
    period_dividends: float
    total_gain: float
    total_return: float | None
    net_invested: float
    dividends_collected: float
    dividends_last_year: float
    dividend_yield: float | None
    scrip_value: float  # the parts of the total gain, with the dividends collected
    purchased_gain: float
    realized_gain: float


class Growth(Model):
    last_12_months: float | None
    annualized: float | None
    last_12_months_on_invested: float | None
    annualized_on_invested: float | None
    since: date
    year_ago: date
    as_of: date
    under_a_year: bool


class Holding(Model):
    symbol: str
    name: str | None
    currency: str | None
    shares: float
    avg_cost: float | None  # this and the price, in the ticker's currency
    price: float | None
    cost: float | None
    value: float | None
    weight: float | None
    dividends: float
    scrip_shares: float
    total_return: float | None
    day_return: float | None
    period_return: float | None


class Stock(Model):
    symbol: str
    name: str
    position: int  # the same in every chart, so that it always has the same colour


class StockSeries(Stock):
    values: list[float | None]


class ValueChart(Model):
    dates: list[date]  # one a week for long periods
    total: list[float]
    with_dividends: list[float]
    net_invested: list[float]
    dividends: list[float]
    gain: list[float]
    stocks: list[StockSeries]  # the most valuable first
    since: date
    days: int  # with prices in the period


class Portfolio(Model):
    period: Period
    base_currency: str
    as_of: date | None
    waiting_for: list[str]  # the stocks without newer prices that hold the valuation back
    figures: PortfolioFigures
    growth: Growth | None
    holdings: list[Holding]  # largest first
    chart: ValueChart | None


# ---------------------------------------------------------------------------
# Transactions
# ---------------------------------------------------------------------------


Quantity = Annotated[
    float,
    Field(allow_inf_nan=False, ge=-LARGEST_QUANTITY, le=LARGEST_QUANTITY),
    AfterValidator(rounded_as_stored),
]
TransactionId = Annotated[int, Field(ge=1, le=2**63 - 1)]  # those of a BIGINT
RecordedType = Literal['buy', 'company_equity', 'scrip', 'sell']
DividendKind = Literal['cash', 'scrip']
ExportFormat = Literal['csv', 'xlsx', 'pdf']  # the extensions of the files


class NewTransaction(Model):
    symbol: Symbol
    type: RecordedType
    date: date
    shares: Quantity | None = None
    price: Quantity | None = None  # None: the closing price of that day


class RecordedTransaction(Model):
    id: int
    symbol: str
    type: RecordedType
    date: date
    shares: float
    price: float


class NewType(Model):
    type: RecordedType


class ChangedTransaction(Model):
    symbol: str
    type: RecordedType
    date: date
    shares: float
    marked_as_cash: date | None  # the ex-dividend date of the dividend that it was the shares of, now marked as cash
    recognized_for: date | None  # that of the dividend for which it is shown as scrip, although it is a buy


class SplitPurchase(Model):
    id: int
    type: Literal['buy', 'scrip']  # scrip also if a buy is recognized as such
    date: date
    shares: float
    price: float  # in the ticker's currency


class Transaction(Model):
    id: int | None  # None: a split, which comes from the market data
    symbol: str
    type: Literal['buy', 'company_equity', 'scrip', 'sell', 'split']  # scrip also if a buy is recognized as such
    recorded_type: RecordedType | None  # None: a split
    date: date
    shares: float  # negative for those a reverse split removed
    price: float | None  # this and the amount, in the ticker's currency
    amount: float | None
    split_ratio: float | None
    counted: bool | None  # whether a split counts for the customer; None: not a split
    shares_left_out: float | None  # by a split that doesn't count, whose `shares` are 0
    looks_recorded_by: SplitPurchase | None  # what to ask about a split: whether these are its shares, counted twice


class SplitChoice(Model):
    counted: bool
    purchase_id: TransactionId | None = None  # the purchase of the question answered; None: it wasn't one


class ChosenSplit(Model):
    symbol: str
    date: date
    counted: bool
    shares: float  # those that it adds if it counts


# ---------------------------------------------------------------------------
# Importing a file
# ---------------------------------------------------------------------------


class FileProblem(Model):
    sheet: str | None  # None: the file has no sheets
    row: int | None  # None: it isn't of one row
    reason: RowReason
    values: Values


class MissingTicker(Model):
    symbol: str
    rows: list[int]


class FileTransaction(Model):
    row: int
    symbol: str
    type: RecordedType
    date: date
    shares: float
    price: float  # in the ticker's currency
    currency: str
    at_close: bool  # the file has no price, and this is the close of that day
    far_close: float | None  # the close of that day, if the price is so far from it that it may be wrong
    recorded_as: (
        RecordedType | None
    )  # to add: the type of a recorded one equal in everything else, perhaps the same one
    like_split: date | None  # to add: the date of the split whose shares it looks like, which would count twice


class FileDividend(Model):
    row: int
    symbol: str
    ex_date: date
    kind: DividendKind
    has_dividend: bool  # without one on its date, it changes nothing


class ImportPreview(Model):
    agreed: str | None  # to import the file; None: it can't be, or it has nothing new
    problems: list[FileProblem]
    missing: list[MissingTicker]  # their data has to be downloaded before the file can be checked whole
    added: list[FileTransaction]
    skipped: list[FileTransaction]  # already recorded
    dividends_added: list[FileDividend]
    dividends_skipped: list[FileDividend]
    dividends_kept: list[FileDividend]  # recorded in the other way, which is what stays
    unused_columns: list[str]
    missing_rates: list[str]  # exchange rates without which the portfolio couldn't be valued


class Imported(Model):
    transactions: int
    dividends: int


# ---------------------------------------------------------------------------
# Dividends of the portfolio
# ---------------------------------------------------------------------------


class DividendFigures(Model):
    collected: float
    last_year: float
    dividend_yield: float | None
    as_shares: float


class DividendPayment(Model):
    symbol: str
    name: str
    ex_date: date
    shares: float
    per_share: float  # in the ticker's currency
    amount: float
    kind: DividendKind
    recorded: bool  # as a scrip dividend transaction, so it can't be cash


class PaymentTotals(Model):
    symbol: str | None  # None: all of them
    payments: int
    cash: float
    scrip: float
    suggested: int


class StockDividends(Stock):
    kind: DividendKind
    amounts: list[float]  # one per year


class YearlyDividends(Model):
    years: list[int]
    by_stock: list[StockDividends]  # the largest payer first
    cash: list[float]
    scrip: list[float]
    total: list[float]


class Dividends(Model):
    base_currency: str
    figures: DividendFigures
    by_year: YearlyDividends
    payments: list[DividendPayment]  # oldest first
    totals: list[PaymentTotals]


class ReceivedAs(Model):
    kind: DividendKind


class ExpectedPayment(Model):
    symbol: str
    ex_date: date
    shares: float
    per_share: float  # in the ticker's currency
    amount: float


class StockForecast(Stock):
    amounts: list[float]  # one per period


class ProjectedDividends(Model):
    base_currency: str
    end: date
    total: float
    next_12_months: float
    forward_yield: float | None
    next_payment: ExpectedPayment
    payments: list[ExpectedPayment]
    group_by: Literal['month', 'year']
    periods: list[date]  # the first day of each
    stocks: list[StockForecast]  # the largest payer first
    per_period: list[float]
