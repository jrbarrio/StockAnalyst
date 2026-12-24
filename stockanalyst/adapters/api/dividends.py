"""The dividends the portfolio has earned, and those expected."""

from datetime import date
from typing import Literal

from fastapi import APIRouter

from stockanalyst.adapters.api import schemas
from stockanalyst.adapters.api.dependencies import Services, SignedInCustomer
from stockanalyst.adapters.api.portfolio import stock_descriptions
from stockanalyst.domain.portfolio import DIVIDEND_KINDS, Projection, payment_totals

router = APIRouter(prefix='/api/dividends')


@router.get('')
def dividends(customer: SignedInCustomer, services: Services) -> schemas.Dividends | None:
    """Null if there are no transactions."""
    history = services.portfolio.history(customer, 'max')
    if history is None:
        return None
    describe = stock_descriptions(history)
    symbols = sorted({p.symbol for p in history.payments})
    return schemas.Dividends(
        base_currency=history.base_currency,
        figures=schemas.DividendFigures(
            collected=history.total_dividends,
            last_year=history.dividends_last_year,
            dividend_yield=history.dividend_yield,
            as_shares=history.scrip_dividends,
        ),
        by_year=yearly(history, describe),
        payments=[
            schemas.DividendPayment(
                symbol=p.symbol,
                name=describe(p.symbol)['name'],
                ex_date=p.ex_date,
                shares=p.shares,
                per_share=p.per_share,
                amount=p.amount,
                kind=p.kind,
                recorded=p.source == 'recorded',
            )
            for p in history.payments
        ],
        totals=[
            totals(None, history.payments),
            *(totals(symbol, [p for p in history.payments if p.symbol == symbol]) for symbol in symbols),
        ],
    )


def yearly(history, describe):
    by_year, by_form = history.received_by_year, history.received_by_form
    return schemas.YearlyDividends(
        years=by_form.index.tolist(),
        by_stock=[
            schemas.StockDividends(**describe(symbol), kind=kind, amounts=by_year[symbol, kind].tolist())
            for symbol in history.dividend_payers
            for kind in DIVIDEND_KINDS
            if (symbol, kind) in by_year and by_year[symbol, kind].any()
        ],
        cash=by_form['cash'].tolist(),
        scrip=by_form['scrip'].tolist(),
        total=history.received_per_year.tolist(),
    )


def totals(symbol, payments):
    return schemas.PaymentTotals(symbol=symbol, **vars(payment_totals(payments)))


@router.put('/{symbol}/{ex_date}', status_code=204)
def receive_as(
    symbol: schemas.Symbol, ex_date: date, received: schemas.ReceivedAs, customer: SignedInCustomer, services: Services
) -> None:
    services.customers.set_dividend_kind(customer, symbol, ex_date, received.kind)


@router.get('/projection')
def projection(
    customer: SignedInCustomer, services: Services, group_by: Literal['month', 'year'] = 'month'
) -> schemas.ProjectedDividends | None:
    """Until December of next year. Null if the stocks held paid nothing in the last 12 months."""
    expected = services.portfolio.dividend_projection(customer)
    if not expected:
        return None
    history = services.portfolio.history(customer, '1y')
    describe = stock_descriptions(history)
    projected = Projection(expected, services.portfolio.clock().date(), history.current_value)
    grouped = projected.grouped(group_by)
    return schemas.ProjectedDividends(
        base_currency=history.base_currency,
        end=projected.end,
        total=projected.total,
        next_12_months=projected.next_12_months,
        forward_yield=projected.forward_yield,
        next_payment=projected.next_payment,
        payments=projected.payments,
        group_by=group_by,
        periods=[period.start_time.date() for period in grouped.index],
        stocks=[schemas.StockForecast(**describe(symbol), amounts=grouped[symbol].tolist()) for symbol in grouped],
        per_period=projected.per_period(group_by).tolist(),
    )
