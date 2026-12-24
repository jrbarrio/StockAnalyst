from datetime import date

import pandas as pd
import pytest

from stockanalyst.domain.prices import history_for_period, slice_period, to_weekly
from tests.fakes import daily_prices

TODAY = date(2026, 9, 27)


@pytest.mark.parametrize('period, first', [
    ('1mo', '2026-08-27'),
    ('1y', '2025-09-29'),  # 2025-09-27 is a Saturday
    ('ytd', '2026-01-01'),
    ('max', '2024-01-01'),
])
def test_slice_period_start(period, first):
    assert slice_period(daily_prices(), period, TODAY).index[0] == pd.Timestamp(first)


def test_slice_period_rejects_unknown_period():
    with pytest.raises(ValueError):
        slice_period(daily_prices(), '7d', TODAY)


def test_to_weekly_aggregates_ohlcv():
    prices = daily_prices('2026-09-07', '2026-09-18')  # two full weeks
    prices['high'] = range(len(prices))
    weekly = to_weekly(prices)
    assert list(weekly.index) == [pd.Timestamp('2026-09-07'), pd.Timestamp('2026-09-14')]
    assert weekly['volume'].tolist() == [5000.0, 5000.0]
    assert weekly['high'].tolist() == [4, 9]


def test_history_for_long_periods_is_weekly():
    assert len(history_for_period(daily_prices(), '1y', TODAY)) > 250
    assert len(history_for_period(daily_prices(), 'max', TODAY)) < 150
