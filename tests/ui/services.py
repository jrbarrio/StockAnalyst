"""The real services over in-memory data (see market.py), for the UI tests."""

import os

from stockanalyst.application.copilot import CopilotService
from stockanalyst.application.customers import CustomerService
from stockanalyst.application.loader import TickerLoader
from stockanalyst.application.portfolio import PortfolioService
from stockanalyst.application.service import TickerService
from stockanalyst.bootstrap import Services, export_service, import_service
from tests.fakes import FakeCustomerRepository, FakeProvider, FakeRepository
from tests.ui.conversations import ScriptedModel
from tests.ui.market import customer_data, downloadable_tickers, stored_tickers


class ScenarioCustomerRepository(FakeCustomerRepository):
    """Gives new customers the data of the scenario their subject id starts with, e.g. 'investor:1f3a'."""

    def sign_in(self, identity, language=None):
        is_new = (identity.provider, identity.subject) not in self.customers
        customer = super().sign_in(identity, language)
        if is_new:
            symbols, transactions = customer_data(identity.subject.split(':')[0])
            for symbol in symbols:
                self.add_to_watchlist(customer.id, symbol)
            for transaction in transactions:
                self.add_transaction(customer.id, transaction, self.recorded(customer.id))
        return customer


def in_memory_services():
    repository = FakeRepository()
    for snapshot in stored_tickers():
        repository.save(snapshot)
    tickers = TickerService(repository)
    loader = TickerLoader(repository, FakeProvider(downloadable_tickers()))
    customers = CustomerService(ScenarioCustomerRepository(), tickers, loader)
    # Like the real entry point without a key.
    copilot = CopilotService(None if os.getenv('COPILOT_WITHOUT_KEY') else ScriptedModel())
    portfolio = PortfolioService(customers, tickers)
    files = export_service(customers, portfolio), import_service(customers, portfolio, loader)
    return Services(tickers, customers, portfolio, loader, copilot, *files)
