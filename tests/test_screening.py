from datetime import date

import numpy as np
import pandas as pd

from stockanalyst.domain.dates import calendar_years
from stockanalyst.domain.models import CompanyInfo, DividendStats, Valuation
from stockanalyst.domain.screening import (
    ALL_MET,
    FUNDAMENTAL,
    NOT_MET,
    TIMING,
    TIMING_PENDING,
    Alert,
    AlertTotals,
    Criterion,
    Screen,
    annual_dividends,
    fundamental_criteria,
    rank,
    screen,
    totals,
)
from tests.test_technical import prices_from

TODAY = date(2026, 9, 30)
STEADY = pd.Series(0.5, index=pd.to_datetime([f'{y}-{m}-15' for y in range(2019, 2027) for m in (1, 7)]))


def info(dividend_yield=5.0, avg=4.0, payout=0.6, pe=12.0):
    return CompanyInfo(
        dividend_stats=DividendStats(
            dividend_yield=dividend_yield, five_year_avg_dividend_yield=avg, payout_ratio=payout
        ),
        valuation=Valuation(trailing_pe=pe),
    )


def met(criteria):
    return {c.name: c.met for c in criteria}


def test_fundamentals_of_a_cheap_steady_payer_are_all_met():
    assert all(met(fundamental_criteria(info(), STEADY, TODAY)).values())


def test_each_fundamental_can_fail():
    failing = met(fundamental_criteria(info(dividend_yield=3.0, payout=1.1, pe=30), STEADY, TODAY))
    assert failing == {
        'Yield above its 5-year average': False,
        'Payout ratio under 80%': False,
        'Dividends every year for 5 years, no cuts': True,
        'P/E under 20': False,
    }


def test_missing_years_and_cuts_break_continuity():
    gap = STEADY[calendar_years(STEADY) != 2023]
    [c] = [c for c in fundamental_criteria(info(), gap, TODAY) if c.name.startswith('Dividends')]
    assert not c.met and c.detail == 'No dividends in 2023'
    cut = STEADY.copy()
    cut[calendar_years(cut) == 2024] = 0.2
    [c] = [c for c in fundamental_criteria(info(), cut, TODAY) if c.name.startswith('Dividends')]
    assert not c.met and c.detail == 'Dividend cut in 2024'
    assert annual_dividends(STEADY, TODAY).to_dict() == {y: 1.0 for y in range(2021, 2026)}


def test_missing_data_is_not_met():
    unknown = met(fundamental_criteria(CompanyInfo(), STEADY, TODAY))
    assert unknown['P/E under 20'] is None and unknown['Payout ratio under 80%'] is None


def test_verdict_needs_the_fundamentals_and_two_timing_signals():
    # A long uptrend, a sharp dip to the rising SMA 200, and the first days of a rebound.
    closes = np.concatenate([np.linspace(50, 100, 400), np.linspace(100, 78, 20), np.linspace(78, 82, 6)])
    prices = prices_from(closes, start='2025-01-01')
    result = screen(info(), STEADY, prices, TODAY)
    timing = met(result.group(TIMING))
    assert timing['RSI recovering from oversold'] and timing['Pullback toward a rising SMA 200']
    assert result.verdict == ALL_MET
    assert len(result.group(FUNDAMENTAL)) == 4

    rising = prices_from(np.linspace(50, 100, 400), start='2025-01-01')  # no dip: timing not there
    assert screen(info(), STEADY, rising, TODAY).verdict == TIMING_PENDING
    assert screen(info(pe=35), STEADY, prices, TODAY).verdict == NOT_MET
    assert screen(None, STEADY, prices, TODAY) is None


def made_up(symbol, verdict, fundamentals, timing):
    criteria = [Criterion(f'f{i}', FUNDAMENTAL, i < fundamentals, '') for i in range(4)] + [
        Criterion(f't{i}', TIMING, i < timing, '') for i in range(4)
    ]
    return Alert(symbol, Screen(criteria, verdict))


def test_alerts_rank_full_matches_then_timing_then_fundamentals():
    alerts = [
        made_up('A', NOT_MET, 3, 1),
        made_up('B', NOT_MET, 2, 3),
        made_up('C', ALL_MET, 4, 2),
        made_up('D', TIMING_PENDING, 4, 1),
        made_up('E', NOT_MET, 3, 3),
    ]
    assert [a.symbol for a in rank(alerts)] == ['C', 'E', 'B', 'D', 'A']
    assert [a.entry_signal for a in rank(alerts)] == [True, True, True, False, False]


def test_criteria_met_by_group():
    screen = made_up('A', NOT_MET, 3, 1).screen
    assert (screen.met(FUNDAMENTAL), screen.met(TIMING)) == (3, 1)


def test_totals_of_the_alerts():
    alerts = [made_up('A', ALL_MET, 4, 2), made_up('B', NOT_MET, 0, 3), made_up('C', NOT_MET, 3, 1)]
    assert totals(alerts) == AlertTotals(all_met=1, entry_signals=2, checked=3)
    assert totals([]) == AlertTotals(0, 0, 0)
