# Valuation and gains

The Value tab of My portfolio. All totals are in the base currency (EUR).

## Position in one stock

- **POS-01** Average-cost method: a purchase adds its amount to the cost; a sale removes shares at the average cost.
- **POS-02** Realized gain of a sale = `shares × (sale price - average cost)`.
- **POS-03** Selling everything resets the cost: a later purchase starts from zero.
- **POS-04** Scrip shares have no cost, so they lower the average cost.

## Currency

- **CUR-01** Holdings are converted with Yahoo's daily rates (`USDEUR=X`), using the rate of each day or the last known
  one before it. Before the first known rate, the first one is used.
- **CUR-02** Purchases and sales convert at the rate of their date, dividends at the rate of the ex-dividend date.
- **CUR-03** Quotes in minor units (`GBp`, `GBX`, `ZAc`, `ILA`) are divided by 100.
- **CUR-04** A ticker with no known currency is treated as quoted in EUR.
- **CUR-05** If a needed exchange rate isn't stored, nothing is valued: the Value and Dividends tabs show an error with
  the command that loads it. The Transactions tab keeps working.

## Valuation date

- **VAL-01** Everything is valued on the latest date on which **every** stock held has a price, so no stock is valued at
  an older price than the others. The page shows this date and names the stocks holding it back when others have newer
  prices.
- **VAL-02** Transactions after that date count on it, so a purchase recorded today shows up at once.
- **VAL-03** The value on each day is shares held that day × that day's price × that day's rate. Prices and rates carry
  over days without trading.

## Figures

- **GAIN-01** With `value` on the valuation date and dividends meaning cash dividends:

| Figure | Definition |
|---|---|
| Value | Sum of the holdings |
| Day change | Shares × (price - previous close) × rate, summed; % of the previous day's value |
| Net invested | Purchases - sales |
| Total gain | Value + dividends collected - net invested; % of net invested |
| Gain (period) | Change in value - net purchases in the period + dividends in the period |
| Gain % (period) | That gain / (value at the start + net purchases in the period, if positive) |
| Dividends (period) | Cash dividends after the period's first day, up to its last |
| Dividend yield | Dividends of the last 12 months / value |

The figures are in the sidebar: the value first, the largest, then those of the selected period, the totals and the
growth rates. Labels and amounts that don't fit in a line continue on the next one, and are never cut.

- **GAIN-02** Total gain has four parts, shown in its help text:
  1. Current value of the scrip shares
  2. Current value of the purchased shares minus their cost
  3. Cash dividends collected
  4. Gains on shares sold
- **GAIN-03** Part 4 is the total minus the other three, so it also absorbs any difference between them.
- **GAIN-04** Growth rates are defined in [Growth rates](growth-rates.md).

- **VAL-12** The line under the title starts with the value, so it is also visible when the sidebar is closed, as it is
  at first on a phone.

## Map of the holdings

- **VAL-10** One tile for each holding with a value, its area in proportion to it, largest first. It shows the symbol,
  name, return, value and weight, and pressing it opens the ticker, also with the keyboard. A tile too small for all of
  it shows what fits whole, in this order: symbol, return, name, value and weight; if not even the symbol fits, no
  text. Its accessible name and tooltip always have everything. Without holdings with a value there is no map.
- **VAL-11** The colour is that of a return: Day (default), Period or Gain, the same figures as those columns of the
  table. It goes from grey at 0 to full green above or full red below at a fixed limit, shown on a scale: ±2% for Day,
  ±30% for Period and ±60% for Gain. A holding without that return is grey and shows `–`.

## Charts

- **VAL-04** Periods are those of the [ticker chart](../tickers/ticker-details.md#chart), counted back from the valuation
  date. With 10Y and Max the chart draws one point a week, counting back from the valuation date, each with the value of
  its own date. The figures always use daily values.
- **VAL-05** Views:

| View | Shows |
|---|---|
| Total value | Value, value plus dividends, net invested, dividends collected |
| By stock | The same, with the value stacked by stock |
| Gain | Value + dividends - net invested; green above 0, red below |

- **VAL-06** With fewer than 3 days of history, points are drawn and a message suggests recording the real purchase
  dates.
- **VAL-07** Each stock keeps its colour in every chart by stock, whatever the period. The map's colours mean returns instead.

## Holdings table

- **VAL-08** Largest first: ticker with the name under it, shares, average cost and price (ticker's currency), purchase
  value and value (EUR), weight, cash dividends, scrip shares, gain, day change, return over the period, and a button
  that opens the ticker.
- **VAL-09** The Gain column is price / average cost - 1 in the ticker's currency: it leaves out currency changes and
  dividends.

If there are no transactions, the page explains how to record the first one.

Code: `application/portfolio.py` (`history`), `domain/portfolio.py` (`PortfolioHistory`, `Holding`).
The map is `adapters/components/holdings_map.*` and its colours `adapters/theme.py`; in React, `components/HoldingsMap.tsx`
and `theme.ts`, over `adapters/api/portfolio.py`.
Tests: `tests/test_portfolio.py`, `tests/test_theme.py`, `tests/test_api.py`, `frontend/src/charts/treemap.test.ts`.
