"""Portfolio use cases: how a customer's holdings evolved, valued in one base currency."""

import logging
from datetime import UTC, datetime

import pandas as pd

from stockanalyst.application.customers import CustomerService
from stockanalyst.application.service import TickerService
from stockanalyst.domain import portfolio as accounting
from stockanalyst.domain.customers import Customer
from stockanalyst.domain.errors import ExchangeRateNotLoaded
from stockanalyst.domain.models import CompanyInfo
from stockanalyst.domain.portfolio import MINOR_UNITS, Holding, PortfolioHistory
from stockanalyst.domain.portfolio_file import Stock
from stockanalyst.domain.prices import slice_period

log = logging.getLogger(__name__)


class PortfolioService:
    def __init__(
        self, customers: CustomerService, tickers: TickerService, base_currency='EUR', clock=lambda: datetime.now(UTC)
    ):
        self.customers = customers
        self.tickers = tickers
        self.base_currency = base_currency
        self.clock = clock

    # --- Exchange rates --------------------------------------------------------

    def fx_symbol(self, currency):
        """Yahoo Finance symbol of the daily rate from `currency` to the base currency, e.g. 'USDEUR=X'.
        None if no conversion is needed."""
        return accounting.fx_symbol(currency, self.base_currency)

    def fx_rates(self, currency):
        """Daily rates from `currency` (the ticker's quotes) to the base currency; None if no conversion is needed.
        Raises ExchangeRateNotLoaded if the rate is needed but not stored."""
        _, factor = MINOR_UNITS.get(currency, (currency, 1.0))
        symbol = self.fx_symbol(currency)
        if symbol is not None:
            rates = self.tickers.daily_closes(symbol)
            if rates.empty:
                raise ExchangeRateNotLoaded(symbol)
            return rates * factor
        # Same currency as the base, possibly quoted in minor units: a constant rate.
        return None if factor == 1.0 else pd.Series([factor], index=[pd.Timestamp('1900-01-01')])

    # --- Use cases -------------------------------------------------------------

    def stocks(self, symbols) -> dict[str, Stock]:
        """{symbol: Stock} of stored tickers. One without a known currency counts as quoted in the base one."""
        stocks = {}
        for symbol in symbols:
            info = self.tickers.company_info(symbol) or CompanyInfo()
            stocks[symbol] = Stock(symbol, info.display_name(symbol), info.identity.currency or self.base_currency)
        return stocks

    def _currencies(self, symbols):
        return {symbol: stock.currency for symbol, stock in self.stocks(symbols).items()}

    def fx_symbols(self, symbols):
        """Exchange-rate symbols the loader must store to value `symbols` (stored tickers) in the base currency."""
        currencies = set(self._currencies(sorted(symbols)).values())
        return sorted(fx for currency in currencies if (fx := self.fx_symbol(currency)))

    def dividend_payments(self, customer: Customer, transactions=None):
        """Every dividend the customer earned, with how it was received (their choice, else suggested, else cash)."""
        transactions = self.customers.transactions(customer) if transactions is None else transactions
        symbols = sorted({t.symbol for t in transactions})
        currencies = self._currencies(symbols)
        return self._payments(customer, transactions, {s: self.fx_rates(currencies[s]) for s in symbols})

    def _payments(self, customer, transactions, fx):
        symbols = sorted({t.symbol for t in transactions})
        dividends = {s: accounting.unadjust(self.tickers.dividends(s), self.tickers.splits(s)) for s in symbols}
        return accounting.dividend_payments(transactions, dividends, fx, self.customers.dividend_kinds(customer))

    def scrip_purchase_ids(self, customer: Customer) -> set:
        """Ids of the customer's purchases that are shares received for scrip dividends."""
        return self._scrip_ids(customer, self.customers.transactions(customer))

    def _scrip_ids(self, customer, transactions):
        # Matching compares amounts in each ticker's currency, so no exchange rates are needed.
        return accounting.scrip_purchases(transactions, self._payments(customer, transactions, fx={}))

    def positions(self, customer: Customer) -> dict:
        """{symbol: Position} with scrip dividend shares at no cost (they lower the average cost)."""
        transactions = self.customers.transactions(customer)
        return accounting.positions(accounting.as_free_shares(transactions, self._scrip_ids(customer, transactions)))

    def history(self, customer: Customer, period) -> PortfolioHistory | None:
        """The customer's current holdings and the portfolio's value over `period`, in the base currency.

        Everything is valued as of the latest date on which every holding has a price (so no stock is valued at an
        older price than the others); transactions dated after it count on that date. None if the customer has no
        transactions. Raises ExchangeRateNotLoaded if a needed exchange rate is not stored."""
        transactions = self.customers.transactions(customer)
        if not transactions:
            return None
        symbols = sorted({t.symbol for t in transactions})
        currencies = self._currencies(symbols)
        fx = {s: self.fx_rates(currencies[s]) for s in symbols}
        today = self.clock().date()

        splits = {s: self.tickers.splits(s) for s in symbols}
        closes = {s: accounting.unadjust(self.tickers.daily_closes(s), splits[s]) for s in symbols}
        payments = self._payments(customer, transactions, fx)
        dividends = accounting.payments_frame(payments, accounting.CASH)  # scrip dividends count as shares
        scrip_ids = accounting.scrip_purchases(transactions, payments)
        scrip_shares = {}
        for t in transactions:
            if t.id in scrip_ids:
                scrip_shares[t.symbol] = scrip_shares.get(t.symbol, 0.0) + t.shares
        # Scrip shares are free: not money invested, no cost. The shares themselves are unchanged.
        transactions = accounting.as_free_shares(transactions, scrip_ids)
        held = [s for s, p in accounting.positions(transactions).items() if p.shares]
        as_of = accounting.common_price_date(closes, held or symbols) or today
        valued = accounting.up_to(transactions, as_of)
        values = accounting.value_history(valued, closes, fx, as_of)
        flows = accounting.cash_flows(valued, fx)
        growth = accounting.growth_rates(values.sum(axis=1), flows, dividends)  # whole history, not the period
        values = slice_period(values, period, as_of)

        base_positions = accounting.positions(accounting.in_base_currency(transactions, fx))
        holdings = []
        for symbol, pos in accounting.positions(transactions).items():
            if not pos.shares:
                continue
            info = self.tickers.company_info(symbol)
            price, previous_close = accounting.close_on(closes[symbol], as_of)
            holdings.append(
                Holding(
                    symbol,
                    pos,
                    name=info.display_name(symbol) if info else symbol,
                    currency=currencies[symbol],
                    price=price,
                    previous_close=previous_close,
                    rate=accounting.rate_on(fx[symbol], as_of),
                    dividends=float(dividends[symbol].sum()) if symbol in dividends else 0.0,
                    scrip_shares=scrip_shares.get(symbol, 0.0),
                    base_cost=base_positions[symbol].cost_basis,
                    price_date=self.tickers.last_price_date(symbol),
                )
            )
        holdings.sort(key=lambda h: h.base_value or 0.0, reverse=True)
        return PortfolioHistory(self.base_currency, holdings, values, flows, dividends, payments, as_of, growth)

    def dividend_projection(self, customer: Customer, years=1) -> list:
        """Dividends expected on the customer's current holdings over the next `years` years (see
        domain.portfolio.project_dividends), in the base currency."""
        held = {s: p.shares for s, p in self.customers.positions(customer).items() if p.shares}
        if not held:
            return []
        currencies = self._currencies(held)
        today = self.clock().date()
        dividends = {s: accounting.unadjust(self.tickers.dividends(s), self.tickers.splits(s)) for s in held}
        rates = {s: accounting.rate_on(self.fx_rates(currencies[s]), today) for s in held}
        return accounting.project_dividends(held, dividends, rates, today, years)
