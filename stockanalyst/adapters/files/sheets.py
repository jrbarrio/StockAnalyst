"""The sheets of an Excel file that are imported. Apart from the other names, as the process that opens the file has a limit
of memory and loads nothing else (excel_tables.py)."""

SHEETS = TRANSACTIONS, DIVIDENDS = 'transactions', 'dividends'
ENGLISH_SHEETS = {TRANSACTIONS: 'Transactions', DIVIDENDS: 'Dividends'}
SPANISH_SHEETS = {TRANSACTIONS: 'Operaciones', DIVIDENDS: 'Dividendos'}
SHEET_KEYS = {name.casefold(): key for names in (ENGLISH_SHEETS, SPANISH_SHEETS) for key, name in names.items()}
