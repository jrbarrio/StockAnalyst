# Export and import

My portfolio gives the portfolio as a file, from the bar at the top, and the transactions of such a file can be added to a
portfolio in its Transactions tab. Only the transactions and the dividends marked by the customer have to travel: the rest is calculated from
them.

## Export

- **EXP-01** In the three tabs of My portfolio, and on no other page, the bar at the top (ARC-09) has a menu, Export, with each format and
  what its file has, and says that the files have financial data and aren't protected. The file is called `stockanalyst-2026-12-25.csv`, with
  the date of the export (ARC-06). While it is being prepared, the button says so and can't be pressed. Going to another page
  doesn't stop it: the file is downloaded there, and on coming back meanwhile the button still says it. It is in the language that
  the page had when it was asked for. The [Copilot](../copilot/copilot.md) gives the same files (COP-22), also meanwhile.
- **EXP-02** The file has every [transaction](transactions.md) as it was recorded, also of the stocks sold: neither the
  shares of splits (SPL-01) nor the Scrip label of a purchase that was only recognized as such (TX-13).
- **EXP-03** It also has the dividends that the customer marked as [cash or shares](../dividends/dividends-received.md),
  if they have transactions of that stock. A dividend that wasn't marked isn't in it.
- **EXP-19** The files are in the language of the page, also those of the Copilot: the names of the sheets, columns and types,
  the texts and the dates in words. The file name, the layout and the format of the CSV are the same in both. The names in
  English and Spanish: Date, Fecha; Name, Nombre; Type, Tipo; Shares, Acciones; Price, Precio; Currency, Divisa; Amount,
  Importe; Ex-dividend date, Fecha ex-dividendo; Received as, Recibido en. Ticker is the same. The sheets that are imported
  are Transactions, Operaciones, and Dividends, Dividendos. The rules below give the names in English.
- **EXP-04** The customer's name and email aren't in the file, nor the tickers without transactions.
- **EXP-05** A stock without a known currency is exported in EUR (CUR-04).
- **EXP-06** Without transactions the menu has no formats, and says that there is nothing to export yet. If it isn't known
  whether there are, as the portfolio is being read or couldn't be valued, the formats are there and the server answers. If the
  transactions were deleted in another tab, exporting says so, and the page is read again. If the file
  can't be prepared or doesn't arrive whole, or the page notices meanwhile that the session has ended or another account has signed in, there is an
  error and nothing is saved. The message is that of the bar (ARC-09), which says which file it was, on whatever page.

## CSV

- **EXP-07** One row for each transaction and each dividend marked, by date, with the columns Date, Ticker, Name, Type,
  Shares, Price, Currency and Amount. The types are `Buy`, `Company equity`, `Scrip dividend`, `Sell`, `Dividend in cash`
  and `Dividend in shares`; the last two have only the date, the ticker and the name. In Spanish: `Compra`, `Plan de
  acciones`, `Scrip dividend`, `Venta`, `Dividendo en efectivo` and `Dividendo en acciones`. "Scrip dividend" isn't
  translated, so as not to be confused with the last one, which only marks a dividend.
- **EXP-08** It is made for spreadsheets set to Spanish: `;` between columns, a decimal comma and no thousands separator,
  in UTF-8 with its mark. Dates are `2021-02-15`.
- **EXP-09** A number has as many decimals as it needs, except that one of three gets a fourth: `1,7270`, because `1,727`
  could be 1727. The amount is rounded to 8 decimals, unless that made it 0.
- **EXP-10** A text that begins with `=`, `+`, `-`, `@`, a tab or a line break gets a `'` before it, so that a spreadsheet
  doesn't run it as a formula.
- **EXP-11** It can be exported without the exchange rates, as nothing in it is valued.

## Excel

- **EXP-12** An `.xlsx` with five sheets. Overview has the value, the total gain, the net invested and the dividends of
  [the portfolio](valuation-and-gains.md), with a chart of the holdings, at most the 12 largest, and one of the value over
  time. Holdings has the current ones and their total. Transactions and Dividends have what is needed to import it. Value
  history has the last day of each month, and in the latest one the valuation date.
- **EXP-13** Dates and numbers are stored as such, so the language of the spreadsheet doesn't matter. Amount is a formula,
  which follows when the shares or the price are edited. The type, and how a dividend was received, are chosen from a list.
- **EXP-14** Text is always written as text: a name such as `=1+1` isn't a formula.
- **EXP-15** Without an exchange rate that it needs, there is no Excel file, nor PDF: the message says how to load it (CUR-05).

## PDF

- **EXP-16** A report to read, on landscape A4 pages, which can't be imported and says so. The first page has the value, the
  total gain, the net invested, the dividends and their yield, the map of the holdings and the value over time, with a
  point a week. The next ones have the tables of holdings, transactions and marked dividends, whole.
- **EXP-20** Its figures are written as on the page in that language (LAN-03, LAN-04).
- **EXP-17** The map has the layout of [the page's](valuation-and-gains.md), with the gain of each holding as its colour,
  the strongest at 60%. A tile has only the lines that fit in it.
- **EXP-18** A letter that the font lacks loses its accent or stroke, or becomes `?`: it has those of Western Europe. A name
  too long is cut, and a figure too long is written smaller. The ticker is always there.

## Import

- **IMP-01** An import adds the transactions and marked dividends of a file. It never changes or deletes what is recorded.
- **IMP-02** A file is checked first, which records nothing, and shows what would be added, what is skipped and what is
  wrong. If any row is wrong, nothing can be imported.

### The file

- **IMP-03** It is known by its first bytes, not by its name. A PDF, an old Excel file (`.xls`) or one with a password, a
  damaged file and one without transactions are rejected, each with what to do.
- **IMP-04** Limits: 5 MB, 1,000 columns up to the last one with a title, 5,000 rows, transactions and marked dividends together, and 50 tickers whose data has to be
  downloaded. An Excel file can't have more than 20 MB once uncompressed, nor a sheet more than a million cells up to the
  last one, as a small file could otherwise take all the memory. Over them, the message says to delete the columns added, or to divide the file and
  import the oldest rows first. Excel files are opened in a process of their own, two at once at most, which is stopped
  if it needs more than 1 GB or 20 seconds.
- **IMP-28** The app works with four files at once at most, exported or imported, of all the customers, so that the pages
  still answer. Another one isn't exported, checked or recorded: the page says that the app is busy, and it can be tried
  again.
- **IMP-05** The columns are found by their names, in any order and without regard to upper case. Name isn't needed. If
  another one is missing or repeated, the file is rejected; those that aren't of the format are named and not used. Amount
  is only needed in a CSV.
- **IMP-31** The names of the columns, sheets and types can be those of any language, whatever that of the page, and also
  mixed, as rows can be added to an older file. The same column in two languages is repeated, and a file with both
  Transactions and Operaciones, or Dividends and Dividendos, is rejected. A message quotes a name as the file has it, and
  gives one that is missing in the language of the page.
- **IMP-06** A CSV can be in UTF-8 or Windows-1252, with `;`, `,` or tabs between columns. Empty rows are ignored.

- **IMP-25** Of an Excel file (`.xlsx`, also of the kind Strict Open XML), only the sheets Transactions and Dividends are read, in either language (IMP-31). Both are needed, although one can be
  empty. In Dividends, Received as is `Cash` or `Shares`, in Spanish `Efectivo` or `Acciones`. A row with nothing but its amount is empty.
- **IMP-26** A cell with an error, or with a formula that nobody has calculated, is wrong: an empty price would be taken as
  the close of the day. A cell of text is read as in a CSV, and a time beside a date is ignored.

### Numbers and dates

They are written as each spreadsheet does, and one that can be read in two ways is never guessed:

- **IMP-07** A number that can only be read in one way, such as `10,35`, `1.234,56` or `1727,325`, tells the decimal mark
  of the file. One such as `1,727` is read with that mark; if no number tells it, the row is wrong and the message says
  how to write it. If some numbers tell one mark and some the other, the file is rejected, naming a row of each.
- **IMP-08** Dates are `2021-02-15`, or have the year last, with 2 or 4 digits. One such as `25/02/2021` tells the order of
  the day and the month, as with the decimal mark. A date that is the same in both orders needs nothing else.
- **IMP-09** A number in scientific notation is wrong, as it has lost digits.
- **IMP-10** In a CSV, a row with a price needs its amount, which has to be shares × price as far as its decimals go. An
  amount of 0 is wrong unless the price is 0. This notices a price that a spreadsheet in another language has multiplied
  by 1,000, unless it has done the same to the amount.
- **IMP-27** A price 100 times or more above or below the close of its day is marked in the preview, which says to check
  it. It can be imported, as it may be right. One of 0 isn't marked.

### Checking each row

All the rows are checked, and each one tells its first problem:

- **IMP-11** The rules are those of the form: TX-02 to TX-04 and TX-14. The types are those of the export, without regard to
  upper case.
- **IMP-12** The currency has to be that of the ticker, exactly: `GBp` isn't `GBP`. `GBX` is another name for `GBp`. A
  ticker without a known currency counts as quoted in EUR.
- **IMP-13** An empty price is the close of that day (TX-04), and the page says so.
- **IMP-14** A transaction already recorded, with the same ticker, date, type, shares and price, is skipped. Equal ones are
  counted: with two in the file and one recorded, one is added. So importing a file twice adds nothing the second time.
  A row without a price is the recorded one with everything else equal, whatever its price: the close of a day can change
  when prices are loaded again.
- **IMP-29** One that equals a recorded transaction in all but its type is added, as both can be real, but the preview marks
  it with the type recorded and warns of it: the type may have been [changed](transactions.md) after exporting the file.
  They are counted as in IMP-14, among the recorded ones that aren't in the file.
- **IMP-30** One that the page would ask about once recorded, because it looks like the shares of a split
  ([SPL-09 and SPL-10](transactions.md#splits-that-dont-count)), is added too, but the preview marks it with the date of
  the split and warns that the page will ask. What the customer chooses about each split isn't in the files.
- **IMP-15** Sales are checked over what is recorded and what would be added, with the shares of splits, so the order of
  the rows doesn't matter. A ticker without enough shares gives one problem, with the date of the sale that lacks them,
  which can be one already recorded. It is checked once all the rows of the ticker are right.
- **IMP-16** A dividend already marked in the same way is skipped. If it is marked otherwise, what is recorded stays, and
  the page says so. One without a dividend on its date is added, with a warning that it changes nothing. Two opposite
  marks of the same dividend are wrong, and so is the mark of a ticker without transactions, in the file or recorded.

### Downloading what is missing

- **IMP-17** The tickers that aren't stored are downloaded one by one, with their exchange rates, before the rest of the
  file is checked. Their currency has to be known (LOAD-13). Nothing is followed yet. A missing exchange rate of a stored ticker is
  downloaded too.
- **IMP-18** The rows of a ticker that Yahoo doesn't know are wrong. If it can't be known now, trying again goes on with
  the tickers that are left. Without its exchange rate a ticker is imported, with a warning that the portfolio can't be
  valued until it is loaded (CUR-05). With wrong rows nothing is downloaded, so the rate isn't mentioned.

### Recording

- **IMP-19** The file is checked again when it is confirmed. If it would do something other than what the customer was
  shown, or the warnings of IMP-29 and IMP-30 would be others, nothing is recorded.
- **IMP-20** It is recorded whole or not at all, and the tickers of its new transactions become followed. Two confirmations
  at the same time wait for each other, and the second one finds that the portfolio has changed.

### On the page

- **IMP-21** Import, above the history, opens a panel to choose the file, also without transactions. The file is read once
  and checked at once; what is confirmed is what was read, even if the file changes meanwhile. It is kept while
  changing pages, and forgotten when the import ends or is cancelled, the page is reloaded or the customer changes.
- **IMP-22** While checking and downloading, the page says what it is doing, such as "Downloading 2 of 5: SAN.MC", and
  can be stopped, which goes back to the chosen file. Another file can be chosen at any moment before confirming. An
  answer that arrives late is ignored.
- **IMP-23** The preview has what is wrong, with the row numbers of the spreadsheet, or what will be added and what is
  skipped or kept. Lists of more than 20 show the first ones and a button for the rest. The button to confirm says what
  it does, such as "Add 14 transactions and 2 choices", and is there only if nothing is wrong and something is new.
- **IMP-24** While recording there is no way to stop. If the portfolio has changed since the preview, the new preview is
  shown, with a notice. If it isn't known whether the file was recorded, the page says so and offers to check it again:
  what was recorded appears as skipped.

Code: `application/exporting.py`, `application/importing.py`, `domain/portfolio_file.py`, `domain/file_reading.py`,
`domain/written_values.py`, `domain/importing.py`, `domain/treemap.py`, `adapters/files/`, `adapters/api/files.py`,
`frontend/src/pages/portfolio/` (`ExportMenu.tsx`, `ImportPanel.tsx`, `importing.ts`). Tests: `tests/test_export.py`, `tests/test_excel.py`, `tests/test_pdf.py`, `tests/test_treemap.py`,
`tests/test_import.py`, `tests/test_file_languages.py`,
`tests/test_written_values.py`, `tests/test_yfinance_provider.py`, `tests/test_api.py`,
`frontend/src/pages/portfolio/Export.test.tsx`, `frontend/src/pages/portfolio/Import.test.tsx`, `tests/ui/test_export_and_import.py`.
