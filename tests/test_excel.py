"""docs/spec/portfolio/export-and-import.md: the Excel file, written, read, and saved by others."""

import io
import subprocess
import sys
import zipfile
from datetime import date, datetime

import pytest
import xlsxwriter
from python_calamine import CalamineWorkbook

from stockanalyst.adapters.files import excel_tables
from stockanalyst.adapters.files.reader import FileReader
from stockanalyst.domain.errors import ExchangeRateNotLoaded, FileRejected
from stockanalyst.domain.portfolio import BUY, SELL
from tests.portfolios import ANA, LUIS, in_memory_services, record_sample_portfolio, stock, store_sample_stocks

DAY = date(2025, 3, 3)
TRANSACTION_TITLES = ['Date', 'Ticker', 'Name', 'Type', 'Shares', 'Price', 'Currency', 'Amount']
DIVIDEND_TITLES = ['Ex-dividend date', 'Ticker', 'Name', 'Received as']
PURCHASE = [DAY, 'TEF.MC', '', 'Buy', 10, 4.5, 'EUR', 45]


@pytest.fixture
def services():
    services = in_memory_services()
    store_sample_stocks(services)
    services.tickers.repository.save(stock('TEF.MC'))
    return services


@pytest.fixture
def ana(services):
    return services.customers.sign_in(ANA)


@pytest.fixture
def check(services, ana):
    return lambda content: services.importing.check(ana, content).plan


def exported(services, customer):
    content = services.exporting.export(customer, 'xlsx').content
    with CalamineWorkbook.from_filelike(io.BytesIO(content)) as book:
        return {name: book.get_sheet_by_name(name).to_python(skip_empty_area=False) for name in book.sheet_names}


def workbook(transactions=(), dividends=(), titles=TRANSACTION_TITLES, **sheets):
    """An Excel file with these rows, written as someone would by hand."""
    content = io.BytesIO()
    with xlsxwriter.Workbook(content, {'in_memory': True, 'default_date_format': 'dd/mm/yyyy'}) as book:
        contents = {'Transactions': [titles, *transactions], 'Dividends': [DIVIDEND_TITLES, *dividends], **sheets}
        for name, rows in contents.items():
            if rows is None:
                continue
            sheet = book.add_worksheet(name)
            for number, row in enumerate(rows):
                sheet.write_row(number, 0, row)
    return content.getvalue()


def changed(content, path, change):
    """The same file with one of the files inside it changed."""
    result = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(content)) as old, zipfile.ZipFile(result, 'w', zipfile.ZIP_DEFLATED) as new:
        for name in old.namelist():
            new.writestr(name, change(old.read(name)) if name == path else old.read(name))
    return result.getvalue()


SHEET = 'xl/worksheets/sheet1.xml'
TEXTS = 'xl/sharedStrings.xml'


def problems(plan):
    return [(str(problem.place), problem.message) for problem in plan.problems]


# --- Writing ---------------------------------------------------------------------


def test_the_figures_are_those_of_the_page(services, ana):
    record_sample_portfolio(services, ana)
    history = services.portfolio.history(ana, 'max')
    sheets = exported(services, ana)
    assert list(sheets) == ['Overview', 'Holdings', 'Transactions', 'Dividends', 'Value history']
    overview = [value for row in sheets['Overview'] for value in row if value != '']
    assert overview[:4] == ['My portfolio on 23 Dec 2026', 'Total gain', 'Net invested', 'Dividends collected']
    figures = [history.current_value, history.total_gain, history.net_invested, history.total_dividends]
    assert overview[4:8] == pytest.approx(figures)
    assert overview[8:10] == [pytest.approx(history.total_return), 'since 15 Feb 2021']

    title, *rows, total = sheets['Holdings']
    assert title[6:8] == ['Cost (EUR)', 'Value (EUR)']
    assert [row[0] for row in rows] == [held.symbol for held in history.holdings]
    assert [row[7] for row in rows] == pytest.approx([held.base_value for held in history.holdings])
    assert (total[0], total[7]) == ('Total', pytest.approx(history.current_value))

    months = sheets['Value history'][1:]
    assert months[0][0] == date(2021, 2, 26) and months[-1][0] == date(2026, 12, 23)
    assert len(months) == 71
    assert months[-1][1:] == pytest.approx([history.current_value, history.net_invested])


def test_the_tables_to_import(services, ana):
    record_sample_portfolio(services, ana)
    sheets = exported(services, ana)
    assert sheets['Transactions'][0] == TRANSACTION_TITLES
    assert sheets['Transactions'][14] == [
        date(2026, 6, 8),
        'HBFN.L',
        'Harbour & Finch PLC',
        'Buy',
        80,
        1727.325,
        'GBp',
        138186,  # a formula, with its value
    ]
    assert sheets['Dividends'] == [
        DIVIDEND_TITLES,
        [date(2023, 6, 9), 'TRMT.MC', 'Tramontana Infraestructuras, S.A.', 'Cash'],
        [date(2025, 7, 14), 'NORT.MC', 'Nortia Energía, S.A.', 'Shares'],
    ]


def test_names_are_never_formulas(services, ana):
    services.tickers.repository.save(stock('EVIL.MC', name='=1+1'))
    services.customers.record(ana, 'EVIL.MC', BUY, 1, DAY, 1)
    content = services.exporting.export(ana, 'xlsx').content
    assert exported(services, ana)['Holdings'][1][1] == '=1+1'
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        everything = b''.join(archive.read(name) for name in archive.namelist())
    assert b'<f>1+1' not in everything
    assert b'ana@example.com' not in everything and b'Ana Example' not in everything


def test_after_selling_everything(services, ana, check):
    services.customers.record(ana, 'TEF.MC', BUY, 10, DAY, 4.5)
    services.customers.record(ana, 'TEF.MC', SELL, 10, date(2025, 5, 5), 5)
    sheets = exported(services, ana)
    assert [row[0] for row in sheets['Holdings']] == ['Ticker', '', 'Total']
    assert len(sheets['Transactions']) == 3
    assert len(check(services.exporting.export(ana, 'xlsx').content).skipped) == 2


def test_bought_today(services, ana):
    """There may be no value yet for today."""
    services.customers.record(ana, 'TEF.MC', BUY, 10, date(2026, 12, 25), 4.5)
    assert exported(services, ana)['Transactions'][1][0] == date(2026, 12, 25)


def test_more_holdings_than_bars(services, ana):
    for number in range(15):
        services.tickers.repository.save(stock(f'S{number}.MC'))
        services.customers.record(ana, f'S{number}.MC', BUY, number + 1, DAY, 1)
    assert len(exported(services, ana)['Holdings']) == 17


def test_a_missing_exchange_rate_stops_the_export(services, ana):
    services.tickers.repository.save(stock('SWISS.SW', currency='CHF'))
    services.customers.record(ana, 'SWISS.SW', BUY, 1, DAY, 1)
    with pytest.raises(ExchangeRateNotLoaded):
        services.exporting.export(ana, 'xlsx')


# --- Reading ---------------------------------------------------------------------


def test_both_sheets_are_read(check):
    plan = check(
        workbook([PURCHASE], [[date(2025, 6, 2), 'TEF.MC', '', 'cash'], ['2024-06-03', 'TEF.MC', '', 'Shares']])
    )
    assert plan.ready
    [new] = plan.added
    assert (new.transaction.trade_date, new.transaction.shares, new.transaction.price) == (DAY, 10, 4.5)
    assert [(c.written.kind, str(c.written.place)) for c in plan.choices_added] == [
        ('cash', 'row 2 of Dividends'),
        ('scrip', 'row 3 of Dividends'),
    ]


def test_cells_of_text_are_read_like_a_csv(check):
    plan = check(
        workbook([['25/02/2025', 'tef.mc', '', 'buy', '1.600', '10,35', 'EUR'], [*PURCHASE[:5], '1,727', 'EUR']])
    )
    assert [(n.transaction.shares, n.transaction.price) for n in plan.added] == [(1600, 10.35), (10, 1.727)]


def test_columns_and_sheets_in_another_order(services, ana):
    titles = ['currency', 'Notes', 'Price', 'Shares', 'TYPE', 'Ticker', 'Date']
    row = ['EUR', 'mine', 4.5, 10, 'Buy', 'TEF.MC', DAY]
    content = workbook(**{'Transactions': None, 'My notes': [['x']], ' transactions': [[], titles, [], row]})
    preview = services.importing.check(ana, content)
    assert [(n.written.place.row, n.transaction.price) for n in preview.plan.added] == [(4, 4.5)]
    assert preview.unused_columns == ['Notes']


def strict(content):
    """As Excel saves the kind of file that it calls Strict Open XML."""
    names = {
        b'"http://schemas.openxmlformats.org/officeDocument/2006/relationships"': b'"http://purl.oclc.org/ooxml/officeDocument/relationships"',
        b'http://schemas.openxmlformats.org/spreadsheetml/2006/main': b'http://purl.oclc.org/ooxml/spreadsheetml/main',
    }
    for path in ('xl/workbook.xml', SHEET, TEXTS):
        for usual, other in names.items():
            content = changed(content, path, lambda xml, usual=usual, other=other: xml.replace(usual, other))
    return content


def test_strict_files_are_read(check):
    [new] = check(strict(workbook([PURCHASE]))).added
    assert (new.transaction.symbol, new.transaction.shares, new.transaction.price) == ('TEF.MC', 10, 4.5)


def test_rows_left_empty_are_ignored(check):
    assert len(check(workbook([PURCHASE, [''] * 7 + [0], [None], PURCHASE])).added) == 2


@pytest.mark.parametrize(
    'row, message',
    [
        ([45000, *PURCHASE[1:]], 'the date is the number 45000.0: give the cell the format of a date'),
        ([DAY, 'TEF.MC', '', 'Buy', DAY, 4.5, 'EUR'], 'Shares: "2025-03-03" is not a number'),
        ([DAY, 'TEF.MC', '', 'Buy', 10, True, 'EUR'], 'Price: "TRUE" is not a number'),
        (
            [DAY, 'TEF.MC', '', 'Buy', 10, '=1/0', 'EUR'],
            'Price: "an error, or a formula without a value" is not a number',
        ),
        ([DAY, 'TEF.MC', '', 'Buy', 10, 4.5, ''], 'the currency is missing'),
    ],
)
def test_cells_that_are_wrong(check, row, message):
    content = changed(workbook([row]), SHEET, lambda xml: xml.replace(b'</f><v>0</v>', b'</f>'))
    assert problems(check(content)) == [('row 2 of Transactions', message)]


def test_an_error_is_not_an_empty_price(check):
    """Which would be taken as the close of the day."""

    def as_error(xml):
        return xml.replace(b'<c r="F2"><v>4.5</v></c>', b'<c r="F2" t="e"><f>1/0</f><v>#DIV/0!</v></c>')

    [(_, message)] = problems(check(changed(workbook([PURCHASE]), SHEET, as_error)))
    assert message == 'Price: "an error, or a formula without a value" is not a number'
    assert check(workbook([[*PURCHASE[:5], '', 'EUR']])).added[0].at_close


def test_a_last_row_without_values_is_not_left_out(check):
    formulas = [f'={value}' for value in range(1, 9)]
    content = workbook([PURCHASE, formulas])
    uncalculated = changed(content, SHEET, lambda xml: xml.replace(b'</f><v>0</v>', b'</f>'))
    [(place, _)] = problems(check(uncalculated))
    assert place == 'row 3 of Transactions'


@pytest.mark.parametrize(
    'received, message', [('', 'how the dividend was received is missing'), ('Gold', 'use Cash or Shares')]
)
def test_dividends_that_are_wrong(check, received, message):
    [(place, reason)] = problems(check(workbook([PURCHASE], [[DAY, 'TEF.MC', '', received]])))
    assert place == 'row 2 of Dividends' and message in reason


def test_a_time_beside_the_date_is_ignored(check):
    assert check(workbook([[datetime(2025, 3, 3, 13, 30), *PURCHASE[1:]]])).added[0].transaction.trade_date == DAY


# --- Files that are rejected -----------------------------------------------------


def with_entry(name, content=b'x'):
    result = io.BytesIO(workbook([PURCHASE]))
    with zipfile.ZipFile(result, 'a', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(name, content)
    return result.getvalue()


def zip_of(**files):
    result = io.BytesIO()
    with zipfile.ZipFile(result, 'w') as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return result.getvalue()


def far_cell(reference):
    cell = (
        f'<row r="{reference.lstrip("ABCDEFGHIJKLMNOPQRSTUVWXYZ")}"><c r="{reference}"><v>1</v></c></row></sheetData>'
    )
    return changed(workbook([PURCHASE]), SHEET, lambda xml: xml.replace(b'</sheetData>', cell.encode()))


def cell_with(attributes):
    cell = f'<row r="3"><c {attributes} xmlns:z="z"><v>1</v></c></row></sheetData>'
    return changed(workbook([PURCHASE]), SHEET, lambda xml: xml.replace(b'</sheetData>', cell.encode()))


def sheet_hidden_from_the_scan():
    """It reads the usual sheet, and python-calamine another one, with a cell so far that it takes 3 GB."""
    with zipfile.ZipFile(io.BytesIO(far_cell('CP1048576'))) as archive:
        far = archive.read(SHEET)
    path = b'../xl/worksheets/sheet1.xml'
    content = with_entry(f'xl/{path.decode()}', far)
    return changed(content, 'xl/_rels/workbook.xml.rels', lambda xml: xml.replace(b'worksheets/sheet1.xml', path))


ENTITIES = b'<!DOCTYPE x [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;">]>'
HARMFUL = {
    'sheets missing': (workbook(Transactions=None), 'no sheet called Transactions'),
    'dividends missing': (workbook([PURCHASE], Dividends=None), 'no sheet called Dividends'),
    'columns missing': (
        workbook([PURCHASE], titles=['Date', 'Ticker']),
        'The sheet Transactions lacks these columns: Type',
    ),
    'nothing': (workbook(), 'has no transactions'),
    'empty sheets': (workbook(Transactions=[], Dividends=[]), 'The sheet Transactions lacks these columns'),
    'too many rows': (workbook([['x']] * 4000, [['x']] * 1001), 'more than 5,000 transactions'),
    'cut off': (workbook([PURCHASE])[:3000], 'damaged or of another kind'),
    'another zip': (zip_of(a='b'), 'damaged or of another kind'),
    'no contents': (b'PK\x03\x04', 'damaged or of another kind'),
    'large inside': (with_entry('xl/media/a.png', bytes(21 * 1024 * 1024)), 'too large inside'),
    'the same entry twice': (with_entry('XL/workbook.xml'), 'damaged or of another kind'),
    'the last cell': (far_cell('XFD1048576'), 'too large inside'),
    'a far cell': (far_cell('AX1048576'), 'too large inside'),
    'a long text in many cells': (
        changed(workbook([['x']] * 4000), TEXTS, lambda xml: xml.replace(b'<t>x<', b'<t>' + b'x' * 200_000 + b'<')),
        'too large inside',
    ),
    'a far cell with another reference': (cell_with('r="CP1048576" z:r="A3"'), 'too large inside'),
    'a sheet hidden from the scan': (sheet_hidden_from_the_scan(), 'too large inside'),
    'a reference of many letters': (cell_with(f'r="{"A" * 1_000_000}3"'), 'damaged or of another kind'),
    'two sheets with a name': (
        changed(
            workbook([PURCHASE], Other=[]), 'xl/workbook.xml', lambda xml: xml.replace(b'"Other"', b'"Transactions"')
        ),
        'damaged or of another kind',
    ),
    'entities': (
        changed(workbook([PURCHASE]), TEXTS, lambda xml: xml.replace(b'<sst', ENTITIES + b'<sst', 1)),
        'damaged or of another kind',
    ),
    'not XML': (changed(workbook([PURCHASE]), SHEET, lambda xml: xml[:500]), 'damaged or of another kind'),
}


@pytest.mark.parametrize('content, reason', HARMFUL.values(), ids=HARMFUL.keys())
def test_files_that_are_rejected(check, content, reason):
    with pytest.raises(FileRejected, match=reason):
        check(content)


def test_a_file_that_takes_too_long_is_stopped(check, monkeypatch):
    monkeypatch.setattr(excel_tables, 'MOST_SECONDS', 0.01)
    with pytest.raises(FileRejected, match='too large inside'):
        check(workbook([PURCHASE]))


READ_IN_LITTLE_MEMORY = """
import resource, sys
from stockanalyst.adapters.files.reader import FileReader
from stockanalyst.domain.errors import FileRejected
used = int(open('/proc/self/statm').read().split()[0]) * resource.getpagesize()
resource.setrlimit(resource.RLIMIT_AS, (used + 300 * 2**20,) * 2)
for path in sys.argv[1:]:
    try:
        FileReader().read(open(path, 'rb').read())
    except FileRejected as error:
        assert error.__context__ is None or not isinstance(error.__context__, MemoryError)
"""


@pytest.mark.skipif(sys.platform != 'linux', reason='the memory is measured as Linux does')
def test_harmful_files_take_little_time_and_memory(tmp_path):
    paths = [tmp_path / f'{number}.xlsx' for number in range(len(HARMFUL))]
    for path, (content, _) in zip(paths, HARMFUL.values(), strict=True):
        path.write_bytes(content)
    subprocess.run([sys.executable, '-c', READ_IN_LITTLE_MEMORY, *paths], check=True, timeout=20)


def test_a_file_at_the_limit_is_read(check):
    rows = [[DAY, 'TEF.MC', '', 'Buy', number + 1, 2, 'EUR'] for number in range(5000)]
    assert len(FileReader().read(workbook(rows)).rows) == 5000


def test_an_imported_file_has_the_same_figures(services, ana):
    record_sample_portfolio(services, ana)
    luis = services.customers.sign_in(LUIS)
    content = services.exporting.export(ana, 'xlsx').content
    services.importing.record(luis, content, services.importing.check(luis, content).plan.fingerprint)
    assert exported(services, luis) == exported(services, ana)
    assert not services.importing.check(luis, content).plan.ready
    assert not services.importing.check(ana, services.exporting.export(luis, 'csv').content).plan.ready
