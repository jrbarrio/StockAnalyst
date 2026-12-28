from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from stockanalyst.domain.technical import (
    BEARISH,
    BULLISH,
    analyze,
    days_since_cross,
    drawdown_periods,
    moving_averages,
    risk_metrics,
    technical_target,
)
from tests.fakes import daily_prices


def prices_from(closes, start='2024-01-01'):
    index = pd.bdate_range(start, periods=len(closes), name='date')
    closes = pd.Series(closes, index=index, dtype=float)
    return pd.DataFrame(
        {
            'open': closes,
            'high': closes * 1.01,
            'low': closes * 0.99,
            'close': closes,
            'adj_close': closes,
            'volume': 1000.0,
            'dividends': 0.0,
            'stock_splits': 0.0,
        }
    )


def test_steady_rise_is_a_strong_bullish_trend():
    analysis = analyze(prices_from(np.linspace(50, 100, 400)))
    s = analysis.signals
    assert s.trend == BULLISH and s.ema_signal == BULLISH
    assert s.rsi > 70 and s.rsi_zone == 'overbought'
    assert s.adx > 25 and s.adx_strength == 'strong'
    assert s.target == s.year_high  # bullish: the 1-year high
    assert analysis.risk.max_drawdown == 0 and analysis.risk.sharpe > 0
    assert (analysis.key_risk, analysis.catalyst) == ('overbought', None)


def test_rise_then_fall_is_bearish_with_a_death_cross():
    closes = np.concatenate([np.linspace(50, 140, 300), np.linspace(140, 90, 150)])
    analysis = analyze(prices_from(closes))
    s = analysis.signals
    assert s.trend == BEARISH and s.ema_signal == BEARISH
    assert s.golden_cross is False and s.ma_cross_days is not None
    assert s.target == pytest.approx(s.year_low + (s.year_high - s.year_low) / 2)  # 50% retracement
    assert analysis.key_risk == 'death_cross'
    assert analysis.catalyst == 'golden_cross_ahead'
    assert analysis.risk.max_drawdown == pytest.approx(90 / 140 - 1, abs=0.01)


def test_target_is_the_fibonacci_midpoint_unless_bullish():
    assert technical_target(BEARISH, 67.8, 140.4) == pytest.approx(104.1)  # the ACS example
    assert technical_target(BULLISH, 67.8, 140.4) == 140.4


def test_days_since_cross():
    fast = pd.Series([1, 1, 3, 3, 3], dtype=float)
    slow = pd.Series([2, 2, 2, 2, 2], dtype=float)
    assert days_since_cross(fast, slow) == (2, True)
    assert days_since_cross(slow, slow + 1) == (None, None)


def test_risk_metrics():
    closes = pd.Series([100, 110, 99, 105, 120], index=pd.bdate_range('2026-01-05', periods=5), dtype=float)
    risk = risk_metrics(closes)
    assert risk.max_drawdown == pytest.approx(99 / 110 - 1)
    assert drawdown_periods(closes) == [2]
    assert risk.avg_drawdown_days == 2
    returns = closes.pct_change().dropna()
    assert risk.volatility == pytest.approx(returns.std() * np.sqrt(252))


def test_too_few_prices():
    assert analyze(daily_prices().iloc[:0]) is None
    one = analyze(daily_prices().iloc[:1])
    assert one.risk is None and one.signals.sma50 is None


def test_moving_averages_use_the_history_before_their_first_date():
    closes = pd.Series([1, 2, 3, 4, 5], index=pd.bdate_range('2026-01-05', periods=5), dtype=float)
    averages = moving_averages(closes, [2, 4], closes.index[2])
    assert averages.index.equals(closes.index[2:])
    assert averages[2].tolist() == [2.5, 3.5, 4.5]
    assert pd.isna(averages[4].iloc[0]) and averages[4].iloc[1:].tolist() == [2.5, 3.5]
    assert moving_averages(closes.iloc[:0], [2], closes.index[0]).empty


def test_change_to_the_target():
    signals = analyze(prices_from(np.linspace(50, 100, 400))).signals
    assert signals.target_change == pytest.approx(101 / 100 - 1)  # the 1-year high is 1% above the last close
    assert replace(signals, price=0.0).target_change is None
