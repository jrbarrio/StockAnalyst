# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository. The rules for every agent are in AGENTS.md:

@AGENTS.md

StockAnalyst is a web app, a React client over a FastAPI API, where investors sign in with Google, follow tickers, record purchases and sales, and see portfolio value, dividends and screening alerts. A Copilot answers questions about them, through OpenRouter. Market data comes from Yahoo Finance and is stored in Postgres.

## Commands

Run everything from the project root, with `uv` (Python 3.14+). GitHub Actions runs `npm run check` on every push (`.github/workflows/ci.yml`).

```bash
uv sync                          # install dependencies
uv run lefthook install          # once: format and check before each commit (lefthook.yml)
make db-up                       # start Postgres (Docker); needed by the app and the loader
make app                         # http://localhost:8501; needs Node, and secrets.toml (see the .example)
make frontend-dev                # http://localhost:5173, updated as you edit the client; needs app
make api-types                   # after changing the API's schemas or routes, or the Copilot's tools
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
make test-ui                     # the pages in a browser, against docs/spec; not part of make test

npm run check                    # everything: formatting, lint, types, secrets, tests with 80% coverage, test-ui
npm run check:quick              # the same without test-ui
npm run format                   # fix the formatting
```

`make db-reset` deletes all data, after a backup unless `SKIP_BACKUP=1`. Market data can be downloaded again; customers' transactions and choices about dividends and splits can't.

The app and loader read `DATABASE_URL` from the environment. `.env` configures the Postgres container and the Copilot (`OPENROUTER_API_KEY`, `OPENROUTER_MODEL`): `make app` loads all of it, the loader none.

## Specifications

`docs/spec/` describes the current behaviour as rules with ids (`TX-03`, `SPL-02`, `ARC-01`); start at `docs/spec/spec.md`. Read the relevant spec before changing behaviour and update the rule in the same change. Don't reuse the id of a removed rule. `docs/spec/known-gaps.md` lists known defects (`GAP-xx`), so check there before treating odd behaviour as new. `docs/architecture/` has C4 diagrams and `docs/TECH_STACK.md` covers setup, operation and troubleshooting. `docs/changes/` has the intent and plan of each change, and `docs/STATUS.md` says where each one stands: update it when that changes.

Code follows `docs/STANDARDS.md`; changes are reviewed against `docs/REVIEW.md`.

## Architecture

Hexagonal: `domain/` (pure logic) ← `application/` (use cases and `ports.py` Protocols) ← `adapters/` (HTTP API, loader CLI, Postgres, yfinance, OpenRouter, files), wired only in `bootstrap.py`. `app.py` and `update_db.py` are thin entry points. `tests/test_architecture.py` fails if domain or application import adapters, `bootstrap`, fastapi, starlette, uvicorn, httpx2, psycopg, yfinance or the libraries of the files; pandas, NumPy and TA-Lib are allowed.

- `TickerService` only reads stored data. `TickerLoader` is the only user of the market data provider. The app downloads only when a customer adds a ticker that isn't stored (`CustomerService.watch` → `TickerLoader.load_new`); refreshing is the loader CLI's job.
- `PortfolioService` builds on `CustomerService` and `TickerService`; the calculations are in `domain/portfolio.py`.
- `adapters/api/` is the HTTP API and `frontend/` its React client. The API sends values (`schemas.py`), never sentences, and the client writes and formats them (`src/format.ts`, checked against Python): put calculations in the domain, never in the client. Services raise domain errors with a reason and its values, which `errors.py` turns into responses; a new reason goes in `domain/errors.py`, `tests/test_reasons.py` and both languages. After changing the API, run `make api-types`.
- The Copilot's conversation runs in the browser (`docs/spec/copilot/copilot.md`): `POST /api/copilot` only relays each step to the model, and checks the tools it asks for (`copilot_tools.py`). The client uses them with the requests of the pages, and a change is sent, or the portfolio downloaded, only from the button of its card, which is built from the checked arguments. Text from the model or from Yahoo is never trusted. A new tool needs its model in `copilot_tools.py` and its request in `frontend/src/copilot/`.
- Export and import (`docs/spec/portfolio/export-and-import.md`): `adapters/files/` writes and reads the files, `domain/file_reading.py` turns their cells into transactions and `domain/importing.py` plans what an import adds, all of it or nothing. The file comes from outside: the size of an Excel file is checked before a library opens it, and a number or a date that can be read in two ways is never guessed. Names go to the files as text, never as formulas.
- Languages (`docs/spec/system/languages.md`): every text of the client is in `frontend/src/texts/en.ts` and `es.ts`, and what is kept while pages change is kept as a function of the texts. The server writes only the files, with the names of `adapters/files/names.py`; the domain knows columns and types by their keys. Yahoo's texts aren't translated.
- The server caches nothing. The client keeps ticker details for 15 minutes, and any change to data discards everything it keeps (`src/api/queries.ts`).
- The colours of the page are in `frontend/src/styles.css`, and those of the charts and the map in `theme.ts`. Names come from Yahoo: show them as text, also in Plotly, which reads some HTML.
- `TickerRepository.prices()` reads the full history with every column, which is slow in a loop over tickers. Use `daily_closes()` or `splits()` of `TickerService` when they are enough.
- Services take a `clock`, so tests can fix "today". Tests use the in-memory adapters in `tests/fakes.py`: a change to a port may need the fakes updated too. The Postgres adapters have almost no automated tests, and of the yfinance one only how it tells errors apart is tested.
- `tests/ui/` runs the app in a browser over those in-memory adapters, with local stand-ins for Google and for the Copilot's model (`conversations.py`). Each test names the rules it checks with `@pytest.mark.spec('TX-03')`; the run ends with the rules that fail or aren't checked. Tests of a known defect are `xfail` with its `GAP-xx`: remove the mark when fixing it. Tests act through `AppPage`, which knows the HTML. `sign_in` skips the sign-in page, except in `test_accounts.py`. Cases that only read share one sign-in, each in `subtests.test(...)`; after choosing what a chart shows, wait with `app.redrawing()`. Screenshots go to `tests/ui/screenshots/`: look at them after changing a page.

### Portfolio accounting

These rules span several modules and are easy to break:

- Holdings are derived entirely from transactions. Use `CustomerService.transactions()`, which adds split shares, rather than the repository's raw rows. Split transactions are derived on read, never stored, and have no id. A customer can choose that a split doesn't count (SPL-07): it adds no shares then, but prices and dividends are still unadjusted with it.
- Yahoo's prices and dividends are split-adjusted, but customers record the shares and prices they actually had. Apply `portfolio.unadjust` to historical prices and dividends before combining them with shares held.
- Scrip dividends are shares received instead of cash: they count as holdings with zero cost and not as money invested. They are either recorded as such or matched to a dividend by date and amount.
- Transactions are in the ticker's quote currency, which may be a minor unit such as pence (`GBp`, see `MINOR_UNITS`). Portfolio totals are in `BASE_CURRENCY` (EUR), using exchange rates stored as ordinary tickers (`USDEUR=X`).
- The portfolio is valued on the latest date for which every stock held has a price, not today.
- Dividend yields are percentages (4.35 = 4.35%); payout ratio, margins, returns and growth are fractions.

### Database

The repositories share one connection pool, created in `bootstrap.py`. Connections go back to it, so don't change their settings: set `row_factory` on the cursor, for example. Without a database, each query waits about 5 s and raises `StorageUnavailable`: let it reach `adapters/api/errors.py`, so the page stops. Its message is shown to customers and must not quote `DATABASE_URL`, which holds the password.

Plain SQL through psycopg, with no ORM or migration tool. `db/init/*.sql` runs in order when the database is created, and `make db-schema` runs all of it again to upgrade an existing one, so every script must be idempotent (`IF NOT EXISTS`, drop and re-add constraints). Put schema changes in a new numbered file.

To add a company info field, change three places: the `Section` dataclass in `domain/models.py`, `INFO_KEYS` in `adapters/yfinance_provider.py`, and a column of the same name in the section's table (`SECTION_TABLES` in `adapters/postgres_repository.py`), whose SQL is generated from the dataclass fields.
