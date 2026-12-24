# Market data loading

All market data comes from Yahoo Finance through the `yfinance` library and is stored in Postgres. The app reads only
the stored copy.

## When data is downloaded

| Trigger | What |
|---|---|
| `make load` | Every ticker at least one customer follows, then the exchange rates they need |
| `make load TICKERS="TEF.MC SAN.MC"` | Only these; exchange rates aren't refreshed unless listed |
| A customer adds a ticker that isn't stored | That ticker, and its exchange rate if it isn't stored |

- **LOAD-01** Nothing schedules the refresh: someone has to run `make load`, or set up a scheduled job.
- **LOAD-02** The app never refreshes a ticker that is already stored.

## What is downloaded

- **LOAD-03** The full daily price history (up to 100 years) with dividends and splits; company info; annual and quarterly
  statements; analyst ratings and price targets; holders; news.
- **LOAD-04** Days without a close are discarded. Dates are the exchange's trading days.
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

Code: `application/loader.py`, `adapters/cli.py`, `adapters/yfinance_provider.py`, `adapters/postgres_repository.py`.
Tests: `tests/test_service.py`.
