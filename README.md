# StockAnalyst

A web app for private investors: follow stocks, record purchases and sales, and see what your portfolio is worth, what it has earned and which stocks look attractive for their dividends.

- **My portfolio**: value in EUR, gains, growth rates, transactions, and dividends received and expected. Export it to CSV, Excel or PDF, and import transactions from CSV or Excel
- **My tickers**: chart, technical analysis, financials, dividends, analysts, holders and news for each stock
- **Alerts**: your tickers ranked by a set of dividend value criteria
- **Copilot**: ask in plain words; it looks things up and, if you confirm, records transactions, follows tickers, sets how dividends were received and exports the portfolio

In English and Spanish. What Yahoo Finance gives stays in its language.

Built with Python, FastAPI, React and PostgreSQL. Market data comes from Yahoo Finance.

## Quick start

You need Linux, [uv](https://docs.astral.sh/uv/), Node 22.22 or later, Docker with Compose 2.24 or later, and Make.

```bash
uv sync
uv run lefthook install                # checks before each commit
make db-up
cp secrets.toml.example secrets.toml   # then fill it in, see below
make app                               # http://localhost:8501
```

Signing in requires a Google OAuth client: follow the steps at the top of `secrets.toml`. Then add a ticker, such as `TEF.MC`, and the app downloads its data.

The Copilot is optional: put a key of [OpenRouter](https://openrouter.ai/settings/keys) in `.env` as `OPENROUTER_API_KEY`. Your questions, and the portfolio data needed to answer them, go to OpenRouter and the AI provider it chooses.

If Docker's normal networking works on your machine, delete `docker-compose.override.yml`. It is a local workaround that puts Postgres on the host's network.

## Common commands

| Command | Does |
|---|---|
| `make load` | Refreshes the market data; nothing does this automatically |
| `make test` | Runs the tests; needs neither database nor network |
| `make test-ui` | Tests the pages in a browser; first `uv run playwright install --only-shell chromium` |
| `npm run check` | Runs every check and test; `npm run check:quick` skips the browser. Needs [gitleaks](https://github.com/gitleaks/gitleaks) |
| `make db-schema` | Applies schema changes to an existing database, keeping the data. Run it before starting a new version |
| `make db-backup` | Backs up the database to `~/backups/stockanalyst` |
| `make db-down` | Stops the database, keeping the data |
| `make help` | Lists all the commands |

## Documentation

- [Setup, operation, backups and troubleshooting](docs/TECH_STACK.md)
- [Specifications](docs/spec/spec.md) and [known gaps](docs/spec/known-gaps.md)
- [Architecture diagrams](docs/architecture/README.md)
- [Status of each change](docs/STATUS.md)
