"""docs/spec/portfolio/export-and-import.md: the files in each language, and importing them whatever the language."""

import csv
import io
from datetime import date
from pathlib import Path

import pytest
import xlsxwriter
from pypdf import PdfReader
from python_calamine import CalamineWorkbook

from stockanalyst.adapters.api.settings import PROJECT
from stockanalyst.adapters.files.names import EX_DATE, NAMES
from stockanalyst.adapters.files.pdf_writer import axis_ticks, day_labels, short
from stockanalyst.domain.errors import FileRejected
from stockanalyst.domain.file_reading import NAME, RECEIVED_AS
from stockanalyst.domain.portfolio_file import RowType
from tests.portfolios import (
    ANA,
    LUIS,
    TRANSACTIONS,
    in_memory_services,
    record_sample_portfolio,
    stock,
    store_sample_stocks,
)

MOCKUP = PROJECT / 'docs' / 'mockups' / '06-export-import' / 'csv' / 'c-spreadsheet.csv'
BEFORE = Path(__file__).parent / 'exported_before_languages'
SPANISH_TITLES = 'Fecha;Ticker;Nombre;Tipo;Acciones;Precio;Divisa;Importe'
FILES = ['csv', 'xlsx']


@pytest.fixture
def services():
    services = in_memory_services()
    store_sample_stocks(services)
    services.tickers.repository.save(stock('TEF.MC', dividends={'2025-06-02': 0.5}))
    return services


@pytest.fixture
def ana(services):
    ana = services.customers.sign_in(ANA)
    record_sample_portfolio(services, ana)
    return ana


@pytest.fixture
def check(services):
    """What importing this content would do for a customer without anything."""
    luis = services.customers.sign_in(LUIS)
    return lambda content: services.importing.check(luis, content)


def sheets(content):
    with CalamineWorkbook.from_filelike(io.BytesIO(content)) as book:
        return {name: book.get_sheet_by_name(name).to_python() for name in book.sheet_names}


def workbook(**contents):
    content = io.BytesIO()
    with xlsxwriter.Workbook(content, {'default_date_format': 'dd/mm/yyyy'}) as book:
        for name, rows in contents.items():
            sheet = book.add_worksheet(name)
            for number, row in enumerate(rows):
                sheet.write_row(number, 0, row)
    return content.getvalue()


def found(preview):
    """What a customer agrees to, without the places of the rows."""
    plan = preview.plan
    assert plan.ready and not preview.unused_columns
    choices = {(new.written.symbol, new.written.ex_date): new.written.kind for new in plan.choices_added}
    return [new.transaction for new in plan.added], choices, plan.fingerprint


def test_every_language_names_the_same_things():
    english = NAMES['en']
    for names in NAMES.values():
        assert set(names.columns) == set(english.columns)
        assert set(names.types) == set(RowType)
        assert (set(names.received), set(names.sheets)) == (set(english.received), set(english.sheets))
        assert len(names.months) == 12


def test_no_name_is_that_of_another_thing_in_any_language():
    for name_of in (lambda n: n.columns, lambda n: n.types, lambda n: n.received, lambda n: n.sheets):
        keys = {}
        for names in NAMES.values():
            for key, name in name_of(names).items():
                assert keys.setdefault(name.casefold(), key) == key


@pytest.mark.parametrize('extension', FILES)
def test_a_file_says_the_same_in_every_language(services, ana, check, extension):
    english, spanish = (
        found(check(services.exporting.export(ana, extension, language).content)) for language in ('en', 'es')
    )
    assert english == spanish
    assert len(english[0]) == len(TRANSACTIONS)


@pytest.mark.parametrize('extension', FILES)
def test_a_file_exported_before_there_were_languages(services, ana, check, extension):
    content = (BEFORE / f'portfolio.{extension}').read_bytes()
    assert found(check(content)) == found(check(services.exporting.export(ana, extension, 'es').content))
    plan = services.importing.check(ana, content).plan  # their own
    assert not plan.added and not plan.choices_added and not plan.problems


def test_the_csv_in_spanish(services, ana):
    file = services.exporting.export(ana, 'csv', 'es')
    assert file.name == 'stockanalyst-2026-12-25.csv'
    rows = list(csv.reader(io.StringIO(file.content.decode('utf-8-sig')), delimiter=';'))
    assert rows[0] == SPANISH_TITLES.split(';')
    assert {row[3] for row in rows[1:]} == {
        'Compra',
        'Plan de acciones',
        'Scrip dividend',
        'Venta',
        'Dividendo en efectivo',
        'Dividendo en acciones',
    }


def test_the_csv_in_english_is_the_one_of_before(services, ana):
    before = (BEFORE / 'portfolio.csv').read_bytes()
    assert services.exporting.export(ana, 'csv').content == before
    assert MOCKUP.read_bytes().replace(b'1727,325;', b'1727,3250;').splitlines() == before.splitlines()


def test_the_workbook_in_spanish(services, ana):
    content = services.exporting.export(ana, 'xlsx', 'es').content
    written = sheets(content)
    assert list(written) == ['Resumen', 'Posiciones', 'Operaciones', 'Dividendos', 'Historial de valor']
    assert written['Operaciones'][0] == SPANISH_TITLES.split(';')
    assert written['Dividendos'][0] == ['Fecha ex-dividendo', 'Ticker', 'Nombre', 'Recibido en']
    assert {row[3] for row in written['Dividendos'][1:]} == {'Efectivo', 'Acciones'}
    texts = {cell for row in written['Resumen'] for cell in row if isinstance(cell, str)}
    assert 'Mi cartera a 23 dic 2026' in texts and 'desde el 15 feb 2021' in texts
    english = sheets(services.exporting.export(ana, 'xlsx', 'en').content)
    figures = lambda table: [[c for c in row if not isinstance(c, str)] for row in table]
    assert [figures(table) for table in written.values()] == [figures(table) for table in english.values()]
    same = {name for names in NAMES.values() for name in ('Ticker', 'Total', names.types[RowType.SCRIP_DIVIDEND])}
    stocks = {
        text
        for held in services.portfolio.stocks({t[0] for t in TRANSACTIONS}).values()
        for text in vars(held).values()
    }
    left = {c for table in written.values() for row in table for c in row if isinstance(c, str) and c}
    left &= {c for table in english.values() for row in table for c in row if isinstance(c, str)}
    assert left - same - stocks == set()


def test_the_pdf_in_spanish(services, ana):
    history = services.portfolio.history(ana, 'max')
    reader = PdfReader(io.BytesIO(services.exporting.export(ana, 'pdf', 'es').content))
    text = '\n'.join(page.extract_text() for page in reader.pages)
    value = f'{history.current_value:,.2f}'.translate(str.maketrans(',.', '.,'))
    for expected in (
        f'{value} EUR',
        f'{history.total_return:+.1%}'.replace('.', ',').replace('%', ' %'),
        'Mi cartera a 23 dic 2026',
        'desde el 15 feb 2021',
        'Página 1 de 2',
        'Operaciones',
        'Dividendos marcados a mano',
        'Plan de acciones',
        'Efectivo',
    ):
        assert expected in text
    for english in ('Holdings', 'Shares', 'Buy', 'Value', 'Page', 'Cash', ' in ', 'Dec', 'the '):
        assert english not in text
    assert reader.root_object['/Lang'] == 'es'


# --- Reading names of both languages -----------------------------------------------


def test_a_csv_with_names_of_both_languages(check):
    rows = [
        'Fecha;Ticker;Name;Type;Acciones;Price;Divisa;Amount',
        '2025-03-03;TEF.MC;;Compra;10;4,5;EUR;45',
        '2025-03-04;TEF.MC;;buy;10;4,5;EUR;45',
        '2025-06-02;TEF.MC;;DIVIDENDO EN ACCIONES;;;;',
    ]
    transactions, choices, _ = found(check('\n'.join(rows).encode()))
    assert [t.side for t in transactions] == ['buy', 'buy']
    assert choices == {('TEF.MC', date(2025, 6, 2)): 'scrip'}


def test_a_workbook_with_names_of_both_languages(check):
    content = workbook(
        Operaciones=[
            ['Date', 'Ticker', 'Tipo', 'Shares', 'Precio', 'Currency'],
            [date(2025, 3, 3), 'TEF.MC', 'Buy', 10, 4.5, 'EUR'],
        ],
        Dividends=[['Fecha ex-dividendo', 'Ticker', 'Received as'], [date(2025, 6, 2), 'TEF.MC', 'Acciones']],
    )
    transactions, choices, _ = found(check(content))
    assert (len(transactions), choices) == (1, {('TEF.MC', date(2025, 6, 2)): 'scrip'})


@pytest.mark.parametrize(
    'content, message',
    [
        (f'{SPANISH_TITLES};Date\n'.encode(), "columns_repeated columns=['Date / Fecha'] sheet=None"),
        (f'{SPANISH_TITLES};fecha\n'.encode(), "columns_repeated columns=['Fecha'] sheet=None"),
        (
            b'Fecha;Ticker\n2025-03-03;TEF.MC',
            "columns_missing columns=['type', 'shares', 'price', 'currency', 'amount']",
        ),
        (
            workbook(Transactions=[], Operaciones=[], Dividends=[]),
            "sheets_repeated sheets=['Transactions', 'Operaciones']",
        ),
        (workbook(Operaciones=[]), 'sheet_missing sheet=dividends'),
        (
            workbook(Operaciones=[['Fecha']], Dividendos=[]),
            "columns=['ticker', 'type', 'shares', 'price', 'currency'] sheet=Operaciones",
        ),
    ],
    ids=['both names', 'twice', 'missing', 'both sheets', 'without dividends', 'columns of a sheet'],
)
def test_files_that_are_rejected(check, content, message):
    with pytest.raises(FileRejected) as rejected:
        check(content)
    assert message in str(rejected.value)


def test_a_file_can_have_empty_columns_at_the_end_but_not_too_many(check):
    row = '2025-03-03;TEF.MC;;Compra;10;4,5;EUR;45'
    assert len(found(check(f'{SPANISH_TITLES}{";" * 5000}\n{row}'.encode()))[0]) == 1
    with pytest.raises(FileRejected, match='file_with_too_many_columns'):
        check(f'{SPANISH_TITLES}{";" * 1000}x\n{row}'.encode())


def test_a_problem_quotes_the_names_that_the_file_has(check):
    rows = ['Fecha;Ticker;Tipo;ACCIONES;Precio;Divisa;Importe', '2025-03-03;TEF.MC;Compra;ten;4,5;EUR;45']
    rows += [
        '2025-03-03;TEF.MC;Regalo;1;4,5;EUR;4,5',
        '2025-03-03;TEF.MC;dividend_in_cash;;;;',
        '2025-03-03;TEF.MC;buy ;1;1;EUR;1',
    ]
    problems = check('\n'.join(rows).encode()).plan.problems
    assert [(p.place.row, p.reason, dict(p.values)) for p in problems] == [
        (2, 'not_a_number', {'written': 'ten', 'column': 'ACCIONES'}),
        (3, 'not_a_type', {'written': 'Regalo'}),
        (4, 'not_a_type', {'written': 'dividend_in_cash'}),  # a key isn't a name
    ]
    sheet = [
        ['Date', 'Ticker', 'Type', 'Shares', 'Price', 'Currency'],
        [date(2025, 3, 3), 'TEF.MC', 'Buy', 0, 1, 'EUR'],
    ]
    dividends = [['Ex-dividend date', 'Ticker', 'Recibido en'], [date(2025, 6, 2), 'TEF.MC', 'Oro']]
    problems = check(workbook(Transactions=sheet, Dividendos=dividends)).plan.problems
    assert [(p.place.sheet, p.reason) for p in problems] == [
        ('Transactions', 'shares_missing'),
        ('Dividendos', 'not_received_as'),
    ]


# --- Figures and dates of the PDF ----------------------------------------------------


@pytest.mark.parametrize(
    'high, ticks',
    [
        (55_000, ['0', '15.000', '30.000', '45.000', '60.000']),
        (3.2e9, ['0', '1.000 M', '2.000 M', '3.000 M', '4.000 M']),
    ],
)
def test_the_scale_of_the_chart_in_spanish(high, ticks):
    assert [short(tick, NAMES['es']) for tick in axis_ticks(0, high)] == ticks


def test_the_dates_of_the_chart_in_spanish():
    labels = [label for _, label in day_labels(date(2025, 11, 5), date(2026, 2, 3), NAMES['es'])]
    assert labels == ['dic 2025', 'ene 2026', 'feb 2026']


def test_the_columns_of_the_client_are_those_of_the_files():
    for language, names in NAMES.items():
        text = (Path(__file__).parent.parent / 'frontend' / 'src' / 'texts' / f'{language}.ts').read_text()
        for key, name in names.columns.items():
            if key != NAME:  # it can be missing
                assert f"{key}: '{name}'" in text
        assert EX_DATE in names.columns and RECEIVED_AS in names.columns
