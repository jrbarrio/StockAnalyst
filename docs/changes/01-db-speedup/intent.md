# 01 Database speed-up: intent

Status: implemented, 2026-12-24. How to do it: [plan](plan.md).

## Problem

Pages are slow because they repeat the same database work, and Streamlit runs the whole page again on every click.
Times for the service calls behind each page (no chart rendering), with 41 followed tickers and 62 transactions in 14
of them:

| Page | Before | Prototype | Implemented |
|---|---|---|---|
| My tickers | 9.2 s | 0.09 s | 0.09 s |
| My portfolio | 3.1 s | 0.5 s | 0.66 s |
| Alerts | 1.5 s | 0.7 s | 0.75 s |

The Prototype column was measured on a prototype, in which the portfolio values, holdings and alerts were identical to the
current ones. It reused a single connection, so a pool may be slightly slower.

## Causes

1. **Repeated calculation.** `page_tickers` calls `CustomerService.transactions()` once per Observation ticker, only to
   count its transactions. Each call takes about 0.3 s, because it works out the splits of every ticker traded. The page
   also builds the whole watchlist twice, once for each list.
2. **Reading too much.** `TickerService.splits()` and `daily_closes()` load the full price history, nine columns and up to
   16,294 rows per ticker, to use one column. Valuing the portfolio does this 57 times, which is 1.1 s of its 1.4 s. For
   the largest ticker, reading only its splits takes about 2 ms instead of 38 ms.
3. **A connection per query.** One portfolio valuation opens 129 connections.

The SQL and indexes are not the problem: the price query already uses the primary key.

## Goals

- Reach roughly the times above on the same data.
- Show exactly the same figures as before.
- Keep data as fresh as now: portfolio and alerts still read the database on every page run.
- Keep the layers as they are: the domain doesn't change, and only the adapters and `bootstrap.py` know about the pool.

## Not included

- **Caching the data behind the portfolio, watchlist and alerts.** With a warm cache, the prototype took these pages to
  0.24 s, 0.02 s and 0.09 s, but `make load` results could then take up to 15 minutes to appear there. Reconsider it if
  the pages still feel slow.
- **New indexes, schema changes or Postgres tuning.** They would gain little.
- **Faster loading from Yahoo Finance or faster chart rendering.** Neither was measured.

## Risks

| Risk | Mitigation |
|---|---|
| A narrower query returns a series that differs slightly (type, index, empty case) and changes a figure | Compare the results before and after on real data |
| The pool hands out a connection that Postgres has closed, for example after a restart | Check each connection when it is taken from the pool, at about 0.1 ms per query |
| With the database down, the pool waits before failing (30 s by default), where today the error is immediate | Set a 5 s timeout and keep the `StorageUnavailable` message |
