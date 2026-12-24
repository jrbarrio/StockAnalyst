from dataclasses import replace
from datetime import UTC, date, datetime

import pandas as pd

from stockanalyst.adapters.yfinance_provider import company_info
from stockanalyst.domain.dividends import (
    ANNOUNCED,
    ESTIMATED,
    NextDividend,
    dividends_per_year,
    next_dividend,
    paid_since,
)
from stockanalyst.domain.models import DividendStats
from tests.fakes import daily_prices, snapshot
from tests.test_service import make_service

TODAY = date(2026, 9, 29)


def paid(points):
    return pd.Series(points.values(), index=pd.to_datetime(list(points)), dtype=float)


HISTORY = paid({'2025-06-16': 0.15, '2025-12-17': 0.15, '2026-06-16': 0.15})


def test_announced_ex_date_ahead_is_the_next_dividend():
    stats = DividendStats(
        ex_dividend_date=date(2026, 10, 6),
        dividend_date=date(2026, 10, 20),
        last_dividend_value=0.2,
        last_dividend_date=date(2026, 10, 6),
    )
    assert next_dividend(stats, HISTORY, TODAY) == NextDividend(date(2026, 10, 6), date(2026, 10, 20), 0.2, ANNOUNCED)


def test_announced_payment_still_to_come_after_its_ex_date():
    history = paid({'2026-09-15': 0.53})
    stats = DividendStats(ex_dividend_date=date(2026, 9, 15), dividend_date=date(2026, 10, 1))
    assert next_dividend(stats, history, TODAY) == NextDividend(date(2026, 9, 15), date(2026, 10, 1), 0.53, ANNOUNCED)


def test_without_an_announcement_last_years_dividend_is_repeated():
    stats = DividendStats(
        ex_dividend_date=date(2026, 6, 16), last_dividend_value=0.15, last_dividend_date=date(2026, 6, 16)
    )  # already paid
    assert next_dividend(stats, HISTORY, TODAY) == NextDividend(date(2026, 12, 17), None, 0.15, ESTIMATED)


def test_no_dividends_no_next_dividend():
    assert next_dividend(DividendStats(), pd.Series(dtype=float), TODAY) is None
    assert next_dividend(None, paid({'2020-06-01': 1.0}), TODAY) is None  # stopped paying


def test_provider_reads_the_announced_dates():
    stamp = lambda d: int(datetime(*d, tzinfo=UTC).timestamp())
    info = company_info(
        {
            'exDividendDate': stamp((2026, 9, 15)),
            'dividendDate': stamp((2026, 10, 1)),
            'lastDividendValue': 0.53,
            'lastDividendDate': stamp((2026, 9, 15)),
        }
    )
    assert info.dividend_stats == DividendStats(
        ex_dividend_date=date(2026, 9, 15),
        dividend_date=date(2026, 10, 1),
        last_dividend_value=0.53,
        last_dividend_date=date(2026, 9, 15),
    )


def test_service_gives_the_next_dividend_of_a_stored_ticker():
    prices = daily_prices()
    prices.loc['2025-12-17', 'dividends'] = 0.15
    snap = snapshot('TEF.MC', prices)
    snap.info = replace(snap.info, dividend_stats=DividendStats(ex_dividend_date=date(2026, 6, 16)))
    service, repo = make_service()
    repo.save(snap)
    assert service.next_dividend('TEF.MC') == NextDividend(date(2026, 12, 17), None, 0.15, ESTIMATED)


def test_dividends_per_year():
    assert dividends_per_year(HISTORY).to_dict() == {2025: 0.30, 2026: 0.15}
    assert dividends_per_year(paid({})).empty


def test_dividends_of_the_last_years():
    assert paid_since(HISTORY, 1, date(2026, 6, 16)).tolist() == [0.15, 0.15]  # not the one of exactly a year ago
    assert paid_since(paid({}), 1, TODAY).empty
