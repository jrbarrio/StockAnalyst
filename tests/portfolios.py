"""The services over in-memory adapters, and the portfolio of the file mockups (docs/mockups/06-export-import)."""

from dataclasses import replace
from datetime import UTC, date, datetime

from stockanalyst.application.copilot import CopilotService
from stockanalyst.application.customers import CustomerService
from stockanalyst.application.loader import TickerLoader
from stockanalyst.application.portfolio import PortfolioService
from stockanalyst.application.service import TickerService
from stockanalyst.bootstrap import Services, export_service, import_service
from stockanalyst.domain.customers import VerifiedIdentity
from stockanalyst.domain.models import CompanyInfo, Identity
from stockanalyst.domain.portfolio import BUY, CASH, SCRIP, SELL
from tests.fakes import FakeChatModel, FakeCustomerRepository, FakeProvider, FakeRepository, daily_prices, snapshot

NOW = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)
ANA = VerifiedIdentity('google', 'sub-ana', 'ana@example.com', 'Ana Example')
LUIS = VerifiedIdentity('google', 'sub-luis', 'luis@example.com', 'Luis Example')

STOCKS = {
    'NORT.MC': ('Nortia Energía, S.A.', 'EUR'),
    'CDRW': ('Cedarwood Foods, Inc.', 'USD'),
    'BCLH.MC': ('Banco Calahorra, S.A.', 'EUR'),
    'LMSA.PA': ('Lumière Santé SA', 'EUR'),
    'OLMT.MC': ('Olmo Telecom, S.A.', 'EUR'),
    'HBFN.L': ('Harbour & Finch PLC', 'GBp'),
    'TRMT.MC': ('Tramontana Infraestructuras, S.A.', 'EUR'),
}
TRANSACTIONS = [
    ('NORT.MC', BUY, 600, date(2021, 2, 15), 10.35),
    ('CDRW', BUY, 120, date(2021, 5, 10), 34.86),
    ('BCLH.MC', BUY, 1500, date(2021, 9, 20), 4.54),
    ('LMSA.PA', BUY, 45, date(2022, 3, 14), 64.92),
    ('OLMT.MC', BUY, 700, date(2022, 4, 4), 4.96),
    ('HBFN.L', BUY, 220, date(2022, 10, 17), 1697),
    ('NORT.MC', BUY, 24, date(2023, 2, 6), 11.66, {'scrip_dividend': True}),
    ('TRMT.MC', BUY, 210, date(2023, 4, 24), 27.32),
    ('OLMT.MC', SELL, 700, date(2024, 2, 19), 5.38),
    ('BCLH.MC', BUY, 900, date(2024, 5, 13), 4.73),
    ('TRMT.MC', BUY, 90, date(2025, 3, 17), 20.84),
    ('NORT.MC', BUY, 18, date(2025, 8, 4), 13.37),
    ('CDRW', BUY, 50, date(2026, 2, 9), 59.1, {'company_equity': True}),
    ('HBFN.L', BUY, 80, date(2026, 6, 8), 1727.325),
]
CHOICES = [('TRMT.MC', date(2023, 6, 9), CASH), ('NORT.MC', date(2025, 7, 14), SCRIP)]


def in_memory_services(downloadable=None, now=NOW):
    def clock():
        return now

    tickers = TickerService(FakeRepository(clock), clock)
    loader = TickerLoader(tickers.repository, FakeProvider(downloadable))
    customers = CustomerService(FakeCustomerRepository(clock), tickers, loader)
    portfolio = PortfolioService(customers, tickers, clock=clock)
    copilot = CopilotService(FakeChatModel(), clock)
    files = export_service(customers, portfolio), import_service(customers, portfolio, loader)
    return Services(tickers, customers, portfolio, loader, copilot, *files)


def stock(symbol, name=None, currency='EUR', close=10.0, dividends=None, splits=None):
    """A stored ticker with the same price every day."""
    prices = daily_prices('2020-01-01', '2026-12-23', close)
    for column, amounts in (('dividends', dividends), ('stock_splits', splits)):
        for day, amount in (amounts or {}).items():
            prices.loc[day, column] = amount
    info = CompanyInfo(identity=Identity(long_name=name or symbol, currency=currency))
    return replace(snapshot(symbol, prices), info=info)


def store_sample_stocks(services):
    dividends = {'TRMT.MC': {'2023-06-09': 0.8}, 'NORT.MC': {'2025-07-14': 0.4}}
    for symbol, (name, currency) in STOCKS.items():
        services.tickers.repository.save(stock(symbol, name, currency, dividends=dividends.get(symbol)))
    for symbol, rate in (('USDEUR=X', 0.9), ('GBPEUR=X', 1.2)):
        services.tickers.repository.save(stock(symbol, close=rate))


def record_sample_portfolio(services, customer):
    for symbol, side, shares, day, price, *flags in TRANSACTIONS:
        services.customers.record(customer, symbol, side, shares, day, price, **(flags[0] if flags else {}))
    for symbol, ex_date, kind in CHOICES:
        services.customers.set_dividend_kind(customer, symbol, ex_date, kind)
