"""What the portfolio is worth, and how it got there."""

from fastapi import APIRouter

from stockanalyst.adapters.api import schemas
from stockanalyst.adapters.api.dependencies import Services, SignedInCustomer
from stockanalyst.adapters.api.series import dates
from stockanalyst.domain.portfolio import chart_dates

router = APIRouter(prefix='/api/portfolio')


@router.get('')
def portfolio(
    customer: SignedInCustomer, services: Services, period: schemas.Period = '1y'
) -> schemas.Portfolio | None:
    """Null if there are no transactions."""
    history = services.portfolio.history(customer, period)
    if history is None:
        return None
    growth = history.growth
    return schemas.Portfolio(
        period=period,
        base_currency=history.base_currency,
        as_of=history.as_of,
        waiting_for=sorted(history.waiting_for),
        figures=figures(history),
        growth=growth if growth and growth.as_of else None,
        holdings=[holding(history, held) for held in history.holdings],
        chart=value_chart(history, period) if history.stocks_shown else None,
    )


def figures(history):
    gain, period_return = history.period_gain()
    return schemas.PortfolioFigures(
        value=history.current_value,
        day_change=history.day_change,
        day_return=history.day_return,
        period_gain=gain,
        period_return=period_return,
        period_dividends=history.period_dividends(),
        total_gain=history.total_gain,
        total_return=history.total_return,
        net_invested=history.net_invested,
        dividends_collected=history.total_dividends,
        dividends_last_year=history.dividends_last_year,
        dividend_yield=history.dividend_yield,
        scrip_value=history.scrip_value,
        purchased_gain=history.purchased_gain,
        realized_gain=history.realized_gain,
    )


def holding(history, held):
    return schemas.Holding(
        symbol=held.symbol,
        name=held.name,
        currency=held.currency,
        shares=held.shares,
        avg_cost=held.position.avg_cost,
        price=held.price,
        cost=held.base_cost,
        value=held.base_value,
        weight=history.weight(held),
        dividends=held.dividends,
        scrip_shares=held.scrip_shares,
        total_return=held.unrealized_return,
        day_return=held.change,
        period_return=history.period_gain(held.symbol)[1],
    )


def value_chart(history, period):
    drawn = chart_dates(history.values.index, period)
    describe = stock_descriptions(history)
    return schemas.ValueChart(
        dates=dates(drawn),
        total=history.total[drawn].tolist(),
        with_dividends=history.value_with_dividends[drawn].tolist(),
        net_invested=history.invested_over_time[drawn].tolist(),
        dividends=history.dividends_over_time[drawn].tolist(),
        gain=history.gain_over_time[drawn].tolist(),
        stocks=[
            schemas.StockSeries(**describe(symbol), values=history.values.loc[drawn, symbol].tolist())
            for symbol in history.stocks_shown
        ],
        since=history.values.index[0].date(),
        days=len(history.values.index),
    )


def stock_descriptions(history):
    """A function that gives the name of a stock and its position among all those of the portfolio."""
    positions = {symbol: position for position, symbol in enumerate(history.all_stocks)}
    names = {held.symbol: held.name for held in history.holdings}
    return lambda symbol: {'symbol': symbol, 'name': names.get(symbol) or symbol, 'position': positions[symbol]}
