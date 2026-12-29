"""The server says why with a reason and its values, and the client writes the sentence (frontend/src/texts). The client's
tests write each of these examples in every language, and compare the English one; to write them again:
uv run python -m tests.test_reasons"""

import json
from datetime import UTC, date, datetime
from typing import get_args

import pytest
from pydantic import TypeAdapter

from stockanalyst.adapters.api.schemas import Reason
from stockanalyst.adapters.api.settings import PROJECT
from stockanalyst.domain.errors import FileRejected, InvalidInput, RowReason, Unreadable, Values

CASES = PROJECT / 'frontend' / 'src' / 'texts' / 'reasons.cases.json'

DAY = date(2021, 2, 15)
OVERSOLD: Values = {'symbol': 'TEF.MC', 'date': DAY, 'sold': 1500.5, 'held': 6000.0}
SOLD = 'elling 1500.5 TEF.MC on 2021-02-15 but only 6000 held'
UNTIL: Values = {'until': datetime(2026, 12, 25, 0, 1, tzinfo=UTC)}
LIMIT = 'The Copilot has reached the limit of requests of its OpenRouter key.'
SPENT = 'The Copilot has no credit left, or has reached the spending limit of its OpenRouter key.'

EXAMPLES: list[tuple[str, Values, str]] = [
    ('unknown_type', {'written': 'gift'}, 'Unknown transaction type "gift".'),
    ('only_purchases_are_company_equity', {}, 'Only purchases can be company equity.'),
    ('scrip_is_received', {}, 'A scrip dividend is shares received, not a sale or a company equity purchase.'),
    ('shares_missing', {}, 'Enter how many shares (more than 0).'),
    ('date_in_the_future', {}, "The date can't be in the future."),
    ('date_too_early', {'date': date(2000, 1, 1)}, "The date can't be before 01 Jan 2000."),
    ('price_negative', {}, "The price can't be negative."),
    ('number_too_large', {'most': 1e12}, "Shares and prices can't be more than 1,000,000,000,000."),
    ('identity_incomplete', {}, 'Google gave no email.'),
    ('symbol_missing', {}, 'Empty ticker symbol.'),
    (
        'price_missing',
        {'symbol': 'TEF.MC', 'date': DAY},
        'There is no TEF.MC price on or before 2021-02-15; enter the price you paid.',
    ),
    (
        'price_missing_in_file',
        {'symbol': 'TEF.MC', 'date': DAY},
        'There is no TEF.MC price on or before 2021-02-15; write the price you paid.',
    ),
    ('split_always_counts', {}, 'A split that removes shares always counts.'),
    ('unknown_dividend_kind', {'written': 'gold'}, 'Unknown dividend type "gold".'),
    ('not_followed', {'symbol': 'TEF.MC'}, 'TEF.MC is not one of your tickers.'),
    ('nothing_to_export', {}, 'There are no transactions to export.'),
    (
        'wrong_currency',
        {'symbol': 'TEF.MC', 'currency': 'EUR', 'written': 'USD'},
        'TEF.MC is quoted in EUR, not in "USD".',
    ),
    (
        'digits_lost',
        {'written': '1,2E+05', 'column': 'Shares'},
        'Shares: "1,2E+05" has lost digits: write the whole number.',
    ),
    ('not_a_number', {'written': 'ten', 'column': 'Price'}, 'Price: "ten" is not a number.'),
    (
        'number_in_two_ways',
        {'written': '1,727', 'with_decimals': '1,7270', 'without_decimals': '1727', 'column': 'Price'},
        'Price: "1,727" can be read in two ways: write 1,7270 if it has decimals, or 1727 if it does not.',
    ),
    (
        'number_out_of_range',
        {'written': '1' * 30, 'column': 'Shares'},
        'Shares: "111111111111111111111111111111" is out of range.',
    ),
    ('not_a_date', {'written': 'soon'}, '"soon" is not a date such as 2021-02-15.'),
    (
        'date_in_two_ways',
        {'written': '03/02/2021', 'dates': [date(2021, 2, 3), date(2021, 3, 2)]},
        '"03/02/2021" can be read in two ways: write it as 2021-02-03 or 2021-03-02.',
    ),
    ('date_is_a_number', {'written': '45000.0'}, 'The date is the number 45000.0: give the cell the format of a date.'),
    ('date_missing', {}, 'The date is missing.'),
    ('type_missing', {}, 'The type is missing.'),
    (
        'not_a_type',
        {'written': 'Gift'},
        '"Gift" is not a type: use Buy, Company equity, Scrip dividend, Sell, Dividend in cash, Dividend in shares.',
    ),
    ('received_as_missing', {}, 'How the dividend was received is missing.'),
    ('not_received_as', {'written': 'Gold'}, '"Gold" is not how a dividend is received: use Cash or Shares.'),
    ('ticker_missing', {}, 'The ticker is missing.'),
    ('not_a_ticker', {'written': 'TEF MC'}, '"TEF MC" is not a ticker.'),
    ('currency_missing', {}, 'The currency is missing.'),
    ('amount_without_price', {}, 'There is an amount but no price.'),
    ('amount_missing', {}, 'The amount is missing: write shares × price.'),
    (
        'amount_wrong',
        {'amount': 138186.0, 'shares': 80.0, 'price': 1727325.0},
        "The amount 138186 isn't 80 shares × 1727325: correct the one that is wrong.",
    ),
    ('dividend_with_figures', {}, 'A dividend in cash or in shares has only a date and a ticker.'),
    ('without_transactions', {'symbol': 'TEF.MC'}, 'There are no transactions of TEF.MC, in the file or recorded.'),
    ('opposite_dividend', {'row': 3, 'sheet': None}, 'Row 3 says the opposite of this dividend.'),
    ('opposite_dividend', {'row': 3, 'sheet': 'Dividends'}, 'Row 3 of Dividends says the opposite of this dividend.'),
    (
        'file_too_large',
        {'most': 5},
        'The file is larger than 5 MB. Divide it into several files, and import the oldest rows first.',
    ),
    (
        'file_damaged',
        {},
        'The file is damaged or of another kind. Save it again as CSV or as Excel (.xlsx), and choose the new one.',
    ),
    ('file_without_rows', {}, 'The file has no transactions. Choose another one.'),
    (
        'file_with_too_many_columns',
        {'most': 1000, 'sheet': None},
        'The file has more than 1,000 columns. Delete those that you added, and try again.',
    ),
    (
        'file_with_too_many_rows',
        {'most': 5000},
        'The file has more than 5,000 transactions. Divide it into several files, and import the oldest rows first.',
    ),
    (
        'file_with_too_many_tickers',
        {'count': 51, 'most': 50},
        'The file has 51 tickers whose data has to be downloaded, and at most 50 can be at once. Divide it into several files, and import the oldest rows first.',
    ),
    (
        'excel_too_large',
        {},
        'The Excel file is too large inside. Divide it into several files, and import the oldest rows first.',
    ),
    (
        'excel_too_old',
        {},
        'This is an old Excel file (.xls), or has a password. Save it as .xlsx without a password, and choose the new one.',
    ),
    ('pdf_not_imported', {}, "A PDF can't be imported. Export the portfolio as CSV or Excel, and choose that file."),
    (
        'columns_missing',
        {'columns': ['date', 'ticker'], 'sheet': None},
        'The file lacks these columns: Date, Ticker. Only files with the columns of the export can be imported.',
    ),
    (
        'columns_missing',
        {'columns': ['type'], 'sheet': 'Transactions'},
        'The sheet Transactions lacks these columns: Type. Only files with the columns of the export can be imported.',
    ),
    (
        'columns_repeated',
        {'columns': ['Price'], 'sheet': None},
        'The file has more than one column called Price. Leave only one.',
    ),
    (
        'sheets_repeated',
        {'sheets': ['Transactions', 'Operaciones']},
        'The file has more than one sheet with the same data: Transactions, Operaciones. Leave only one.',
    ),
    (
        'sheet_missing',
        {'sheet': 'dividends'},
        'The file has no sheet called Dividends. Only Excel files with the sheets of the export can be imported: Transactions and Dividends, even if one is empty.',
    ),
    (
        'numbers_mixed',
        {'found': [{'text': '4,5', 'row': 2, 'sheet': None}, {'text': '4.5', 'row': 3, 'sheet': None}]},
        'The file mixes numbers with a decimal comma and with a point: "4,5" in row 2 and "4.5" in row 3. Write all of them in the same way.',
    ),
    (
        'dates_mixed',
        {
            'found': [
                {'text': '25/02/2021', 'row': 2, 'sheet': 'Dividends'},
                {'text': '02/25/2021', 'row': 3, 'sheet': 'Dividends'},
            ]
        },
        'The file mixes dates with the day first and with the month first: "25/02/2021" in row 2 of Dividends and "02/25/2021" in row 3 of Dividends. Write all of them in the same way.',
    ),
    ('not_signed_in', {}, 'Sign in to continue.'),
    (
        'customer_changed',
        {},
        'Another account has signed in to StockAnalyst in this browser. Nothing was done; reload the page to continue with that account.',
    ),
    ('wrong_address', {'detail': 'http://localhost:8501'}, 'Open the app at http://localhost:8501.'),
    ('foreign_request', {}, 'Changes are only accepted from the app itself.'),
    ('not_found', {}, 'There is nothing at this address.'),
    ('not_accepted', {'detail': 'Method Not Allowed'}, 'Method Not Allowed.'),
    ('wrong_fields', {'fields': ['price', 'shares']}, 'Check these values: price, shares.'),
    ('ticker_not_found', {'symbol': 'TEF.MC'}, 'No data found for "TEF.MC". Check the symbol on finance.yahoo.com.'),
    (
        'ticker_not_loaded',
        {'symbol': 'TEF.MC'},
        'TEF.MC has not been loaded into the database yet; run: uv run python update_db.py TEF.MC.',
    ),
    ('transaction_not_found', {}, 'This transaction is no longer recorded, so nothing was changed.'),
    (
        'transactions_changed',
        {'symbol': 'TEF.MC', 'count': 1},
        'Nothing was deleted: TEF.MC now has 1 recorded transaction. Check them and try again.',
    ),
    (
        'transactions_changed',
        {'symbol': 'TEF.MC', 'count': 2},
        'Nothing was deleted: TEF.MC now has 2 recorded transactions. Check them and try again.',
    ),
    ('split_not_found', {}, 'This split no longer applies to your shares, so nothing was changed.'),
    ('question_changed', {}, 'Your transactions have changed, so nothing was done.'),
    ('oversold', OVERSOLD, f'S{SOLD}.'),
    ('cannot_delete', OVERSOLD, f"Can't delete it: a later sale needs these shares (s{SOLD})."),
    ('cannot_change_type', OVERSOLD, f"Can't change the type: there wouldn't be enough shares (s{SOLD})."),
    (
        'cannot_choose_split',
        OVERSOLD,
        f"Can't change whether the split counts: there wouldn't be enough shares (s{SOLD}).",
    ),
    (
        'exchange_rate_not_loaded',
        {'symbol': 'USDEUR=X'},
        'Your portfolio can\'t be valued because the exchange rate USDEUR=X is missing. Load it with `make load TICKERS="USDEUR=X"` and reload the page.',
    ),
    ('import_changed', {}, 'Your portfolio has changed since the file was checked, so nothing was imported.'),
    ('files_busy', {}, 'The app is busy with other files, so nothing was done with yours. Try again in a moment.'),
    ('changes_busy', {}, 'Other changes of yours are still being made, so this one was not. Try again in a moment.'),
    (
        'yahoo_limit',
        {'symbol': 'TEF.MC'},
        'Yahoo Finance accepts no more requests for now, so TEF.MC could not be downloaded. Wait some minutes and try again.',
    ),
    (
        'yahoo_refused',
        {'symbol': 'TEF.MC'},
        'Yahoo Finance refused to give the data of TEF.MC. Try again; if it goes on, the app has to be updated: the details are in its log.',
    ),
    (
        'yahoo_no_answer',
        {'symbol': 'TEF.MC'},
        'Yahoo Finance gave no useful answer about TEF.MC. Try again in a moment.',
    ),
    (
        'yahoo_incomplete',
        {'symbol': 'TEF.MC'},
        'Yahoo Finance did not say in which currency TEF.MC is quoted, so nothing was stored. Try again in a moment.',
    ),
    (
        'copilot_not_configured',
        {},
        "The Copilot isn't configured: it needs a valid key of OpenRouter. Put it in `.env` as `OPENROUTER_API_KEY` and restart the app.",
    ),
    ('copilot_limit', {}, f'{LIMIT} Try again later.'),
    ('copilot_limit_until', UNTIL, f'{LIMIT} Try again after 00:01 UTC on 25 Dec 2026.'),
    ('copilot_spent', {}, f'{SPENT} Add credit or raise the limit in OpenRouter.'),
    ('copilot_spent_until', UNTIL, f'{SPENT} Try again after 00:01 UTC on 25 Dec 2026.'),
    (
        'copilot_too_long',
        {},
        'This is too long for the AI model or for the limits of its key. Ask for something simpler, or in parts.',
    ),
    (
        'copilot_too_expensive',
        {},
        'This costs more than the credit in OpenRouter allows for one request. Ask for something simpler, or in parts, or add credit in OpenRouter.',
    ),
    (
        'copilot_model',
        {},
        "The AI model can't be used. Check `OPENROUTER_MODEL` in `.env`: the model has to exist and support tools. Then restart the app.",
    ),
    (
        'copilot_not_allowed',
        {},
        "The OpenRouter key isn't allowed to do this: it lacks a permission, or one of its guardrails blocked the question. Check the key in OpenRouter, or ask in another way.",
    ),
    ('copilot_refused', {}, 'The AI model, or OpenRouter, refused this question. Ask it in another way.'),
    (
        'copilot_no_provider',
        {},
        'No provider can answer with the AI model now. Try again in a moment. If it goes on, check `OPENROUTER_MODEL` in `.env`: the model has to support tools.',
    ),
    ('copilot_unavailable', {}, 'The AI models are busy or gave no useful answer. Try again in a moment.'),
    (
        'storage_unavailable',
        {'detail': 'connection refused'},
        'Could not connect to the database. Start it with `make db-up`.\n\nconnection refused',
    ),
    ('internal', {}, 'Something went wrong. The details are in the log of the app.'),
]


def cases():
    write = TypeAdapter(Values)
    return [
        {'reason': reason, 'values': write.dump_python(values, mode='json'), 'text': text}
        for reason, values, text in EXAMPLES
    ]


def test_the_cases_of_the_client_are_these_examples():
    assert json.loads(CASES.read_text()) == cases()


def test_every_reason_has_an_example():
    assert {reason for reason, _, _ in EXAMPLES} == {*get_args(Reason), *get_args(RowReason)}


@pytest.mark.parametrize('kind', [InvalidInput, Unreadable, FileRejected])
def test_the_log_has_the_reason_and_its_values(kind):
    error = kind('not_a_number', written='ten', column='Price')
    assert str(error) == 'not_a_number written=ten column=Price'


if __name__ == '__main__':
    CASES.write_text('[\n' + ',\n'.join(f'  {json.dumps(case, ensure_ascii=False)}' for case in cases()) + '\n]\n')
