# Architecture

A single Python process (Streamlit) and a loader command, both over one Postgres database. Hexagonal: the core knows
nothing about Streamlit, Postgres or Yahoo Finance.

```
Streamlit UI ─┐                                   ┌─ Postgres repositories ── Postgres
              ├─► application services ─► ports ──┤
Loader CLI ───┘            │                      └─ yfinance provider ────── Yahoo Finance
                           ▼
                        domain
```

| Layer | Folder | Contents |
|---|---|---|
| Domain | `stockanalyst/domain/` | Models and calculations, no I/O |
| Application | `stockanalyst/application/` | Use cases and the ports they need |
| Adapters | `stockanalyst/adapters/` | Streamlit UI, loader CLI, Postgres, yfinance |
| Composition | `stockanalyst/bootstrap.py` | The only place that chooses the adapters |

- **ARC-01** Domain and application must not import adapters, `bootstrap`, Streamlit, psycopg, yfinance or Plotly.
  `tests/test_architecture.py` enforces it. pandas, NumPy and TA-Lib are allowed.
- **ARC-02** The UI talks only to the services.

## Services

| Service | Responsibility |
|---|---|
| `TickerService` | Reads stored market data; never downloads |
| `CustomerService` | Sign-in, followed tickers, transactions, dividend choices, alerts |
| `PortfolioService` | Valuation, dividends earned, projection |
| `TickerLoader` | The only one that uses the market data provider |

## Ports

| Port | Implementation |
|---|---|
| `MarketDataProvider` | `YFinanceProvider` |
| `TickerRepository` | `PostgresTickerRepository` |
| `CustomerRepository` | `PostgresCustomerRepository` |

## Behaviour across features

- **ARC-03** Ticker detail queries are cached for 15 minutes. Adding a ticker or recording a transaction clears the cache;
  the loader, a separate process, doesn't, so refreshed data can take up to 15 minutes to appear there. Portfolio and
  alerts are computed on every page run.
- **ARC-04** If the database can't be reached, the page says so, with the reason, and suggests `make db-up`. If
  `DATABASE_URL` is malformed, the reason says so without quoting it, as it holds the password. The message takes about
  5 s to appear, the time a query waits for a connection, plus up to about 2 s to find out the reason if the server
  doesn't answer. The page stops there, instead of waiting again for each section.
- **ARC-05** Each repository call takes a connection from a pool shared by all repositories, committing on success and
  rolling back on error.
- **ARC-06** Services take "today" from a clock that tests can replace. By default it is in UTC.
- **ARC-07** The core is tested with in-memory adapters (`tests/fakes.py`). The UI is tested in a real browser
  over those adapters (`tests/ui/`). The Postgres and yfinance adapters have almost no automated tests.
- **ARC-08** Every page has the same dark theme, whatever the browser prefers; there is no light one. It is set in
  `.streamlit/config.toml`, and the chart colours in `adapters/theme.py`. The app serves its own font from `static/`, so
  showing a page requests no fonts from other sites. Everything in `static/` can be read without signing in.
- **ARC-09** On a phone the pages show one column with the sidebar closed, and only tables scroll sideways. Everything
  that can be pressed also works with touch and with the keyboard.
- **ARC-10** Text has a contrast of at least 4.5:1 with its background. The title of a chart is above it and its legend
  below, so that neither covers the other or the chart, whatever the width.
