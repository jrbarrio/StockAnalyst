# 01 Database speed-up: plan

Implements the [intent](intent.md). There are three independent steps, each in its own commit, with the largest gain
first. After each one, run `make test` and [compare the results](#comparing-results).

## Before starting

Save the baseline with the script [below](#comparing-results). Don't run `make load` or change transactions until the
last comparison, and finish on the same day (UTC): new data or a new date changes the figures.

## Step 1: calculate once in My tickers

In `page_tickers` (`stockanalyst/adapters/streamlit_app.py`):

- [x] Call `customers.watchlist_items(customer)` once and split it by `item.owned`, instead of calling `portfolio()` and
      `observation()`. Keep the alphabetical order.
- [x] Call `customers.transactions(customer)` once, before the loop, and count the ones that aren't splits by symbol. Use
      those counts for the remove buttons.

Check in the app: both lists and their counts are the same, and removing an Observation ticker with past transactions
still asks for confirmation with the right number. To try the deletion itself, use a test ticker: it deletes the
ticker's transactions.

## Step 2: read only the columns needed

- [x] `application/ports.py`: add `closes(symbol)` and `splits(symbol)` to `TickerRepository`. Both return a series by
      date, oldest first; `splits` has only the days with a split.
- [x] `adapters/postgres_repository.py`: implement them, selecting `trade_date` and `close`, or `stock_splits` where it is
      above 0. Match what `prices()` gives today: `float` values, a `DatetimeIndex` named `date` built with
      `pd.to_datetime`, and the series named after its column, also when there are no rows.
- [x] `application/service.py`: use them in `daily_closes()` and `splits()`. `close_on()` benefits without changes. Leave
      the methods that need several columns on `prices()`.
- [x] `tests/fakes.py`: add both methods to `FakeRepository`, taken from its `prices()`.
- [x] Tests: the two service methods return the right values and handle a ticker that isn't stored, and
      `PortfolioService.history()` works with a repository whose `prices()` raises, so that full reads can't come back
      unnoticed.

Check on the real database that, for every stored ticker, `closes()` and `splits()` equal the same columns of `prices()`
(`pd.testing.assert_series_equal`).

## Step 3: connection pool

- [x] `uv add "psycopg[binary,pool]"`
- [x] `adapters/postgres.py`: `PostgresAdapter` receives a pool instead of a URL, and `_connect()` takes connections from
      it. `pool.connection()` commits and rolls back as now.
- [x] Turn only a failure to get a connection into `StorageUnavailable`, as now. `PoolTimeout` is a
      `psycopg.OperationalError`, so the same `except` works, but it must not cover the queries themselves.
- [x] `company_info()`: set `row_factory=dict_row` on the cursor, not on the connection, which now goes back to the pool.
- [x] `bootstrap.py`: create one pool and share it between both repositories: `min_size=1`, `max_size=10`, `timeout=5`,
      `open=True`, `check=ConnectionPool.check_connection`. Close it with `atexit`.
- [x] Added while implementing: `reconnect_timeout=5` in the pool. With the default (5 minutes, with growing delays), the
      app took 22 s to work again after a 36 s outage; with 5 s, 0.4 s.
- [x] Added while implementing: `adapters/cli.py` sets the `psycopg.pool` logger to `WARNING`, as at `INFO` the loader
      would print every connection used.
- [x] Added while implementing: when the pool times out, `PostgresAdapter` tries one direct connection (2 s at most) to
      give the reason, as `PoolTimeout` doesn't. A malformed `DATABASE_URL` is reported without quoting it, as the page
      shows the reason and the URL holds the password.
- [x] Added while implementing: `safe()` in `adapters/streamlit_app.py` lets `StorageUnavailable` through, so the page
      stops instead of waiting 5 s for each section.

Tried with psycopg_pool 3.3.4 on Python 3.14:

| Case | Result |
|---|---|
| Postgres closes a connection, no `check` | A later query fails with `AdminShutdown` |
| The same, with `check` | The connection is replaced and the query works |
| Database down, `timeout=5` | `PoolTimeout` after 5 s |
| Pool not closed at exit | Exit code 0, but a `PythonFinalizationError` traceback is printed |
| Pool closed with `atexit` | Clean exit |

Check in the app:

- With the database stopped (`docker stop stockanalyst-db`), the page shows the `make db-up` message in about 5 s.
- After starting it again, the open app works without a restart.
- `make load TICKERS="TEF.MC"` works and exits cleanly. Do this after the last comparison, as it changes the data.

## Documentation

In the same commit as the step that changes it:

- [x] Step 3: `docs/spec/system/architecture.md`, **ARC-05**: repository calls take a connection from a shared pool, still
      committing on success and rolling back on error.
- [x] Step 3: `docs/spec/system/architecture.md`, **ARC-04**: the message can take about 5 to 7 s to appear, and what
      it says.
- [x] Step 3: `docs/TECH_STACK.md`: add the `pool` package to the psycopg row.
- [x] At the end: set the status in the intent to implemented, with the times measured.

**ARC-03** (what is cached) doesn't change.

## Comparing results

Save this outside the repository, as its output has customer data. Run it from the project root with
`PYTHONPATH=. uv run python <script> <customer id> <output file>`, once before starting and once after each step:

```python
import pickle, sys, time

from types import SimpleNamespace
from stockanalyst.bootstrap import build_services

s, customer = build_services(), SimpleNamespace(id=int(sys.argv[1]))
calls = {
    'transactions': lambda: s.customers.transactions(customer),
    'watchlist': lambda: s.customers.watchlist_items(customer),
    'alerts': lambda: s.customers.alerts(customer),
    'scrip': lambda: s.portfolio.scrip_purchase_ids(customer),
    'projection': lambda: s.portfolio.dividend_projection(customer, 1),
    'history': lambda: s.portfolio.history(customer, 'max'),
}
results = {}
for name, call in calls.items():
    call()  # warm up
    start = time.perf_counter()
    results[name] = call()
    print(f'{name}: {(time.perf_counter() - start) * 1000:.0f} ms')
pickle.dump(results, open(sys.argv[2], 'wb'))
```

Load both files and compare each entry: `==` for the lists and sets, and field by field for `history`, using
`pd.testing.assert_frame_equal` or `assert_series_equal` for its pandas fields. Any difference must be explained before
going on.

These are single calls, so their times don't add up to the page times in the intent. Step 1 only changes the page, so
its gain shows in the app and not here.

## Undoing it

Revert the step's commit. No step changes the schema or the stored data.
