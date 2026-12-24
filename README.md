# StockAnalyst

A web app for private investors: follow stocks, record purchases and sales, and see what your portfolio is worth, what it has earned and which stocks look attractive for their dividends.

- **My portfolio**: value in EUR, gains, growth rates, transactions, and dividends received and expected
- **My tickers**: chart, technical analysis, financials, dividends, analysts, holders and news for each stock
- **Alerts**: your tickers ranked by a set of dividend value criteria

Built with Python, Streamlit and PostgreSQL. A React client over an HTTP API is [replacing Streamlit](docs/changes/04-react-frontend/plan.md): `make app-react`. Market data comes from Yahoo Finance.

## Quick start

You need [uv](https://docs.astral.sh/uv/), Docker with Compose 2.24 or later, and Make.

```bash
uv sync
make db-up
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # then fill it in, see below
make app                                                     # http://localhost:8501
```

Signing in requires a Google OAuth client: follow the steps at the top of `.streamlit/secrets.toml`. Then add a ticker, such as `TEF.MC`, and the app downloads its data.

If Docker's normal networking works on your machine, delete `docker-compose.override.yml`. It is a local workaround that puts Postgres on the host's network.

## Common commands

| Command | Does |
|---|---|
| `make load` | Refreshes the market data; nothing does this automatically |
| `make test` | Runs the tests; needs neither database nor network |
| `make test-ui` | Tests the pages in a browser; first `uv run playwright install --only-shell chromium` |
| `make db-schema` | Applies schema changes to an existing database, keeping the data |
| `make db-backup` | Backs up the database to `~/backups/stockanalyst` |
| `make db-down` | Stops the database, keeping the data |
| `make help` | Lists all the commands |

## Documentation

- [Setup, operation, backups and troubleshooting](docs/TECH_STACK.md)
- [Specifications](docs/spec/spec.md) and [known gaps](docs/spec/known-gaps.md)
- [Architecture diagrams](docs/architecture/README.md)
- [Status of each change](docs/STATUS.md)
