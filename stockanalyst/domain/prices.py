"""Price history calculations on the domain's daily price DataFrame (see models.PRICE_COLUMNS)."""
import pandas as pd

PERIOD_OFFSETS = {
    '1mo': pd.DateOffset(months=1), '3mo': pd.DateOffset(months=3), '6mo': pd.DateOffset(months=6),
    '1y': pd.DateOffset(years=1), '2y': pd.DateOffset(years=2), '5y': pd.DateOffset(years=5),
    '10y': pd.DateOffset(years=10),
}
PERIODS = [*PERIOD_OFFSETS, 'ytd', 'max']

# Periods long enough that daily bars are too dense to chart; they are shown as weekly bars.
WEEKLY_PERIODS = {'10y', 'max'}


def slice_period(prices, period, today):
    """Rows of `prices` that fall in `period` ('1mo'...'10y', 'ytd' or 'max') counting back from `today`."""
    today = pd.Timestamp(today).normalize()
    if period == 'max':
        return prices
    if period == 'ytd':
        return prices[prices.index.year == today.year]
    if period not in PERIOD_OFFSETS:
        raise ValueError(f'unknown period {period!r}, expected one of {PERIODS}')
    return prices[prices.index >= today - PERIOD_OFFSETS[period]]


def to_weekly(prices):
    """Weekly OHLCV bars starting on Mondays, like yfinance's interval='1wk'."""
    return prices.resample('W-MON', label='left', closed='left').agg({
        'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last', 'adj_close': 'last', 'volume': 'sum',
    }).dropna(subset=['close'])


def history_for_period(prices, period, today):
    """Bars to chart for `period`: daily, or weekly for long periods. Dividend and split columns are dropped."""
    data = slice_period(prices, period, today).drop(columns=['dividends', 'stock_splits'], errors='ignore')
    return to_weekly(data) if period in WEEKLY_PERIODS else data
