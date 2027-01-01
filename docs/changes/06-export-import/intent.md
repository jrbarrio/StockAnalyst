# 06 Export and import the portfolio: intent

Status: decided, 2026-12-25. See the [plan](plan.md).

## Problem

Customers type in their transactions by hand, and can't take them out again:

1. **They can't use their data elsewhere**, such as in a spreadsheet, or give it to a tax adviser.
2. **They have no copy of their own.** Backups (OPS-05) are the owner's, and cover the whole database.
3. **Recording is one transaction at a time.** Entering years of purchases, or moving to another account or
   installation, means filling in the form once for each.

Importing and exporting transactions is listed as not covered in the [known gaps](../../spec/known-gaps.md).

## Proposed outcome

The Transactions tab has two new actions:

- **Export** downloads the portfolio as a CSV, Excel or PDF file.
- **Import** reads a CSV or Excel file in the format of the export. It first shows what it would add, what it
  would skip and what is wrong, and records nothing until the customer confirms.

## What the file contains

Holdings, cost, gains and dividends are derived from the transactions, so the transactions are what has to travel.

| Data | CSV | Excel | PDF | Imported |
|---|---|---|---|---|
| Transactions: date, ticker, type, shares, price, currency | Yes | Yes | Yes | Yes |
| Dividends that the customer marked as cash or scrip | Yes | Yes | Yes | Yes |
| Name of each stock, and amount of each transaction | Yes | Yes | Amount | No, but a CSV file's amounts are checked |
| Holdings on the valuation date: shares, average cost, value, gain | No | Yes | Yes | No, they are calculated |
| Main figures, and value over time | No | Yes | Yes | No, they are calculated |

- **Types are exported as recorded.** The history also labels Scrip the purchases that were only recognized as such
  (TX-13). Exporting that label would turn them into recorded scrip dividends when imported.
- **Split shares are left out**, because they are derived (SPL-01) and would count twice.
- **Tickers already sold are included**, as their transactions are part of the gains. Those only in Observation, with no
  transactions, aren't.
- The customer's name and email aren't in the file.

## Goals

- **Nothing is lost on the way.** Exporting, and importing the file into an empty account of the same installation,
  gives the same transactions, choices and portfolio figures, from CSV and from Excel.
- **The same rules as the form** apply to each imported transaction (TX-02 to TX-06, TX-14). Sales are checked against
  the whole result, so the order of the rows doesn't matter.
- **All or nothing.** If any row is wrong, or saving fails, no transaction or choice is recorded and no ticker is
  followed. The customer sees every wrong row, with its number and the reason, not only the first.
- **Importing only adds.** It never changes or deletes what is recorded. If a dividend is already marked differently,
  the recorded choice stays and the preview says so.
- **Importing a file twice adds nothing the second time.** Transactions already recorded are skipped and listed. Two
  equal purchases on the same day can both be real, so equal ones are counted: with two in the file and one recorded,
  one is added.
- **The currency is checked.** A price in pounds for a ticker quoted in pence is rejected, not recorded 100 times
  too low.
- **Files edited in a spreadsheet still work**, also in one set to Spanish, which writes `;` between columns and
  `1.234,56`. A number or date that can be read in two ways is rejected, never guessed.
- **The amount is checked in a CSV file.** A spreadsheet in another language can turn `1727,325` into 1,727,325 without
  warning. If shares × price isn't the amount, the row is rejected.
- **Uploaded files aren't trusted or kept.** They have limits of size and rows, nothing in them is run, and text from
  them or from Yahoo can't become a formula in an exported file.

## Not included

- Files from brokers or other apps, or choosing which column is which.
- Importing PDFs, also those that the app exports. Import says so, and suggests CSV or Excel.
- Replacing the portfolio with the file, or undoing an import in one step.
- Editing transactions (TX-09), and recording fees or taxes (TX-07).
- Exporting market data, alerts or the list of tickers in Observation.
- Scheduled exports, sending files by email, or saving them to a cloud service.
- Importing or exporting through the Copilot.

## Effect on the specs

| Document | Change |
|---|---|
| `portfolio/` | A new document with the rules of the files, the export and the import |
| [Transactions](../../spec/portfolio/transactions.md) | The two actions, and import as another way of recording |
| [Followed tickers](../../spec/tickers/followed-tickers.md) | WAT-05: an import can also download tickers, several at once |
| [Architecture](../../spec/system/architecture.md) | The new operations, their errors, and the limits of an upload |
| [Known gaps](../../spec/known-gaps.md) | Remove importing and exporting from "Not covered" |

The database schema shouldn't need to change.

## Risks

| Risk | Mitigation |
|---|---|
| A wrong import mixes with good data, and undoing it means deleting rows one by one | Preview and confirmation, all or nothing, and equal transactions skipped |
| Today each transaction is saved separately, and its ticker is followed before the last checks ([GAP-05](../../spec/known-gaps.md)) | Check everything first, then save tickers, transactions and choices in one database transaction |
| Tickers that aren't stored have to be downloaded from Yahoo, which is slow and can fail halfway | Show progress, say which ticker failed and allow trying again. Data already downloaded can stay, as it is shared and follows nothing |
| The portfolio changes between the preview and the confirmation, for example in another tab | Check again when confirming, and show the new preview if the result differs |
| The answer to the confirmation is lost, and the customer doesn't know if it was recorded | Importing the same file again is safe, and shows what is already there |
| A crafted Excel file exhausts the server or attacks the library that reads it | Limits before and while reading, maintained libraries, and tests with harmful files |
| An exported file is private financial data outside the app | Say so beside the button |

## Success criteria

1. `npm run check` passes, with browser tests of the export, the preview and the import.
2. A portfolio with purchases, sales, company equity, recorded and recognized scrip, a split and a stock in pence gives
   the same figures after exporting it and importing it into an empty account, from CSV and from Excel.
3. Importing the same file again adds nothing.
4. A file with three wrong rows shows the three, and leaves transactions, choices and followed tickers as they were.
5. A CSV file saved by a spreadsheet set to Spanish imports with the right numbers and dates.
6. The owner's real portfolio, exported and imported into a separate test database, matches the original.

## Decisions

Made by the owner on 2026-12-25:

1. **Three formats**: CSV, Excel and PDF. Excel keeps numbers and dates as such, which avoids the problems of CSV in
   spreadsheets of another language, but adds a library.
2. **Design C for the CSV**: a table for spreadsheets in Spanish, with the name and the amount.
3. **Design C for Excel**: an overview with charts, then a sheet for each kind of data.
4. **Design C for the PDF**: a page with the map of the holdings and the value over time, then the tables.
5. **The PDF is only for export.** Reading its tables is unreliable: a misread figure would look like a real one.
6. **Importing only adds** to the portfolio. Replacing it would delete data that can't be downloaded again.
7. **The files include the cash or scrip choices.** Without them, the dividends and the cost can differ after importing.

The designs are in the [file mockups](../../mockups/06-export-import/README.md).

## For the plan to settle

- The exact columns of the chosen designs, and how a later version of the format is told apart.
- The libraries for Excel and PDF, and what each adds.
- The limits of size, rows and new tickers in one import.
- Whether an empty price takes the close of the day, as in the form (TX-04), and how the preview shows it.
- Where the two actions go in the Transactions tab, also on a phone.
