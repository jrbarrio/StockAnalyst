# Architecture

A web app and a loader command, both over one Postgres database. Hexagonal: the core knows nothing about the web, Postgres,
Yahoo Finance, OpenRouter or the formats of files.

The web app is an HTTP API with a React client in the browser. One process serves both, and starts another for a
moment to open each Excel file that is imported ([IMP-04](../portfolio/export-and-import.md)). It works with four files at
once at most, exported or imported (IMP-28).

```
React client ─► HTTP API ─┐                                  ┌─ Postgres repositories ── Postgres
                          ├─► application services ─► ports ─┼─ yfinance provider ────── Yahoo Finance
              Loader CLI ─┘            │                     ├─ OpenRouter adapter ───── OpenRouter
                                       │                     └─ files ────────────────── CSV, Excel, PDF
                                       ▼
                                    domain
```

| Layer | Folder | Contents |
|---|---|---|
| Domain | `stockanalyst/domain/` | Models and calculations, no I/O |
| Application | `stockanalyst/application/` | Use cases and the ports they need |
| Adapters | `stockanalyst/adapters/` | HTTP API (`api/`), loader CLI, Postgres, yfinance, OpenRouter, files (`files/`) |
| Composition | `stockanalyst/bootstrap.py` | The only place that chooses the adapters |
| Client | `frontend/` | The React client of the API, in TypeScript. No calculations: only formats and draws |

- **ARC-01** Domain and application must not import adapters, `bootstrap`, FastAPI, Starlette, uvicorn, httpx2,
  psycopg, yfinance, python-calamine, XlsxWriter or fpdf2. pandas, NumPy and TA-Lib are allowed. The API must not import
  other adapters or `bootstrap`. `tests/test_architecture.py` enforces both.
- **ARC-02** The API talks only to the services, and the React client only to the API.

## Services

| Service | Responsibility |
|---|---|
| `TickerService` | Reads stored market data; never downloads |
| `CustomerService` | Sign-in, followed tickers, transactions, dividend choices, alerts |
| `PortfolioService` | Valuation, dividends earned, projection |
| `ExportService` | The portfolio as a file |
| `ImportService` | What a file would add to the portfolio, and adding it |
| `TickerLoader` | The only one that uses the market data provider |
| `CopilotService` | The next step of a conversation with the Copilot; the only one that uses the language model |

## Ports

| Port | Implementation |
|---|---|
| `MarketDataProvider` | `YFinanceProvider` |
| `TickerRepository` | `PostgresTickerRepository` |
| `CustomerRepository` | `PostgresCustomerRepository` |
| `ChatModel` | `OpenRouter` |
| `PortfolioFileWriter` | `CsvWriter`, `ExcelWriter`, `PdfWriter` |
| `PortfolioFileReader` | `FileReader` |

## Behaviour across features

- **ARC-03** The browser keeps ticker details for 15 minutes; any change the customer makes discards them, also one that
  fails, as something changed in another tab can be the reason, unless the page stops (ARC-04). It asks for the
  portfolio, transactions, followed tickers and alerts again each time their page opens. The server caches nothing, so
  reloading the page shows at once what the loader has stored.
- **ARC-04** If the database can't be reached, the page says so, with the reason, and suggests `make db-up`. If
  `DATABASE_URL` is malformed, the reason says so without quoting it, as it holds the password. The message takes about
  5 s to appear, the time a query waits for a connection, plus up to about 2 s to find out the reason if the server
  doesn't answer. The page stops there, instead of waiting again for each section. It has a button to try again.
  Without a network, a request fails at once, and is never kept to be sent when the network comes back.
  If it happens while signing in, the reason is only in the log.
- **ARC-05** Each repository call takes a connection from a pool shared by all repositories, committing on success and
  rolling back on error. Those that change a customer's transactions or dividend choices also lock that customer until
  they end, so they wait for each other ([TX-16](../portfolio/transactions.md), IMP-20).
- **ARC-06** Services take "today" from a clock that tests can replace. By default it is in UTC.
- **ARC-07** The core is tested with in-memory adapters (`tests/fakes.py`). The pages are tested in a real browser over
  those adapters (`tests/ui/`), and the API without one (`tests/test_api.py`). The client has
  tests of its own over a stand-in for the API (`frontend/src/**/*.test.ts`, `*.test.tsx`). The Postgres adapters have almost no
  automated tests. The yfinance one has tests of how it tells errors apart (`tests/test_yfinance_provider.py`), but
  hardly any of the data that it reads.
  In the UI tests a script stands in for the Copilot's language model, and `COPILOT_WITHOUT_KEY`, which only they read,
  starts the app as if there were no key.
- **ARC-08** Every page has the same dark theme, whatever the browser prefers; there is no light one. The
  colours of the page are in `frontend/src/styles.css`, and those of the charts in `theme.ts`. The app serves its own
  font, so showing a page requests no fonts from other sites.
- **ARC-09** A bar at the top of the main area, on every page, has the menu of languages (ACC-15), the Copilot button and the account menu (ACC-08), which is an icon; in
  My portfolio, also the Export menu (EXP-01); and, on a phone, the button that opens the sidebar. If the buttons of the bar have less than 500 px, the menus show
  the code of the language, `EN` or `ES`, instead of its name, and only the icon of Export, which pulses while a file is being prepared. If the
  page has stopped (ARC-04), Export goes with it. The sign-in page has only the menu of languages and the button to sign in, and the page shown when the session can't be read has no bar. If something chosen in the bar can't be done, a message below it says what and why, in view wherever the page is
  scrolled. It stays when going to another page, until it is closed or the same thing is tried again. An error that stops
  the page (ARC-04) is only on the page. On a phone the pages show one column with the sidebar closed, the [Copilot](../copilot/copilot.md) covers the screen, and only tables and the row of tabs scroll
  sideways. Everything that can be pressed also works with touch and with the keyboard.
- **ARC-17** The menus, those of the bar and Change type (TX-09), open with a press, Enter or Space, with the focus on their
  first option. Tab and the up and down arrows go through the options without choosing. Escape, their button or going elsewhere closes them.
  After Escape or choosing, the focus is on their button, also once what was chosen is done, unless the customer has gone on to read or scroll the page. A key held down doesn't choose. For half a second after choosing with
  a press, or closing a message of the bar, another press at the same place is ignored, so that a double click doesn't press what was beneath.
- **ARC-10** Text has a contrast of at least 4.5:1 with its background. The title of a chart is above it and its legend
  below, so that neither covers the other or the chart, whatever the width.

## API

- **ARC-11** Only the state of the session, the sign-in and the client's files are answered without a session. The API
  describes itself in `/api/openapi.json`, for those signed in; the client's types are generated from that description,
  and the tests fail if they are out of date.
- **ARC-12** An error is a status, a `code`, which decides what the page does, and the `reason` and `values` of its message (ARC-16): `not_signed_in` (401), `forbidden_origin`
  (403), `not_found`, `ticker_not_found`, `transaction_not_found` and `split_not_found` (404), `oversold`, `question_changed`, `transactions_changed`, `import_changed`,
  `customer_changed` and `exchange_rate_not_loaded` (409), `invalid_input`, `file_rejected` and `copilot_rejected`
  (422), `copilot_limit` (429), `copilot_unavailable` and `market_data_unavailable` (502), `copilot_not_configured`,
  `copilot_spent`, `files_busy`, `changes_busy` and `storage_unavailable` (503), and `internal` (500), whose details are only in the log.
- **ARC-16** The API sends no sentences: a `reason` of a closed list and its values, or the keys of a verdict or a signal, and
  the client writes them in the language of the page. One that the client doesn't know, as the page is older than the
  server, asks to reload it. `tests/test_reasons.py` has an example of every reason, which the client's tests write in both
  languages. The server writes only the files (EXP-19).
- **ARC-13** The API answers only at its own address (`APP_URL`), and accepts changes only from its own pages, as the
  browser says in `Origin`. Otherwise other sites, or other apps on this machine, could make changes for whoever is signed
  in. Its pages run no scripts from elsewhere and can't be shown inside other sites.
- **ARC-14** Browsers don't store the API's answers. They keep the client's files, except the page itself, whose names
  change with each version.
- **ARC-15** A file is sent as the body of the request, as it is. Reading stops at 5 MB, and the file isn't stored.
