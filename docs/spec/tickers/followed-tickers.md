# Followed tickers

A customer follows tickers. Each one is in exactly one of two lists, depending on the shares held:

| List | Condition |
|---|---|
| My tickers | shares held > 0 |
| Observation | no shares held |

- **WAT-01** Shares held are the sum of the ticker's [transactions](../portfolio/transactions.md), including the shares
  added or removed by splits. They are never entered directly.
- **WAT-02** A ticker moves between the lists by itself: a first purchase moves it to My tickers, selling everything
  moves it to Observation.

## Adding

- **WAT-03** Any Yahoo Finance symbol can be added: `AAPL`, `TEF.MC` (Madrid), `BTC-EUR` (crypto).
- **WAT-04** Symbols are trimmed and converted to upper case. An empty symbol is ignored.
- **WAT-05** If the ticker isn't stored yet, it is downloaded together with the exchange rate it needs. This is the only
  time the app itself downloads data (see [Market data loading](../system/market-data-loading.md)).
- **WAT-06** If Yahoo has no prices for the symbol, an error is shown and nothing is added. If Yahoo can't be asked, the
  error says so instead, and what to do (LOAD-12).
- **WAT-07** Adding a ticker that is already followed changes nothing.
- **WAT-08** After adding a ticker to Observation, the page shows it.

Recording a transaction for a ticker that isn't followed also adds it.

## Removing

- **WAT-09** Only Observation tickers can be removed from the page. To remove an owned ticker, its shares must first be
  sold or its transactions deleted.
- **WAT-10** Removing a ticker also deletes the customer's transactions and dividend choices for it. If it has recorded
  transactions, the app says how many and asks for confirmation; otherwise it is removed at once. If that number
  has changed since the page was loaded, nothing is deleted: a message says how many there are now.
- **WAT-11** The stored market data stays, as other customers may use it.

## My tickers page

- **WAT-12** The sidebar has two collapsible lists, both closed at first, with their counts. Tickers are in alphabetical
  order, with their day change in green (0 or more) or red. The selected one is framed.
- **WAT-13** The main area shows the [details](ticker-details.md) of the selected ticker: by default the first of My
  tickers, else the first of Observation. With no tickers, a welcome message explains how to start.
- **WAT-14** The sidebar shows when the selected ticker's data was loaded and the date of its latest price.

Code: `application/customers.py` (`watch`, `unwatch`, `watchlist_items`), `adapters/api/watchlist.py`,
`frontend/src/pages/Tickers.tsx`, `frontend/src/pages/TickerLists.tsx`. Tests: `tests/test_customers.py`, `tests/test_api.py`.
