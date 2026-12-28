"""Export use case: the customer's portfolio as a file."""

from collections.abc import Mapping
from dataclasses import dataclass

from stockanalyst.application.customers import CustomerService
from stockanalyst.application.portfolio import PortfolioService
from stockanalyst.application.ports import PortfolioFileWriter
from stockanalyst.domain.customers import Customer, Language
from stockanalyst.domain.errors import InvalidInput
from stockanalyst.domain.portfolio import chronological
from stockanalyst.domain.portfolio_file import ExportedPortfolio, MarkedDividend


@dataclass(frozen=True)
class ExportedFile:
    name: str
    content: bytes


class ExportService:
    def __init__(
        self,
        customers: CustomerService,
        portfolio: PortfolioService,
        writers: Mapping[str, PortfolioFileWriter],  # by the extension of their files
    ):
        self.customers = customers
        self.portfolio = portfolio
        self.writers = writers

    def export(self, customer: Customer, extension, language: Language = 'en') -> ExportedFile:
        """Raises InvalidInput if there are no transactions, and ExchangeRateNotLoaded if the file shows what the
        portfolio is worth and a rate is missing."""
        writer = self.writers[extension]
        portfolio = self.contents(customer, valued=writer.shows_value)
        return ExportedFile(f'stockanalyst-{portfolio.exported_on}.{extension}', writer.write(portfolio, language))

    def contents(self, customer: Customer, valued) -> ExportedPortfolio:
        recorded = [t for t in self.customers.transactions(customer) if not t.split]
        if not recorded:
            raise InvalidInput('nothing_to_export')
        stocks = self.portfolio.stocks({t.symbol for t in recorded})
        dividends = [
            MarkedDividend(symbol, ex_date, kind)
            for (symbol, ex_date), kind in self.customers.dividend_kinds(customer).items()
            if symbol in stocks
        ]
        return ExportedPortfolio(
            exported_on=self.portfolio.clock().date(),
            stocks=stocks,
            transactions=chronological(recorded),
            dividends=sorted(dividends, key=lambda d: (d.ex_date, d.symbol)),
            history=self.portfolio.history(customer, 'max') if valued else None,
        )
