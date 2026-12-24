# Dividend value criteria and alerts

A mechanical check for undervalued stocks with continuous dividends. It states which rules a stock meets and is not
investment advice; every place that shows a verdict says so: the ticker's At a glance panel and Technical tab, and the
Alerts page.

## Fundamentals (all needed)

- **ALR-01**

| Criterion | Met when |
|---|---|
| Yield above its 5-year average | Current yield > 5-year average yield |
| Payout ratio under 80% | 0 < payout ratio < 0.8 |
| Dividends every year for 5 years, no cuts | Paid in each of the last 5 full calendar years, and none paid over 10% less than the year before |
| P/E under 20 | Trailing P/E < 20 |

## Timing (at least 2 of 4)

- **ALR-02**

| Criterion | Met when |
|---|---|
| RSI recovering from oversold | RSI 14 was under 30 in the last 10 trading days and is now above that low |
| Price near or below the lower Bollinger band | Price in the bottom 20% of the band width, or below it |
| Pullback toward a rising SMA 200 | SMA 200 is higher than 20 trading days ago, and the price is at most 5% above it |
| EMA 12 above EMA 26 | EMA 12 > EMA 26 |

- **ALR-03** A criterion without enough data shows as `–` and counts as not met.
- **ALR-04** The third timing criterion has no lower limit: a price far below a rising SMA 200 also meets it.

## Verdict

- **ALR-05**

| Verdict | Condition |
|---|---|
| All criteria met | All fundamentals and at least 2 timing signals |
| Fundamentals met, timing signals pending | All fundamentals, fewer than 2 timing signals |
| Fundamentals not met | Any fundamental not met |

The ticker's Technical tab shows the verdict and the detail of each criterion.

## Alerts page

- **ALR-06** Checks every followed ticker, owned or not. Tickers without stored prices or company info are left out.
- **ALR-07** Order: tickers meeting all criteria first; then by timing signals met; then by fundamentals met; then by
  symbol.
- **ALR-08** Entry signal: at least 2 timing signals, **whatever the fundamentals**. These tickers are framed in the
  ranking and in the grid.
- **ALR-09** Totals, in the sidebar: tickers meeting all criteria, tickers with an entry signal, tickers checked.
- **ALR-10** Each ticker of the ranking has a button that opens it. Pressing it in the grid selects it instead
  (ALR-13).
- **ALR-11** Alerts are computed when the page is opened. Nothing is sent by email or push.
- **ALR-12** A grid places each ticker checked by the criteria it meets: timing signals (0 to 4) across, fundamentals (0
  to 4) up. The area where all criteria are met is highlighted. A cell grows to fit all its tickers.
- **ALR-13** The criteria of the selected ticker are shown with their detail, as in its Technical tab. A ticker is
  selected by pressing it in the grid or its symbol in the ranking, also with the keyboard. At first, or if the selected
  one is no longer checked, it is the first of the ranking. The ranking says which one is
  selected.
- **ALR-14** In React, the address holds the selected ticker once one is chosen: `/alerts?symbol=TEF.MC`. Reloading or a
  bookmark show the same one. Streamlit's address doesn't say which one is selected.

Code: `domain/screening.py`, `application/customers.py` (`alerts`), `adapters/components/alerts_grid.*`,
`adapters/api/alerts.py`, `frontend/src/pages/Alerts.tsx`, `frontend/src/components/AlertsGrid.tsx`.
Tests: `tests/test_screening.py`, `tests/test_api.py`.
