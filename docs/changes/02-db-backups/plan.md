# 02 Database backups and local access: plan

Implements the [intent](intent.md). There are four steps, which were committed together. The order
matters: by the time step 4 recreates the container, there are tested backups. After each step, run `make test`.

## Before starting

Checked on 2026-12-24:

| Fact | Consequence |
|---|---|
| The database takes 81 MB, and a compressed dump of all of it 7 MB and 0.8 s | Back up everything; 14 copies take about 100 MB |
| `pg_dump` in the container is the server's version, 17 | Run it there: nothing to install, and versions always match |
| Postgres has `listen_addresses = *`, on the host's network | This is the cause of GAP-08 on this machine |
| The only clients connected were on this machine | A single look, so ask before step 4 whether another machine ever connects |
| User services stop at logout (`Linger=no`) | A missed backup runs at the next login |

## Step 1: back up and restore

- [x] `scripts/db_backup.sh [label]` (label `manual` by default):
  - Writes `stockanalyst-<label>-<UTC date and time>.dump` to `BACKUP_DIR`, by default `~/backups/stockanalyst`. The
    folder and files are readable only by their owner (`umask 077`).
  - Runs `pg_dump --format=custom` through `docker compose exec -T db`, with the `POSTGRES_USER` and `POSTGRES_DB` of the
    container. The Makefile's own values ignore `.env`.
  - Writes to a `.partial` file and renames it only if `pg_dump` succeeds and `pg_restore --file=/dev/null` can read it
    to the end. If not, it deletes the partial file and exits with an error.
  - After a successful `daily` backup, deletes all but the 14 latest `daily` ones. Backups with other labels are never
    deleted automatically.
- [x] `scripts/db_restore.sh <file> [database]`:
  - Checks that the file can be read, shows its name and the database it will replace, and asks for confirmation.
  - Backs up the current data with the label `before-restore`, and stops if that fails.
  - Runs `pg_restore --clean --if-exists --no-owner --single-transaction --exit-on-error`, so a failure changes nothing.
  - With a database name, restores into that one, which must exist, without the backup. This is for testing backups.
- [x] `Makefile`: `db-backup`, and `db-restore FILE=...`, which runs `db-schema` afterwards because an old backup may lack
      later schema changes. Add both to `help`.
- [x] `tests/test_db_scripts.py`, with a fake `docker` command in `PATH`, so `make test` still needs no database:
  - A failed or unreadable dump exits with an error, leaves no file and deletes no earlier backup.
  - Only the oldest `daily` backups are deleted.
  - The files and folder have the right permissions.
  - A restore that isn't confirmed, or whose previous backup fails, doesn't run `pg_restore`.

Check with real data: do the [restore test](#restore-test).

## Step 2: back up before a reset

- [x] `make db-reset`: after the confirmation, make a backup with the label `before-reset`, and stop if it fails.
- [x] `SKIP_BACKUP=1` allows a reset when the database is too damaged to back up. The confirmation then says that there
      will be no backup.

Don't try it on the real database. Use a copy of the Compose project with another project name, container name, port and
volume, and check that the original container and volume are untouched.

## Step 3: daily backup

- [x] `ops/stockanalyst-backup.service`: runs `scripts/db_backup.sh daily` in the project folder. `Type=oneshot`, with
      `Restart=on-failure` every 5 minutes, up to 3 attempts, because the database may still be starting at login.
- [x] `ops/stockanalyst-backup.timer`: `OnCalendar=daily` and `Persistent=true`, to catch up after the computer was off.
- [x] `make db-backup-schedule` installs both in `~/.config/systemd/user` with the path of the project, and enables the
      timer. `make db-backup-unschedule` removes them. If the project folder moves, schedule it again.
- [x] `make db-status` also shows the date of the latest backup, or says that there is none.

Check:

- `systemctl --user start stockanalyst-backup.service` creates a backup.
- With `BACKUP_DIR` set to a folder that can't be written, the service ends as failed and
  `journalctl --user -u stockanalyst-backup` gives the reason.
- `systemctl --user list-timers` shows the next run.

## Step 4: accept only local connections

- [x] Confirm with the owner that no other machine uses the database.
- [x] `docker-compose.override.yml`: add `command: postgres -c listen_addresses=localhost`. Its comment becomes true.
- [x] `docker-compose.yml`: publish `127.0.0.1:${POSTGRES_PORT:-5432}:5432`. Don't set `listen_addresses` here: on the
      bridge network, it would make Postgres unreachable.
- [x] Make a backup, count the rows of the customer tables, and apply it with `make db-up`. It recreates the container,
      so the app loses the database for a few seconds.

Check:

- `ss -ltn` shows port 5432 only on `127.0.0.1`, and connecting to the machine's network address is refused.
- The row counts are the same.
- The app, `make load TICKERS="TEF.MC"`, `make db-psql` and `make db-backup` work.
- `docker compose -f docker-compose.yml config` shows `host_ip: 127.0.0.1`. The bridge network can't be tried on this
  machine, so say so in the review.

## Documentation

With the step that changes it:

- [x] Step 1: `docs/TECH_STACK.md`, "Back up and restore": replace the manual commands. Keep the advice to stop the app
      before restoring.
- [x] Step 1: `docs/spec/system/configuration-and-operations.md`: the new commands and `BACKUP_DIR`, **OPS-03** (there is
      a backup command), and a new **OPS-05** with what a backup guarantees.
- [x] Step 2: the `db-reset` rows in both documents, and in `CLAUDE.md`.
- [x] Step 3: a new **OPS-06** with the schedule and how many backups are kept. Remove "backups" from "Not covered" in
      `docs/spec/known-gaps.md`.
- [x] Step 4: **OPS-04**, and GAP-08, which keeps only the default password.
- [x] At the end: set the status in the intent to implemented.

## Restore test

With the app and loader stopped, so that the data doesn't change in between:

1. `make db-backup`.
2. Create the database `restore_check` in the same container, and restore the backup into it with `db_restore.sh`.
3. In both databases, compare the row count of every table, and an `md5` of the ordered rows of `customers`,
   `customer_transactions`, `customer_dividends` and `customer_watchlist`. They must be equal.
4. Restore a truncated copy of the file: it must fail and leave `restore_check` as it was.
5. Delete `restore_check`.

## Undoing it

The steps don't have separate commits. To undo everything, run `make db-backup-unschedule`, revert the commits and run
`make db-up`, which opens the port again. To undo only one step, remove its files and settings by hand: step 3 needs
`make db-backup-unschedule` first, and step 4 `make db-up` afterwards. No step changes the schema or the stored data, and
existing backups are kept.
