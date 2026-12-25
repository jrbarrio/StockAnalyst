"""docs/spec/portfolio/export-and-import.md: what the exported files contain."""

import csv
import io
from datetime import date

import pytest

from stockanalyst.adapters.api.settings import PROJECT
from stockanalyst.domain.errors import InvalidInput
from stockanalyst.domain.portfolio import BUY, SCRIP, SELL
from tests.portfolios import ANA, LUIS, in_memory_services, record_sample_portfolio, stock, store_sample_stocks

MOCKUP = PROJECT / 'docs' / 'file-mockups' / 'csv' / 'c-spreadsheet.csv'
DAY = date(2025, 3, 3)


@pytest.fixture
def services():
    return in_memory_services()


@pytest.fixture
def ana(services):
    return services.customers.sign_in(ANA)


def csv_rows(services, customer):
    content = services.exporting.export(customer, 'csv').content.decode('utf-8-sig')
    return list(csv.reader(io.StringIO(content), delimiter=';'))[1:]


def test_the_sample_portfolio_gives_the_file_of_the_mockup(services, ana):
    store_sample_stocks(services)
    record_sample_portfolio(services, ana)
    file = services.exporting.export(ana, 'csv')
    assert file.name == 'stockanalyst-2026-12-25.csv'
    assert file.content.splitlines() == MOCKUP.read_bytes().replace(b'1727,325;', b'1727,3250;').splitlines()


def test_what_is_recorded_is_exported_and_not_what_is_derived_from_it(services, ana):
    dividends, splits = {'2025-02-03': 0.2}, {'2025-06-02': 3.0}
    services.tickers.repository.save(stock('SPLT.MC', dividends=dividends, splits=splits))
    services.customers.record(ana, 'SPLT.MC', BUY, 100, date(2024, 1, 8), 10)
    scrip = services.customers.record(ana, 'SPLT.MC', BUY, 5, date(2025, 2, 20), 10)
    assert services.portfolio.scrip_purchase_ids(ana) == {scrip.id}  # the history labels it as scrip
    assert [row[3:6] for row in csv_rows(services, ana)] == [['Buy', '100', '10'], ['Buy', '5', '10']]


def test_stocks_sold_are_exported_and_those_only_followed_are_not(services, ana):
    for symbol in ('SOLD.MC', 'SEEN.MC'):
        services.tickers.repository.save(stock(symbol))
        services.customers.watch(ana, symbol)
        services.customers.set_dividend_kind(ana, symbol, DAY, SCRIP)
    services.customers.record(ana, 'SOLD.MC', BUY, 5, DAY, 10)
    services.customers.record(ana, 'SOLD.MC', SELL, 5, DAY, 11)
    assert [row[1:4:2] for row in csv_rows(services, ana)] == [
        ['SOLD.MC', 'Buy'],
        ['SOLD.MC', 'Sell'],
        ['SOLD.MC', 'Dividend in shares'],
    ]


@pytest.mark.parametrize(
    'shares, price, written',
    [
        (3, 1.727, ['3', '1,7270', '5,1810']),  # with three decimals, it could be 1727
        (1500, 1234567.5, ['1500', '1234567,5', '1851851250']),
        (0.00000001, 0.5, ['0,00000001', '0,5', '0,000000005']),  # with 8 decimals the amount would be 0
        (0.12345678, 0.12345678, ['0,12345678', '0,12345678', '0,01524158']),
        (10, 0, ['10', '0', '0']),
    ],
)
def test_numbers(services, ana, shares, price, written):
    services.tickers.repository.save(stock('TEF.MC'))
    services.customers.record(ana, 'TEF.MC', BUY, shares, DAY, price)
    [row] = csv_rows(services, ana)
    assert [row[4], row[5], row[7]] == written


@pytest.mark.parametrize(
    'name, written',
    [
        ('Uno; "Dos"', 'Uno; "Dos"'),
        ('=1+1', "'=1+1"),
        ('+1', "'+1"),
        ('-1', "'-1"),
        ('@SUM(A1)', "'@SUM(A1)"),
        ('\t=1+1', "'\t=1+1"),
        ('\n=1+1', "'\n=1+1"),
    ],
)
def test_no_name_is_a_formula(services, ana, name, written):
    services.tickers.repository.save(stock('TEF.MC', name))
    services.customers.record(ana, 'TEF.MC', BUY, 1, DAY, 1)
    [row] = csv_rows(services, ana)
    assert row[2] == written


def test_a_stock_without_a_known_currency_counts_as_euros(services, ana):
    services.tickers.repository.save(stock('TEF.MC', currency=None))
    services.customers.record(ana, 'TEF.MC', BUY, 1, DAY, 1)
    assert csv_rows(services, ana)[0][6] == 'EUR'


def test_the_file_does_not_say_whose_it_is(services, ana):
    luis = services.customers.sign_in(LUIS)
    services.tickers.repository.save(stock('TEF.MC'))
    services.customers.record(ana, 'TEF.MC', BUY, 1, DAY, 1)
    services.customers.record(luis, 'TEF.MC', BUY, 7, DAY, 1)
    content = services.exporting.export(ana, 'csv').content.decode()
    assert 'Ana' not in content and '@' not in content
    assert len(csv_rows(services, ana)) == 1


def test_the_csv_does_not_need_the_exchange_rates(services, ana):
    services.tickers.repository.save(stock('AAPL', currency='USD'))
    services.customers.record(ana, 'AAPL', BUY, 1, DAY, 1)
    assert len(csv_rows(services, ana)) == 1


def test_without_transactions_there_is_nothing_to_export(services, ana):
    services.tickers.repository.save(stock('TEF.MC'))
    services.customers.watch(ana, 'TEF.MC')
    with pytest.raises(InvalidInput, match='no transactions to export'):
        services.exporting.export(ana, 'csv')
