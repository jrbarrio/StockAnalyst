# Technical analysis

The Technical tab reads one stock's trend from its daily prices. It describes past prices and is not investment advice;
the page says so.

## Indicators

- **TEC-01** Computed with TA-Lib on the full stored daily history:

| Indicator | Parameters |
|---|---|
| EMA | 12, 26 and 50 days (50 is computed but not shown) |
| SMA | 50 and 200 days |
| ADX | 14 days |
| RSI | 14 days |
| Bollinger Bands | 20 days, 2 standard deviations |

## Signals

All of them refer to the latest stored day.

- **TEC-02** Trend:

| Trend | Condition |
|---|---|
| Bullish | Price above both SMA 50 and SMA 200 |
| Bearish | Price below SMA 50, and below SMA 200 if there is one |
| Mixed | Anything else, including too little history |

- **TEC-03** RSI: above 70 overbought, below 30 oversold, otherwise neutral.
- **TEC-04** ADX: 25 or more is a strong trend, 20 to 25 developing, under 20 weak. It says nothing about direction.
- **TEC-05** EMA 12/26: bullish while EMA 12 is above EMA 26, else bearish, with the trading days since they last crossed.
- **TEC-06** Bollinger position: above the upper band, below the lower band, or in the upper region (top 20% of the
  width), lower region (bottom 20%) or middle region.
- **TEC-07** Golden cross: SMA 50 crossed above SMA 200. Death cross: it crossed below. The latest one counts.

## 12-month technical target

- **TEC-08** With a bullish trend, the 1-year high. Otherwise the midpoint of the 1-year range (50% Fibonacci
  retracement): `low + (high - low) × 0.5`. It uses intraday highs and lows.

## Text

- **TEC-09** A summary puts the signals and the last year's risk into sentences, in the language of the page. The rules that
  choose them are the domain's, which gives facts and not sentences (ARC-16).
- **TEC-10** Key risk: the first of these that applies, or none: latest cross was a death cross; bearish trend;
  overbought RSI; ADX under 20.
- **TEC-11** Catalyst: the first that applies, or none: after a death cross, a new golden cross; if the trend isn't
  bullish, a close above SMA 50; after a golden cross, that cross supports the uptrend.

## Chart

- **TEC-12** Closes with Bollinger Bands, EMA 12/26 and SMA 50/200; RSI with lines at 30 and 70; ADX with a line at 25.
  Same periods as the price chart, always daily.

## Risk over the last 12 months

- **TEC-13** Not shown with fewer than two closes. The risk-free rate is 0.

| Metric | Definition |
|---|---|
| Return | Total price return, annualized; dividends not included |
| Volatility | Standard deviation of daily returns × √252 |
| Sharpe ratio | Return / volatility |
| Sortino ratio | Return / annualized standard deviation of the negative daily returns |
| Max drawdown | Largest fall from a previous high |
| Avg drawdown | Average length, in trading days, of the periods below a previous high |

Code: `domain/technical.py`. Tests: `tests/test_technical.py`.
