"""Composition root: the only place that picks concrete adapters for the application's ports."""

import atexit
from dataclasses import dataclass

from psycopg_pool import ConnectionPool

from stockanalyst import config
from stockanalyst.adapters.files.csv_file import CsvWriter
from stockanalyst.adapters.files.excel_writer import ExcelWriter
from stockanalyst.adapters.files.pdf_writer import PdfWriter
from stockanalyst.adapters.files.reader import FileReader
from stockanalyst.adapters.openrouter import OpenRouter
from stockanalyst.adapters.postgres_customers import PostgresCustomerRepository
from stockanalyst.adapters.postgres_repository import PostgresTickerRepository
from stockanalyst.adapters.yfinance_provider import YFinanceProvider
from stockanalyst.application.copilot import CopilotService
from stockanalyst.application.customers import CustomerService
from stockanalyst.application.exporting import ExportService
from stockanalyst.application.importing import ImportService
from stockanalyst.application.loader import TickerLoader
from stockanalyst.application.portfolio import PortfolioService
from stockanalyst.application.service import TickerService


@dataclass(frozen=True)
class Services:
    tickers: TickerService
    customers: CustomerService
    portfolio: PortfolioService
    loader: TickerLoader
    copilot: CopilotService
    exporting: ExportService
    importing: ImportService


def export_service(customers, portfolio):
    return ExportService(customers, portfolio, {'csv': CsvWriter(), 'xlsx': ExcelWriter(), 'pdf': PdfWriter()})


def import_service(customers, portfolio, loader):
    return ImportService(customers, portfolio, loader, FileReader())


def connection_pool():
    """The connections to Postgres, shared by all repositories. It opens without waiting for the database."""
    pool = ConnectionPool(
        config.DB_URL,
        min_size=1,
        max_size=10,
        open=True,
        check=ConnectionPool.check_connection,  # replaces connections Postgres has closed, e.g. in a restart
        timeout=5,  # seconds a query waits for a connection before failing with StorageUnavailable
        reconnect_timeout=5,  # by default it retries for 5 minutes, less and less often, so it notices late that
        # the database is back; after giving up, the next query tries again at once
    )
    atexit.register(pool.close)
    return pool


def build_services():
    """The app only reads stored data, except that adding a ticker to a watchlist downloads it (CustomerService.watch).
    Refreshing the stored data is the loader CLI's job."""
    pool = connection_pool()
    repository = PostgresTickerRepository(pool)
    tickers = TickerService(repository)
    loader = TickerLoader(repository, YFinanceProvider(), base_currency=config.BASE_CURRENCY)
    customers = CustomerService(PostgresCustomerRepository(pool), tickers, loader)
    portfolio = PortfolioService(customers, tickers, base_currency=config.BASE_CURRENCY)
    key = config.OPENROUTER_API_KEY
    copilot = CopilotService(OpenRouter(key, config.OPENROUTER_MODEL) if key else None)
    files = export_service(customers, portfolio), import_service(customers, portfolio, loader)
    return Services(tickers, customers, portfolio, loader, copilot, *files)
