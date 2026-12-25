# Market data loading

All market data comes from Yahoo Finance through the `yfinance` library and is stored in Postgres. The app reads only
the stored copy.

## When data is downloaded

| Trigger | What |
|---|---|
| `make load` | Every ticker at least one customer follows, then the exchange rates they need |
| `make load TICKERS="TEF.MC SAN.MC"` | Only these; exchange rates aren't refreshed unless listed |
| A customer adds a ticker that isn't stored | That ticker, and its exchange rate if it isn't stored |
| A customer imports a file with tickers that aren't stored | The same, one by one, before following them |

- **LOAD-01** Nothing schedules the refresh: someone has to run `make load`, or set up a scheduled job.
- **LOAD-02** The app never refreshes a ticker that is already stored.

## What is downloaded

- **LOAD-03** The full daily price history (up to 100 years) with dividends and splits; company info; annual and quarterly
  statements; analyst ratings and price targets; holders; news.
- **LOAD-04** Days without a close are discarded. Dates are the exchange's trading days. Prices are asked for up to
  the present moment, whatever the time zone of the computer.
- **LOAD-05** A symbol without prices is treated as not found and nothing is stored.
- **LOAD-06** Everything other than prices is optional: a section that fails is logged and skipped.

## How it is stored

- **LOAD-07** Each ticker is saved in one transaction: all or nothing.
- **LOAD-08** Replaced and updated tables are listed in the [data model](data-model.md#market-data).
- **LOAD-09** If company info or price targets aren't available, the stored ones are kept. Statements, ratings and holders
  are replaced even when the new download is empty; see [GAP-03](../known-gaps.md).

## Failures

- **LOAD-10** The loader continues after a ticker fails, lists the failed ones at the end and exits with status 1.
- **LOAD-11** When adding a ticker, a failed exchange rate is only logged and the ticker is still added. The
  portfolio can't be valued until that rate is loaded ([CUR-05](../portfolio/valuation-and-gains.md#currency)).

- **LOAD-12** "It doesn't exist" is told from "it can't be known now". A symbol is taken as unknown only when Yahoo itself
  says that it has no data for it. Over the limit of requests, the message says to wait some minutes; if Yahoo refuses
  the request, that the app may need an update, which the log explains to the owner; and with no network, a timeout or
  an answer that makes no sense, to try again. Nothing is stored in any of them.
- **LOAD-13** For an import, a ticker without its currency isn't stored either: taking it for EUR (CUR-04) would reject the
  right currency in the file. Following a ticker doesn't need it.

Code: `application/loader.py`, `adapters/cli.py`, `adapters/yfinance_provider.py`, `adapters/postgres_repository.py`.
Tests: `tests/test_service.py`, `tests/test_yfinance_provider.py`.
