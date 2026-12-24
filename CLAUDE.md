# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

StockAnalyst is a Streamlit app where investors sign in with Google, follow tickers, record purchases and sales, and see portfolio value, dividends and screening alerts. Market data comes from Yahoo Finance and is stored in Postgres.

## Commands

Run everything from the project root, with `uv` (Python 3.14+). There is no linter or CI.

```bash
uv sync                          # install dependencies
make db-up                       # start Postgres (Docker); needed by the app and the loader
make app                         # http://localhost:8501; needs .streamlit/secrets.toml (see the .example)
make app-react                   # http://localhost:8502; the version in React, which will replace Streamlit
make frontend-dev                # http://localhost:5173, updated as you edit the client; needs app-react
make api-types                   # after changing the API's schemas or routes
make load                        # refresh every followed ticker and the exchange rates they need
make load TICKERS="TEF.MC"       # only these, without exchange rates
make db-schema                   # apply db/init/*.sql to the existing database (keeps data)
make db-psql                     # SQL shell
make db-backup                   # back up everything to ~/backups/stockanalyst (or BACKUP_DIR)
make db-backup-schedule          # do it daily, keeping 14 (systemd user timer)
make db-restore FILE=...         # replace the data with a backup; asks first

make test                        # all tests, also the client's; needs neither database nor network
uv run pytest tests/test_portfolio.py::test_overselling_is_an_error   # a single test
uv run playwright install --only-shell chromium   # once, for the next one
make test-ui                     # the pages of both UIs in a browser, against docs/spec; not part of make test
```

`make db-reset` deletes all data, after a backup unless `SKIP_BACKUP=1`. Market data can be downloaded again; customers' transactions and dividend choices can't.

The app and loader read `DATABASE_URL` from the environment, not `.env`, which only configures the Postgres container.

## Specifications

`docs/spec/` describes the current behaviour as rules with ids (`TX-03`, `SPL-02`, `ARC-01`); start at `docs/spec/spec.md`. Read the relevant spec before changing behaviour and update the rule in the same change. Don't reuse the id of a removed rule. `docs/spec/known-gaps.md` lists known defects (`GAP-xx`), so check there before treating odd behaviour as new. `docs/architecture/` has C4 diagrams and `docs/TECH_STACK.md` covers setup, operation and troubleshooting. `docs/changes/` has the intent and plan of each change, and `docs/STATUS.md` says where each one stands: update it when that changes.

Code follows `docs/STANDARDS.md`; changes are reviewed against `docs/REVIEW.md`.

## Architecture

Hexagonal: `domain/` (pure logic) ← `application/` (use cases and `ports.py` Protocols) ← `adapters/` (HTTP API, Streamlit, loader CLI, Postgres, yfinance), wired only in `bootstrap.py`. `app.py`, `api.py` and `update_db.py` are thin entry points. `tests/test_architecture.py` fails if domain or application import adapters, `bootstrap`, streamlit, psycopg, yfinance or plotly; pandas, NumPy and TA-Lib are allowed.

- `TickerService` only reads stored data. `TickerLoader` is the only user of the market data provider. The app downloads only when a customer adds a ticker that isn't stored (`CustomerService.watch` → `TickerLoader.load_new`); refreshing is the loader CLI's job.
- `PortfolioService` builds on `CustomerService` and `TickerService`; the calculations are in `domain/portfolio.py`.
- The UI (`adapters/streamlit_app.py`) talks only to the services. Ticker queries go through `load('<TickerService method>', symbol, ...)`, cached for 15 minutes, so anything that changes data must clear that cache. The loader is a separate process and can't clear it.
- The colours of charts and components are in `adapters/theme.py`, with the little custom CSS there is; those of the page are in `.streamlit/config.toml`. `adapters/components/` has the Streamlit components (`st.components.v2`) that draw the portfolio map and the alerts grid: they receive plain values and must set text with `textContent`, as names come from Yahoo.
- `adapters/api/` is the HTTP API and `frontend/` its React client. The API sends values (`schemas.py`) and the client formats them (`src/format.ts`, checked against Python): put calculations in the domain, never in the client. Services raise domain errors, which `errors.py` turns into responses. After changing the API, run `make api-types`.
- `TickerRepository.prices()` reads the full history with every column, which is slow in a loop over tickers. Use `daily_closes()` or `splits()` of `TickerService` when they are enough.
- Services take a `clock`, so tests can fix "today". Tests use the in-memory adapters in `tests/fakes.py`: a change to a port may need the fakes updated too. The Postgres and yfinance adapters have almost no automated tests.
- `tests/ui/` runs both UIs (`--ui streamlit|react`) in a browser over those in-memory adapters, with a local stand-in for Google. Each test names the rules it checks with `@pytest.mark.spec('TX-03')`; the run ends with the rules that fail or aren't checked. Tests of a known defect are `xfail` with its `GAP-xx`: remove the mark when fixing it. Tests act through `AppPage`: only `StreamlitPage` and `ReactPage` know each UI's HTML. Screenshots go to `tests/ui/screenshots/`: look at them after changing a page.

### Portfolio accounting

These rules span several modules and are easy to break:

- Holdings are derived entirely from transactions. Use `CustomerService.transactions()`, which adds split shares, rather than the repository's raw rows. Split transactions are derived on read, never stored, and have no id.
- Yahoo's prices and dividends are split-adjusted, but customers record the shares and prices they actually had. Apply `portfolio.unadjust` to historical prices and dividends before combining them with shares held.
- Scrip dividends are shares received instead of cash: they count as holdings with zero cost and not as money invested. They are either recorded as such or matched to a dividend by date and amount.
- Transactions are in the ticker's quote currency, which may be a minor unit such as pence (`GBp`, see `MINOR_UNITS`). Portfolio totals are in `BASE_CURRENCY` (EUR), using exchange rates stored as ordinary tickers (`USDEUR=X`).
- The portfolio is valued on the latest date for which every stock held has a price, not today.
- Dividend yields are percentages (4.35 = 4.35%); payout ratio, margins, returns and growth are fractions.

### Database

The repositories share one connection pool, created in `bootstrap.py`. Connections go back to it, so don't change their settings: set `row_factory` on the cursor, for example. Without a database, each query waits about 5 s and raises `StorageUnavailable`: let it reach `main()` in the UI, so the page stops. Its message is shown to customers and must not quote `DATABASE_URL`, which holds the password.

Plain SQL through psycopg, with no ORM or migration tool. `db/init/*.sql` runs in order when the database is created, and `make db-schema` runs all of it again to upgrade an existing one, so every script must be idempotent (`IF NOT EXISTS`, drop and re-add constraints). Put schema changes in a new numbered file.

To add a company info field, change three places: the `Section` dataclass in `domain/models.py`, `INFO_KEYS` in `adapters/yfinance_provider.py`, and a column of the same name in the section's table (`SECTION_TABLES` in `adapters/postgres_repository.py`), whose SQL is generated from the dataclass fields.
