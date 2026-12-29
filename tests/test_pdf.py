"""docs/spec/portfolio/export-and-import.md: the PDF, read back with pypdf."""

import io
import re
import time
from datetime import date, timedelta

import pytest
from pypdf import PdfReader

from stockanalyst.adapters.files.names import NAMES
from stockanalyst.adapters.files.pdf_writer import axis_ticks, day_labels, map_color, price, shares, short
from stockanalyst.domain.portfolio import BUY, CASH, SELL, Transaction
from tests.portfolios import ANA, TRANSACTIONS, in_memory_services, record_sample_portfolio, stock, store_sample_stocks

DAY = date(2025, 3, 3)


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
def pages(services, ana):
    """The text of each page of Ana's PDF."""

    def read():
        reader = PdfReader(io.BytesIO(services.exporting.export(ana, 'pdf').content))
        for page in reader.pages:
            assert (round(page.mediabox.width), round(page.mediabox.height)) == (842, 595)
        return [page.extract_text() for page in reader.pages]

    return read


def test_the_figures_are_those_of_the_page(services, ana, pages):
    record_sample_portfolio(services, ana)
    history = services.portfolio.history(ana, 'max')
    summary, tables = pages()
    for text in (
        'My portfolio on 23 Dec 2026',
        f'{history.current_value:,.2f} EUR',
        f'{history.total_gain:+,.2f}',
        f'{history.total_return:+.1%}',
        f'{history.net_invested:,.2f}',
        f'{history.total_dividends:,.2f}',
        'since 15 Feb 2021',
        'Page 1 of 2',
    ):
        assert text in summary
    for held in history.holdings:
        assert held.symbol in tables
        assert f'{held.base_value:,.2f}' in tables and f'{history.weight(held):.1%}' in tables
    assert len(re.findall(r'\d\d \w{3} \d{4} [A-Z.]+ (?:Buy|Sell|Company equity|Scrip dividend) ', tables)) == len(
        TRANSACTIONS
    )
    assert '1,727.325' in tables and '138,186.00' in tables
    assert '09 Jun 2023' in tables and '14 Jul 2025' in tables
    assert 'GBp is pence' in tables and 'Page 2 of 2' in tables


def test_the_file_is_not_of_anyone(services, ana):
    record_sample_portfolio(services, ana)
    reader = PdfReader(io.BytesIO(services.exporting.export(ana, 'pdf').content))
    everything = ' '.join([str(reader.metadata), *(page.extract_text() for page in reader.pages)])
    assert 'StockAnalyst portfolio, 25 Dec 2026' in everything
    assert 'ana@example.com' not in everything and 'Ana Example' not in everything


@pytest.mark.parametrize(
    'name, written',
    [
        ('Žabka Łódź', 'Zabka Lódz'),
        ('腾讯控股', '????'),
        ('A\nB\x00C', 'A?B?C'),
        ('Çelik Ørsted €', 'Çelik Ørsted €'),
        ('**Bold** <b>{nb}</b>', '**Bold** <b>'),
    ],
)
def test_letters_that_the_font_lacks(services, ana, pages, name, written):
    services.tickers.repository.save(stock('ODD.MC', name=name))
    services.customers.record(ana, 'ODD.MC', BUY, 1, DAY, 1)
    assert written in pages()[1]


def test_long_names_are_cut(services, ana, pages):
    services.tickers.repository.save(stock('LONG.MC', name='The Very Long Name of a Company ' * 5))
    services.customers.record(ana, 'LONG.MC', BUY, 1, DAY, 1)
    assert re.search(r'The Very Long Name of a Company The V[^\n]*… 1 ', pages()[1])


def test_figures_are_never_cut(services, ana, pages):
    services.customers.record(ana, 'TEF.MC', BUY, 12345.12345678, DAY, 987654321.12345678)
    assert '12,345.12345678 987,654,321.12345' in pages()[1] and '…' not in pages()[1]


def test_a_single_holding(services, ana, pages):
    services.customers.record(ana, 'TEF.MC', BUY, 10, DAY, 4.5)
    summary, tables = pages()
    assert 'TEF.MC\n+122.2%\n100 EUR · 100.0%' in summary
    assert 'Dividends marked by hand' not in tables and 'GBp' not in tables
    assert 'This PDF is for reading.' in tables


def test_after_selling_everything(services, ana, pages):
    services.customers.record(ana, 'TEF.MC', BUY, 10, DAY, 4.5)
    services.customers.record(ana, 'TEF.MC', SELL, 10, date(2025, 5, 5), 5)
    summary, tables = pages()
    assert 'There are no holdings now.' in summary and '0.00 EUR' in summary
    assert 'Transactions' in tables and 'Sell' in tables


@pytest.mark.parametrize('day', [date(2026, 12, 25), date(2026, 12, 23), date(2026, 12, 22), date(2026, 12, 1)])
def test_a_portfolio_that_has_just_begun(services, ana, pages, day):
    services.customers.record(ana, 'TEF.MC', BUY, 10, day, 4.5)
    assert 'Value over time' in pages()[0]


def test_nothing_is_lost_in_many_pages(services, ana, pages):
    repository = services.customers.repository
    repository.add_to_watchlist(ana.id, 'TEF.MC')
    for n in range(1, 5001):
        purchase = Transaction('TEF.MC', date(2021, 1, 4) + timedelta(n // 4), BUY, n, 1)
        repository.add_transaction(ana.id, purchase, repository.recorded(ana.id))
    for n in range(60):
        repository.set_dividend_kind(ana.id, 'TEF.MC', date(2021, 1, 4) + timedelta(n), CASH)
    started = time.monotonic()
    texts = pages()
    assert time.monotonic() - started < 60
    everything = '\n'.join(texts)
    assert [int(n.replace(',', '')) for n in re.findall(r' Buy ([\d,]+) 1\.00 ', everything)] == list(range(1, 5001))
    assert everything.count(' Cash') == 60
    assert everything.count('This PDF is for reading.') == 1
    assert f'Page {len(texts)} of {len(texts)}' in texts[-1]


def test_many_holdings(services, ana, pages):
    for number in range(60):
        services.tickers.repository.save(stock(f'S{number}.MC'))
        services.customers.record(ana, f'S{number}.MC', BUY, number + 1, DAY, 1)
    tables = '\n'.join(pages()[1:])
    assert all(tables.count(f'S{number}.MC ') >= 2 for number in range(60))  # as a holding and as a transaction


@pytest.mark.parametrize(
    'low, high, ticks',
    [
        (0, 55000, ['0', '15k', '30k', '45k', '60k']),
        (-300, 900, ['-300', '0', '300', '600', '900']),
        (0, 0, ['0', '1']),
        (0, 3.2e9, ['0', '1B', '2B', '3B', '4B']),
    ],
)
def test_the_scale_of_the_chart(low, high, ticks):
    assert [short(tick, NAMES['en']) for tick in axis_ticks(low, high)] == ticks


@pytest.mark.parametrize(
    'first, last, labels',
    [
        (date(2021, 2, 15), date(2024, 5, 1), ['2022', '2023', '2024']),
        (date(1995, 5, 1), date(2026, 5, 1), ['1996', '2000', '2004', '2008', '2012', '2016', '2020', '2024']),
        (date(2025, 11, 5), date(2026, 2, 3), ['Dec 2025', 'Jan 2026', 'Feb 2026']),
        (date(2026, 12, 2), date(2026, 12, 9), ['02 Dec 2026']),
    ],
)
def test_the_dates_of_the_chart(first, last, labels):
    assert [label for _, label in day_labels(first, last, NAMES['en'])] == labels


def test_figures_and_colours():
    assert (price(4.5), price(1727.325), price(0.12345678), price(1000)) == (
        '4.50',
        '1,727.325',
        '0.12345678',
        '1,000.00',
    )
    assert (shares(2400), shares(0.5), shares(1e-8)) == ('2,400', '0.5', '0.00000001')
    assert map_color(None) == map_color(0) == (0xE5, 0xE6, 0xEE)
    assert map_color(5) == map_color(0.6) == (0x6F, 0xD6, 0xB8)
    assert map_color(-1) == (0xF0, 0xA4, 0x98)
