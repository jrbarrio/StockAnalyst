# Configuration and operations

## Requirements

Python 3.14 or later with `uv`, Docker with Compose, and a Google OAuth client.

## Settings

| Setting | Where | Default |
|---|---|---|
| `DATABASE_URL` | Environment of the app and the loader | `postgresql://stockanalyst:stockanalyst@localhost:5432/stockanalyst` |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_PORT` | `.env`, read by Docker Compose | `stockanalyst` (all three), `5432` |
| Google client id and secret, cookie secret, redirect URI | `.streamlit/secrets.toml` | None |
| Base currency | `BASE_CURRENCY` in `stockanalyst/config.py` | `EUR` |

- **OPS-01** `.env` configures only the database container. If you change the user, password, database or port there, set
  `DATABASE_URL` to match.
- **OPS-02** `.env` and `.streamlit/secrets.toml` hold secrets and must not be committed. `.gitignore` currently covers
  only the second.

## First run

1. `make db-up`
2. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill it in. The OAuth client needs the
   redirect URI `http://localhost:8501/oauth2callback`.
3. `make app`, then sign in and add tickers.

## Commands

| Command | Does |
|---|---|
| `make app` | Starts the app on <http://localhost:8501> |
| `make load` | Refreshes the market data |
| `make test` | Runs the unit tests; needs neither database nor network |
| `make test-ui` | Tests the pages against these specs in a browser; needs neither database nor network |
| `make db-up`, `db-down`, `db-restart` | Start, stop or restart Postgres; the data is kept |
| `make db-status`, `db-logs`, `db-psql` | Inspect the database |
| `make db-schema` | Applies `db/init/*.sql` to the running database |
| `make db-reset` | **Deletes all data** after asking for confirmation |

- **OPS-03** Market data can be downloaded again; customers' transactions and dividend choices can't. There is no backup
  command: use `pg_dump` before risky operations.
- **OPS-04** `docker-compose.override.yml` puts Postgres on the host's network, to work around a machine that can't reach
  Docker's bridge network. Elsewhere it can be deleted. See [GAP-08](../known-gaps.md) on who can reach the port.
