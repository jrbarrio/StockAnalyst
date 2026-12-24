"""Composition root: the only place that picks concrete adapters for the application's ports."""
from dataclasses import dataclass

from stockanalyst import config
from stockanalyst.adapters.postgres_customers import PostgresCustomerRepository
from stockanalyst.adapters.postgres_repository import PostgresTickerRepository
from stockanalyst.adapters.yfinance_provider import YFinanceProvider
from stockanalyst.application.customers import CustomerService
from stockanalyst.application.portfolio import PortfolioService
from stockanalyst.application.loader import TickerLoader
from stockanalyst.application.service import TickerService


@dataclass(frozen=True)
class Services:
    tickers: TickerService
    customers: CustomerService
    portfolio: PortfolioService
    loader: TickerLoader


def build_services():
    """The app only reads stored data, except that adding a ticker to a watchlist downloads it (CustomerService.watch).
    Refreshing the stored data is the loader CLI's job."""
    repository = PostgresTickerRepository(config.DB_URL)
    tickers = TickerService(repository)
    loader = TickerLoader(repository, YFinanceProvider(), base_currency=config.BASE_CURRENCY)
    customers = CustomerService(PostgresCustomerRepository(config.DB_URL), tickers, loader)
    portfolio = PortfolioService(customers, tickers, base_currency=config.BASE_CURRENCY)
    return Services(tickers, customers, portfolio, loader)
