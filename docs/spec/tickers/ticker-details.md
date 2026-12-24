# Ticker details

What the My tickers page shows for the selected ticker. Everything comes from the stored data. A missing value shows
as `–`; a section without data shows a message and doesn't break the rest of the page. If the database can't be reached,
the whole page stops instead ([ARC-04](../system/architecture.md#behaviour-across-features)).

- **TKD-01** A ticker page needs at least a price or a long name; otherwise it shows "No data found".
- **TKD-22** In React, the address holds the ticker: `/stock?symbol=TEF.MC`. Reloading, going back or a bookmark show the same
  one. If the customer doesn't follow it, or there is none, the default ticker is shown. Streamlit's address doesn't say
  which ticker is shown.

## Header

- **TKD-02** Title: long name, else short name, else symbol. Below it: symbol, exchange, currency, sector, industry and
  the date of the latest daily price.
- **TKD-03** Figures, in the sidebar below the lists: price with its change on the previous close, market cap, trailing and
  forward P/E, dividend yield, beta, 52-week low and high, volume, average volume, trailing EPS and price/book.

These are Yahoo's figures at the time of the last load, not live quotes.

## At a glance

- **TKD-21** A panel beside the tabs, below them in a narrow window, shows for the selected ticker:
  - The verdict and how many timing signals and fundamentals are met
    ([Dividend value criteria](../alerts/dividend-value-criteria.md))
  - The trend, the RSI and the 12-month target with its difference from the price
    ([Technical analysis](technical-analysis.md))
  - The next dividend, marked if estimated, and its ex-dividend date
    ([Future dividends](../dividends/future-dividends.md))
  - The shares held and their value in the ticker's currency, or "No shares"

  They are the same figures as in the tabs. It says that it isn't investment advice.

## Chart

- **TKD-04** Periods: 1M, 3M, 6M, YTD, 1Y (default), 2Y, 5Y, 10Y, Max, counted back from today.
- **TKD-05** Bars are daily; for 10Y and Max they are weekly, starting on Mondays.
- **TKD-06** Candles (default) or a line of closes, with volume below.
- **TKD-07** Optional moving averages: SMA 20, 50 and 200 (50 and 200 by default). They are computed on the full daily
  history, so they start at the left edge of the chart.
- **TKD-08** Below the chart: return over the period (first to last close shown), high, low and last close, plus a table
  of the bars, newest first.

Prices are Yahoo's, adjusted for splits but not for dividends.

## Technical

See [Technical analysis](technical-analysis.md) and [Dividend value criteria](../alerts/dividend-value-criteria.md).

## Profile

- **TKD-09** Business summary, website, sector, industry, country, city and employees.
- **TKD-10** Key statistics in three groups:
  - Valuation: enterprise value, EV/EBITDA, EV/revenue, price/sales, PEG
  - Profitability: profit and operating margins, return on assets and on equity, revenue growth
  - Balance sheet: cash, debt, debt/equity, current ratio, free cash flow

## Financials

- **TKD-11** Income statement, balance sheet or cash flow; annual or quarterly.
- **TKD-12** A bar chart of the statement's main lines, oldest period first, and a table with every line, newest first.

| Statement | Lines charted, when available |
|---|---|
| Income statement | Total revenue, gross profit, operating income, EBITDA, net income |
| Balance sheet | Total assets, total liabilities, stockholders' equity, total debt, cash and equivalents |
| Cash flow | Operating cash flow, capital expenditure, free cash flow, dividends paid |

## Dividends

- **TKD-13** Range: 1Y, 2Y, 5Y (default), 10Y, 20Y, Max. Up to 2Y, one bar per payment; longer ranges, one bar per
  calendar year, with the current, incomplete year in grey.
- **TKD-14** Figures: last dividend, annual rate, 5-year average yield, payout ratio, ex-dividend date.
- **TKD-15** Next dividend: amount, ex-dividend date and payment date, marked as estimated if the company hasn't
  announced it. Rules in [Future dividends](../dividends/future-dividends.md).
- **TKD-16** Tables of all dividend payments and all splits, newest first. Past dividends are split-adjusted.

## Analysts

- **TKD-17** Consensus, number of analysts, and mean, low and high price targets, with the mean's difference from the
  price at the time the targets were loaded.
- **TKD-18** Ratings (strong buy to strong sell) for this month and up to three earlier ones, as stacked bars.

## Holders

- **TKD-19** Breakdown of major holders and a table of the top institutional holders, largest first.

## News

- **TKD-20** The 15 newest articles, with a link, the publisher and the date. Older articles stay stored after they
  leave Yahoo's feed. In React, a link to anything but a web address (`http` or `https`) is shown as text; so is the
  company's website.

Code: `application/service.py`, `domain/prices.py`, `domain/models.py`, `adapters/streamlit_app.py` (`render_*`),
`adapters/api/tickers.py`, `frontend/src/pages/ticker/`. Tests: `tests/test_prices.py`, `tests/test_service.py`,
`tests/test_api.py`.
