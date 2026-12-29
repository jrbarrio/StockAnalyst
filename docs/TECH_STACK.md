# Technical stack and operation

StockAnalyst is a Python application with a web app, a command-line data loader and a PostgreSQL database. The web
app is an HTTP API with a React client. See the [architecture diagrams](architecture/README.md) for how they fit together.

To start the app, go to [Run the app](#run-the-app).

Versions are the ones locked in `uv.lock` and `frontend/package-lock.json` when this was written.

## Runtime

| Technology | Version | Used for |
|---|---|---|
| Python | 3.14 or later | Web app and loader |
| FastAPI, uvicorn | 0.168.4, 0.54.0 | HTTP API and its server |
| React, React Router | 19.3.1, 8.5.5 | Web client |
| TanStack Query | 5.108.9 | Requests of the client and how long it keeps the answers |
| Authlib | 1.8.0 | OpenID Connect sign-in. It needs httpx2, and itsdangerous for the session cookie |
| httpx2 | 2.18.2 | Requests to OpenRouter |
| Plotly.js | 4.4.0 | Interactive charts of the client |
| pandas | 3.0.6 | Price series, portfolio calculations and tables |
| NumPy | 2.5.3 | Numeric work in the technical analysis |
| TA-Lib | 0.8.0 | Technical indicators |
| yfinance | 1.7.0 | Downloading data from Yahoo Finance |
| python-calamine | 0.11.0 | Reading Excel files |
| XlsxWriter | 3.3.7 | Writing Excel files |
| fpdf2 | 2.9.0 | Writing PDF files |
| psycopg | 3.3.6 | PostgreSQL driver, with the prebuilt `binary` package and the `pool` package (psycopg_pool 3.3.4) for the connection pool |

## Data

| Technology | Version | Used for |
|---|---|---|
| PostgreSQL | 17 (`postgres:17` image) | Ticker and customer data |

The code uses plain SQL, with no ORM. The schema is the numbered scripts in `db/init/`, with no migration tool:
PostgreSQL runs them when it creates the database, and `make db-schema` applies them to an existing one.

## External services

| Service | Used for | Access |
|---|---|---|
| Yahoo Finance | Prices, exchange rates, company data, dividends, analyst ratings and news | yfinance, no API key |
| Google Identity | Customer sign-in | OpenID Connect, needs an OAuth client |
| OpenRouter | The language model of the Copilot, by default one of its free ones | HTTPS, needs an API key |

## Development tools

| Tool | Version | Used for |
|---|---|---|
| Node, npm | 22.22 or later | Building and testing the client |
| Vite, TypeScript | 8.4.6, 5.9.3 | Building the client and checking its types |
| Vitest | 5.1.2 | Tests of the client, run with `make test` |
| openapi-typescript | 7.13.0 | The client's types, from the description of the API |
| uv | Not pinned | Dependencies, virtual environment and running commands |
| Docker Compose | Not pinned | Running PostgreSQL locally |
| systemd | Not pinned | Daily backups, as a user timer |
| Make | Not pinned | Shortcuts for common tasks, listed by `make help` |
| pytest | 9.1.1 | Unit tests, run with `make test` |
| pytest-playwright | 0.10.0 | UI tests in headless Chromium, run with `make test-ui` |
| pytest-xdist | 3.9.0 | Runs the unit and UI tests in parallel |
| pytest-cov | 7.1.0 | Coverage of the unit tests |
| pypdf | 7.4.2 | Reads the PDF files in the tests |
| Ruff | 0.17.8 | Formatting and lint of the Python code |
| ty | 1.5.0 | Types of the Python code |
| Prettier | 3.10.3 | Formatting of the client |
| ESLint | 9.39.5 | Lint of the client, with typescript-eslint, React Hooks and jsx-a11y. Version 10 isn't supported by jsx-a11y yet |
| Testing Library, jsdom | 16.3.3, 31.3.0 | Tests of the client's pages without a browser |
| Lefthook | 2.3.3 | Git hook that formats and checks before each commit |
| gitleaks | Not pinned | Finds secrets in the files and the git history |
| Jupyter | 1.1.1 | Exploration notebooks: `explore.ipynb` and `stocks/` |
| Matplotlib | 3.11.2 | Charts in the notebooks only |
| PlantUML | Not pinned | Architecture diagrams, using its bundled C4 library |

`npm run check` runs all the checks on this machine, and GitHub Actions runs it on every push: see
[OPS-07 and OPS-10](spec/system/configuration-and-operations.md).

## Code structure

The `stockanalyst` package is hexagonal (ports and adapters):

- `domain/`: models and pure logic, using only pandas, NumPy and TA-Lib
- `application/`: use cases, and the ports they need as `typing.Protocol` interfaces
- `adapters/`: the HTTP API, the loader CLI, PostgreSQL, yfinance, OpenRouter, and the CSV, Excel and PDF files
- `bootstrap.py`: connects the adapters to the use cases

`frontend/` is the React client: `src/api/` asks the API, with types generated from its description, `src/pages/` and
`src/components/` have the pages and their parts, `src/charts/` the charts, and `src/format.ts` writes the figures as
Python does. The font, Red Hat Text, is there too, with its licence. `adapters/files/fonts/` has the
same one in the two weights that the PDF uses, as TTF.

`tests/test_architecture.py` fails if the domain or application code imports an adapter or an I/O library, or if the API
imports another adapter or `bootstrap.py`.

## Configuration

| Where | Sets |
|---|---|
| `.env` | PostgreSQL user, password, database and port for Docker Compose; `OPENROUTER_API_KEY` and `OPENROUTER_MODEL` for the Copilot |
| `DATABASE_URL` environment variable | Database the app and loader connect to. Defaults to the local one |
| `secrets.toml` | Google OAuth client and cookie secret |
| `APP_URL` environment variable | Address and port of the app. Defaults to `http://localhost:8501` |
| `SECRETS_FILE` environment variable | Another secrets file, instead of `secrets.toml` |
| `BACKUP_DIR` environment variable | Folder for database backups, as an absolute path. Defaults to `~/backups/stockanalyst` |
| `stockanalyst/config.py` | Base currency, EUR |

`make app` loads `.env` into the app's environment, and what is already there wins. The loader does not read it. If you
change the PostgreSQL settings there, set `DATABASE_URL` to match, in the environment of both: a `DATABASE_URL` in `.env`
would apply to the app but not to the loader.

`.env` and `secrets.toml` are not committed. Each has an `.example` file to copy.

## Run the app

You need Linux, whose limits of memory protect the app from the Excel files that are imported,
[uv](https://docs.astral.sh/uv/), Node 22.22 or later, Docker with Compose 2.24 or later, and Make. Run every command from the
project root.

### First-time setup

1. Install the dependencies. uv also downloads Python 3.14 if you don't have it.

   ```bash
   uv sync
   uv run lefthook install   # formats and checks before each commit
   ```

2. Start the database. The first start also creates the tables.

   ```bash
   make db-up
   make db-status   # wait until it says "healthy"
   ```

   You don't need a `.env` file: the defaults match what the app expects. To use your own password, copy
   `.env.example` to `.env` **before** the first start, and set the same password for the app and loader:

   ```bash
   export DATABASE_URL=postgresql://stockanalyst:YOUR_PASSWORD@localhost:5432/stockanalyst
   ```

   `docker-compose.override.yml` is a workaround for one machine: it puts the database on the host's network and
   ignores `POSTGRES_PORT`. Delete it if Docker's normal networking works for you.

3. Set up Google sign-in, which the app requires:

   ```bash
   cp secrets.toml.example secrets.toml
   ```

   Follow the steps at the top of that file to create the OAuth client, then fill in the client ID, client secret and
   cookie secret.

4. If you want the Copilot, create a key at <https://openrouter.ai/settings/keys> and put it in `.env` as
   `OPENROUTER_API_KEY`. A key without credits allows about 50 free requests a day, and each question takes several. The
   questions, and the portfolio data needed to answer them, go to OpenRouter and the provider it chooses.

### Start and stop

```bash
make db-up     # if the database isn't running
make app       # then open http://localhost:8501
```

The first start also installs the client's packages and builds it.

Sign in with Google, then add a ticker such as `TEF.MC`. The app downloads its data when you add it.

Press Ctrl+C to stop the app and run `make db-down` to stop the database. The data is kept.

## Operate the app

### Refresh the market data

The app doesn't refresh stored tickers by itself, and no refresh is scheduled. Run the loader when you want new prices:

```bash
make load                            # every followed ticker and the exchange rates they need
make load TICKERS="TEF.MC SAN.MC"    # only these, without exchange rates
```

The loader carries on if a ticker fails, and lists the failures at the end. It is safe to run again. Reload an
open page to see the new data: the browser keeps ticker details for 15 minutes.

### Update to a new version

```bash
git pull
uv sync
make db-backup
make db-schema   # applies schema changes and keeps the data
```

Then restart the app. If `make db-schema` is left out and there is a new table, the pages that use it fail with "Something went
wrong", and the log names it.

### Back up and restore

Market data can be downloaded again, but customers' transactions can't.

```bash
make db-backup
```

This saves the whole database in `~/backups/stockanalyst`, or in `BACKUP_DIR` if you set it. Keep that folder outside
the repository, because backups contain personal data.

To back up every day, with systemd:

```bash
make db-backup-schedule     # add BACKUP_DIR=... for another folder
make db-backup-unschedule   # stops it
```

It keeps the latest 14 daily backups and never deletes the others. Schedule it again if the project folder moves.
`make db-status` shows the date of the latest backup, and `journalctl --user -u stockanalyst-backup` why one failed.

To restore, stop the app first. This **replaces** the current data, after asking for confirmation and backing it up:

```bash
make db-restore FILE=~/backups/stockanalyst/stockanalyst-manual-2026-12-24T114932Z.dump
```

If it fails, the database stays as it was. That happens if the backup is older than a table that refers to one of its
tables ("cannot drop constraint"): delete the newer table in `make db-psql` and try again. Restoring creates it again,
empty.

To test a backup, restore it into another database:

```bash
docker compose exec db sh -c 'createdb -U "$POSTGRES_USER" restore_check'
scripts/db_restore.sh ~/backups/stockanalyst/stockanalyst-manual-2026-12-24T114932Z.dump restore_check
docker compose exec db sh -c 'dropdb -U "$POSTGRES_USER" restore_check'
```

### Other database commands

| Command | Does |
|---|---|
| `make db-logs` | Follows the database log |
| `make db-psql` | Opens a SQL shell |
| `make db-restart` | Restarts the database |
| `make db-reset` | **Deletes all data**, including transactions, and creates an empty database. Asks first, and makes a backup. If the database is too damaged for that, `make db-reset SKIP_BACKUP=1` |

### Troubleshooting

| Problem | Fix |
|---|---|
| "Could not connect to the database" | Run `make db-up` and check `make db-status`. If you use a `.env`, check that `DATABASE_URL` matches it |
| Password rejected after editing `.env` | PostgreSQL only reads the password when it first creates the database. Go back to the original one, or change it with `ALTER USER` in `make db-psql` |
| "Google sign-in is not configured yet" | Fill in `secrets.toml` and restart the app |
| Google reports a redirect URI mismatch | Add `http://localhost:8501/oauth2callback` to the OAuth client, and run the app on port 8501 |
| "Open the app at…" | Use that exact address: `127.0.0.1` isn't `localhost` for the app |
| An exchange rate is not loaded | Run `make load` without `TICKERS` |
| "No data found" when adding a ticker | Check the symbol on finance.yahoo.com. Madrid stocks end in `.MC` |
