"""A stock's next dividend: the one the company has announced, or else an estimate from its dividend history."""

from dataclasses import dataclass
from datetime import date

import pandas as pd

from stockanalyst.domain.dates import calendar_years, timestamp

ANNOUNCED, ESTIMATED = 'announced', 'estimated'


@dataclass(frozen=True)
class NextDividend:
    ex_date: date | None  # buy before it to earn the dividend
    pay_date: date | None  # when it is paid; None if not announced
    per_share: float | None  # in the ticker's currency; None if not known
    source: str  # ANNOUNCED (by the company, via the data provider) or ESTIMATED


def dividends_per_year(dividends):
    """Dividend per share paid in each calendar year with dividends (`dividends`: per share by ex-date)."""
    return dividends.groupby(calendar_years(dividends)).sum()


def paid_since(dividends, years, today):
    """The dividends with an ex-date in the last `years` years."""
    return dividends[dividends.index > timestamp(today) - pd.DateOffset(years=years)]


def next_dividend(stats, dividends, today):
    """The next dividend payment of a stock as of `today`, or None if there is none to expect.

    If the announced ex-dividend date is today or later, or its payment date is, that dividend is the next one (its
    amount is the one recorded for the ex-date, else the provider's last dividend value for that date). Otherwise
    the estimate repeats last year's dividends (`dividends`: per share by ex-date) a year later: the first one after
    `today`, without a payment date.
    """
    today = timestamp(today).date()
    if stats is not None:
        ex, pay = stats.ex_dividend_date, stats.dividend_date
        if (ex and ex >= today) or (pay and pay >= today):
            return NextDividend(ex, pay, announced_amount(stats, dividends), ANNOUNCED)
    if dividends is None or dividends.empty:
        return None
    end = timestamp(today)
    last_year = dividends[(dividends.index > end - pd.DateOffset(years=1)) & (dividends.index <= end)]
    upcoming = sorted(((d + pd.DateOffset(years=1)).date(), float(amount)) for d, amount in last_year.items())
    upcoming = [(d, amount) for d, amount in upcoming if d > today]
    if not upcoming:
        return None
    ex, amount = upcoming[0]
    return NextDividend(ex, None, amount, ESTIMATED)


def announced_amount(stats, dividends):
    ex = stats.ex_dividend_date
    if ex is not None and dividends is not None and not dividends.empty:
        on_ex = dividends[dividends.index == pd.Timestamp(ex)]
        if not on_ex.empty:
            return float(on_ex.iloc[-1])
    if ex is not None and stats.last_dividend_date == ex:
        return stats.last_dividend_value
    return None
