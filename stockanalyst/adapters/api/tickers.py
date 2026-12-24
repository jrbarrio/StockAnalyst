"""The details of a ticker the customer follows: one operation for the page and one for each of its tabs."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends

from stockanalyst.adapters.api import schemas
from stockanalyst.adapters.api.alerts import screen
from stockanalyst.adapters.api.dependencies import Services, SignedInCustomer
from stockanalyst.adapters.api.series import columns, dated_values, dates
from stockanalyst.domain.customers import normalize_symbol
from stockanalyst.domain.dividends import ESTIMATED, dividends_per_year, paid_since
from stockanalyst.domain.errors import StorageUnavailable, TickerNotFound, TickerNotLoaded
from stockanalyst.domain.models import Frequency, Statement
from stockanalyst.domain.prices import summarize

log = logging.getLogger(__name__)

AVERAGES = (20, 50, 200)

router = APIRouter(prefix='/api/tickers/{symbol}')


def followed_symbol(symbol: str, customer: SignedInCustomer, services: Services):
    symbol = normalize_symbol(symbol)
    if symbol not in services.customers.watchlist(customer):
        raise TickerNotFound(symbol)
    return symbol


FollowedSymbol = Annotated[str, Depends(followed_symbol)]


@router.get('')
def ticker(symbol: FollowedSymbol, customer: SignedInCustomer, services: Services) -> schemas.Ticker:
    loaded_at = services.tickers.last_updated(symbol)
    if loaded_at is None:
        raise TickerNotLoaded(symbol)
    info = services.tickers.company_info(symbol)
    return schemas.Ticker(
        symbol=symbol,
        loaded_at=loaded_at,
        price_date=services.tickers.last_price_date(symbol),
        details=details(symbol, info, customer, services) if info and info.is_known() else None,
    )


def details(symbol, info, customer, services):
    market, valuation = info.market_data, info.valuation
    return schemas.TickerDetails(
        name=info.display_name(symbol),
        exchange=info.identity.exchange_name,
        currency=info.identity.currency,
        figures=schemas.KeyFigures(
            price=market.price,
            change=market.change,
            change_rate=market.change_rate,
            fifty_two_week_low=market.fifty_two_week_low,
            fifty_two_week_high=market.fifty_two_week_high,
            volume=market.last_volume,
            average_volume=market.average_volume,
            market_cap=valuation.market_cap,
            dividend_yield_pct=info.dividend_stats.dividend_yield,
            trailing_pe=valuation.trailing_pe,
            forward_pe=valuation.forward_pe,
            trailing_eps=valuation.trailing_eps,
            price_to_book=valuation.price_to_book,
            beta=market.beta,
        ),
        glance=at_a_glance(symbol, customer, services),
        profile=info.profile,
        statistics=schemas.Statistics(**{**vars(valuation), **vars(info.profitability), **vars(info.balance_sheet)}),
    )


def at_a_glance(symbol, customer, services):
    tickers = services.tickers
    analysis = attempt(tickers.technical_analysis, symbol)
    signals = analysis.signals if analysis else None
    checked = attempt(tickers.dividend_screen, symbol)
    item = next(item for item in services.customers.watchlist_items(customer) if item.symbol == symbol)
    return schemas.AtAGlance(
        screen=screen(checked) if checked else None,
        trend=signals and signals.trend,
        rsi=signals and signals.rsi,
        rsi_zone=signals and signals.rsi_zone,
        target=signals and signals.target,
        target_change=signals and signals.target_change,
        next_dividend=next_dividend(attempt(tickers.next_dividend, symbol)),
        shares=item.shares,
        value=item.value,
    )


def attempt(query, symbol):
    """None if the query fails, so that the rest is shown. Without a database, nothing else can be."""
    try:
        return query(symbol)
    except StorageUnavailable:
        raise
    except Exception:
        log.exception('%s of %s', query.__name__, symbol)
        return None


def next_dividend(upcoming):
    if upcoming is None:
        return None
    return schemas.NextDividend(
        per_share=upcoming.per_share,
        ex_date=upcoming.ex_date,
        pay_date=upcoming.pay_date,
        estimated=upcoming.source == ESTIMATED,
    )


@router.get('/prices')
def prices(symbol: FollowedSymbol, services: Services, period: schemas.Period = '1y') -> schemas.Prices | None:
    """The bars of the period, weekly if it is long. Null if there are none."""
    bars = services.tickers.price_history(symbol, period)
    if bars.empty:
        return None
    averages = services.tickers.moving_averages(symbol, AVERAGES, bars.index[0])
    return schemas.Prices(
        dates=dates(bars.index),
        **columns(bars, ['open', 'high', 'low', 'close', 'adj_close', 'volume']),
        averages=schemas.MovingAverages(
            dates=dates(averages.index),
            lines=[schemas.MovingAverage(window=window, values=averages[window].tolist()) for window in AVERAGES],
        ),
        summary=summarize(bars),
    )


@router.get('/technical')
def technical(symbol: FollowedSymbol, services: Services) -> schemas.Technical | None:
    """Null if there are no prices."""
    analysis = services.tickers.technical_analysis(symbol)
    if analysis is None:
        return None
    checked = services.tickers.dividend_screen(symbol)
    return schemas.Technical(
        signals=analysis.signals,
        risk=analysis.risk,
        summary=analysis.summary,
        key_risk=analysis.key_risk,
        catalyst=analysis.catalyst,
        screen=screen(checked) if checked else None,
    )


@router.get('/indicators')
def indicators(symbol: FollowedSymbol, services: Services, period: schemas.Period = '1y') -> schemas.Indicators:
    """Always daily."""
    values = services.tickers.indicators(symbol, period)
    drawn = [name for name in schemas.Indicators.model_fields if name != 'dates']
    return schemas.Indicators(dates=dates(values.index), **columns(values, drawn))


@router.get('/statements/{statement}/{frequency}')
def financial_statement(
    symbol: FollowedSymbol, statement: Statement, frequency: Frequency, services: Services
) -> schemas.FinancialStatement:
    table = services.tickers.statement(symbol, statement, frequency)
    if table.empty:
        return schemas.FinancialStatement(periods=[], lines=[])
    return schemas.FinancialStatement(
        periods=list(table.columns),
        lines=[
            schemas.StatementLine(name=name, values=values) for name, values in zip(table.index, table.values.tolist())
        ],
    )


@router.get('/dividends')
def ticker_dividends(symbol: FollowedSymbol, services: Services) -> schemas.TickerDividends:
    tickers = services.tickers
    paid, info, today = tickers.dividends(symbol), tickers.company_info(symbol), tickers.clock().date()
    stats = info.dividend_stats if info else None
    return schemas.TickerDividends(
        payments=dated_values(paid),
        last_year=dated_values(paid_since(paid, 1, today)),
        last_two_years=dated_values(paid_since(paid, 2, today)),
        per_year=[
            schemas.YearlyDividend(year=year, per_share=amount) for year, amount in dividends_per_year(paid).items()
        ]
        if len(paid)
        else [],
        this_year=today.year,
        annual_rate=stats and stats.dividend_rate,
        five_year_avg_yield_pct=stats and stats.five_year_avg_dividend_yield,
        payout_ratio=stats and stats.payout_ratio,
        ex_dividend_date=stats and stats.ex_dividend_date,
        next_dividend=next_dividend(tickers.next_dividend(symbol)),
        splits=dated_values(tickers.splits(symbol)),
    )


@router.get('/analysts')
def analysts(symbol: FollowedSymbol, services: Services) -> schemas.Analysts:
    info = services.tickers.company_info(symbol)
    consensus = info.analyst_consensus if info else None
    return schemas.Analysts(
        consensus=consensus and consensus.recommendation_key,
        opinions=consensus and consensus.number_of_analyst_opinions,
        targets=services.tickers.price_targets(symbol),
        trends=services.tickers.recommendations(symbol)[::-1],
    )


@router.get('/holders')
def holders(symbol: FollowedSymbol, services: Services) -> schemas.Holders:
    return schemas.Holders(
        major=[
            schemas.MajorHolder(name=name, value=value)
            for name, value in services.tickers.major_holders(symbol).items()
        ],
        institutional=services.tickers.institutional_holders(symbol),
    )


@router.get('/news')
def news(symbol: FollowedSymbol, services: Services) -> list[schemas.NewsArticle]:
    return services.tickers.news(symbol)
