# Configuration and operations

## Requirements

Python 3.14 or later with `uv`, Node 22.22 or later, Docker with Compose, and a Google OAuth client.

## Settings

| Setting | Where | Default |
|---|---|---|
| `DATABASE_URL` | Environment of the app and the loader | `postgresql://stockanalyst:stockanalyst@localhost:5432/stockanalyst` |
| `OPENROUTER_API_KEY` | `.env`, or the environment of the app: the key of the Copilot's language model | None: the Copilot says that it isn't configured |
| `OPENROUTER_MODEL` | The same | `openrouter/free`, which picks a free model for each request |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_PORT` | `.env`, read by Docker Compose | `stockanalyst` (all three), `5432` |
| Google client id and secret, cookie secret | `secrets.toml` | None |
| `APP_URL` | Environment of the app, and of `make frontend-dev`: the address customers open, and its port | `http://localhost:8501` |
| `SECRETS_FILE` | Environment of the app: another secrets file. The UI tests use it | `secrets.toml` |
| `BACKUP_DIR` | Environment of the backup commands; an absolute path | `~/backups/stockanalyst` |
| `UI_PROCESSES` | Environment of `make test-ui`: how many browsers test the pages at once | `8`, and `6` on GitHub |
| Base currency | `BASE_CURRENCY` in `stockanalyst/config.py` | `EUR` |

- **OPS-01** `.env` configures the database container and the Copilot. `make app` loads it into the app's environment if it
  exists; what is already in the environment wins. The loader doesn't read it. If you change the user, password, database
  or port there, set `DATABASE_URL` to match, in the environment of both: in `.env` it would only reach the app.
- **OPS-02** `.env` (the database password and the key of OpenRouter) and `secrets.toml` hold secrets and must not be committed.
  `.gitignore` covers both. The redirect URI
  isn't a setting: it is `APP_URL` plus `/oauth2callback`.

## First run

1. `make db-up`
2. Copy `secrets.toml.example` to `secrets.toml` and fill it in. The OAuth client needs the redirect URI
   `http://localhost:8501/oauth2callback`.
3. `make app`, then sign in and add tickers.

## Commands

| Command | Does |
|---|---|
| `make app` | Builds the client if it changed, and starts the app on <http://localhost:8501>. Only this machine can connect |
| `make frontend-dev` | Serves the client on <http://localhost:5173>, updated as it is edited. Needs `make app` running |
| `make api-types` | Generates the client's types after changing the API |
| `make load` | Refreshes the market data |
| `make test` | Runs the unit tests of Python and of the client, with their coverage, and checks the client's types; needs neither database nor network, except the first time, to install the client's packages |
| `npm run check`, `check:quick` | Run every check, and every check but `make test-ui` (OPS-07) |
| `npm run format` | Fixes the formatting of the Python code and the client |
| `make test-ui` | Tests the pages against these specs in a browser; needs neither database nor network |
| `make db-up`, `db-down`, `db-restart` | Start, stop or restart Postgres; the data is kept |
| `make db-status`, `db-logs`, `db-psql` | Inspect the database; `db-status` also shows the date of the latest backup |
| `make db-schema` | Applies `db/init/*.sql` to the running database |
| `make db-backup` | Backs up the whole database to `BACKUP_DIR` |
| `make db-backup-schedule`, `db-backup-unschedule` | Start or stop the daily backups |
| `make db-restore FILE=...` | **Replaces the data** with a backup after asking for confirmation, then applies `db/init/*.sql` |
| `make db-reset` | **Deletes all data** after asking for confirmation and making a backup labelled `before-reset`. Stops if the backup fails, unless run with `SKIP_BACKUP=1` |

- **OPS-03** Market data can be downloaded again; customers' transactions and dividend choices can't. Run
  `make db-backup` before risky operations.
- **OPS-04** `docker-compose.override.yml` puts Postgres on the host's network, to work around a machine that can't reach
  Docker's bridge network. Elsewhere it can be deleted. With or without it, Postgres accepts connections only from the
  same machine. See [GAP-08](../known-gaps.md) on the default password.
- **OPS-05** Backups and restores:
  - A backup is a file named `stockanalyst-<label>-<UTC date and time>.dump`, with the label `manual` for
    `make db-backup`. Only its owner can read it, and the folder too if the command creates it.
  - A backup fails if another session keeps a table locked for more than 60 seconds.
  - It has its final name only once it has been read back completely. A failed backup is an error, leaves no file and
    deletes no other backup.
  - Restoring first checks the file, asks for confirmation and makes a backup labelled `before-restore`. If any of these
    fails, or the restore itself, the database stays as it was.
  - `scripts/db_restore.sh <file> <database>` restores into another existing database, to test a backup. It asks for
    confirmation, but makes no backup of that database unless it is the app's. It rejects connection strings.
  - A backup can't be restored while the database has a newer table that refers to one in the backup: delete that table
    first.
- **OPS-06** Once scheduled, a systemd user timer makes a backup labelled `daily` every day at midnight, or at the next
  login if the computer was off or the user logged out. It uses the project folder and `BACKUP_DIR` of when it was
  scheduled, and refuses to schedule paths with characters such as `&` or `%`. If it fails or takes more than 10
  minutes, it tries again every 5 minutes, up to 3 attempts, and then the service is marked as failed.
  Each successful daily backup deletes all but the latest 14 daily ones; backups with other labels are never deleted
  automatically.
- **OPS-07** `npm run check` runs all its checks even if one fails, and fails if any does: the formatting (Prettier, Ruff),
  the lint (ESLint, Ruff) with a cyclomatic complexity of at most 15 per function, the types (`tsc`, ty), secrets
  (gitleaks), the unit tests, with a coverage of at least 80% of the Python code and of the client, and `make test-ui`.
  gitleaks reads the git history and the project folder, including what git ignores, except `.env`, `secrets.toml` and
  `.venv/`. It has to be installed separately.
- **OPS-08** Once `uv run lefthook install` has been run, each commit first formats the staged files and stages the
  result, leaving unstaged changes as they were. It then runs the lint and the types on the whole project, and gitleaks
  on what is staged. The commit stops if any of them fails. It doesn't run the tests.
- **OPS-09** In Claude Code, `.claude/settings.json` sets two hooks. When Claude finishes a turn, `npm run check:quick`
  runs, and a failure is sent back to it once; the next time it finishes, nothing is checked. Edits to any file named
  `.env` are blocked, with the editing tools and with common shell commands, but not from a script that writes the file.
- **OPS-10** On GitHub, each push to any branch runs `.github/workflows/ci.yml`. It first looks for secrets in the git
  history with gitleaks, and stops if it finds any. Then it runs `npm run check` (OPS-07), with the browser tests in
  Google Chrome. If it fails, the traces and screenshots of the browser tests that failed are kept as the artifact
  `playwright-report`. It uses no secrets. Git never converts line endings (`.gitattributes`), so it checks the same
  files as here.
