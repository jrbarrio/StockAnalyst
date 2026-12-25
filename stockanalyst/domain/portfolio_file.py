"""What the files of a portfolio contain: its transactions as they were recorded, and the dividends that the customer
marked as received in cash or in shares. Everything else is calculated from them."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from stockanalyst.domain.portfolio import BUY, CASH, SCRIP, SELL, PortfolioHistory, Transaction


class RowType(StrEnum):
    """How the files call what each row records."""

    BUY = 'Buy'
    COMPANY_EQUITY = 'Company equity'
    SCRIP_DIVIDEND = 'Scrip dividend'
    SELL = 'Sell'
    DIVIDEND_IN_CASH = 'Dividend in cash'
    DIVIDEND_IN_SHARES = 'Dividend in shares'


CHOICE_TYPES = {CASH: RowType.DIVIDEND_IN_CASH, SCRIP: RowType.DIVIDEND_IN_SHARES}
RECEIVED = {CASH: 'Cash', SCRIP: 'Shares'}  # the same, in the files that have the dividends apart
KINDS = {type_: kind for kind, type_ in CHOICE_TYPES.items()}


def type_of(transaction):
    """The type that was recorded, whatever the transaction was recognized as afterwards (TX-13)."""
    if transaction.scrip_dividend:
        return RowType.SCRIP_DIVIDEND
    if transaction.company_equity:
        return RowType.COMPANY_EQUITY
    return RowType.SELL if transaction.side == SELL else RowType.BUY


def side_of(type_):
    return SELL if type_ is RowType.SELL else BUY


def transaction_of(type_, symbol, trade_date, shares, price):
    """The transaction whose type_of is `type_`."""
    return Transaction(
        symbol,
        trade_date,
        side_of(type_),
        shares,
        price,
        company_equity=type_ is RowType.COMPANY_EQUITY,
        scrip_dividend=type_ is RowType.SCRIP_DIVIDEND,
    )


@dataclass(frozen=True)
class Stock:
    symbol: str
    name: str
    currency: str


@dataclass(frozen=True)
class MarkedDividend:
    """How the customer said that they received a dividend."""

    symbol: str
    ex_date: date
    kind: str  # CASH or SCRIP


@dataclass(frozen=True)
class ExportedPortfolio:
    exported_on: date
    stocks: dict[str, Stock]
    transactions: list[Transaction]  # oldest first, without the shares of splits
    dividends: list[MarkedDividend]  # oldest first
    history: PortfolioHistory | None = None  # only for the files that show what it is worth
