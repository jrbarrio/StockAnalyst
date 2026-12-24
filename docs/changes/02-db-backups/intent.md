# 02 Database backups and local access: intent

Status: proposed, 2026-12-24.

## Problem

Customers' transactions and dividend choices exist only in the database, and can't be downloaded again (OPS-03). Two
things put them at risk:

1. **Backups depend on remembering them.** `docs/TECH_STACK.md` gives `pg_dump` and `psql` commands to copy by hand.
   Nothing runs them regularly, or before `make db-reset`, which deletes everything after a single "y".
2. **Other machines may reach the database** ([GAP-08](../../spec/known-gaps.md)), unless a firewall blocks them. The
   default user and password are in the code, so whoever reaches it can read, change or delete all the data.

## Causes of the open port

- `docker-compose.override.yml` puts the container on the host's network, where the Postgres image listens on every
  interface. Its comment says it listens on localhost.
- `docker-compose.yml`, used alone on other machines, publishes the port without an address, which also means every
  interface.

Both files need the fix, and not the same one: on Docker's bridge network, Postgres itself must keep listening beyond
the container's localhost.

## Goals

- One command makes a backup, and another restores a chosen one. Both work with the user and database set in `.env`.
- Backups are made every day without anyone remembering, and old ones are deleted.
- A failed backup is reported, and never replaces a good one or looks like one.
- Restoring asks for confirmation, and leaves the database as it was if it fails.
- Backups are stored outside the repository and only their owner can read them: they contain customers' email addresses
  and transactions.
- Postgres accepts connections only from the same machine, with either Compose configuration. The app, the loader and
  the `make db-*` commands work as before.
- A backup has been restored into a separate, temporary database and its contents compared: an untested backup doesn't
  count.

## Not included

- **Changing the default password.** Once only the same machine can connect, it matters much less. GAP-08 stays open for
  this part.
- **Copies on another machine or in the cloud.** Daily backups on the same disk don't survive losing it. The backup
  folder can be one that is already synchronized.
- **Point-in-time recovery.** Losing up to a day of changes is acceptable for data typed in by hand.
- **Restricting who can sign in** (GAP-07), which is a separate change.

## Risks

| Risk | Mitigation |
|---|---|
| Restoring replaces newer transactions with older ones | Ask for confirmation, and back up the current data first |
| Changing the port settings recreates the container | The data is in a volume, which is kept. Make a backup before, and compare the number of transactions after |
| The daily backup fails unnoticed, for example with the database stopped | Exit with an error that the scheduler records, and show the date of the latest backup in `make db-status` |
| Someone connects to the database from another machine today, and stops being able to | Confirm that nobody does before changing it |

## To decide before the plan

1. **What to back up:** everything, which is simplest to restore, or only customers' data, which is much smaller but
   needs market data to be loaded again. Suggested: everything.
2. **How to schedule it:** a systemd user timer, which catches up after the computer was off, or cron. Suggested:
   systemd.
3. **Where and for how long:** suggested, `~/backups/stockanalyst`, keeping the last 14.
4. **Whether `make db-reset` makes a backup first.** Suggested: yes, and stop if it fails.
