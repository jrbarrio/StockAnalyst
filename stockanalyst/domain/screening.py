"""Checks a stock against the customer's criteria for buying undervalued stocks with continuous dividends.

Two groups of criteria: the fundamentals say whether the stock is a candidate (cheap against its own dividend
history, a sustainable and unbroken dividend, a reasonable price), the timing signals whether the price is at a
dip that is turning (see domain.technical). The result states which criteria are met; it is a mechanical screen of
those rules, not investment advice.
"""

from dataclasses import dataclass
from typing import Literal, TypedDict

import pandas as pd

from stockanalyst.domain import technical
from stockanalyst.domain.dates import timestamp
from stockanalyst.domain.dividends import dividends_per_year

FUNDAMENTAL, TIMING = 'fundamental', 'timing'

MAX_PAYOUT_RATIO = 0.8
MAX_PE = 20
DIVIDEND_YEARS = 5  # full calendar years with dividends
MAX_DIVIDEND_CUT = 0.10  # a year paying more than 10% less than the one before counts as a cut
RSI_LOOKBACK_DAYS = 10  # "recovering from oversold": RSI under 30 within this many trading days, rising since
SMA200_SLOPE_DAYS = 20
NEAR_SMA200 = 0.05  # "near": at most 5% above it
MIN_TIMING = 2  # timing signals needed alongside all the fundamentals

Verdict = Literal['all_met', 'timing_pending', 'not_met']
ALL_MET: Verdict = 'all_met'
TIMING_PENDING: Verdict = 'timing_pending'  # the fundamentals are met
NOT_MET: Verdict = 'not_met'

CriterionKey = Literal['yield', 'payout', 'dividends', 'pe', 'rsi', 'bollinger', 'sma200', 'ema']


class CriterionValues(TypedDict, total=False):
    """What a criterion compares. Each one has only its own, and none of them if they aren't known."""

    most: float  # what the payout ratio or the P/E has to be under
    yield_pct: float
    average_yield_pct: float  # of 5 years
    payout_ratio: float | None
    trailing_pe: float | None
    first_year: int  # of those in which there have to be dividends
    last_year: int
    years_without: list[int]
    years_with_a_cut: list[int]
    rsi: float
    lowest_rsi: float  # in the last `days`
    days: int  # trading days looked at
    price: float
    lower_band: float
    upper_band: float
    sma200: float
    rising: bool  # the average of 200 days, over `days`
    from_sma200: float  # from it to the price, as a fraction
    above: bool  # the average of 12 days, of that of 26
    crossed_days_ago: int | None


@dataclass(frozen=True)
class Criterion:
    key: CriterionKey
    group: str  # FUNDAMENTAL or TIMING
    met: bool | None  # None: not enough data to tell
    values: CriterionValues


@dataclass(frozen=True)
class Screen:
    criteria: list[Criterion]
    verdict: Verdict

    def group(self, group):
        return [c for c in self.criteria if c.group == group]

    def met(self, group):
        """How many criteria of the group are met."""
        return sum(bool(c.met) for c in self.group(group))


def annual_dividends(dividends, today):
    """Dividend per share paid in each of the last DIVIDEND_YEARS full calendar years before `today` (0 if none)."""
    this_year = timestamp(today).year
    years = range(this_year - DIVIDEND_YEARS, this_year)
    paid = dividends_per_year(dividends) if not dividends.empty else pd.Series(dtype=float)
    return pd.Series([float(paid.get(y, 0.0)) for y in years], index=list(years))


def fundamental_criteria(info, dividends, today):
    stats, valuation = info.dividend_stats, info.valuation
    dy, avg = stats.dividend_yield, stats.five_year_avg_dividend_yield
    has_yields = dy is not None and avg is not None
    payout, pe = stats.payout_ratio, valuation.trailing_pe
    return [
        Criterion(
            'yield',
            FUNDAMENTAL,
            dy > avg if has_yields else None,
            {'yield_pct': dy, 'average_yield_pct': avg} if has_yields else {},
        ),
        Criterion(
            'payout',
            FUNDAMENTAL,
            0 < payout < MAX_PAYOUT_RATIO if payout is not None else None,
            {'most': MAX_PAYOUT_RATIO, 'payout_ratio': payout},
        ),
        unbroken_dividends(dividends, today),
        Criterion('pe', FUNDAMENTAL, pe < MAX_PE if pe is not None else None, {'most': MAX_PE, 'trailing_pe': pe}),
    ]


def unbroken_dividends(dividends, today):
    yearly = annual_dividends(dividends, today)
    missing = [int(y) for y, v in yearly.items() if v <= 0]
    cuts = [
        int(y)
        for (_, before), (y, now) in zip(list(yearly.items())[:-1], list(yearly.items())[1:])
        if before > 0 and now < before * (1 - MAX_DIVIDEND_CUT)
    ]
    return Criterion(
        'dividends',
        FUNDAMENTAL,
        not missing and not cuts,
        {
            'first_year': int(yearly.index[0]),
            'last_year': int(yearly.index[-1]),
            'years_without': missing,
            'years_with_a_cut': cuts,
        },
    )


def timing_criteria(prices):
    ind = technical.indicators(prices)
    return [recovery(ind), near_lower_band(ind), pullback(ind), momentum(ind)]


def recovery(ind):
    rsi = ind['rsi'].dropna()
    if rsi.empty:
        return Criterion('rsi', TIMING, None, {})
    recent = rsi.iloc[-RSI_LOOKBACK_DAYS:]
    now, lowest = float(recent.iloc[-1]), float(recent.min())
    met = len(recent) > 1 and lowest < technical.RSI_OVERSOLD and now > lowest
    return Criterion('rsi', TIMING, met, {'rsi': now, 'lowest_rsi': lowest, 'days': RSI_LOOKBACK_DAYS})


def near_lower_band(ind):
    price, upper, lower = (float(ind[name].iloc[-1]) for name in ('close', 'bb_upper', 'bb_lower'))
    if pd.isna(upper) or pd.isna(lower):
        return Criterion('bollinger', TIMING, None, {})
    met = price <= lower + (upper - lower) * 0.2
    return Criterion('bollinger', TIMING, met, {'price': price, 'lower_band': lower, 'upper_band': upper})


def pullback(ind):
    price, sma200 = float(ind['close'].iloc[-1]), ind['sma200'].dropna()
    if len(sma200) <= SMA200_SLOPE_DAYS:
        return Criterion('sma200', TIMING, None, {})
    average = float(sma200.iloc[-1])
    rising = bool(average > sma200.iloc[-1 - SMA200_SLOPE_DAYS])
    near = price <= average * (1 + NEAR_SMA200)
    values: CriterionValues = {
        'sma200': average,
        'rising': rising,
        'days': SMA200_SLOPE_DAYS,
        'from_sma200': price / average - 1,
    }
    return Criterion('sma200', TIMING, rising and near, values)


def momentum(ind):
    last = ind.iloc[-1]
    crossed, _ = technical.days_since_cross(ind['ema12'], ind['ema26'])
    above = not pd.isna(last['ema12']) and bool(last['ema12'] > last['ema26'])
    met = above if not pd.isna(last['ema26']) else None
    return Criterion('ema', TIMING, met, {'above': above, 'crossed_days_ago': crossed})


def screen(info, dividends, prices, today):
    """The stock's Screen; None without prices or company info."""
    if info is None or prices is None or prices.empty:
        return None
    fundamentals = fundamental_criteria(info, dividends, today)
    timing = timing_criteria(prices)
    if not all(c.met for c in fundamentals):
        verdict = NOT_MET
    elif sum(bool(c.met) for c in timing) >= MIN_TIMING:
        verdict = ALL_MET
    else:
        verdict = TIMING_PENDING
    return Screen(fundamentals + timing, verdict)


@dataclass(frozen=True)
class Alert:
    """A followed stock and how well it matches the entry criteria."""

    symbol: str
    screen: Screen
    name: str | None = None
    owned: bool = False

    @property
    def timing_met(self):
        return self.screen.met(TIMING)

    @property
    def fundamentals_met(self):
        return self.screen.met(FUNDAMENTAL)

    @property
    def entry_signal(self):
        """At least MIN_TIMING timing signals: the price is at a dip that is turning."""
        return self.timing_met >= MIN_TIMING


def rank(alerts):
    """Best matches first: all criteria met, then by timing signals met, then by fundamentals met; ties by symbol."""
    return sorted(alerts, key=lambda a: (a.screen.verdict != ALL_MET, -a.timing_met, -a.fundamentals_met, a.symbol))


@dataclass(frozen=True)
class AlertTotals:
    all_met: int
    entry_signals: int
    checked: int


def totals(alerts):
    return AlertTotals(
        sum(a.screen.verdict == ALL_MET for a in alerts), sum(a.entry_signal for a in alerts), len(alerts)
    )
