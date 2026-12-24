"""Checks a stock against the customer's criteria for buying undervalued stocks with continuous dividends.

Two groups of criteria: the fundamentals say whether the stock is a candidate (cheap against its own dividend
history, a sustainable and unbroken dividend, a reasonable price), the timing signals whether the price is at a
dip that is turning (see domain.technical). The result states which criteria are met; it is a mechanical screen of
those rules, not investment advice.
"""

from dataclasses import dataclass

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

ALL_MET, TIMING_PENDING, NOT_MET = (
    'all criteria met',
    'fundamentals met, timing signals pending',
    'fundamentals not met',
)


@dataclass(frozen=True)
class Criterion:
    name: str
    group: str  # FUNDAMENTAL or TIMING
    met: bool | None  # None: not enough data to tell
    detail: str


@dataclass(frozen=True)
class Screen:
    criteria: list[Criterion]
    verdict: str  # ALL_MET, TIMING_PENDING or NOT_MET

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
    criteria = []

    dy, avg = stats.dividend_yield, stats.five_year_avg_dividend_yield
    criteria.append(
        Criterion(
            'Yield above its 5-year average',
            FUNDAMENTAL,
            dy > avg if dy is not None and avg is not None else None,
            f'Yield {dy:.2f}% against a 5-year average of {avg:.2f}%'
            if dy is not None and avg is not None
            else 'Yield or 5-year average not available',
        )
    )

    payout = stats.payout_ratio
    criteria.append(
        Criterion(
            f'Payout ratio under {MAX_PAYOUT_RATIO:.0%}',
            FUNDAMENTAL,
            0 < payout < MAX_PAYOUT_RATIO if payout is not None else None,
            f'Payout ratio {payout:.0%}' if payout is not None else 'Payout ratio not available',
        )
    )

    yearly = annual_dividends(dividends, today)
    missing = [y for y, v in yearly.items() if v <= 0]
    cuts = [
        y
        for (_, before), (y, now) in zip(list(yearly.items())[:-1], list(yearly.items())[1:])
        if before > 0 and now < before * (1 - MAX_DIVIDEND_CUT)
    ]
    if missing:
        detail = 'No dividends in ' + ', '.join(map(str, missing))
    elif cuts:
        detail = 'Dividend cut in ' + ', '.join(map(str, cuts))
    else:
        detail = f'Paid every year {yearly.index[0]}–{yearly.index[-1]} without cuts'
    criteria.append(
        Criterion(
            f'Dividends every year for {DIVIDEND_YEARS} years, no cuts', FUNDAMENTAL, not missing and not cuts, detail
        )
    )

    pe = valuation.trailing_pe
    criteria.append(
        Criterion(
            f'P/E under {MAX_PE}',
            FUNDAMENTAL,
            pe < MAX_PE if pe is not None else None,
            f'Trailing P/E {pe:.1f}' if pe is not None else 'P/E not available (no earnings or no data)',
        )
    )
    return criteria


def timing_criteria(prices):
    ind = technical.indicators(prices)
    last = ind.iloc[-1]
    criteria = []

    rsi = ind['rsi'].dropna()
    recent = rsi.iloc[-RSI_LOOKBACK_DAYS:]
    recovering = (
        bool(len(recent) > 1 and recent.min() < technical.RSI_OVERSOLD and recent.iloc[-1] > recent.min())
        if len(rsi)
        else None
    )
    criteria.append(
        Criterion(
            'RSI recovering from oversold',
            TIMING,
            recovering,
            f'RSI {rsi.iloc[-1]:.1f}, lowest {recent.min():.1f} in the last {RSI_LOOKBACK_DAYS} trading days'
            if len(rsi)
            else 'Not enough price history',
        )
    )

    upper, lower = last['bb_upper'], last['bb_lower']
    has_bands = not pd.isna(upper) and not pd.isna(lower)
    criteria.append(
        Criterion(
            'Price near or below the lower Bollinger band',
            TIMING,
            bool(last['close'] <= lower + (upper - lower) * 0.2) if has_bands else None,
            f'Price {last["close"]:,.2f}, bands {lower:,.2f} – {upper:,.2f}'
            if has_bands
            else 'Not enough price history',
        )
    )

    sma200 = ind['sma200'].dropna()
    if len(sma200) > SMA200_SLOPE_DAYS:
        rising = sma200.iloc[-1] > sma200.iloc[-1 - SMA200_SLOPE_DAYS]
        near = last['close'] <= sma200.iloc[-1] * (1 + NEAR_SMA200)
        criteria.append(
            Criterion(
                'Pullback toward a rising SMA 200',
                TIMING,
                bool(rising and near),
                f'SMA 200 {sma200.iloc[-1]:,.2f}, {"rising" if rising else "falling"} over {SMA200_SLOPE_DAYS} days; '
                f'price {last["close"] / sma200.iloc[-1] - 1:+.1%} from it',
            )
        )
    else:
        criteria.append(Criterion('Pullback toward a rising SMA 200', TIMING, None, 'Not enough price history'))

    ema_cross, _ = technical.days_since_cross(ind['ema12'], ind['ema26'])
    above = not pd.isna(last['ema12']) and last['ema12'] > last['ema26']
    criteria.append(
        Criterion(
            'EMA 12 above EMA 26 (rebound confirmed)',
            TIMING,
            bool(above) if not pd.isna(last['ema26']) else None,
            (
                f'{"Above" if above else "Below"} since they crossed {ema_cross} trading days ago'
                if ema_cross is not None
                else ('Above' if above else 'Below')
            ),
        )
    )
    return criteria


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
