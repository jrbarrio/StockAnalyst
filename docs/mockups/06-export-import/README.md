# File mockups

Three designs of each file for [change 06, export and import](../../changes/06-export-import/intent.md), to choose one CSV,
one Excel and one PDF. **Chosen on 2026-12-25: design C for the three.** They all hold the same data: the 14
transactions behind the sample portfolio of the [page mockups](../03-map-redesign/), and two dividends marked as cash or scrip.
The companies are invented.

## CSV

| | [A: one table](csv/a-one-table.csv) | [B: sections](csv/b-sections.csv) | [C: spreadsheet](csv/c-spreadsheet.csv) |
|---|---|---|---|
| Layout | One table; dividend choices are rows with their own type | Format version, then a table of transactions and another of dividends | As A, with the name and amount too |
| Numbers | `10.35`, columns split by `,` | As A | `10,35`, columns split by `;` |
| Types | `company_equity` | `company_equity` | `Company equity` |
| Good for | Other programs, spreadsheets in English | Telling the two kinds of data apart, changing the format later | Reading and editing in a spreadsheet in Spanish |
| Bad for | Spreadsheets in Spanish | Sorting, filtering and other programs, which expect one table | Spreadsheets in English, most programs |

Dates are `2021-02-15` in all three, which a spreadsheet reads the same in both languages.

**The language of the spreadsheet matters.** Opened in LibreOffice with the settings of the other language, a price of
two decimals stays as text, but one of three becomes another number without warning: `1727.325` in A and B turns into
1,727,325 in Spanish, and so does `1727,325` of C in English. If the file is then saved and imported, the price is 1,000
times too high. In C, the import can notice, because shares × price no longer gives the amount; in exchange, whoever
edits a price has to correct the amount too. Excel hasn't been tried.

**Chosen: C.** The import can still accept both ways of writing numbers.

## Excel

| | [A: one sheet](excel/a-one-sheet.xlsx) | [B: three sheets](excel/b-three-sheets.xlsx) | [C: overview](excel/c-overview.xlsx) |
|---|---|---|---|
| Layout | The table of CSV C | Transactions, Dividends and Holdings | As B, after an Overview with the main figures and two charts, and with the Value history that one of them draws |
| Amount | A value | A value | A formula, which follows when the shares or the price are edited |
| Good for | Sorting and editing everything in one place | Working with the data, without extras | Reading it as a report and editing it, in one file |
| Bad for | Seeing the holdings: it has none | Seeing how the portfolio is doing | It takes the most work, and has more sheets to go through |

In all three, dates and numbers are stored as such, so the language of the spreadsheet doesn't matter, and the type is
chosen from a list. Importing would read only Transactions and Dividends in B and C; the other sheets are calculated.
Opened and saved again in LibreOffice, the three keep the same data and their formulas work. Excel hasn't been tried.

The charts of C are the spreadsheet's own. It has bars instead of the map of the holdings, because LibreOffice may not
show Excel's own kind of map.

**Chosen: C**, which goes with the chosen PDF.

## PDF

| | [A: statement](pdf/a-statement.pdf) | [B: stock by stock](pdf/b-stock-by-stock.pdf) | [C: visual report](pdf/c-visual-report.pdf) |
|---|---|---|---|
| Layout | Summary, holdings, transactions by date | A block for each stock, with its figures and transactions, also those sold | A page with the map and the value over time, then the tables, in landscape |
| Good for | Printing, or giving to a tax adviser | Checking one stock against the broker | Seeing how the portfolio is doing |
| Bad for | Following one stock | Seeing one year's transactions together | Printing, and it takes the most work: the charts have to be drawn again for paper |
| Pages here | 1 | 2 | 2 |

**Chosen: C.**

The PDF is only for export: importing reads CSV and Excel.

### Previews of the PDF

A: statement

![A: statement](pdf/a-statement.png)

B: stock by stock

![B: stock by stock](pdf/b-stock-by-stock.png)

C: visual report

![C: visual report](pdf/c-visual-report.png)

### Previews of the Excel file

As LibreOffice shows them, with the font it uses when Calibri isn't installed.

A: one sheet

![A: one sheet](excel/a-one-sheet.png)

B: three sheets

![B: three sheets](excel/b-three-sheets.png)

C: overview (the Value history continues to December 2026)

![C: overview](excel/c-overview.png)
