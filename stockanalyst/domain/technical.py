"""Technical analysis of one stock from its daily prices: indicators, the signals they give, risk metrics over the
last year and a plain-language reading of the trend.

The indicators are the usual TA-Lib ones: EMA 12/26 (short-term momentum), SMA 50/200 (medium and long-term trend),
ADX 14 (trend strength), RSI 14 (overbought/oversold) and Bollinger Bands (20 days, 2 standard deviations).
Prices are the domain's daily price DataFrame (see models.PRICE_COLUMNS).
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
import talib

TRADING_DAYS = 252

BULLISH, BEARISH, MIXED = 'bullish', 'bearish', 'mixed'
RSI_OVERBOUGHT, RSI_OVERSOLD = 70, 30
ADX_STRONG, ADX_WEAK = 25, 20
FIBONACCI_RETRACEMENT = 0.5


def indicators(prices):
    """Daily indicator values (dates x columns ema12, ema26, ema50, sma50, sma200, adx, rsi, bb_upper, bb_middle,
    bb_lower); NaN until each has enough history."""
    close, high, low = (prices[c].astype(float) for c in ('close', 'high', 'low'))
    upper, middle, lower = talib.BBANDS(close, timeperiod=20, nbdevup=2, nbdevdn=2)
    return pd.DataFrame(
        {
            'close': close,
            'ema12': talib.EMA(close, timeperiod=12),
            'ema26': talib.EMA(close, timeperiod=26),
            'ema50': talib.EMA(close, timeperiod=50),
            'sma50': talib.SMA(close, timeperiod=50),
            'sma200': talib.SMA(close, timeperiod=200),
            'adx': talib.ADX(high, low, close, timeperiod=14),
            'rsi': talib.RSI(close, timeperiod=14),
            'bb_upper': upper,
            'bb_middle': middle,
            'bb_lower': lower,
        },
        index=prices.index,
    )


def moving_averages(closes, windows, since):
    """Simple moving averages of `closes` from `since` on (dates x windows). They use the whole history, so that long
    ones are defined from the first date."""
    averages = pd.DataFrame({window: closes.rolling(window).mean() for window in windows}, index=closes.index)
    return averages[averages.index >= pd.Timestamp(since)]


def days_since_cross(fast, slow):
    """(trading days since `fast` last crossed `slow`, True if it crossed above); (None, None) if it never did."""
    above = (fast > slow)[fast.notna() & slow.notna()]
    if above.empty:
        return None, None
    changes = above.ne(above.shift()).iloc[1:]
    crossings = changes[changes].index
    if crossings.empty:
        return None, None
    last = crossings[-1]
    return len(above.loc[last:]) - 1, bool(above.loc[last])


@dataclass(frozen=True)
class TechnicalSignals:
    as_of: pd.Timestamp
    price: float
    sma50: float | None
    sma200: float | None
    trend: str  # BULLISH (price above both averages), BEARISH (below both) or MIXED
    rsi: float | None
    rsi_zone: str  # 'overbought', 'oversold' or 'neutral'
    adx: float | None
    adx_strength: str  # 'strong trend', 'developing trend' or 'weak trend'
    bb_upper: float | None
    bb_middle: float | None
    bb_lower: float | None
    bb_position: str  # where the price is within the Bollinger Bands
    ema_signal: str  # BULLISH if EMA 12 is above EMA 26, else BEARISH
    ema_cross_days: int | None  # trading days since the last EMA 12/26 crossover
    ma_cross_days: int | None  # trading days since the last SMA 50/200 cross
    golden_cross: bool | None  # True: that cross was a golden cross (SMA 50 above SMA 200); False: death cross
    year_low: float
    year_high: float
    target: float  # technical 12-month target (see technical_target)

    @property
    def target_change(self):
        """From the price to the target, e.g. 0.05 = +5%."""
        return self.target / self.price - 1 if self.price else None


def technical_target(trend, low, high):
    """12-month technical target: the 1-year high while the trend is bullish; otherwise the 50% Fibonacci
    retracement of the 1-year swing range (halfway between the low and the high)."""
    return high if trend == BULLISH else low + (high - low) * FIBONACCI_RETRACEMENT


def bollinger_position(price, upper, middle, lower):
    if upper is None or lower is None:
        return 'not available'
    if price > upper:
        return 'above the upper band'
    if price < lower:
        return 'below the lower band'
    width = upper - lower
    if width and price >= upper - width * 0.2:
        return 'upper band region'
    if width and price <= lower + width * 0.2:
        return 'lower band region'
    return 'middle band region'


def value(x):
    return None if x is None or pd.isna(x) else float(x)


def signals(prices):
    """TechnicalSignals of the latest day in `prices` (needs at least one row)."""
    ind = indicators(prices)
    last = ind.iloc[-1]
    price, sma50, sma200 = float(last['close']), value(last['sma50']), value(last['sma200'])
    if sma50 is not None and sma200 is not None and price > sma50 and price > sma200:
        trend = BULLISH
    elif sma50 is not None and price < sma50 and (sma200 is None or price < sma200):
        trend = BEARISH
    else:
        trend = MIXED
    rsi, adx = value(last['rsi']), value(last['adx'])
    rsi_zone = (
        'overbought'
        if rsi is not None and rsi > RSI_OVERBOUGHT
        else 'oversold'
        if rsi is not None and rsi < RSI_OVERSOLD
        else 'neutral'
    )
    adx_strength = (
        'strong trend'
        if adx is not None and adx >= ADX_STRONG
        else 'developing trend'
        if adx is not None and adx >= ADX_WEAK
        else 'weak trend'
    )
    upper, middle, lower = value(last['bb_upper']), value(last['bb_middle']), value(last['bb_lower'])
    ema_cross_days, _ = days_since_cross(ind['ema12'], ind['ema26'])
    ma_cross_days, golden = days_since_cross(ind['sma50'], ind['sma200'])
    year = prices[prices.index > prices.index[-1] - pd.DateOffset(years=1)]
    low, high = float(year['low'].min()), float(year['high'].max())
    return TechnicalSignals(
        as_of=prices.index[-1],
        price=price,
        sma50=sma50,
        sma200=sma200,
        trend=trend,
        rsi=rsi,
        rsi_zone=rsi_zone,
        adx=adx,
        adx_strength=adx_strength,
        bb_upper=upper,
        bb_middle=middle,
        bb_lower=lower,
        bb_position=bollinger_position(price, upper, middle, lower),
        ema_signal=BULLISH if value(last['ema12']) is not None and last['ema12'] > last['ema26'] else BEARISH,
        ema_cross_days=ema_cross_days,
        ma_cross_days=ma_cross_days,
        golden_cross=golden,
        year_low=low,
        year_high=high,
        target=technical_target(trend, low, high),
    )


@dataclass(frozen=True)
class RiskMetrics:
    """Over the last year of daily closes; the risk-free rate is taken as 0."""

    annual_return: float  # total return over the period, annualized
    volatility: float  # annualized standard deviation of daily returns
    sharpe: float | None  # annual_return / volatility
    sortino: float | None  # annual_return / annualized standard deviation of the negative daily returns
    max_drawdown: float  # largest fall from a previous peak (negative)
    avg_drawdown_days: float | None  # average length of the periods below a previous peak, in trading days


def drawdown_periods(closes):
    """Lengths (in trading days) of the periods in which `closes` stays below its previous peak."""
    under = (closes < closes.cummax()).astype(int)
    groups = (under != under.shift()).cumsum()
    return [len(g) for _, g in under.groupby(groups) if g.iloc[0] == 1]


def risk_metrics(closes, years=1):
    """RiskMetrics of the last `years` years of `closes` (daily closes by date). None if there are fewer than two."""
    closes = closes[closes.index > closes.index[-1] - pd.DateOffset(years=years)].dropna() if len(closes) else closes
    if len(closes) < 2:
        return None
    returns = closes.pct_change().replace([np.inf, -np.inf], np.nan).dropna()
    elapsed = (closes.index[-1] - closes.index[0]).days / 365
    total = closes.iloc[-1] / closes.iloc[0] - 1
    annual = (1 + total) ** (1 / elapsed) - 1 if elapsed > 0 else total
    volatility = float(returns.std() * np.sqrt(TRADING_DAYS))
    downside = returns[returns < 0].std() * np.sqrt(TRADING_DAYS)
    periods = drawdown_periods(closes)
    return RiskMetrics(
        annual_return=float(annual),
        volatility=volatility,
        sharpe=float(annual / volatility) if volatility else None,
        sortino=float(annual / downside) if downside and not pd.isna(downside) else None,
        max_drawdown=float((closes / closes.cummax() - 1).min()),
        avg_drawdown_days=float(np.mean(periods)) if periods else None,
    )


@dataclass(frozen=True)
class TrendAnalysis:
    signals: TechnicalSignals
    risk: RiskMetrics | None
    summary: str  # the trend in a few sentences
    key_risk: str | None
    catalyst: str | None


def analyze(prices):
    """TrendAnalysis of a stock from its daily prices; None if there are none."""
    if prices is None or prices.empty:
        return None
    s = signals(prices)
    risk = risk_metrics(prices['close'].astype(float))
    return TrendAnalysis(s, risk, summary(s, risk), key_risk(s), catalyst(s))


def summary(s, risk):
    averages = (
        f'{s.price:,.2f} against SMA 50 {s.sma50:,.2f} and SMA 200 {s.sma200:,.2f}'
        if s.sma50 is not None and s.sma200 is not None
        else f'{s.price:,.2f}'
    )
    trend = {
        BULLISH: f'The trend is bullish: the price ({averages}) is above both moving averages.',
        BEARISH: f'The trend is bearish: the price ({averages}) is below its moving averages.',
        MIXED: f'The trend is mixed: the price ({averages}) is between its moving averages.',
    }[s.trend]
    parts = [trend]
    if s.adx is not None:
        parts.append(
            f'ADX {s.adx:.1f} points to a {s.adx_strength}'
            + (', so the current direction is well established.' if s.adx >= ADX_STRONG else '.')
        )
    if s.rsi is not None:
        parts.append(
            {
                'overbought': f'RSI {s.rsi:.1f} is overbought: the rise may be stretched and a pause is common.',
                'oversold': f'RSI {s.rsi:.1f} is oversold: selling may be exhausted and a rebound is common.',
                'neutral': f'RSI {s.rsi:.1f} is neutral.',
            }[s.rsi_zone]
        )
    momentum = 'positive' if s.ema_signal == BULLISH else 'negative'
    side = 'above' if s.ema_signal == BULLISH else 'below'
    parts.append(
        f'Short-term momentum is {momentum}: EMA 12 has been {side} EMA 26 since they crossed '
        f'{s.ema_cross_days} trading days ago.'
        if s.ema_cross_days is not None
        else f'Short-term momentum is {momentum}: EMA 12 is {side} EMA 26.'
    )
    parts.append(
        f'The price is in the {s.bb_position} of the Bollinger Bands.'
        if 'region' in s.bb_position
        else f'The price is {s.bb_position} of the Bollinger Bands.'
    )
    if risk is not None:
        parts.append(
            f'Over the last year it returned {risk.annual_return:+.1%} with {risk.volatility:.1%} '
            f'annualized volatility and a maximum drawdown of {risk.max_drawdown:.1%}.'
        )
    return ' '.join(parts)


def key_risk(s):
    if s.golden_cross is False and s.ma_cross_days is not None:
        return (
            f'Death cross {s.ma_cross_days} trading days ago (SMA 50 below SMA 200): the long-term trend has '
            'turned down.'
        )
    if s.trend == BEARISH:
        return 'The price is below its moving averages; the downtrend has not reversed yet.'
    if s.rsi_zone == 'overbought':
        return 'RSI is overbought: a pullback toward the moving averages is possible.'
    if s.adx is not None and s.adx < ADX_WEAK:
        return 'ADX is weak: the price lacks a clear direction and signals are less reliable.'
    return None


def catalyst(s):
    if s.golden_cross is False:
        return 'SMA 50 climbing back above SMA 200 (a golden cross) would signal the long-term trend turning up.'
    if s.trend != BULLISH and s.sma50 is not None:
        return f'A close above SMA 50 ({s.sma50:,.2f}) would be the first sign of the trend improving.'
    if s.golden_cross and s.ma_cross_days is not None:
        return (
            f'Golden cross {s.ma_cross_days} trading days ago supports the uptrend while the price holds above SMA 50.'
        )
    return None
