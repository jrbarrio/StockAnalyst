# 06 Export and import the portfolio: plan

Implements the [intent](intent.md). There are seven steps, each in its own commit. Export to CSV comes first, then
importing it, and Excel and PDF are added to what already works. Each step updates its specs first, and ends with
`npm run check` passing.

Status: agreed on 2026-12-25. All the steps are done and merged into `main`.

## Before starting

Checked on 2026-12-25 against the code, and with throwaway scripts outside the repository.

| Fact | Consequence |
|---|---|
| `python-calamine` (0.11.0, December 2026, no dependencies) reads the chosen Excel mockup with its dates, numbers and calculated amounts, and 5,000 rows in under 0.1 s. `openpyxl` has had no release since June 2024 | Read Excel with `python-calamine` |
| It refuses a sheet with a cell in the last row and column, doesn't expand XML entities, and refuses a file larger inside than it declares. It does open one that declares 46 MB, using 319 MB of memory | Add up the declared sizes before opening it, and refuse over 20 MB |
| `XlsxWriter` (3.3.7) writes `=1+1` as text with `write_string` | Write Excel with it, and names always with `write_string` |
| `fpdf2` (2.9.0) draws shapes and tables with the app's font and works on Python 3.14. A table of 5,000 rows takes 7 s and 168 pages. What it needs, Pillow and fontTools, is already installed | Write the PDF with it |
| It needs the font as TTF, and the app's is a variable WOFF2. Made static, Regular and Bold take 34 KB each | Add both files, with their license |
| The font has Western European letters only. `fpdf2` leaves out a letter such as `Ł` or `腾`, with just a warning in the log | Replace the letters it lacks, and test it |
| LibreOffice runs `=1+1` in a CSV name as a formula | Protect the text that begins like a formula |
| LibreOffice keeps `2021-02-15` as it is, but saves `1,7270` as `1.727`, and in English turns an amount of `5,181` into `5181`. A `;` between columns doesn't tell which decimal mark follows | Decide the decimal mark from all the numbers of the file, and check the amounts |
| yfinance gives an empty table for an unknown symbol, according to its code. Without a network it raises `ConnectionError`, and over the limit `YFRateLimitError`: the app answers both with "Something went wrong". Other failures can be hidden as an empty table, as if the symbol didn't exist | The provider has to tell "it doesn't exist" from "try again" |
| With `hide_exceptions` off, an unknown symbol raises `HTTPError` 404 | That is how to tell them apart |
| `PUT /api/dividends/…` accepts a choice for a date without a dividend | An import can't assume that every choice has its payment |

## Design

### Who does what

The server keeps nothing between requests. The browser holds the file, and sends it again to confirm:

```
choose a file ─► POST /api/imports/check ─► preview, with the tickers that are missing
                    ▲                            │
                    │     POST /api/imports/tickers, one by one: "Downloading 2 of 5: SAN.MC"
                    └────────────────────────────┘
Confirm ─► POST /api/imports?agreed=… ─► checks everything again ─► saves all of it, or nothing
```

`agreed` is a hash of the preview: what would be added, skipped and kept. If checking again gives another hash, nothing
is saved, and the page shows the new preview. The alternative, to keep the checked file on the server, would need
storage, an expiry and a rule for two tabs.

### Where things go

| Path | Contents |
|---|---|
| `domain/written_values.py` | Reading numbers and dates written as text, and deciding how a whole file writes them |
| `domain/portfolio_file.py` | The rows of a file, and what an import would do: add, skip, keep, or what is wrong. No I/O |
| `domain/treemap.py` | The layout of the map, for the PDF. The same as `treemap.ts`, checked with shared cases like `format.cases.json` |
| `application/ports.py` | `PortfolioFileReader` and `PortfolioFileWriter`; in `CustomerRepository`, `add_import` |
| `application/exporting.py`, `application/importing.py` | `ExportService` and `ImportService` |
| `adapters/files/` | `csv_file.py`, `excel_tables.py`, `excel_reader.py`, `excel_writer.py`, `pdf_writer.py`, and the two fonts |
| `adapters/api/files.py` | The operations |
| `frontend/src/pages/portfolio/` | `ExportButtons.tsx`, `ImportPanel.tsx` and `importing.ts` (its states) |

ARC-01 and `tests/test_architecture.py` also forbid the three libraries in the core.

### Operations

| Operation | Does |
|---|---|
| `GET /api/export/{format}` | `csv`, `xlsx` or `pdf`, as a download called `stockanalyst-2026-12-25.csv` |
| `POST /api/imports/check` | Receives the file as the body, and returns the preview |
| `POST /api/imports/tickers` | Downloads one ticker and its exchange rate, and follows nothing |
| `POST /api/imports?agreed=…` | Receives the same file, and records it |

- The file is the body as it is, without a form, so `python-multipart` isn't needed. It is read in parts, and reading stops
  at the limit. Its name isn't sent.
- The kind of file is known by its first bytes, not by its extension.
- The client downloads with `fetch`, not a link, so that `X-Customer` is sent and an error is shown on the page.

### Limits

| Limit | Value |
|---|---|
| Size of the file | 5 MB |
| Size of an Excel file once uncompressed | 20 MB |
| Rows, transactions and choices together | 5,000 |
| Tickers to download in one import | 50 |

Export has no limit. A portfolio of more than 5,000 rows has to be divided to import it, and the message says so.

### The files

The columns, in the order of the export. Reading finds them by name, in any order, without regard to upper case:

| File | Columns |
|---|---|
| CSV | Date, Ticker, Name, Type, Shares, Price, Currency, Amount |
| Excel, Transactions | The same. Amount is a formula |
| Excel, Dividends | Ex-dividend date, Ticker, Name, Received as (`Cash`, `Shares`) |
| Excel, Holdings, Value history, Overview | As in the mockup. Not read |

- **Types**: `Buy`, `Company equity`, `Scrip dividend` and `Sell`; in the CSV also `Dividend in cash` and
  `Dividend in shares`, which have only a date and a ticker.
- **Versions**: the names of the columns tell them apart, without a version number. A later version can add columns, but
  one whose meaning changes gets a new name. A missing column rejects the file, and the preview names those not used.
- **CSV**: UTF-8 with BOM, `;`, decimal comma, no thousands separator. Reading also accepts Windows-1252, which Spanish
  Excel writes, and `,` or tabs between columns.
- **Numbers of three decimals get a fourth**: `1,7270`, as `1,727` could be 1,727. Nothing else in the export is
  ambiguous.
- **Amounts** have up to 8 decimals.
- **Text that begins with `=`, `+`, `-`, `@`, a tab or a line break** gets a `'` before it in the CSV, which reading
  removes from the ticker.
- **Choices without transactions** of their ticker aren't exported, like the tickers in Observation.
- **Value history** has the last value of each month and that of the valuation date. The PDF draws one point a week.
- **PDF**: a letter that the font lacks loses its accent, or becomes `?`. The ticker is always beside the name.

### Reading numbers and dates

Everything written as text is read the same way, also in a text cell of Excel:

1. A number that can only be read one way says which decimal mark the file uses: `10,35`, `1.234,56`, `1727,325`.
2. If some numbers show one mark and others the other, the file is rejected.
3. A number such as `1,727` is read with the file's mark. If no number shows it, its row is wrong, and the message says
   to write `1,7270` or `1727`.
4. Dates are `2021-02-15`, or have the year last, with 2 or 4 digits. As with the numbers, one such as `25/02/2021` decides
   the order for the file. Without any, `03/02/2021` is wrong and `03/03/2021` is right.
5. Scientific notation (`1,2E+05`) is wrong, because digits have been lost.
6. In the CSV, a row with a price needs its amount, which must be shares × price rounded to the decimals it is written with.
   One that rounds to 0 is wrong, unless the price is 0.

### Checking an import

In this order. A row stops at its first problem, but all rows are checked:

1. **Each row**: the rules of the form (TX-02 to TX-04 and TX-14), with the same code. `CustomerService.record` and the
   import share a function taken out of `record`.
2. **The ticker**: stored, or in the list of those to download. The rows of one that Yahoo doesn't know are wrong.
3. **The currency** is that of the ticker, exactly: `GBp` isn't `GBP`, but `GBX` is the same as `GBp`. A ticker without a
   known currency counts as EUR (CUR-04), also when exporting.
4. **An empty price** takes the close of the day, as in the form (TX-04). The preview marks it "day's close".
5. **Already recorded**: equal ticker, date, type, shares and price, to 8 decimals. They are counted, as the intent says.
6. **Sales**, for each ticker whose rows are all right, over what is recorded plus what is new, with splits. A ticker that
   fails gives one problem, with the date of the sale that lacks shares, which can be one already recorded.
7. **Choices**: an equal one is skipped, and a different one keeps what is recorded and says so. One without a dividend on
   its date is added with a warning that it has no effect. Two opposite ones in the file, or one for a ticker without
   transactions, are wrong.

### Saving

`add_import(customer_id, expected, symbols, transactions, choices)` uses one connection, so it is one database
transaction. It locks the customer's row, compares the ids of their transactions and their choices with `expected`, and
then inserts. Two confirmations at the same time can't both add the same rows: the second gets `import_changed`.

A transaction deleted on another page in that same instant could still get past the check, as with the form today. This
change doesn't solve it.

### The page

- Above the history: **Export** with three buttons, CSV, Excel and PDF, and **Import**. On a phone they wrap below the
  title. Beside them: "The files have your financial data and aren't protected: keep them somewhere safe."
- Without transactions there is only Import.
- Import opens a panel in the same place, with the file, the limits and the formats accepted. After checking, it has:
  what is wrong, with row numbers; or what will be added, what is skipped and which choices are kept. Long lists show 20
  rows and a button for the rest.
- **Confirm says what it does**: "Add 14 transactions and 2 choices". It is there only if nothing is wrong and something
  is new.
- The file is read once, when it is chosen, and stays in memory while changing pages, until the import ends or is
  cancelled. Reloading or logging out loses it.

## What can go wrong

### With the file

All are `file_rejected` (422), without Try again: the same file would fail again. The customer chooses another.

| What happens | What the message says to do |
|---|---|
| Empty, or only the titles | Choose a file with transactions |
| Over 5 MB, over 20 MB uncompressed, or over 5,000 rows | Divide it |
| A PDF | Export as CSV or Excel |
| An `.xls`, or an Excel file with a password: both begin with the same bytes | Save it as `.xlsx` without a password |
| Another kind of file, a damaged Excel file or text that can't be read | Save it again as CSV or `.xlsx` |
| Columns or sheets missing | Names them |
| Both decimal marks, or both orders of dates | Names a row of each |
| More than 50 tickers to download | Divide it |

A library that raises anything else on a crafted file counts as a damaged one, and the reason goes to the log.

### Downloading a ticker

yfinance doesn't document its answers as a list. These come from its code and from the requests above; before writing the
adapter, read its current documentation and complete the list. The names go in `DOCUMENTED`, in one test.

| What happens | Code | What solves it |
|---|---|---|
| 404, `YFTzMissingError`, `YFPricesMissingError`, or an answer without prices | `ticker_not_found` | Correcting the ticker in the file. No Try again |
| 429 or `YFRateLimitError` | `market_data_unavailable` (502) | Waiting some minutes. Try again |
| No network, a timeout, 5xx, "Yahoo is down", an answer that isn't JSON | `market_data_unavailable` | Trying again in a moment. Try again |
| 401 or 403 | `market_data_unavailable` | Trying again; if it goes on, the owner updates yfinance. The log says so |
| Prices but no company data, so no currency | `market_data_unavailable`, and nothing is stored | Trying again. Taking EUR would reject the right currency |
| Prices, but not the exchange rate | None | It is imported. My portfolio says how to load the rate (CUR-05), and the preview warns |

Read on 2026-12-25: the pages of yfinance on `history`, configuration, logging and caching, and its changelog. They name no
exception except the one of the limit, and don't say what an unknown symbol, a timeout or an outage gives, nor that
failed answers are kept. What was found with yfinance 1.7.0:

| Request | Answer |
|---|---|
| `NOSUCHTICKER.MC`, `ZZZZQQ1`, `ZZZZQQ2`, `A B` | An empty table. Asking Yahoo directly for the first one: 404, `Not Found`, "No data found, symbol may be delisted" |
| The same with `hide_exceptions` off | `HTTPError` 404 for the first two, then `YFTzMissingError`: it depends on what was asked before |
| `TEF.MC` without a network | `ConnectionError` |
| `TEF.MC` | 6,928 prices, and `EUR` |

So `hide_exceptions` stays as it is, and after an empty table or an exception, which can be about a later request than the
one that failed, the provider asks Yahoo directly: only its 404 `Not Found`, or an answer without prices, means that the
symbol doesn't exist. yfinance keeps failed answers in memory, so they are discarded after each failure: otherwise Try
again would get the same one. 429, 401, 403 and 5xx weren't caused, and are tested with stand-in answers (`DOCUMENTED` in
`tests/test_yfinance_provider.py`).

Following a ticker and the form get the new code too, instead of "Something went wrong". Only an import insists on the
currency: following a ticker without one keeps working.

Try again goes on with the tickers that are left, not those already downloaded.

### Confirming, and in the meantime

| What happens | What the customer sees |
|---|---|
| The portfolio changed since the preview: here, in another tab or through the Copilot | `import_changed` (409): the new preview, with a notice. Nothing was saved |
| The answer doesn't arrive | The page stops, as for any outage. When it is back, the panel still has the file, says that it may have been recorded, and offers to check it again: what was recorded appears as skipped |
| The database fails while saving | The same. Nothing was saved |
| Another customer has signed in | `customer_changed`, as everywhere. The file is forgotten |
| Stop while checking or downloading | Back to the chosen file. An answer that arrives late is ignored |
| Stop while saving | There isn't one: it can't be undone halfway. The button is disabled |
| Another file is chosen meanwhile | It starts again, and the previous answers are ignored |
| The session has ended | The sign-in page, as everywhere |

### Exporting

| What happens | What the customer sees |
|---|---|
| An exchange rate is missing (CUR-05) | Excel and PDF give the usual message. CSV works, as it values nothing |
| There is nothing to export, because it was deleted in another tab | `invalid_input`, and the list is refreshed |
| The connection is lost halfway | An error, and no file is saved |
| Pressed twice | The buttons are disabled while one is being prepared |

## Step 1: export to CSV

- [x] `ExportService`, its port, `csv_file.py` and the operation. It exports what is recorded, not the labels of TX-13 nor
      the splits.
- [x] `client.ts` downloads files. The Export buttons, with only CSV for now.
- [x] Tests: each type; recognized scrip leaves as `Buy`; no split rows; a ticker sold; pence; numbers of three decimals;
      names with `;`, quotes and formulas; no name or email of the customer; nothing to export; no session.

Check: the sample portfolio gives the file of the mockup, except for the fourth decimal of `1727,3250`.

## Step 2: read and check

- [x] `written_values.py`, `portfolio_file.py`, the CSV reader, `ImportService.check` and its operation.
- [x] The rules of a transaction, taken out of `CustomerService.record`, with its tests unchanged.
- [x] `OversoldError` keeps its ticker and date.
- [x] Tests of every rule in "Reading numbers and dates" and "Checking an import", and of every row of "With the file".
      Among them: the CSV saved by a spreadsheet in Spanish and in English; three wrong rows; sales before their purchases;
      two equal purchases with one recorded; a new sale that leaves a recorded one without shares.
- [x] A test with random portfolios: exporting and reading gives the same transactions and choices.

Check: nothing is written, whatever the file.

## Step 3: download and save

- [x] Read yfinance's documentation, complete the table and make the provider tell its errors apart. One real request for
      each case that can be caused, with the result here.
- [x] `add_import` in Postgres and in the fake, and the two operations.
- [x] Tests: a failure in the middle leaves nothing; a preview that is out of date; the same confirmation twice; a ticker
      that fails follows nothing.
- [x] Try `add_import` against a real Postgres, in a separate container that is deleted afterwards, never in the owner's
      database: a failure halfway, and two confirmations at once.

Check: success criteria 3 and 4, through the API.

Result of `add_import` in a real Postgres 17, in a container deleted afterwards: nothing is left after a failure in a
transaction or in the choices; of 4 confirmations at once, one saved and three got `import_changed`; 5,000 rows take 0.3 s.

## Step 4: the import on the page

- [x] `importing.ts`, `ImportPanel.tsx`, and a client request that sends a file.
- [x] Client tests for each row of "Confirming, and in the meantime" and of "Downloading a ticker", pressing the button that
      each error offers and checking what is left on the page.
- [x] UI tests: export and import again; wrong rows; a ticker to download; a change by the form while the preview is
      open; 390 px wide; only with the keyboard. Look at the screenshots.

Check: a CSV goes out and comes back in the browser, with the same figures.

## Step 5: Excel

- [x] `excel_writer.py` and `excel_reader.py`, and the Excel button.
- [x] Tests: the round trip; text cells; formulas without a calculated value; error cells; reordered and missing columns and
      sheets; the harmful files of "Before starting", with their time and memory limited.
- [x] Open the file in LibreOffice, save it and import it. Compare it with the mockup.

Check: success criterion 2, for CSV and Excel.

Result with LibreOffice, set to Spanish and to English, on 2026-12-25: the file opened and saved again gives the same
import, and so does the mockup. Its sheets look like the mockup.

Found while testing `python-calamine` 0.11.0, and solved in `excel_reader.py` before it opens the file:

| Finding | Consequence |
|---|---|
| It gives a cell with an error, or a formula without its value, as an empty one | The sheet is also read apart, to tell them |
| It accepts sheets of up to 100 million cells. A small file with one in the last row and 50 columns took 1.8 GB | At most a million cells up to the last one |
| It copies a shared text into each cell. A file of 26 KB took 1.5 GB | The length of the texts, as many times as they are used, is at most 20 MB |
| Without enough memory it ends the whole process, without an exception | The limits have to be checked before |

## Step 6: PDF

- [x] The two fonts, `treemap.py` with its shared cases, and `pdf_writer.py`, in the light colours of the mockup.
- [x] Tests, reading it with `pypdf` (only for development): the figures are those of the page; long names; letters that the
      font lacks; one holding; none left, after selling everything; 5,000 rows.
- [x] Look at every page as an image, beside the mockup.

Check: the three formats have the same figures.

Result on 2026-12-25: every page was looked at as an image, beside the mockup, and so were those of 45 holdings, of amounts
of hundreds of thousands of millions, and of a portfolio bought today. 5,000 transactions take 1.1 s.

## Step 7: try it for real and finish

- [x] The owner exports their portfolio, and it is imported into a separate test database (criterion 6). The files stay
      out of the repository and are deleted afterwards.
- [x] The owner opens the CSV and the Excel file in the spreadsheet they use, set to Spanish, changes a row, saves and
      imports them (criterion 5). Microsoft Excel hasn't been tried so far.
- [x] A security review, and a review against `docs/REVIEW.md`, by an agent that didn't write the change.
- [x] `docs/IMPROVE.md`, and the status in `docs/STATUS.md`.

Check: the six success criteria.

The owner exported and imported their portfolio on 2026-12-25, and also opened the CSV and the Excel file, changed them and
imported them. They report that all of it works.

Result of the two reviews on 2026-12-25, by agents that didn't write the change. Fixed, each with a test:

- An Excel file of 6 KB could end the server: python-calamine read cells that the check before it didn't see. Excel files
  are now opened in a process of their own, with limits of memory and time (IMP-04). A cell reference of many letters, and
  a CSV title repeated 100,000 times, took minutes or hours.
- A price multiplied by 1,000 passed if the amount was too, as LibreOffice in English does with `3;1,727;5,181`. The preview
  marks prices far from the close of their day (IMP-27).
- A row without a price was added again once the close of its day had changed (IMP-14).
- Last rows of an Excel file with only uncalculated formulas disappeared without a warning (IMP-26).
- The missing exchange rate of a stored ticker was told as failed without asking for it (IMP-17).
- The file of a customer stayed for the next one if the session changed after an outage (IMP-21).
- The reason why nothing could be exported went away with the buttons (EXP-06).

Found by a later review, and fixed:

- A purchase could be deleted while an import saved its sale, confirmed with two connections to a real Postgres. Recording,
  deleting and removing a ticker now take the same lock as the import, and are checked again if something changed (TX-16).
- Excel files of the kind Strict Open XML were rejected as damaged (IMP-25). Tried with a converted file, not with one that
  Excel saved.
- 50 uploads of 23 KB at once made any page wait for 19 s. Now four files at once are accepted (IMP-28).
- That limit didn't cover exports: 50 PDF files of 5,000 transactions at once made any page wait for 50 s. They share it now.

Found while following `docs/IMPROVE.md`, and fixed: closing the file when the customer changed (IMP-21) left the Copilot's
conversation and the answers kept by the page. The page now asks to be reloaded instead (ACC-13).

Not fixed:

- A name such as `Foo,=1+1,bar` could be a formula in a CSV opened with commas between columns. It would have to come from
  Yahoo.
- Dates with the year first and two digits, and the number of tickers downloaded at once: GAP-14 and GAP-17 in
  [known gaps](../../spec/known-gaps.md).

## Documentation

With the step that changes it:

- [x] Steps 1 to 6: `portfolio/export-and-import.md`, new, with **EXP** and **IMP** rules, and its line in `spec.md`.
- [x] Step 1: `transactions.md`, the actions; `architecture.md`, the services, ports and **ARC-01**; `known-gaps.md`,
      exporting is covered.
- [x] Step 2: **ARC-12**, `file_rejected`; the limits of an upload.
- [x] Step 3: **ARC-12**, `import_changed` and `market_data_unavailable`; **WAT-05** and **WAT-06**;
      `market-data-loading.md`.
- [x] Step 4: `transactions.md`, importing as another way of recording; `known-gaps.md`, importing is covered.
- [x] Step 7: `README.md`, `CLAUDE.md`, `TECH_STACK.md` with the three libraries, and the diagrams.

## Decisions

Confirmed by the owner on 2026-12-25:

1. **Three new libraries**, plus `pypdf` for the tests: `python-calamine` and `XlsxWriter` for Excel, and `fpdf2` for the
   PDF. The licenses are MIT, BSD and LGPL.
2. **The limits**: 5 MB, 5,000 rows and 50 new tickers.
3. **The amount is required in a CSV row with a price.** Someone who writes a file by hand has to calculate it. Making it
   optional is easier, but lets through a price 1,000 times too high.
4. **An empty price takes the close of the day**, marked in the preview, instead of being an error.
5. **Export and Import go above the history**, below the form.

## Undoing it

Revert the commits, the last one first. The database schema doesn't change, and what was imported are ordinary
transactions and choices.
