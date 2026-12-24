# Architecture

A web app and a loader command, both over one Postgres database. Hexagonal: the core knows nothing about the web, Postgres
or Yahoo Finance.

There are two versions of the web app while [React replaces Streamlit](../../changes/04-react-frontend/plan.md): the one in
Streamlit, and an HTTP API with a React client. They do the same over the same data; a rule that differs says so.

```
HTTP API ─────┐
Streamlit UI ─┤                                   ┌─ Postgres repositories ── Postgres
              ├─► application services ─► ports ──┤
Loader CLI ───┘            │                      └─ yfinance provider ────── Yahoo Finance
                           ▼
                        domain
```

| Layer | Folder | Contents |
|---|---|---|
| Domain | `stockanalyst/domain/` | Models and calculations, no I/O |
| Application | `stockanalyst/application/` | Use cases and the ports they need |
| Adapters | `stockanalyst/adapters/` | HTTP API (`api/`), Streamlit UI, loader CLI, Postgres, yfinance |
| Composition | `stockanalyst/bootstrap.py` | The only place that chooses the adapters |
| Client | `frontend/` | The React client of the API, in TypeScript. No calculations: only formats and draws |

- **ARC-01** Domain and application must not import adapters, `bootstrap`, Streamlit, FastAPI, Starlette, uvicorn, psycopg, yfinance
  or Plotly. pandas, NumPy and TA-Lib are allowed. The API must not import other adapters or `bootstrap`.
  `tests/test_architecture.py` enforces both.
- **ARC-02** The Streamlit UI and the API talk only to the services, and the React client only to the API.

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
  alerts are computed on every page run. In React the browser keeps the ticker details, and any change discards them too;
  the server caches nothing, so reloading the page shows the new data at once.
- **ARC-04** If the database can't be reached, the page says so, with the reason, and suggests `make db-up`. If
  `DATABASE_URL` is malformed, the reason says so without quoting it, as it holds the password. The message takes about
  5 s to appear, the time a query waits for a connection, plus up to about 2 s to find out the reason if the server
  doesn't answer. The page stops there, instead of waiting again for each section. In React it has a button to try again,
  and if it happens while signing in, the reason is only in the log.
- **ARC-05** Each repository call takes a connection from a pool shared by all repositories, committing on success and
  rolling back on error.
- **ARC-06** Services take "today" from a clock that tests can replace. By default it is in UTC.
- **ARC-07** The core is tested with in-memory adapters (`tests/fakes.py`). Both UIs are tested in a real
  browser over those adapters, with the same tests (`tests/ui/`), and the API without one (`tests/test_api.py`). The Postgres and yfinance adapters have almost no automated tests.
- **ARC-08** Every page has the same dark theme, whatever the browser prefers; there is no light one. It is set in
  `.streamlit/config.toml`, and the chart colours in `adapters/theme.py`. The app serves its own font from `static/`, so
  showing a page requests no fonts from other sites. Everything in `static/` can be read without signing in. React has the
  same colours and font in `frontend/src/`.
- **ARC-09** On a phone the pages show one column with the sidebar closed, and only tables scroll sideways. Everything
  that can be pressed also works with touch and with the keyboard.
- **ARC-10** Text has a contrast of at least 4.5:1 with its background. The title of a chart is above it and its legend
  below, so that neither covers the other or the chart, whatever the width.

## API

- **ARC-11** Only the state of the session, the sign-in and the client's files are answered without a session. The API
  describes itself in `/api/openapi.json`, for those signed in; the client's types are generated from that description,
  and the tests fail if they are out of date.
- **ARC-12** An error is a status, a `code` and a `message` for the customer: `not_signed_in` (401), `forbidden_origin`
  (403), `not_found` and `ticker_not_found` (404), `oversold`, `transactions_changed` and
  `exchange_rate_not_loaded` (409), `invalid_input` (422),
  `storage_unavailable` (503) and `internal` (500), whose details are only in the log.
- **ARC-13** The API answers only at its own address (`APP_URL`), and accepts changes only from its own pages, as the
  browser says in `Origin`. Otherwise other sites, or other apps on this machine, could make changes for whoever is signed
  in. Its pages run no scripts from elsewhere and can't be shown inside other sites.
- **ARC-14** Browsers don't store the API's answers. They keep the client's files, except the page itself, whose names
  change with each version.
