"""Driven adapter: MarketDataProvider backed by Yahoo Finance through yfinance."""

import logging
import math
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from urllib.parse import quote

import pandas as pd
import yfinance as yf
from yfinance.data import YfData
from yfinance.exceptions import YFRateLimitError

from stockanalyst.domain.errors import MarketDataUnavailable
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
    section_types,
)

log = logging.getLogger(__name__)

HISTORY_YEARS = 100
REFUSALS = (401, 403)
CHART_URL = 'https://query2.finance.yahoo.com/v8/finance/chart/'

# yfinance history() column -> domain price column.
PRICE_RENAMES = dict(
    zip(['Open', 'High', 'Low', 'Close', 'Adj Close', 'Volume', 'Dividends', 'Stock Splits'], PRICE_COLUMNS)
)

# Ticker.info key -> domain field, per CompanyInfo section.
INFO_KEYS = {
    Identity: {
        'longName': 'long_name',
        'shortName': 'short_name',
        'quoteType': 'quote_type',
        'currency': 'currency',
        'exchange': 'exchange',
        'fullExchangeName': 'full_exchange_name',
    },
    Profile: {
        'sector': 'sector',
        'industry': 'industry',
        'country': 'country',
        'city': 'city',
        'website': 'website',
        'fullTimeEmployees': 'full_time_employees',
        'longBusinessSummary': 'long_business_summary',
    },
    MarketData: {
        'currentPrice': 'current_price',
        'regularMarketPrice': 'regular_market_price',
        'previousClose': 'previous_close',
        'regularMarketPreviousClose': 'regular_market_previous_close',
        'volume': 'volume',
        'regularMarketVolume': 'regular_market_volume',
        'averageVolume': 'average_volume',
        'fiftyTwoWeekLow': 'fifty_two_week_low',
        'fiftyTwoWeekHigh': 'fifty_two_week_high',
        'beta': 'beta',
    },
    Valuation: {
        'marketCap': 'market_cap',
        'enterpriseValue': 'enterprise_value',
        'trailingPE': 'trailing_pe',
        'forwardPE': 'forward_pe',
        'trailingEps': 'trailing_eps',
        'priceToBook': 'price_to_book',
        'priceToSalesTrailing12Months': 'price_to_sales_trailing_12m',
        'enterpriseToEbitda': 'enterprise_to_ebitda',
        'enterpriseToRevenue': 'enterprise_to_revenue',
        'trailingPegRatio': 'trailing_peg_ratio',
    },
    Profitability: {
        'profitMargins': 'profit_margins',
        'operatingMargins': 'operating_margins',
        'returnOnAssets': 'return_on_assets',
        'returnOnEquity': 'return_on_equity',
        'revenueGrowth': 'revenue_growth',
    },
    BalanceSheet: {
        'totalCash': 'total_cash',
        'totalDebt': 'total_debt',
        'debtToEquity': 'debt_to_equity',
        'currentRatio': 'current_ratio',
        'freeCashflow': 'free_cashflow',
    },
    DividendStats: {
        'dividendRate': 'dividend_rate',
        'dividendYield': 'dividend_yield',
        'fiveYearAvgDividendYield': 'five_year_avg_dividend_yield',
        'payoutRatio': 'payout_ratio',
        'exDividendDate': 'ex_dividend_date',
        'dividendDate': 'dividend_date',
        'lastDividendValue': 'last_dividend_value',
        'lastDividendDate': 'last_dividend_date',
    },
    AnalystConsensus: {
        'recommendationKey': 'recommendation_key',
        'numberOfAnalystOpinions': 'number_of_analyst_opinions',
    },
}

# DividendStats fields that Ticker.info gives as Unix timestamps.
DIVIDEND_DATES = ['ex_dividend_date', 'dividend_date', 'last_dividend_date']

# yfinance Ticker attribute -> (statement, frequency).
STATEMENT_ATTRIBUTES = {
    'income_stmt': (Statement.INCOME, Frequency.ANNUAL),
    'quarterly_income_stmt': (Statement.INCOME, Frequency.QUARTERLY),
    'balance_sheet': (Statement.BALANCE_SHEET, Frequency.ANNUAL),
    'quarterly_balance_sheet': (Statement.BALANCE_SHEET, Frequency.QUARTERLY),
    'cashflow': (Statement.CASH_FLOW, Frequency.ANNUAL),
    'quarterly_cashflow': (Statement.CASH_FLOW, Frequency.QUARTERLY),
}


def clean(value):
    """Turn NaN into None and numpy/pandas scalars into plain Python values."""
    if value is None or value is pd.NaT:
        return None
    if hasattr(value, 'item'):  # numpy scalar
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


class YFinanceProvider:
    def fetch(self, symbol):
        t = yf.Ticker(symbol)
        try:
            prices = self._prices(t)
        except Exception as e:
            forget_answers()
            if isinstance(e, MarketDataUnavailable):
                raise
            if not isinstance(e, YFRateLimitError):  # no network, a timeout, or an answer that makes no sense
                log.warning('%s: Yahoo gave no useful answer', symbol, exc_info=True)
            raise MarketDataUnavailable(symbol, 'limit' if isinstance(e, YFRateLimitError) else 'no_answer') from e
        if prices.empty:
            return TickerSnapshot(symbol, prices)

        info = self._get(t, 'info')
        targets = self._get(t, 'analyst_price_targets')
        return TickerSnapshot(
            symbol=symbol,
            prices=prices,
            info=company_info(info) if info else None,
            statements={
                key: statement(df)
                for attr, key in STATEMENT_ATTRIBUTES.items()
                if (df := self._get(t, attr)) is not None and not df.empty
            },
            recommendations=recommendations(self._get(t, 'recommendations')),
            price_targets=PriceTargets(
                **{k: clean(targets.get(k)) for k in ['current', 'low', 'high', 'mean', 'median']}
            )
            if targets
            else None,
            major_holders=major_holders(self._get(t, 'major_holders')),
            institutional_holders=institutional_holders(self._get(t, 'institutional_holders')),
            news=[a for item in self._get(t, 'news') or [] if (a := news_article(item))],
        )

    @staticmethod
    def _prices(t):
        end = datetime.now(UTC)  # yfinance takes a time without a zone as that of the exchange
        try:
            data = t.history(start=end - timedelta(days=365 * HISTORY_YEARS), end=end, auto_adjust=False)
        except YFRateLimitError:
            raise
        except Exception:  # often about something that yfinance asked for later, which hides the first failure
            log.warning('%s: yfinance failed', t.ticker, exc_info=True)
            data = pd.DataFrame()
        if data.empty:
            check_unknown(t.ticker)
            return pd.DataFrame(columns=PRICE_COLUMNS, index=pd.DatetimeIndex([]))
        data = data[data['Close'].notna()].rename(columns=PRICE_RENAMES)[PRICE_COLUMNS]
        # Exchange-local midnight -> naive trade date.
        data.index = pd.DatetimeIndex(data.index.tz_localize(None).normalize(), name='date')
        return data

    @staticmethod
    def _get(t, attr):
        """A Ticker attribute, or None if yfinance can't provide it (e.g. fundamentals for crypto)."""
        try:
            return getattr(t, attr)
        except Exception as e:
            log.info('%s: %s not available (%s)', t.ticker, attr, type(e).__name__)
            log.debug('%s: reading %s failed', t.ticker, attr, exc_info=True)
            return None


def forget_answers():
    """yfinance 1.7 keeps the answers to some requests, also the failed ones: trying again would get the same one."""
    YfData().cache_get.cache_clear()


def check_unknown(symbol):
    """yfinance gives nothing for an unknown symbol, and for almost any failure too. So Yahoo is asked directly,
    and unless it says that there is no such symbol, or that it has no prices, this raises MarketDataUnavailable."""
    response = YfData().get(
        f'{CHART_URL}{quote(symbol, safe="")}', params={'range': 'max', 'interval': '3mo'}, timeout=10
    )
    if response.status_code in REFUSALS:
        log.error('%s: Yahoo refuses the requests (%s). If it goes on, update yfinance', symbol, response.status_code)
        raise MarketDataUnavailable(symbol, 'refused')
    chart = response.json()['chart']
    if response.status_code == 404 and chart['error']['code'] == 'Not Found':
        return
    if response.status_code != 200 or chart['error'] or chart['result'][0].get('timestamp'):
        log.warning('%s: Yahoo answered %s, %s', symbol, response.status_code, chart['error'])
        raise MarketDataUnavailable(symbol, 'no_answer')


# ---------------------------------------------------------------------------
# yfinance objects -> domain objects
# ---------------------------------------------------------------------------


def company_info(info):
    sections = {}
    for section_type, keys in INFO_KEYS.items():
        values = {name: clean(info.get(key)) for key, name in keys.items()}
        if section_type is DividendStats:
            for name in DIVIDEND_DATES:
                if values[name]:
                    values[name] = datetime.fromtimestamp(values[name], UTC).date()
        sections[section_type] = section_type(**values)
    return replace(CompanyInfo(), **{name: sections[kind] for name, kind in section_types().items()})


def statement(df):
    df = df.copy()
    df.columns = [c.date() for c in df.columns]
    return df


def recommendations(df):
    if df is None or df.empty:
        return []
    return [
        RecommendationTrend(
            r['period'], *(int(r.get(c, 0)) for c in ['strongBuy', 'buy', 'hold', 'sell', 'strongSell'])
        )
        for _, r in df.iterrows()
    ]


def major_holders(df):
    if df is None or df.empty:
        return {}
    return {breakdown: float(value) for breakdown, value in df['Value'].items() if pd.notna(value)}


def institutional_holders(df):
    if df is None or df.empty:
        return []
    return [
        InstitutionalHolder(
            holder=r['Holder'],
            date_reported=r['Date Reported'].date() if pd.notna(r['Date Reported']) else None,
            pct_held=clean(r.get('pctHeld')),
            shares=clean(r.get('Shares')),
            value=clean(r.get('Value')),
            pct_change=clean(r.get('pctChange')),
        )
        for _, r in df.iterrows()
    ]


def news_article(item):
    """A yfinance news item ({'id', 'content': {...}}), or None if it has no id or title."""
    content = item.get('content') or {}
    if not item.get('id') or not content.get('title'):
        return None
    published = content.get('pubDate')
    return NewsArticle(
        id=item['id'],
        title=content['title'],
        url=(content.get('canonicalUrl') or content.get('clickThroughUrl') or {}).get('url'),
        provider=(content.get('provider') or {}).get('displayName'),
        published_at=datetime.fromisoformat(published) if published else None,
        summary=content.get('summary'),
    )
