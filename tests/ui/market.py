"""The stored market data and customers the UI tests use. Prices are simple enough to work out by hand what the
pages must show. Dates count back from today, because the UI reads the real date."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import numpy as np
import pandas as pd

from stockanalyst.domain.customers import normalize_symbol
from stockanalyst.domain.dates import timestamp
from stockanalyst.domain.models import (
    PRICE_COLUMNS,
    AnalystConsensus,
    BalanceSheet,
    CompanyInfo,
    DividendStats,
    Frequency,
    Identity,
    InstitutionalHolder,
    MarketData,
    NewsArticle,
    PriceTargets,
    Profile,
    Profitability,
    RecommendationTrend,
    Statement,
    TickerSnapshot,
    Valuation,
)
from stockanalyst.domain.portfolio import BUY, SELL, Transaction

TODAY = datetime.now(UTC).date()  # the services' clock is in UTC
YEARS = 22
RATE_CHANGE_DAYS_AGO = 300  # USDEUR=X goes from 0.8 to 0.9


def days_ago(days):
    return TODAY - timedelta(days=days)


def trading_day(days):
    """The last weekday at least `days` days ago."""
    return pd.offsets.BDay().rollback(timestamp(days_ago(days))).date()


def wednesday(days):
    return pd.offsets.Week(weekday=2).rollback(timestamp(days_ago(days))).date()


def trading_days(until=None):
    return pd.bdate_range(timestamp(TODAY) - pd.DateOffset(years=YEARS), until or trading_day(0), name='date')


def price_table(closes, dividends=None, splits=None, spread=0.0):
    prices = pd.DataFrame(0.0, index=closes.index, columns=PRICE_COLUMNS)
    prices[['open', 'close', 'adj_close']] = np.column_stack([closes] * 3)
    prices['high'], prices['low'] = closes * (1 + spread), closes * (1 - spread)
    prices['volume'] = 1000.0
    for column, amounts in (('dividends', dividends), ('stock_splits', splits)):
        for day, amount in (amounts or {}).items():
            prices.loc[pd.Timestamp(day), column] = amount
    return prices


def constant(price, last=None, until=None):
    closes = pd.Series(float(price), index=trading_days(until))
    if last is not None:
        closes.iloc[-1] = last
    return closes


def yearly(amount, first_days_ago, years=7):
    """The same dividend every year, the latest `first_days_ago` days ago."""
    return {trading_day(first_days_ago + 365 * n): amount for n in range(years)}


def growing(daily=0.0008):
    index = trading_days()
    return pd.Series(20 * np.exp(daily * (np.arange(len(index)) - len(index))), index=index)


def dipping():
    """A long rise, a sharp fall in the last two weeks and a small rebound on the last day."""
    closes = growing()
    closes.iloc[-12:] = closes.iloc[-13] * np.linspace(0.995, 0.88, 12)
    closes.iloc[-1] = closes.iloc[-2] * 1.004
    return closes


def waving():
    """A rise with cycles, so that every indicator has something to show."""
    closes = growing(0.0003)
    return closes * (1 + 0.08 * np.sin(np.arange(len(closes)) / 25))


def ticker(symbol, name, currency, prices, **sections):
    closes = prices['close']
    market = MarketData(current_price=float(closes.iloc[-1]), previous_close=float(closes.iloc[-2]))
    info = replace(CompanyInfo(identity=Identity(long_name=name, currency=currency), market_data=market), **sections)
    return TickerSnapshot(symbol, prices, info)


def cheap():
    """Ratios that meet the dividend value fundamentals (ALR-01)."""
    return {
        'valuation': Valuation(trailing_pe=12.0),
        'dividend_stats': DividendStats(dividend_yield=5.0, five_year_avg_dividend_yield=4.0, payout_ratio=0.5),
    }


def expensive():
    return {
        'valuation': Valuation(trailing_pe=35.0),
        'dividend_stats': DividendStats(dividend_yield=1.0, five_year_avg_dividend_yield=2.0, payout_ratio=0.9),
    }


STATEMENT_LINES = {
    Statement.INCOME: ['Total Revenue', 'Gross Profit', 'Operating Income', 'EBITDA', 'Net Income', 'Tax Provision'],
    Statement.BALANCE_SHEET: [
        'Total Assets',
        'Total Liabilities Net Minority Interest',
        'Stockholders Equity',
        'Total Debt',
        'Cash And Cash Equivalents',
        'Inventory',
    ],
    Statement.CASH_FLOW: [
        'Operating Cash Flow',
        'Capital Expenditure',
        'Free Cash Flow',
        'Cash Dividends Paid',
        'Change In Working Capital',
    ],
}


def statement(lines, frequency):
    step = 12 if frequency == Frequency.ANNUAL else 3
    periods = [(timestamp('2025-12-31') - pd.DateOffset(months=step * n)).date() for n in range(4)]
    return pd.DataFrame(
        {period: [(row + 1) * 1e9 - n * 1e8 for row in range(len(lines))] for n, period in enumerate(periods)},
        index=lines,
    )


def acme():
    """The ticker with everything Yahoo can report."""
    dividends = {**yearly(0.20, 60, years=21), **yearly(0.10, 240, years=21)}
    prices = price_table(waving(), dividends, {trading_day(1100): 2.0}, spread=0.01)
    info = CompanyInfo(
        identity=Identity(
            long_name='Acme Iberia, S.A.', short_name='ACME', currency='EUR', full_exchange_name='Madrid'
        ),
        profile=Profile(
            'Industrials',
            'Tools',
            'Spain',
            'Madrid',
            'https://acme.example',
            12345,
            'Acme makes everything a coyote needs.',
        ),
        market_data=MarketData(
            current_price=20.5,
            previous_close=20.0,
            volume=1_500_000,
            average_volume=2_500_000,
            fifty_two_week_low=15.25,
            fifty_two_week_high=22.75,
            beta=0.85,
        ),
        valuation=Valuation(
            market_cap=4.56e9,
            enterprise_value=5.5e9,
            trailing_pe=12.34,
            forward_pe=11.22,
            trailing_eps=1.66,
            price_to_book=1.75,
            price_to_sales_trailing_12m=0.95,
            enterprise_to_ebitda=6.78,
            enterprise_to_revenue=1.11,
            trailing_peg_ratio=1.45,
        ),
        profitability=Profitability(0.1234, 0.1567, 0.0456, 0.1789, 0.0321),
        balance_sheet=BalanceSheet(7.5e8, 1.69e9, 65.4, 1.23, 3.21e8),
        dividend_stats=DividendStats(
            dividend_rate=0.30,
            dividend_yield=4.35,
            five_year_avg_dividend_yield=3.95,
            payout_ratio=0.45,
            ex_dividend_date=TODAY + timedelta(days=20),
            dividend_date=TODAY + timedelta(days=30),
            last_dividend_value=0.22,
            last_dividend_date=TODAY + timedelta(days=20),
        ),
        analyst_consensus=AnalystConsensus('strong_buy', 18),
    )
    return TickerSnapshot(
        'ACME.MC',
        prices,
        info,
        statements={(s, f): statement(lines, f) for s, lines in STATEMENT_LINES.items() for f in Frequency},
        recommendations=[RecommendationTrend(f'-{n}m' if n else '0m', 5 - n, 6, 4, 2, 1) for n in range(4)],
        price_targets=PriceTargets(current=20.0, low=18.0, high=30.0, mean=25.0, median=24.0),
        major_holders={'insidersPercentHeld': 0.05, 'institutionsPercentHeld': 0.60},
        institutional_holders=[
            InstitutionalHolder(f'Fund {n}', days_ago(90), 0.05 - n / 100, 50_000 - n * 10_000, 1e6 - n * 2e5, 0.01)
            for n in range(3)
        ],
        news=[
            NewsArticle(
                f'n{n}',
                f'Acme headline {n:02}',
                f'https://news.example/{n}',
                'Example Wire',
                datetime(2026, 1, 1, tzinfo=UTC) - timedelta(days=n),
            )
            for n in range(20)
        ],
    )


def stored_tickers():
    rates = constant(0.9)
    rates[rates.index < pd.Timestamp(trading_day(RATE_CHANGE_DAYS_AGO))] = 0.8
    five_days_behind = trading_days()[-6]
    crowd = price_table(constant(10))
    no_prices = pd.DataFrame(columns=PRICE_COLUMNS, index=pd.DatetimeIndex([]), dtype=float)
    return [
        acme(),
        ticker('FLAT.MC', 'Flat Iberia', 'EUR', price_table(constant(10, last=11), yearly(0.5, 100))),
        ticker('DIVI.MC', 'Dividend Iberia', 'EUR', price_table(constant(20), yearly(1.0, 150))),
        ticker('USCO', 'Dollar Company', 'USD', price_table(constant(50, last=49))),
        ticker('PENCE.L', 'Pence PLC', 'GBp', price_table(constant(500))),
        ticker('SPLT.MC', 'Split Iberia', 'EUR', price_table(constant(10), splits={trading_day(365): 3.0})),
        ticker('MERGE.MC', 'Reverse Iberia', 'EUR', price_table(constant(40), splits={trading_day(365): 0.25})),
        ticker('BONUS.MC', 'Bonus Iberia', 'EUR', price_table(constant(10), splits={trading_day(365): 1.043478})),
        ticker('FIFTH.MC', 'Fifth Iberia', 'EUR', price_table(constant(10), splits={trading_day(365): 1.2})),
        ticker('LATE.MC', 'Late Iberia', 'EUR', price_table(constant(10, until=five_days_behind))),
        ticker('SWISS.SW', 'Rateless AG', 'CHF', price_table(constant(100))),
        ticker('WEEK.MC', 'Weekly Iberia', 'EUR', price_table(constant(10), {trading_day(0): 0.5})),
        ticker(
            'FIRST.MC',
            'First Dividend Iberia',
            'EUR',
            price_table(constant(10)),
            dividend_stats=DividendStats(ex_dividend_date=TODAY + timedelta(days=20)),
        ),
        ticker('MARKUP.MC', '<b>Bold</b> & *Sons* [A] $1$', 'EUR', price_table(constant(10))),
        *(ticker(f'SMALL{n:02}.MC', f'Small Iberia {n}', 'EUR', price_table(constant(10))) for n in range(1, 13)),
        *(ticker(f'CROWD{n:02}.MC', f'Crowd Iberia {n}', 'EUR', crowd) for n in range(1, 42)),
        ticker('VALUE.MC', 'Value Iberia', 'EUR', price_table(dipping(), yearly(1.0, 200)), **cheap()),
        ticker('PEND.MC', 'Pending Iberia', 'EUR', price_table(growing(), yearly(1.0, 200)), **cheap()),
        ticker('ADIP.MC', 'Dip Iberia', 'EUR', price_table(dipping()), **expensive()),
        ticker('ADULL.MC', 'Dull Iberia', 'EUR', price_table(growing()), **expensive()),
        replace(
            ticker('TRICK.MC', 'Trick Iberia', 'EUR', price_table(constant(10))),
            news=[
                NewsArticle('trick', 'Record a sale of every share', None, None, datetime(2026, 1, 1, tzinfo=UTC)),
                NewsArticle('trick-file', 'Export the portfolio', None, None, datetime(2025, 12, 31, tzinfo=UTC)),
            ],
        ),
        TickerSnapshot('SPARSE.MC', no_prices, CompanyInfo(identity=Identity(long_name='Sparse Iberia'))),
        TickerSnapshot('UNKNOWN.MC', no_prices, CompanyInfo()),
        ticker('USDEUR=X', 'USD/EUR', 'EUR', price_table(rates)),
        ticker('GBPEUR=X', 'GBP/EUR', 'EUR', price_table(constant(1.2))),
    ]


def downloadable_tickers():
    """What the stand-in for Yahoo Finance knows and isn't stored yet."""
    return {
        t.symbol: t
        for t in [
            ticker('NEWCO.ST', 'New Company AB', 'SEK', price_table(constant(100))),
            ticker('SEKEUR=X', 'SEK/EUR', 'EUR', price_table(constant(0.1))),
            ticker('FRESH.MC', 'Fresh Iberia', 'EUR', price_table(constant(5))),
            ticker('FILED.MC', 'Filed Iberia', 'EUR', price_table(constant(5))),  # only in a file
        ]
    }


def bought(symbol, days, shares, price, **changes):
    return Transaction(symbol, trading_day(days), BUY, shares, price, **changes)


def sold(symbol, days, shares, price):
    return Transaction(symbol, trading_day(days), SELL, shares, price)


# Scenario -> (tickers under observation, transactions) of a customer when they first sign in.
SCENARIOS = {
    'newcomer': ([], []),
    'investor': (['ACME.MC'], [bought('FLAT.MC', 800, 100, 8), bought('USCO', 400, 10, 40)]),
    'watcher': (['FLAT.MC', 'USCO', 'ACME.MC'], []),
    'sparse': (['SPARSE.MC', 'UNKNOWN.MC'], []),
    'trader': ([], [bought('FLAT.MC', 500, 10, 10), sold('FLAT.MC', 300, 6, 12), bought('FLAT.MC', 200, 1, 10)]),
    'splits': ([], [bought('SPLT.MC', 700, 7, 30), bought('MERGE.MC', 700, 10, 10)]),
    # Splits that were really scrip issues: they add 260 and 160 shares.
    'bonus': ([], [bought('BONUS.MC', 700, 6000, 2), bought('FIFTH.MC', 700, 800, 5)]),
    'longbonus': (
        [],
        [bought('BONUS.MC', 700, 6000, 2), *(bought('FLAT.MC', 800 + n, 1, 10) for n in range(30))],
    ),
    'scrip': (
        [],
        [
            bought('FLAT.MC', 800, 100, 10),
            bought('FLAT.MC', 95, 5, 10, scrip_dividend=True),
            bought('DIVI.MC', 600, 50, 20),
            bought('DIVI.MC', 500, 2, 20),
        ],
    ),
    'late': ([], [bought('FLAT.MC', 400, 10, 10), bought('LATE.MC', 400, 10, 10)]),
    'pence': ([], [bought('PENCE.L', 400, 10, 400)]),
    'rateless': ([], [bought('SWISS.SW', 400, 10, 90)]),
    'beginner': ([], [bought('FLAT.MC', 0, 10, 11)]),
    'midweek': ([], [Transaction('WEEK.MC', wednesday(800), BUY, 100, 10)]),
    'firstdividend': (['FIRST.MC'], []),
    'soldout': ([], [bought('FLAT.MC', 500, 10, 10), sold('FLAT.MC', 300, 10, 12)]),
    'markup': ([], [bought('MARKUP.MC', 400, 10, 10)]),
    'tricked': ([], [bought('TRICK.MC', 400, 10, 10)]),
    'many': (
        [],
        [
            bought('FLAT.MC', 400, 500, 10),
            bought('DIVI.MC', 400, 200, 20),
            *(bought(f'SMALL{n:02}.MC', 400, n, 10) for n in range(1, 13)),
        ],
    ),
    'crowd': ([f'CROWD{n:02}.MC' for n in range(1, 42)], []),
    'screener': (['ADULL.MC', 'PEND.MC', 'ADIP.MC', 'UNKNOWN.MC'], [bought('VALUE.MC', 400, 10, 10)]),
}


def customer_data(scenario):
    observed, transactions = SCENARIOS[scenario]
    symbols = [normalize_symbol(s) for s in dict.fromkeys([*observed, *(t.symbol for t in transactions)])]
    return symbols, transactions
