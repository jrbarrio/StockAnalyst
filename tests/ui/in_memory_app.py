"""Streamlit entry point for the UI tests: the real UI and services over in-memory data (see market.py)."""
from stockanalyst.adapters import streamlit_app
from stockanalyst.application.customers import CustomerService
from stockanalyst.application.loader import TickerLoader
from stockanalyst.application.portfolio import PortfolioService
from stockanalyst.application.service import TickerService
from stockanalyst.bootstrap import Services
from tests.fakes import FakeCustomerRepository, FakeProvider, FakeRepository
from tests.ui.market import customer_data, downloadable_tickers, stored_tickers


class ScenarioCustomerRepository(FakeCustomerRepository):
    """Gives new customers the data of the scenario their subject id starts with, e.g. 'investor:1f3a'."""

    def sign_in(self, identity):
        is_new = (identity.provider, identity.subject) not in self.customers
        customer = super().sign_in(identity)
        if is_new:
            symbols, transactions = customer_data(identity.subject.split(':')[0])
            for symbol in symbols:
                self.add_to_watchlist(customer.id, symbol)
            for transaction in transactions:
                self.add_transaction(customer.id, transaction)
        return customer


def build_services():
    repository = FakeRepository()
    for snapshot in stored_tickers():
        repository.save(snapshot)
    tickers = TickerService(repository)
    loader = TickerLoader(repository, FakeProvider(downloadable_tickers()))
    customers = CustomerService(ScenarioCustomerRepository(), tickers, loader)
    return Services(tickers, customers, PortfolioService(customers, tickers), loader)


streamlit_app.build_services = build_services
streamlit_app.main()
