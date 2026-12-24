# 04 React frontend: plan

Implements the [intent](intent.md). There are nine steps, each in its own commit. The first two change only Streamlit's
side and are useful by themselves. Then each step delivers whole pages, API and client together. Streamlit goes last.
Each step updates its specs first, and ends with `make test` and `make test-ui` passing on both UIs.

Done on 2026-12-24.

## Before starting

Tried on 2026-12-24 in a prototype outside the repository, over the in-memory data of the UI tests, with Chromium:

| Fact | Consequence |
|---|---|
| FastAPI 0.168 with Authlib, already installed for Streamlit, signs in through the UI tests' stand-in for Google | Use both, and Starlette's signed session cookie |
| Pydantic sends missing values (`NaN`) as `null`. Without a response model, the request fails with an error 500 | Every operation declares a response model |
| A sign-in without an email fails with an error 500 if nothing handles it | Handle it, which closes GAP-12 |
| `Intl.NumberFormat` rounds differently from Python in about 5% of amounts with three decimals, by 0.01 | Format with `toFixed`, which differed only in exact ties (0.125), and round those to even |
| The finance bundle of Plotly 4.4 draws candles, hatched bars and filled lines. It is 440 KB compressed; the rest of the prototype, 107 KB | Load the charts separately, so that Alerts and My profile don't wait for them |
| A prototype chart works with a content security policy that allows only the app's own files, plus inline styles | Send that policy with every page |
| `openapi-typescript` 7.13 fails with TypeScript 7.1 and works with 5.9 | Use TypeScript 5.9 until it is supported |
| All daily indicators of a ticker with 16,294 days are about 3 MB of JSON, 1.3 MB compressed | Send only the columns the chart draws, and measure Max in step 5 |

Baseline: 191 unit tests pass. Of 131 UI tests, 130 pass in 111 s, with one expected failure (GAP-11). They check 143 of
the 182 rules. Keep a copy of `tests/ui/screenshots/`, which isn't in git.

The owner adds `http://localhost:8502/oauth2callback` to the Google OAuth client. Port 8501 stays with Streamlit until
step 9.

## Design

### Where things go

| Path | Contents |
|---|---|
| `stockanalyst/adapters/api/` | The HTTP adapter: `app.py` (creation, errors, security headers, static files), `session.py`, one module of routes per page, and `schemas.py` (response models) |
| `api.py` | Thin entry point, beside `app.py` until step 9 |
| `frontend/` | The client: `src/api/` (generated types and queries), `src/pages/`, `src/components/`, `src/charts/`, `src/format.ts`, `src/theme.ts` |

React Router handles the addresses and TanStack Query the requests. No component library: the pages need few controls,
and change 03 already defines their look.

### Operations

All are under `/api`, except the sign-in addresses.

| Operation | Returns or does |
|---|---|
| `GET /login`, `GET /oauth2callback`, `POST /logout` | Google sign-in and log out |
| `GET /api/session` | The customer, or that nobody is signed in and whether Google is configured |
| `GET /api/alerts` | Ranked alerts with their criteria, and the totals |
| `GET /api/watchlist`, `POST`, `DELETE /{symbol}` | Followed tickers, with how many transactions each has |
| `GET /api/tickers/{symbol}` | Company, key figures and At a glance |
| `GET /api/tickers/{symbol}/…` | One per tab: prices, technical, indicators, statements, dividends, analysts, holders, news |
| `GET /api/portfolio?period=` | Figures, holdings, growth and the series of the value chart |
| `GET /api/transactions`, `POST`, `DELETE /{id}` | Transactions, with splits and scrip marked |
| `GET /api/dividends`, `PUT /{symbol}/{ex_date}` | Payments and yearly totals; cash or scrip |
| `GET /api/dividends/projection?group_by=` | Expected dividends |

The description is generated at `/api/openapi.json`. FastAPI's own documentation page stays off, as it loads files from
other sites. `make api-types` generates the client's types from it, and a test fails if they are out of date.

### Sign-in and session

- The cookie holds only the provider and Google's subject, signed. Each request finds the customer by them, with a new
  `CustomerRepository.find()`. The cookie doesn't hold the customer's number, because after restoring a backup it could
  belong to someone else.
- The provider name stays `google`, so existing customers are recognized.
- The cookie is `HttpOnly` and `SameSite=Lax`, with a name of its own: cookies are shared by every port of `localhost`.
- For the same reason `SameSite` doesn't stop requests from other local apps. Operations that change data also require an
  `Origin` equal to the app's address, and any other `Host` is rejected.
- Without a session, everything under `/api` except `/api/session` answers 401.
- The API reads the Google client and cookie secret from the existing `.streamlit/secrets.toml`, and its own address from
  `APP_URL`, by default `http://localhost:8502`.

### Errors

Every error has a `code` and a message that is safe to show:

| Code | Status | From |
|---|---|---|
| `not_signed_in` | 401 | No session, or a customer that no longer exists |
| `forbidden_origin` | 403 | A change sent from another address |
| `ticker_not_found` | 404 | `TickerNotFound` and `TickerNotLoaded` |
| `oversold` | 409 | `OversoldError` |
| `transactions_changed` | 409 | `TransactionsChanged`: a ticker to remove has other transactions than those the customer was told |
| `customer_changed` | 409 | A page of a customer other than the one signed in now, in another tab |
| `exchange_rate_not_loaded` | 409 | `ExchangeRateNotLoaded` |
| `invalid_input` | 422 | A new `InvalidInput(ValueError)`, for the messages `CustomerService` writes for customers, and FastAPI's validation |
| `storage_unavailable` | 503 | `StorageUnavailable`. The client shows one message for the whole page |
| `internal` | 500 | Anything else: the detail goes only to the log |

### Freshness

The client keeps ticker details for 15 minutes and always asks again for the portfolio, transactions, watchlist and
alerts when their page opens. Any change to data discards everything it keeps. The server caches nothing, so reloading
the page shows what `make load` has just stored. Add a server cache only if a step misses its times.

## Step 1: calculations out of the UI

Streamlit keeps using them, so the current UI tests prove that nothing changes.

- [x] `domain/prices.py`: return, highest and lowest of a period. `domain/technical.py`: moving averages over the full
      history, and the change from the price to the technical target.
- [x] `domain/portfolio.py`: weight of each holding, day change and total gain as fractions, dividend yield, yearly
      totals by stock and by form, totals of the payments shown, and the expected dividends' total, next 12 months,
      forward yield and next payment.
- [x] `domain/dividends.py`: a stock's dividends per year. `domain/screening.py`: criteria met by group, and the totals
      of the alerts.
- [x] `InvalidInput` in `domain/errors.py`, raised by `CustomerService` where it now raises `ValueError`.
- [x] Unit tests for each, with the empty cases: no value, nothing invested, no dividends.

Check: no arithmetic on money, prices or dividends is left in `streamlit_app.py`, except what only draws, such as
splitting the gain line into its red and green areas.

## Step 2: UI tests that don't depend on Streamlit

- [x] Move to `tests/ui/app_page.py` the 34 lines of the tests that look for elements by Streamlit's internal names or
      CSS.
- [x] Split `AppPage` into what every UI shares and a `StreamlitPage`. Charts can be read the same way in both, as both
      use Plotly.
- [x] Move the in-memory services out of `in_memory_app.py`, so that the API can use them too.
- [x] `--ui streamlit|react`, with Streamlit as the default. `make test-ui` runs both from step 3. A test whose page isn't
      in React yet is skipped there with the step that will bring it.

Check: the same tests pass and the same 143 rules are checked.

## Step 3: API, sign-in and My profile

The smallest page, to prove the whole path.

- [x] `uv add fastapi uvicorn authlib`, which so far come only through Streamlit or not at all.
- [x] `adapters/api/`: session, errors, `GET /api/session`, and the client's files. Unknown addresses under `/api` answer
      404; the four page addresses return the client.
- [x] `CustomerRepository.find()` in the port, Postgres and `tests/fakes.py`.
- [x] `frontend/` with exact versions in `package-lock.json`: theme, font, sidebar with navigation, the sign-in page with
      its three cases (ACC-03, GAP-12 and normal), My profile, and the message for an unavailable database.
- [x] `src/format.ts`, with tests that compare it with values formatted by Python: ties, negatives, zero, large amounts,
      fractions of shares and missing values.
- [x] `make app-react` builds the client if its files changed and starts the API on 8502. `make frontend-dev` starts Vite,
      which passes `/api` and the sign-in addresses to it. `make test` also runs the client's tests and type check.
- [x] `tests/test_architecture.py`: forbid `fastapi`, `starlette` and `uvicorn` in the core, and any adapter other than
      the API's own in `adapters/api/`.
- [x] API tests: no session, a changed cookie, another `Origin`, another `Host`, a customer that no longer exists, and an
      unexpected error that shows no detail.

Check: the tests of accounts, outage and theme pass on React, and an existing customer signs in and sees the same
"Member since".

## Step 4: Alerts

- [x] `GET /api/alerts`, the grid, the ranking and the selected ticker's criteria. The grid's drawing comes from
      `alerts_grid.js`, rewritten as a component.
- [x] Open leads to `/stock?symbol=…`.

Check: the alerts tests pass on React, including 41 tickers in one cell.

## Step 5: My tickers

- [x] The watchlist operations and those of each tab. Each tab asks for its data when it opens. A tab that fails says so
      without affecting the others, unless the database is down.
- [x] Sidebar lists, adding with its waiting message, and removing with its confirmation. Removing deletes the ticker's
      transactions: try it only on the in-memory data.
- [x] The selected ticker is in the address: `/stock?symbol=TEF.MC`. A symbol the customer doesn't follow shows the default
      ticker, as now.
- [x] Charts in `src/charts/`: price, technical, dividends and ratings, with the colours of `adapters/theme.py` copied to
      `src/theme.ts`.
- [x] News links only with `http` or `https`; any other is shown as text.
- [x] Tests: reload, back and a bookmark keep the ticker; a `javascript:` news link isn't a link; a name with HTML is shown
      as text, also in charts.

Check: the ticker tests pass on React. Measure the Technical tab with Max on the ticker with most history.

## Step 6: My portfolio, Value tab

- [x] `GET /api/portfolio`, the figures with their help texts, the map from `holdings_map.js`, the three views of the
      chart and the holdings table. Changing the map's colours or the view makes no request.

Check: the portfolio tests pass on React, including one holding, everything sold and a missing exchange rate.

## Step 7: Transactions and Dividends tabs

This step changes data that can't be downloaded again. Use only the in-memory data and `restore_check`.

- [x] Transactions: the form, the history and deleting. Record is disabled while it is being sent, so a double click
      doesn't record twice.
- [x] Dividends: figures, yearly chart, payments and projection. Cash or scrip is a visible control in each row, disabled
      with an explanation for those recorded as transactions.
- [x] API tests: a customer can't delete another's transaction or change their dividends, and each rejected transaction
      gives its code and stores nothing (except the ticker, [GAP-05](../../spec/known-gaps.md)).

Check: the transactions and dividends tests pass on React. No test is skipped there any more.

## Step 8: compare both UIs

- [x] Compare the figures on [real data](#comparing-figures). No differences in figures. It found that a statement without data
      failed in React; fixed. Streamlit's long tables can't be read whole from the page, so their rows further down were
      compared between the API's answers and the services.
- [x] Compare the screenshots of every page and tab with Streamlit's.
- [x] At 390 px wide and with the keyboard only, as in change 03.
- [x] Measure the times of change 03 and the service calls of change 01. None may be noticeably slower. On a copy of the
      real data, going back to a page already seen (React keeps its data in the browser):

      | Action | Streamlit | React |
      |---|---|---|
      | Open My portfolio | 1.00 s | 0.13 s |
      | Open My tickers | 1.01 s | 0.07 s |
      | Open Alerts | 1.30 s | 0.04 s |
      | Select an alert | 0.13 s | 0.05 s |
      | Change the map's colours | 0.04 s | 0.02 s |

      Working out the answers the first time takes 0.4 s for the portfolio, 0.4 s for its dividends, 0.5 s for the
      projection and 0.7 s for the alerts.

- [x] Security review of the branch, by hand because `/security-review` needs `origin/HEAD`, and a review against `docs/REVIEW.md`.
- [x] The owner uses React for their normal tasks and accepts it. **Step 9 doesn't start without this.**

## Step 9: remove Streamlit

- [x] Delete `streamlit_app.py`, `adapters/components/`, `adapters/theme.py`, `.streamlit/config.toml`, `static/` (its font
      and licence are already in `frontend/`), `StreamlitPage` and `--ui`.
- [x] `app.py` starts the API, now on 8501, and `make app` builds and starts it. Remove `api.py` and `make app-react`. The
      existing address in the Google client works again; the owner can delete the one with 8502.
- [x] The secrets move to `secrets.toml` in the project root, ignored by git, with its `.example`. The owner moves the
      file: it isn't in git.
- [x] `uv remove streamlit plotly`: no notebook uses them.
- [x] Set the status in the intent and `docs/STATUS.md`, with the times.

Check: from a clean clone, the documented setup leads to a working app. `grep -ri streamlit` finds it only in
`docs/changes/` and the mockups.

## Documentation

With the step that changes it:

- [x] Step 3: `system/architecture.md`: **ARC-01**, **ARC-02**, **ARC-04**, **ARC-07**, **ARC-08**, and new rules for the
      API, its errors and changes from other addresses. `accounts/sign-in-and-profile.md`: **ACC-03**, **ACC-06**,
      **ACC-07**, and a new rule for what the cookie holds. Remove GAP-12 in step 9, as Streamlit has it until then.
- [x] Step 5: **ARC-03**, and a new TKD rule for the ticker in the address.
- [x] Step 7: a new DIV rule for the cash or scrip control.
- [x] Steps 3 and 9: `system/configuration-and-operations.md` (**OPS-02**, settings, commands), `docs/TECH_STACK.md`,
      `README.md`, `CLAUDE.md` and the architecture diagrams.

While both UIs exist, a rule that differs between them says so.

## Comparing figures

Both UIs run at the same time over a copy of the real database, so the date and the data are the same:

1. `make db-backup`, and restore it into `restore_check` as in the
   [restore test of change 02](../02-db-backups/plan.md#restore-test).
2. Start both UIs with `DATABASE_URL` set to `restore_check` and the UI tests' stand-in for Google, which signs in the
   owner's customer by its subject. This needs no Google account and can't touch the real database.
3. A script reads both through `AppPage` and lists every difference: all figures, the holdings table, transactions,
   dividends and alerts, with 1M, 1Y and Max, and every tab of every followed ticker. Run it in parts, by page.
4. The result must be no differences, except the small fixes of the intent.
5. Delete `restore_check` and any file with real figures.

The stand-in accepts anyone, so it listens only on this machine and runs only during the comparison. The figures and the
customer's subject stay out of the repository.

## Undoing it

Until step 9, stop using port 8502: Streamlit has not changed for its users. To undo everything, revert the commits, the
last one first. After step 9, reverting that commit brings Streamlit back; move the secrets file back too. The database
schema doesn't change, and both UIs store the same data.
