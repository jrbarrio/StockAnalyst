"""Driving adapter: the Streamlit dashboard. Customers sign in with Google (Streamlit's built-in OpenID Connect
support, configured in .streamlit/secrets.toml), keep their own list of tickers and browse one ticker at a time.
It only talks to the application services."""
import re
from collections import Counter
from datetime import date, datetime
from itertools import batched

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from stockanalyst.adapters import theme
from stockanalyst.adapters.components.alerts_grid import Mark, alerts_grid
from stockanalyst.adapters.components.holdings_map import Tile, holdings_map
from stockanalyst.bootstrap import build_services
from stockanalyst.domain.customers import VerifiedIdentity
from stockanalyst.domain.dividends import ESTIMATED
from stockanalyst.domain.screening import ALL_MET, FUNDAMENTAL, MIN_TIMING, NOT_MET, TIMING, TIMING_PENDING
from stockanalyst.domain.portfolio import (
    BUY, CASH, SCRIP, SELL, OversoldError, chart_dates, group_projection, projection_end,
)
from stockanalyst.domain.errors import (
    ExchangeRateNotLoaded, StorageUnavailable, TickerNotFound, TickerNotLoaded,
)
from stockanalyst.domain.models import Frequency, Statement

CACHE_TTL = 15 * 60  # seconds
SIDEBAR_WIDTH = 350  # pixels: two figures fit side by side
AUTH_PROVIDER = 'google'  # [auth.google] section of .streamlit/secrets.toml

# Chart period button label -> service period code.
PERIODS = {
    '1M': '1mo',
    '3M': '3mo',
    '6M': '6mo',
    'YTD': 'ytd',
    '1Y': '1y',
    '2Y': '2y',
    '5Y': '5y',
    '10Y': '10y',
    'Max': 'max',
}

PRICE_LABELS = {'open': 'Open', 'high': 'High', 'low': 'Low', 'close': 'Close', 'adj_close': 'Adj Close',
                'volume': 'Volume'}

STATEMENTS = {'Income statement': Statement.INCOME, 'Balance sheet': Statement.BALANCE_SHEET,
              'Cash flow': Statement.CASH_FLOW}

STATEMENT_HIGHLIGHTS = {
    Statement.INCOME: ['Total Revenue', 'Gross Profit', 'Operating Income', 'EBITDA', 'Net Income'],
    Statement.BALANCE_SHEET: ['Total Assets', 'Total Liabilities Net Minority Interest', 'Stockholders Equity',
                              'Total Debt', 'Cash And Cash Equivalents'],
    Statement.CASH_FLOW: ['Operating Cash Flow', 'Capital Expenditure', 'Free Cash Flow', 'Cash Dividends Paid'],
}

# Portfolio chart views.
PORTFOLIO_VIEWS = {
    'Total value': 'the combined value of your stocks each day, that value plus the dividends collected so far, '
                   'the money you have put in, and the dividends collected',
    'By stock': 'the same value split by stock',
    'Gain': 'value plus dividends collected minus net invested: what you have earned so far',
}

# RecommendationTrend field -> legend label.
RATINGS = {'strong_buy': 'Strong buy', 'buy': 'Buy', 'hold': 'Hold', 'sell': 'Sell', 'strong_sell': 'Strong sell'}


# ---------------------------------------------------------------------------
# Service access. The app reads the database; update_db.py refreshes the data, and only adding a ticker downloads it.
# Query results are cached; the cache is cleared whenever the user changes data.
# ---------------------------------------------------------------------------

@st.cache_resource
def services():
    return build_services()


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def load(query, symbol, *args):
    """Run a TickerService query method by name, e.g. load('price_history', 'TEF.MC', '1y')."""
    return getattr(services().tickers, query)(symbol, *args)


def safe(query, symbol, *args):
    """load() that returns None instead of raising, so one missing section doesn't break the page. Without a database
    it does raise: every section would wait for a connection before failing."""
    try:
        return load(query, symbol, *args)
    except StorageUnavailable:
        raise
    except Exception as e:
        st.caption(f'Not available ({type(e).__name__})')
        return None


def is_empty(obj):
    return obj is None or (hasattr(obj, 'empty') and obj.empty) or (isinstance(obj, (dict, list)) and not obj)


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------

def fmt_big(value, currency=''):
    if value is None:
        return '–'
    for divisor, suffix in ((1e12, 'T'), (1e9, 'B'), (1e6, 'M'), (1e3, 'K')):
        if abs(value) >= divisor:
            return f'{value / divisor:,.2f}{suffix} {currency}'.strip()
    return f'{value:,.2f} {currency}'.strip()


def fmt_num(value, digits=2):
    return '–' if value is None else f'{value:,.{digits}f}'


def plain(text):
    """Text from outside, such as a company name, that Markdown must show as it is."""
    return re.sub(r'([\\`*_\[\]$~:<>#|])', r'\\\1', text)


def fmt_pct(value, already_percent=False):
    if value is None:
        return '–'
    return f'{value if already_percent else value * 100:.2f}%'


# ---------------------------------------------------------------------------
# Sections
# ---------------------------------------------------------------------------

def render_header(symbol, info, price_date=None):
    st.title(info.display_name(symbol))
    st.caption(' · '.join(filter(None, [
        symbol, info.identity.exchange_name, info.identity.currency, info.profile.sector, info.profile.industry,
        f'Prices as of {price_date:%d %b %Y}' if price_date else None,
    ])))


def render_key_figures(info):
    market, valuation = info.market_data, info.valuation
    price, prev = market.price, market.last_close
    delta = None
    if price is not None and prev:
        change = price - prev
        delta = f'{change:+,.2f} ({change / prev:+.2%})'

    st.divider()
    st.container(key='main_figure').metric('Price', fmt_num(price), delta)
    metric_pairs({
        '52-week low': fmt_num(market.fifty_two_week_low),
        '52-week high': fmt_num(market.fifty_two_week_high),
        'Volume': fmt_big(market.last_volume),
        'Avg volume': fmt_big(market.average_volume),
    })
    st.divider()
    metric_pairs({
        'Market cap': fmt_big(valuation.market_cap),
        'Dividend yield': fmt_pct(info.dividend_stats.dividend_yield, already_percent=True),
        'P/E (trailing)': fmt_num(valuation.trailing_pe),
        'P/E (forward)': fmt_num(valuation.forward_pe),
        'EPS (trailing)': fmt_num(valuation.trailing_eps),
        'Price / book': fmt_num(valuation.price_to_book),
        'Beta': fmt_num(market.beta),
    })


def metric_pairs(figures):
    """Figures two to a line, as they fit in the sidebar."""
    for pair in batched(figures.items(), 2):
        for col, (label, value) in zip(st.columns(2), pair):
            col.metric(label, value)


def render_at_a_glance(symbol, info, item):
    """The answers looked for most often, beside the tabs. It uses only the cached ticker queries: valuing the
    portfolio would slow the page down."""
    currency = info.identity.currency or ''
    screen = safe('dividend_screen', symbol)
    analysis = safe('technical_analysis', symbol)
    upcoming = safe('next_dividend', symbol)
    signals = analysis.signals if analysis else None

    with st.container(border=True, key='at_a_glance'):
        st.markdown(f'**At a glance**  \n{verdict_text(screen.verdict) if screen else "–"}')
        for label, group in [('Timing signals', TIMING), ('Fundamentals', FUNDAMENTAL)]:
            fact(label, '{} of {}'.format(*criteria_met(screen, group)) if screen else '–')
        st.divider()
        fact('Trend', signals.trend.title() if signals else '–')
        fact('RSI (14)', f'{signals.rsi:.1f}, {signals.rsi_zone}' if signals and signals.rsi is not None else '–')
        fact('12-month technical target', target_text(signals, currency) if signals else '–')
        st.divider()
        fact('Next dividend' + (' (estimated)' if upcoming and upcoming.source == ESTIMATED else ''),
             f'{upcoming.per_share:,.4f} {currency}' if upcoming and upcoming.per_share is not None else '–')
        fact('Ex-dividend date', f'{upcoming.ex_date:%d %b %Y}' if upcoming and upcoming.ex_date else '–')
        st.divider()
        fact('You hold', holding_text(item))
        st.caption('A mechanical check of your criteria and a reading of past prices, not investment advice.')


def fact(label, value):
    st.markdown(f':small[:gray[{label}]]  \n**{value}**')


def target_text(signals, currency):
    if signals.target is None:
        return '–'
    return f'{fmt_num(signals.target)} {currency}' + (f' ({signals.target / signals.price - 1:+.1%})'
                                                      if signals.price else '')


def holding_text(item):
    if not item.owned:
        return 'No shares'
    return f'{item.shares:,.8g} shares' + (f', {item.value:,.2f} {item.currency or ""}' if item.value else '')


def criteria_met(screen, group):
    """(how many criteria of the group are met, how many there are)."""
    criteria = screen.group(group)
    return sum(bool(c.met) for c in criteria), len(criteria)


def verdict_text(verdict):
    color = {ALL_MET: 'green', TIMING_PENDING: 'orange', NOT_MET: 'red'}[verdict]
    return f':{color}[**{verdict.capitalize()}**]'


def render_chart(symbol):
    period_label = st.segmented_control('Period', list(PERIODS), default='1Y')
    left, right = st.columns(2)
    chart_type = left.radio('Chart', ['Candles', 'Line'], horizontal=True)
    overlays = right.multiselect('Moving averages', ['SMA 20', 'SMA 50', 'SMA 200'], default=['SMA 50', 'SMA 200'])

    visible = safe('price_history', symbol, PERIODS[period_label or '1Y'])
    if is_empty(visible):
        st.info('No price history returned for this period.')
        return
    start = visible.index[0]

    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.75, 0.25], vertical_spacing=0.03)
    if chart_type == 'Candles':
        fig.add_trace(go.Candlestick(
            x=visible.index, open=visible['open'], high=visible['high'], low=visible['low'],
            close=visible['close'], name='Price', increasing_line_color=theme.RISE,
            decreasing_line_color=theme.FALL), row=1, col=1)
    else:
        fig.add_trace(go.Scatter(x=visible.index, y=visible['close'], name='Close', mode='lines',
                                 line={'color': theme.VALUE}), row=1, col=1)

    # Averages use full daily history so long windows start at the left edge of the chart.
    closes = safe('daily_closes', symbol) if overlays else None
    for label in overlays if not is_empty(closes) else []:
        window = int(label.split()[1])
        sma = closes.rolling(window).mean()
        sma = sma[sma.index >= start]
        fig.add_trace(go.Scatter(x=sma.index, y=sma, name=label, mode='lines',
                                 line={'width': 1.2, 'color': theme.AVERAGES[label]}), row=1, col=1)

    fig.add_trace(go.Bar(x=visible.index, y=visible['volume'], name='Volume', marker_color=theme.VOLUME),
                  row=2, col=1)
    fig.update_layout(height=620, xaxis_rangeslider_visible=False, margin={'l': 10, 'r': 10, 't': 10, 'b': 10},
                      legend={'orientation': 'h', 'y': 1.02, 'x': 0})
    st.plotly_chart(fig, width='stretch')

    first, last = visible['close'].iloc[0], visible['close'].iloc[-1]
    cols = st.columns(4)
    cols[0].metric('Return over period', f'{last / first - 1:+.2%}')
    cols[1].metric('High', fmt_num(visible['high'].max()))
    cols[2].metric('Low', fmt_num(visible['low'].min()))
    cols[3].metric('Last close', fmt_num(last), help=f'{visible.index[-1]:%Y-%m-%d}')

    with st.expander('Price table'):
        table = visible.sort_index(ascending=False).rename(columns=PRICE_LABELS).rename_axis('Date')
        st.dataframe(table, width='stretch')


def render_technical(symbol, currency):
    analysis = safe('technical_analysis', symbol)
    if analysis is None:
        st.info('No price history to analyse.')
        return
    s, risk = analysis.signals, analysis.risk
    currency = currency or ''

    def price(value):
        return f'{fmt_num(value)} {currency}'.strip() if value is not None else '–'

    def since(days, what):
        return f'{what} {days} trading days ago' if days is not None else None

    cols = [*st.columns(3), *st.columns(3)]
    cols[0].metric('Trend', s.trend.title(), help=f'Price {price(s.price)} against SMA 50 {price(s.sma50)} and '
                   f'SMA 200 {price(s.sma200)}. Bullish: above both; bearish: below them; mixed: in between.')
    cols[1].metric('RSI (14)', fmt_num(s.rsi, 1), s.rsi_zone.title(), delta_color='off',
                   help='Relative Strength Index: above 70 overbought, below 30 oversold.')
    cols[2].metric('ADX (14)', fmt_num(s.adx, 1), s.adx_strength.capitalize(), delta_color='off',
                   help='Average Directional Index, the strength of the trend whatever its direction: 25 or more '
                        'is a strong trend, under 20 a weak one.')
    cols[3].metric('EMA 12/26', s.ema_signal.title(), since(s.ema_cross_days, 'Crossed'), delta_color='off',
                   help='Short-term momentum: bullish while the 12-day EMA is above the 26-day EMA.')
    cols[4].metric('Bollinger (20, 2σ)', s.bb_position.capitalize(), delta_color='off',
                   help=f'Bands {price(s.bb_lower)} – {price(s.bb_upper)}, middle {price(s.bb_middle)}.')
    cols[5].metric('Technical target (12M)', price(s.target), f'{s.target / s.price - 1:+.1%}' if s.price else None,
                   help=f'1-year range {price(s.year_low)} – {price(s.year_high)}. Bullish trend: the 1-year high; '
                        'otherwise the 50% Fibonacci retracement of that range.')

    st.markdown(analysis.summary)
    render_screen(safe('dividend_screen', symbol))
    if analysis.key_risk:
        st.markdown(f'**Key risk:** {analysis.key_risk}')
    if analysis.catalyst:
        st.markdown(f'**Catalyst:** {analysis.catalyst}')

    period_label = st.segmented_control('Period', list(PERIODS), default='1Y', key='technical_period') or '1Y'
    ind = safe('indicators', symbol, PERIODS[period_label])
    if not is_empty(ind):
        fig = make_subplots(rows=3, cols=1, shared_xaxes=True, row_heights=[0.6, 0.2, 0.2], vertical_spacing=0.04)
        band = {'width': 0.8, 'color': theme.BAND}
        fig.add_trace(go.Scatter(x=ind.index, y=ind['bb_upper'], name='Bollinger upper', line=band), row=1, col=1)
        fig.add_trace(go.Scatter(x=ind.index, y=ind['bb_lower'], name='Bollinger lower', line=band, fill='tonexty',
                                 fillcolor=theme.BAND_AREA), row=1, col=1)
        fig.add_trace(go.Scatter(x=ind.index, y=ind['close'], name='Close',
                                 line={'width': 1.6, 'color': theme.VALUE}), row=1, col=1)
        for column, label in [('ema12', 'EMA 12'), ('ema26', 'EMA 26'), ('sma50', 'SMA 50'), ('sma200', 'SMA 200')]:
            fig.add_trace(go.Scatter(x=ind.index, y=ind[column], name=label,
                                     line={'width': 1.1, 'color': theme.AVERAGES[label]}), row=1, col=1)
        fig.add_trace(go.Scatter(x=ind.index, y=ind['rsi'], name='RSI 14', line={'color': theme.RSI}),
                      row=2, col=1)
        for level in (30, 70):
            fig.add_hline(y=level, line={'dash': 'dot', 'width': 1, 'color': theme.NEUTRAL}, row=2, col=1)
        fig.add_trace(go.Scatter(x=ind.index, y=ind['adx'], name='ADX 14', line={'color': theme.ADX}), row=3, col=1)
        fig.add_hline(y=25, line={'dash': 'dot', 'width': 1, 'color': theme.NEUTRAL}, row=3, col=1)
        fig.update_yaxes(title_text='RSI', range=[0, 100], row=2, col=1)
        fig.update_yaxes(title_text='ADX', row=3, col=1)
        fig.update_layout(height=760, margin={'l': 10, 'r': 10, 't': 10, 'b': 10},
                          legend={'orientation': 'h', 'y': 1.03, 'x': 0})
        st.plotly_chart(fig, width='stretch')

    if risk is not None:
        st.subheader('Risk (last 12 months)')
        cols = [*st.columns(3), *st.columns(3)]
        cols[0].metric('Return', f'{risk.annual_return:+.1%}')
        cols[1].metric('Volatility', f'{risk.volatility:.1%}', help='Annualized standard deviation of daily returns')
        cols[2].metric('Sharpe ratio', fmt_num(risk.sharpe), help='Return / volatility (risk-free rate 0)')
        cols[3].metric('Sortino ratio', fmt_num(risk.sortino),
                       help='Return / annualized volatility of the down days only')
        cols[4].metric('Max drawdown', f'{risk.max_drawdown:.1%}', help='Largest fall from a previous high')
        cols[5].metric('Avg drawdown', f'{risk.avg_drawdown_days:.0f} days' if risk.avg_drawdown_days else '–',
                       help='Average length of the periods below a previous high, in trading days')
    st.caption(f'Indicators on daily closes up to {s.as_of:%d %b %Y}, computed with TA-Lib. A reading of past '
               'prices, not investment advice.')


def render_screen(result):
    """Which of the criteria for undervalued stocks with continuous dividends the stock meets."""
    if result is None:
        return
    fundamentals, timing = result.group(FUNDAMENTAL), result.group(TIMING)
    counts = ('{}/{} fundamentals, '.format(*criteria_met(result, FUNDAMENTAL))
              + '{}/{} timing signals'.format(*criteria_met(result, TIMING)))
    with st.container(border=True):
        st.markdown(f'**Dividend value criteria:** {verdict_text(result.verdict)} ({counts})')
        left, right = st.columns(2)
        for col, title, criteria in [(left, 'Fundamentals (all needed)', fundamentals),
                                     (right, f'Timing (at least {MIN_TIMING})', timing)]:
            col.markdown(f'**{title}**')
            for c in criteria:
                mark = ':green[✓]' if c.met else ':gray[–]' if c.met is None else ':red[✗]'
                col.markdown(f'{mark} {c.name} :gray[· {c.detail}]')
        st.caption('A mechanical check of your criteria for undervalued stocks with continuous dividends, not '
                   'investment advice.')


def render_profile(info):
    profile = info.profile
    left, right = st.columns([2, 1])
    with left:
        st.subheader('Business summary')
        st.write(profile.long_business_summary or 'No summary available.')
        if profile.website:
            st.markdown(f'[{profile.website}]({profile.website})')
    with right:
        st.subheader('Company')
        facts = {
            'Sector': profile.sector,
            'Industry': profile.industry,
            'Country': profile.country,
            'City': profile.city,
            'Employees': f'{profile.full_time_employees:,}' if profile.full_time_employees else None,
        }
        st.table(pd.Series({k: v for k, v in facts.items() if v}, name='').to_frame())

    st.subheader('Key statistics')
    valuation, profitability, balance = info.valuation, info.profitability, info.balance_sheet
    stats = {
        'Valuation': {
            'Enterprise value': fmt_big(valuation.enterprise_value),
            'EV / EBITDA': fmt_num(valuation.enterprise_to_ebitda),
            'EV / revenue': fmt_num(valuation.enterprise_to_revenue),
            'Price / sales': fmt_num(valuation.price_to_sales_trailing_12m),
            'PEG ratio': fmt_num(valuation.trailing_peg_ratio),
        },
        'Profitability': {
            'Profit margin': fmt_pct(profitability.profit_margins),
            'Operating margin': fmt_pct(profitability.operating_margins),
            'Return on assets': fmt_pct(profitability.return_on_assets),
            'Return on equity': fmt_pct(profitability.return_on_equity),
            'Revenue growth': fmt_pct(profitability.revenue_growth),
        },
        'Balance sheet': {
            'Total cash': fmt_big(balance.total_cash),
            'Total debt': fmt_big(balance.total_debt),
            'Debt / equity': fmt_num(balance.debt_to_equity),
            'Current ratio': fmt_num(balance.current_ratio),
            'Free cash flow': fmt_big(balance.free_cashflow),
        },
    }
    for col, (title, values) in zip(st.columns(3), stats.items()):
        col.markdown(f'**{title}**')
        col.table(pd.Series(values, name='').to_frame())


def render_financials(symbol):
    c1, c2 = st.columns([2, 1])
    statement = STATEMENTS[c1.radio('Statement', list(STATEMENTS), horizontal=True)]
    frequency = Frequency(c2.radio('Frequency', ['Annual', 'Quarterly'], horizontal=True).lower())

    df = safe('statement', symbol, statement, frequency)
    if is_empty(df):
        st.info('No data returned for this statement.')
        return
    df = df.copy()
    df.columns = [c.strftime('%Y-%m-%d') for c in df.columns]

    rows = [r for r in STATEMENT_HIGHLIGHTS[statement] if r in df.index]
    if rows:
        chart_df = df.loc[rows, ::-1].T.astype(float)
        fig = go.Figure([go.Bar(x=chart_df.index, y=chart_df[r], name=r, marker_color=color)
                         for r, color in zip(rows, theme.HOLDING_COLORS)])
        fig.update_layout(barmode='group', height=380, xaxis_type='category', margin={'l': 10, 'r': 10, 't': 10, 'b': 10},
                          legend={'orientation': 'h', 'y': 1.1, 'x': 0})
        st.plotly_chart(fig, width='stretch')

    st.dataframe(df.style.format(lambda v: fmt_big(v) if isinstance(v, (int, float)) and pd.notna(v) else '–'),
                 width='stretch', height=500)


def render_dividends(symbol, info):
    dividends = safe('dividends', symbol)
    splits = safe('splits', symbol)
    stats = info.dividend_stats

    if is_empty(dividends):
        st.info('No dividend history.')
    else:
        render_dividend_chart(symbol, dividends)

        cols = st.columns(5)
        cols[0].metric('Last dividend', fmt_num(dividends.iloc[-1], 4), help=f'{dividends.index[-1]:%Y-%m-%d}')
        cols[1].metric('Annual rate', fmt_num(stats.dividend_rate, 4))
        cols[2].metric('5y avg yield', fmt_pct(stats.five_year_avg_dividend_yield, already_percent=True))
        cols[3].metric('Payout ratio', fmt_pct(stats.payout_ratio))
        cols[4].metric('Ex-dividend date', f'{stats.ex_dividend_date:%Y-%m-%d}' if stats.ex_dividend_date else '–')
        render_next_dividend(safe('next_dividend', symbol), info.identity.currency)

        with st.expander('All dividend payments'):
            table = dividends.sort_index(ascending=False).rename('Dividend').to_frame()
            table.index = table.index.strftime('%Y-%m-%d')
            st.dataframe(table, width='stretch')

    st.subheader('Splits')
    if is_empty(splits):
        st.write('No splits recorded.')
    else:
        table = splits.sort_index(ascending=False).rename('Ratio').to_frame()
        table.index = table.index.strftime('%Y-%m-%d')
        st.dataframe(table, width='stretch')


def render_next_dividend(upcoming, currency):
    """A row of metrics like the dividend figures above it: amount, ex-dividend date and payment date."""
    if upcoming is None:
        note = 'None expected: no dividend announced and none paid in the last 12 months.'
    elif upcoming.source == ESTIMATED:
        note = "Estimated: last year's dividend on the same date a year later, not announced yet."
    else:
        note = 'Announced by the company (Yahoo Finance).'
    ex_date, pay_date = (upcoming.ex_date, upcoming.pay_date) if upcoming else (None, None)
    cols = st.columns(5)
    cols[0].metric('Next dividend' + (' (estimated)' if upcoming and upcoming.source == ESTIMATED else ''),
                   fmt_num(upcoming.per_share, 4) if upcoming else '–', help=note)
    cols[1].metric('Next ex-dividend date', f'{ex_date:%Y-%m-%d}' if ex_date else '–',
                   help=note + ' Buy before this date to earn the dividend.')
    cols[2].metric('Payment date', f'{pay_date:%Y-%m-%d}' if pay_date else '–',
                   help=note if pay_date else 'Not announced yet.')


# Dividend chart range label -> years shown (None: all). Up to 2 years each payment is a bar; longer, one bar per year.
DIVIDEND_RANGES = {'1Y': 1, '2Y': 2, '5Y': 5, '10Y': 10, '20Y': 20, 'Max': None}


def render_dividend_chart(symbol, dividends):
    label = st.segmented_control('Range', list(DIVIDEND_RANGES), default='5Y', key=f'dividend_range_{symbol}') \
        or '5Y'
    years = DIVIDEND_RANGES[label]
    this_year = datetime.now().year
    if years is not None and years <= 2:
        shown = dividends[dividends.index > pd.Timestamp.now() - pd.DateOffset(years=years)]
        if shown.empty:
            st.info(f'No dividends in the last {years} year{"s" if years > 1 else ""}.')
            return
        fig = go.Figure(go.Bar(x=shown.index, y=shown.values, marker_color=theme.DIVIDENDS,
                               hovertemplate='%{x|%d %b %Y}: %{y:.4f}<extra></extra>'))
        title = f'Dividends per share, each payment by ex-dividend date (last {label})'
    else:
        per_year = dividends.groupby(dividends.index.year).sum()
        if years is not None:
            per_year = per_year[per_year.index > this_year - years]   # this year and the previous ones
        # The current year is usually incomplete; mark it so it isn't read as a cut.
        colors = [theme.NEUTRAL if y == this_year else theme.DIVIDENDS for y in per_year.index]
        fig = go.Figure(go.Bar(x=per_year.index, y=per_year.values, marker_color=colors,
                               hovertemplate='%{x}: %{y:.4f}<extra></extra>'))
        fig.update_xaxes(dtick=1 if len(per_year) <= 20 else None)
        title = 'Dividends per share by year (grey = current year so far)'
    fig.update_layout(height=360, margin={'l': 10, 'r': 10, 't': 30, 'b': 10}, title=title)
    st.plotly_chart(fig, width='stretch')


def render_analysts(symbol, info):
    recommendations = safe('recommendations', symbol)
    targets = safe('price_targets', symbol)
    consensus = info.analyst_consensus

    cols = st.columns(5)
    cols[0].metric('Consensus', (consensus.recommendation_key or '–').replace('_', ' ').title())
    cols[1].metric('Analysts', consensus.number_of_analyst_opinions or '–')
    if targets is not None:
        cols[2].metric('Target (mean)', fmt_num(targets.mean),
                       f'{targets.upside:+.1%} vs price' if targets.upside is not None else None)
        cols[3].metric('Target (low)', fmt_num(targets.low))
        cols[4].metric('Target (high)', fmt_num(targets.high))

    if is_empty(recommendations):
        st.info('No analyst recommendations returned.')
        return
    months = {0: 'This month', 1: '1 month ago', 2: '2 months ago', 3: '3 months ago'}
    trends = recommendations[::-1]  # oldest first
    x = [months.get(r.months_ago, r.period) for r in trends]
    fig = go.Figure([
        go.Bar(x=x, y=[getattr(r, name) for r in trends], name=label, marker_color=theme.RATINGS[name])
        for name, label in RATINGS.items()
    ])
    fig.update_layout(barmode='stack', height=360, margin={'l': 10, 'r': 10, 't': 30, 'b': 10},
                      title='Analyst recommendations', legend={'orientation': 'h', 'y': -0.15, 'x': 0})
    st.plotly_chart(fig, width='stretch')


def render_holders(symbol):
    major = safe('major_holders', symbol)
    institutional = safe('institutional_holders', symbol)
    left, right = st.columns([1, 2])
    with left:
        st.subheader('Major holders')
        if is_empty(major):
            st.write('Not available.')
        else:
            st.dataframe(pd.Series(major, name='Value').rename_axis('Breakdown').to_frame(), width='stretch')
    with right:
        st.subheader('Top institutional holders')
        if is_empty(institutional):
            st.write('Not available.')
        else:
            table = pd.DataFrame([
                {'Holder': h.holder, 'Date reported': h.date_reported, '% held': h.pct_held, 'Shares': h.shares,
                 'Value': h.value, '% change': h.pct_change}
                for h in institutional
            ])
            st.dataframe(table, width='stretch', hide_index=True)


def render_news(symbol):
    news = safe('news', symbol)
    if is_empty(news):
        st.info('No recent news.')
        return
    for article in news:
        st.markdown(f'**[{article.title}]({article.url})**' if article.url else f'**{article.title}**')
        date = f'{article.published_at.astimezone():%Y-%m-%d %H:%M}' if article.published_at else None
        st.caption(' · '.join(filter(None, [article.provider, date])))


# ---------------------------------------------------------------------------
# Sign-in and the customer's ticker list
# ---------------------------------------------------------------------------

def auth_configured():
    """True when .streamlit/secrets.toml has a filled-in [auth.google] section."""
    try:
        google = st.secrets['auth'][AUTH_PROVIDER]
    except (KeyError, FileNotFoundError):
        return False
    return bool(google.get('client_id')) and not str(google['client_id']).startswith('REPLACE')


def current_identity():
    """The signed-in user as asserted by Google, or None if nobody is signed in."""
    if not st.user.is_logged_in:
        return None
    return VerifiedIdentity(AUTH_PROVIDER, st.user.get('sub'), st.user.get('email'), st.user.get('name'))


def render_sign_in():
    st.title('StockAnalyst')
    st.write('Sign in to keep your own list of stocks and browse their prices, financials, dividends and news.')
    if not auth_configured():
        st.warning('Google sign-in is not configured yet. Fill in the client id and secret in '
                   '`.streamlit/secrets.toml` (see `.streamlit/secrets.toml.example`) and restart the app.')
        return
    st.button('Sign in with Google', type='primary', on_click=st.login, args=(AUTH_PROVIDER,))


def signed_in_customer(identity):
    """Register or look up the customer once per session."""
    key = (identity.provider, identity.subject)
    if st.session_state.get('customer_key') != key:
        st.session_state.customer = services().customers.sign_in(identity)
        st.session_state.customer_key = key
    return st.session_state.customer


def show_ticker(symbol):
    """Make the My tickers page show `symbol` (None: the first ticker in the list)."""
    st.session_state.current_symbol = symbol


def add_ticker_form(customer, key):
    """Text box and button that add any Yahoo Finance symbol to the customer's observation list.
    Returns the added symbol."""
    with st.form(key, clear_on_submit=True, border=False):
        new = st.text_input('Add a ticker', placeholder='Any Yahoo Finance symbol, e.g. AAPL',
                            help='Madrid-listed stocks end in .MC, e.g. TEF.MC. Crypto looks like BTC-EUR.')
        submitted = st.form_submit_button('Add to observation')
    if not (submitted and new.strip()):
        return None
    symbol = new.strip().upper()
    try:
        with st.spinner(f'Loading {symbol}…'):
            added = services().customers.watch(customer, symbol)
    except TickerNotFound:
        st.error(f'No data found for "{symbol}". Check the symbol on finance.yahoo.com.')
        return None
    st.cache_data.clear()
    return added


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------

PAGES = {}  # 'portfolio' / 'stock' / 'alerts' / 'profile' -> st.Page, filled in by main()


def page_portfolio():
    customer = st.session_state.customer
    portfolio = services().portfolio
    st.title('My portfolio')
    as_of = st.empty()  # filled in once the holdings are known

    value_tab, transactions_tab, dividends_tab = st.tabs(['Value', 'Transactions', 'Dividends'])
    with value_tab:
        period_label = st.segmented_control('Period', list(PERIODS), default='1Y', key='portfolio_period') or '1Y'
    with transactions_tab:  # before the valuation, so a purchase recorded here shows up in the other tabs at once
        render_transactions_section(customer)

    try:
        history = portfolio.history(customer, PERIODS[period_label])
    except ExchangeRateNotLoaded as e:
        for tab in (value_tab, dividends_tab):
            tab.error(f'Your portfolio can\'t be valued because the exchange rate {e.symbol} is missing. '
                      f'Load it with `make load TICKERS="{e.symbol}"` and reload the page.')
        return
    if history is None:
        value_tab.info('Your portfolio is empty. Record the stocks you have bought in the Transactions tab.')
        dividends_tab.info('No dividends yet. Record the stocks you have bought in the Transactions tab.')
        return
    as_of.caption(value_line(history))

    colors, names = holding_colors(history)
    with value_tab:
        render_current_value(history, period_label, colors, names)
        st.caption(f"Values in {history.base_currency}; holdings in other currencies are converted at each day's "
                   'exchange rate. The value uses the shares you held on each day, from your purchases and sales. '
                   '"Net invested" is what you paid for purchases minus what you received from sales. The gains '
                   'include the cash dividends collected.')
    with dividends_tab:
        render_dividend_figures(history)
        render_dividends_by_year(history, colors, names)
        render_dividend_payments(history, names)
        render_future_dividends(history, colors, names)
        st.caption('Dividends are gross (before withholding tax), earned on the shares held the day before each '
                   'ex-dividend date. Only cash dividends count as dividends collected. Scrip dividends count as '
                   'the shares you received: those shares cost nothing, so they are not money invested and lower your '
                   'average cost.')


def value_line(history):
    """The value, in the main area too because a phone starts with the sidebar closed, and its date."""
    line = f'**{money_in(history.base_currency)(history.current_value)}**'
    if history.as_of:
        line += f' · Values as of {history.as_of:%d %b %Y}, the latest date with prices for all your stocks'
    if waiting := history.waiting_for:
        line += f' (newer prices are waiting for {", ".join(sorted(waiting))})'
    return line


def holding_colors(history):
    """({symbol: colour}, {symbol: name}): largest holding first, the same colours in every chart."""
    values = history.values.loc[:, (history.values != 0).any()] if not history.values.empty else history.values
    by_value = list(values.iloc[-1].sort_values(ascending=False).index) if not values.empty else []
    extra = [p.symbol for p in history.payments if p.symbol not in by_value]
    ordered = list(dict.fromkeys([*by_value, *extra]))
    colors = {symbol: theme.HOLDING_COLORS[i % len(theme.HOLDING_COLORS)] for i, symbol in enumerate(ordered)}
    names = {h.symbol: h.name or h.symbol for h in history.holdings}
    return colors, names


def money_in(currency):
    def money(value, sign=False):
        return '–' if value is None else f'{value:{"+" if sign else ""},.2f} {currency}'
    return money


def render_current_value(history, period_label, colors, names):
    render_figures(history, period_label)
    if any(h.base_value for h in history.holdings):
        render_holdings_map(history, period_label)
    render_value_chart(history, period_label, colors, names)
    if history.holdings:
        render_holdings_table(history, period_label)
    else:
        st.info('You hold no shares right now; the chart shows your earlier holdings.')


def render_figures(history, period_label):
    """The main figures, in the sidebar: the value, and the others in pairs (selected period, total and growth)."""
    money = money_in(history.base_currency)
    gain, period_return = history.period_gain()
    day_change = history.day_change
    previous = history.current_value - day_change
    invested = history.net_invested
    last_year = history.dividends_last_year

    with st.sidebar:
        st.divider()
        st.container(key='main_figure').metric('Value', money(history.current_value))
        cols = st.columns(2)
        cols[0].metric(f'Day change ({history.as_of:%d %b})' if history.as_of else 'Day change',
                       money(day_change, sign=True), f'{day_change / previous:+.2%}' if previous else None,
                       help='Change on the valuation date against the previous trading day')
        cols[1].metric(f'Gain ({period_label})', money(gain, sign=True),
                       f'{period_return:+.2%}' if period_return is not None else None,
                       help='Change in value plus dividends collected, not counting purchases and sales in the period')
        st.metric(f'Dividends ({period_label})', money(history.period_dividends()),
                  help='Cash dividends collected in the selected period')

        st.divider()
        cols = st.columns(2)
        cols[0].metric('Total gain', money(history.total_gain, sign=True),
                       f'{history.total_gain / invested:+.2%}' if invested > 0 else None,
                       help=total_gain_help(history))
        cols[1].metric('Net invested', money(invested), help='Purchases minus sales')
        cols = st.columns(2)
        cols[0].metric('Dividends collected', money(history.total_dividends),
                       help='Cash dividends earned since your first purchase, gross (before withholding tax). Scrip '
                            'dividends count as shares instead.')
        cols[1].metric('Dividend yield', f'{last_year / history.current_value:.2%}' if history.current_value else '–',
                       help=f'Cash dividends of the last 12 months ({money(last_year)}) relative to the value')
        render_growth(history.growth)


def total_gain_help(history):
    money = money_in(history.base_currency)
    sold = (f' plus gains on shares sold ({money(history.realized_gain, sign=True)})'
            if abs(history.realized_gain) >= 0.005 else '')
    return (f'Current value of your scrip shares ({money(history.scrip_value)}) plus current value minus purchase value '
            f'of your purchased shares ({money(history.purchased_gain, sign=True)}) plus cash dividends collected '
            f'({money(history.total_dividends)}){sold}, since your first purchase.')


@st.fragment
def render_holdings_map(history, period_label):
    """A fragment, so that changing the colours doesn't value the portfolio again."""
    returns = {'Day': lambda h: h.change, 'Period': lambda h: history.period_gain(h.symbol)[1],
               'Gain': lambda h: h.unrealized_return}
    with st.container(horizontal=True, vertical_alignment='bottom', gap='medium'):
        color_by = st.segmented_control(
            'Colour by', list(returns), default='Day', key='map_color',
            help=f'The Day, {period_label} and Gain columns of the table below') or 'Day'
        limit = theme.MAP_LIMITS[color_by]
        render_map_scale(limit)

    def tile(h):
        value = returns[color_by](h)
        return Tile(h.symbol, h.name or h.symbol, h.base_value, '–' if value is None else f'{value:+.2%}',
                    f'{h.base_value:,.2f} {history.base_currency}, {h.base_value / history.current_value:.1%}',
                    theme.return_color(value, limit))

    opened = holdings_map([tile(h) for h in history.holdings if h.base_value], key='holdings_map')
    if opened:
        open_ticker(opened)


def render_map_scale(limit):
    gradient = f'linear-gradient(90deg, {theme.MAP_FALL}, {theme.MAP_ZERO}, {theme.MAP_RISE})'
    st.html(f'<div style="display:flex;align-items:center;gap:10px;font-size:14px;padding-bottom:8px">{-limit:.0%}'
            f'<i style="width:150px;height:8px;border-radius:4px;background:{gradient}"></i>{limit:+.0%}</div>',
            width='content')


def render_value_chart(history, period_label, colors, names):
    values = history.values.loc[:, (history.values != 0).any()] if not history.values.empty else history.values
    by_value = list(values.iloc[-1].sort_values(ascending=False).index) if not values.empty else []
    view = st.segmented_control('Show', list(PORTFOLIO_VIEWS), default='Total value', key='portfolio_view',
                                help='\n'.join(f'- **{k}**: {v}' for k, v in PORTFOLIO_VIEWS.items()))
    if values.empty:
        st.info('No price history for this period.')
        return
    if len(history.values.index) < 3:
        st.info(f'Your portfolio starts on {history.values.index[0]:%d %b %Y} (your first recorded purchase), so there '
                'is almost no history to plot yet. If you bought earlier, record your real purchase dates and prices in '
                'the Transactions tab.')
    st.plotly_chart(portfolio_figure(history, values, PERIODS[period_label], view or 'Total value', by_value, colors,
                                     names), width='stretch')


def render_holdings_table(history, period_label):
    currency = history.base_currency
    widths = [1.75, 0.7, 1.15, 1.15, 1, 1.05, 0.7, 1, 0.7, 0.85, 0.8, 0.85, 0.9]
    with st.container(key='holdings_table'):
        header_row(widths, ['Ticker', 'Shares', 'Avg cost', 'Price', f'Purchase value ({currency})',
                            f'Value ({currency})', 'Weight', f'Cash dividends ({currency})', 'Scrip shares', 'Gain',
                            'Day', period_label, ''], gap='xsmall')
        for h in history.holdings:
            cols = st.columns(widths, vertical_alignment='center', gap='xsmall')
            cols[0].markdown(f'**{h.symbol}**  \n:gray[{plain(h.name or "–")}]')
            cols[1].write(f'{h.shares:,.8g}')
            cols[2].write(f'{fmt_num(h.position.avg_cost)} {h.currency or ""}'.strip())
            cols[3].write(f'{fmt_num(h.price)} {h.currency or ""}'.strip())
            cols[4].write(fmt_num(h.base_cost))
            cols[5].write(fmt_num(h.base_value))
            cols[6].write(f'{h.base_value / history.current_value:.1%}' if h.base_value and history.current_value
                          else '–')
            cols[7].write(fmt_num(h.dividends) if h.dividends else '–')
            cols[8].write(f'{h.scrip_shares:,.8g}' if h.scrip_shares else '–')
            cols[9].markdown(colored_pct(h.unrealized_return))
            cols[10].markdown(colored_pct(h.change))
            cols[11].markdown(colored_pct(history.period_gain(h.symbol)[1]))
            open_button(cols[12], h, f'open_holding_{h.symbol}')


def render_growth(growth):
    if growth is None or growth.as_of is None:
        return
    method = ('Money-weighted return (XIRR): purchases and sales count as money put in and taken out on their dates, '
              'so they are not growth; cash dividends count as money received.')

    def rate(value):
        return f'{value:+.2%}' if value is not None else '–'

    if growth.last_12_months is None:
        last_year_help = 'The portfolio is less than 12 months old.'
    else:
        year_ago = (pd.Timestamp(growth.as_of) - pd.DateOffset(years=1)).date()
        last_year_help = f'{method} From the value on {year_ago:%d %b %Y} to {growth.as_of:%d %b %Y}.'
    annualized_help = f'{method} Per year since your first purchase on {growth.since:%d %b %Y}.'
    if (growth.as_of - growth.since).days < 365:
        annualized_help += ' That is less than a year ago, so the annualized rate can look extreme.'

    on_invested = ('Gain (value plus cash dividends minus net invested) relative to the net invested (purchases minus '
                   'sales).')
    st.divider()
    cols = st.columns(2)
    cols[0].metric('Growth (last 12 months)', rate(growth.last_12_months), help=last_year_help)
    cols[1].metric('Annualized growth', rate(growth.annualized), help=annualized_help)
    cols = st.columns(2)
    cols[0].metric('Gain on invested (last 12 months)', rate(growth.last_12_months_on_invested),
                   help=f'{on_invested} The gain of the last 12 months divided by the net invested a year ago; money '
                        'added during the year is not in the base.' if growth.last_12_months_on_invested is not None
                   else 'The portfolio is less than 12 months old.')
    cols[1].metric('Annualized gain on invested', rate(growth.annualized_on_invested),
                   help=f'{on_invested} The total gain spread evenly over the years since your first purchase on '
                        f'{growth.since:%d %b %Y}, as if all the money had been invested that day.')


def render_dividend_figures(history):
    money = money_in(history.base_currency)
    last_year = history.dividends_last_year
    cols = st.columns(4)
    cols[0].metric('Dividends collected', money(history.total_dividends),
                   help='Cash dividends earned since your first purchase, gross (before withholding tax)')
    cols[1].metric('Last 12 months', money(last_year), help='Cash dividends collected in the last 12 months')
    cols[2].metric('Dividend yield', f'{last_year / history.current_value:.2%}' if history.current_value else '–',
                   help='Cash dividends of the last 12 months relative to the current value')
    cols[3].metric('Received as shares', money(history.scrip_dividends),
                   help='Worth of the scrip dividends, received as new shares. Not counted as dividends collected.')


def portfolio_figure(history, values, period, view, by_value, colors, names):
    currency = history.base_currency
    dates = chart_dates(values.index, period)
    values, total = values.loc[dates], history.total[dates]
    hover = lambda label: f'{label}: %{{y:,.2f}} {currency}<extra></extra>'
    invested = go.Scatter(x=values.index, y=history.invested_over_time[dates], name='Net invested', mode='lines',
                          line={'width': 1.5, 'color': theme.NET_INVESTED, 'dash': 'dash', 'shape': 'hv'},
                          hovertemplate=hover('Net invested'))
    dividends = go.Scatter(x=values.index, y=history.dividends_over_time[dates], name='Dividends collected',
                           mode='lines', line={'width': 1.5, 'color': theme.DIVIDENDS, 'shape': 'hv'},
                           hovertemplate=hover('Dividends collected'))
    with_dividends = go.Scatter(x=values.index, y=history.value_with_dividends[dates], name='Value + dividends',
                                mode='lines', line={'width': 2, 'color': theme.VALUE_WITH_DIVIDENDS},
                                hovertemplate=hover('Value + dividends'))
    if view == 'By stock':
        traces = [
            go.Scatter(x=values.index, y=values[symbol], name=symbol, stackgroup='holdings', mode='lines',
                       line={'width': 0.5, 'color': colors[symbol]}, hovertemplate=hover(names.get(symbol, symbol)))
            for symbol in reversed(by_value)  # largest holding on top
        ]
        traces += [go.Scatter(x=values.index, y=total, name='Total', mode='lines',
                              line={'width': 1.5, 'color': theme.NEUTRAL, 'dash': 'dot'}, hovertemplate=hover('Total')),
                   with_dividends, invested, dividends]
        title = f'Value by stock ({currency})'
    elif view == 'Gain':
        gain = history.gain_over_time[dates]
        traces = [
            go.Scatter(x=gain.index, y=gain.clip(lower=0), fill='tozeroy', mode='none',
                       fillcolor=theme.GAIN_AREA, showlegend=False, hoverinfo='skip'),
            go.Scatter(x=gain.index, y=gain.clip(upper=0), fill='tozeroy', mode='none',
                       fillcolor=theme.LOSS_AREA, showlegend=False, hoverinfo='skip'),
            go.Scatter(x=gain.index, y=gain, name='Gain', mode='lines', line={'width': 2, 'color': theme.VALUE},
                       hovertemplate=hover('Gain')),
        ]
        title = f'Gain: value + dividends - net invested ({currency})'
    else:
        traces = [go.Scatter(x=values.index, y=total, name='Value of your stocks', mode='lines',
                             fill='tozeroy', line={'width': 2, 'color': theme.VALUE},
                             fillcolor=theme.VALUE_AREA, hovertemplate=hover('Value')),
                  with_dividends, invested, dividends]
        title = f'Value of your stocks ({currency})'
    fig = go.Figure(traces)
    fig.update_layout(height=440, hovermode='x unified', margin={'l': 10, 'r': 10, 't': 60, 'b': 10}, title=title,
                      legend={'orientation': 'h', 'yanchor': 'bottom', 'y': 1.02, 'xanchor': 'right', 'x': 1})
    if len(values.index) < 3:
        # One or two days can't form a visible line: draw the points and show a few days around them.
        for trace in fig.data:
            if trace.mode != 'none':
                trace.mode = 'lines+markers'
                trace.marker = {'size': 7 if trace.name == 'Net invested' else 13}  # both visible when equal
        fig.update_xaxes(range=[values.index[0] - pd.Timedelta(days=3), values.index[-1] + pd.Timedelta(days=3)],
                         tickformat='%d %b %Y', dtick=24 * 3600 * 1000)
    return fig


# Bar patterns telling apart how dividends were received (cash: plain).
DIVIDEND_PATTERNS = {CASH: '', SCRIP: '/'}


# Colours of the dividend forms in the yearly totals.
DIVIDEND_FORM_COLORS = {CASH: theme.DIVIDENDS, SCRIP: theme.SCRIP_DIVIDENDS}


def render_dividends_by_year(history, colors, names):
    """All dividends received per year: stacked by stock (scrip hatched), or as yearly totals split into cash and
    scrip."""
    by_year = history.received_by_year
    if by_year.empty:
        return
    currency = history.base_currency
    labels = {CASH: 'cash', SCRIP: 'scrip'}
    view = st.segmented_control('Show', ['By stock', 'Total'], default='By stock', key='dividends_view') or 'By stock'

    if view == 'Total':
        by_form = by_year.T.groupby(level=1).sum().T  # years x kind
        traces = [
            go.Bar(x=by_form.index, y=by_form[kind], name=labels[kind].capitalize(),
                   marker_color=DIVIDEND_FORM_COLORS[kind],
                   hovertemplate=f'%{{x}} {labels[kind]}: %{{y:,.2f}} {currency}<extra></extra>')
            for kind in DIVIDEND_FORM_COLORS if kind in by_form and by_form[kind].any()
        ]
        totals = by_form.sum(axis=1)
        traces.append(go.Scatter(x=totals.index, y=totals, mode='text', text=[f'{v:,.0f}' for v in totals],
                                 textposition='top center', showlegend=False,
                                 hovertemplate=f'%{{x}} total: %{{y:,.2f}} {currency}<extra></extra>'))
        title = f'Total dividends received per year ({currency})'
        caption = 'Yearly totals of all dividends received: cash and scrip shares.'
    else:
        totals = by_year.T.groupby(level=0).sum().T.sum()
        traces = []
        for symbol in totals.sort_values(ascending=False).index:  # largest payer at the bottom
            for kind in DIVIDEND_PATTERNS:
                if (symbol, kind) not in by_year or not by_year[(symbol, kind)].any():
                    continue
                traces.append(go.Bar(
                    x=by_year.index, y=by_year[(symbol, kind)], name=symbol, legendgroup=symbol,
                    showlegend=not any(t.legendgroup == symbol for t in traces),
                    marker={'color': colors.get(symbol, theme.NEUTRAL), 'pattern': {'shape': DIVIDEND_PATTERNS[kind]}},
                    hovertemplate=f'{names.get(symbol, symbol)} %{{x}} ({labels[kind]}): %{{y:,.2f}} {currency}'
                                  '<extra></extra>'))
        title = f'Dividends received per year ({currency})'
        caption = 'All dividends received: cash (plain bars) and scrip shares (hatched /).'
    fig = go.Figure(traces)
    fig.update_layout(barmode='stack', height=380, margin={'l': 10, 'r': 10, 't': 60, 'b': 10}, xaxis_type='category',
                      title=title, legend={'orientation': 'h', 'yanchor': 'bottom', 'y': 1.02, 'xanchor': 'right', 'x': 1})
    st.plotly_chart(fig, width='stretch')
    st.caption(caption + ' Only the cash ones count as dividends collected in the figures and the value chart.')


DIVIDEND_KINDS = {CASH: 'Cash', SCRIP: 'Scrip (shares)'}


def render_dividend_payments(history, names):
    """The dividends earned, one row per payment, with an editable choice of how each was received."""
    payments = history.payments
    if not payments:
        return
    currency = history.base_currency
    customer = st.session_state.customer
    st.subheader('Dividend history')
    with st.container():
        symbols = sorted({p.symbol for p in payments})
        chosen = st.selectbox('Ticker', ['All tickers', *symbols], key='dividend_filter',
                              format_func=lambda s: s if s == 'All tickers' else f'{s} · {names.get(s, s)}')
        shown = [p for p in payments if chosen == 'All tickers' or p.symbol == chosen]
        table = pd.DataFrame({
            'Ex-dividend date': [p.ex_date for p in shown],
            'Ticker': [p.symbol for p in shown],
            'Shares': [p.shares for p in shown],
            'Per share': [p.per_share for p in shown],
            f'Amount ({currency})': [p.amount for p in shown],
            'Received as': [DIVIDEND_KINDS[p.kind] for p in shown],
        })
        edited = st.data_editor(
            table, key=f'dividend_editor_{chosen}', hide_index=True, width='stretch',
            disabled=[c for c in table.columns if c != 'Received as'],
            column_config={
                'Ex-dividend date': st.column_config.DateColumn(format='YYYY-MM-DD'),
                'Shares': st.column_config.NumberColumn(format='%.8g'),
                'Per share': st.column_config.NumberColumn(format='%.4f', help="In the ticker's currency"),
                f'Amount ({currency})': st.column_config.NumberColumn(format='%.2f'),
                'Received as': st.column_config.SelectboxColumn(
                    options=list(DIVIDEND_KINDS.values()), required=True,
                    help='Double-click to change: cash, or new shares instead of cash (scrip dividend)'),
            },
        )
        by_label = {label: kind for kind, label in DIVIDEND_KINDS.items()}
        changed = [(p, by_label[new]) for p, old, new in zip(shown, table['Received as'], edited['Received as'])
                   if new != old]
        if any(p.source == 'recorded' for p, _ in changed):
            st.warning('Scrip dividends recorded as transactions stay scrip: delete the Scrip dividend transaction in '
                       'Transactions to receive them in cash.')
            changed = [(p, kind) for p, kind in changed if p.source != 'recorded']
        if changed:
            for p, kind in changed:
                services().customers.set_dividend_kind(customer, p.symbol, p.ex_date, kind)
            st.rerun()
        totals = {kind: sum(p.amount for p in shown if p.kind == kind) for kind in DIVIDEND_KINDS}
        suggested = sum(1 for p in shown if p.source == 'suggested')
        st.caption(f'{len(shown)} payments: {totals[CASH]:,.2f} {currency} collected in cash; '
                   f'{totals[SCRIP]:,.2f} {currency} taken as scrip shares. Cash dividends count as dividends collected; scrip dividends count as the shares '
                   f'you received. {suggested} of the scrip ones are suggested because a small purchase of the same stock '
                   '(worth about the dividend) was recorded around the ex-dividend date; check them. Double-click '
                   '"Received as" to change any payment, except those recorded as a Scrip dividend transaction.')


def render_future_dividends(history, colors, names):
    """Dividends expected on the current holdings until December of next year, grouped by month or year."""
    st.subheader('Future dividends')
    customer = st.session_state.customer
    currency = history.base_currency
    group_by = st.segmented_control('Group by', ['Month', 'Year'], default='Month', key='forecast_group') or 'Month'
    years = 1  # until December of next year
    projected = services().portfolio.dividend_projection(customer, years)
    if not projected:
        st.info('None of your current holdings paid dividends in the last 12 months.')
        return

    today = date.today()
    next_year = sum(p.amount for p in projected if (p.ex_date - today).days <= 365)
    total = sum(p.amount for p in projected)
    upcoming = projected[0]
    cols = st.columns(4)
    end = projection_end(today, years)
    cols[0].metric(f'Expected to {end:%b %Y}', f'{total:,.2f} {currency}',
                   help=f'From today to the end of {end.year}, the last projected year')
    cols[1].metric('Next 12 months', f'{next_year:,.2f} {currency}')
    cols[2].metric('Forward yield', f'{next_year / history.current_value:.2%}' if history.current_value else '–',
                   help='Next 12 months of expected dividends relative to the current value')
    cols[3].metric('Next payment', f'{upcoming.amount:,.2f} {currency}',
                   help=f'{upcoming.symbol}, ex-dividend around {upcoming.ex_date:%d %b %Y}')

    frame = group_projection(projected, group_by.lower(), today, years)
    frame = frame[frame.sum().sort_values(ascending=False).index]  # largest payer at the bottom
    x = [p.strftime('%b %Y') if group_by == 'Month' else str(p.year) for p in frame.index]
    fig = go.Figure([
        go.Bar(x=x, y=frame[symbol], name=symbol, marker_color=colors.get(symbol, theme.NEUTRAL),
               hovertemplate=f'{names.get(symbol, symbol)} %{{x}}: %{{y:,.2f}} {currency}<extra></extra>')
        for symbol in frame.columns
    ])
    fig.add_trace(go.Scatter(x=x, y=frame.sum(axis=1), mode='text', text=[f'{v:,.0f}' if v else '' for v in
                                                                          frame.sum(axis=1)],
                             textposition='top center', showlegend=False, hoverinfo='skip'))
    fig.update_layout(barmode='stack', height=380, margin={'l': 10, 'r': 10, 't': 60, 'b': 10}, xaxis_type='category',
                      title=f'Expected dividends per {group_by.lower()} ({currency})',
                      legend={'orientation': 'h', 'yanchor': 'bottom', 'y': 1.02, 'xanchor': 'right', 'x': 1})
    st.plotly_chart(fig, width='stretch')

    with st.expander(f'Expected payments ({len(projected)})'):
        st.dataframe(pd.DataFrame({
            'Ex-dividend date (approx.)': [p.ex_date for p in projected],
            'Ticker': [p.symbol for p in projected],
            'Shares': [p.shares for p in projected],
            'Per share': [p.per_share for p in projected],
            f'Amount ({currency})': [p.amount for p in projected],
        }), hide_index=True, width='stretch', column_config={
            'Ex-dividend date (approx.)': st.column_config.DateColumn(format='YYYY-MM-DD'),
            'Shares': st.column_config.NumberColumn(format='%.8g'),
            'Per share': st.column_config.NumberColumn(format='%.4f', help="In the ticker's currency"),
            f'Amount ({currency})': st.column_config.NumberColumn(format='%.2f'),
        })
    st.caption('Projection from today to December of next year: each company repeats the dividends per share it paid over the last 12 months, on '
               'the same dates, on the shares you hold today and at today\'s exchange rates. Gross amounts, whether they end '
               'up paid in cash or as scrip shares. Dividend changes, special dividends and new purchases are '
               'not foreseen.')


def colored_pct(value):
    return '–' if value is None else f':{"green" if value >= 0 else "red"}[{value:+.2%}]'


def page_tickers():
    """The followed tickers in the sidebar (owned, then under observation); the selected one's details in the main
    area."""
    customer = st.session_state.customer
    customers = services().customers
    # Read once per page run: both calls work out the splits of every ticker traded.
    items = sorted(customers.watchlist_items(customer), key=lambda item: item.symbol)
    owned = [item for item in items if item.owned]
    observed = [item for item in items if not item.owned]
    recorded = Counter(t.symbol for t in customers.transactions(customer) if not t.split)
    symbols = [item.symbol for item in owned + observed]
    symbol = st.session_state.get('current_symbol')
    if symbol not in symbols:
        symbol = symbols[0] if symbols else None

    with st.sidebar:
        # Collapsible lists; each remembers whether it is open (both start closed).
        with st.expander(f'My tickers ({len(owned)})', expanded=False, key='owned_list'):
            for item in owned:
                ticker_button(st, item, selected=item.symbol == symbol)
            if not owned:
                st.caption('No stocks owned yet.')
            st.page_link(PAGES['portfolio'], label='Record purchases and sales', icon=':material/edit:')

        with st.expander(f'Observation ({len(observed)})', expanded=False, key='observation_list'):
            for item in observed:
                left, right = st.columns([5, 1], vertical_alignment='center', gap='small')
                ticker_button(left, item, selected=item.symbol == symbol)
                remove_button(right, customer, item, f'remove_observation_{item.symbol}', label=':material/close:',
                              transactions=recorded[item.symbol])
            if added := add_ticker_form(customer, 'add_observation'):
                show_ticker(added)
                st.rerun()

        figures = st.container()  # filled in once the ticker's data is known to exist
        st.divider()
        st.caption('Data from Yahoo Finance via yfinance, stored in Postgres. '
                   'Refresh it with `make load`.')

    render_stock_details(next((item for item in items if item.symbol == symbol), None), figures)


def ticker_button(container, item, selected):
    """A sidebar button that selects `item`: its symbol and day change, highlighted when it is the one shown."""
    change = '' if item.change is None else f' :{"green" if item.change >= 0 else "red"}[{item.change:+.2%}]'
    container.button(f'**{item.symbol}**{change}', key=f'select_{item.symbol}', width='stretch',
                     type='primary' if selected else 'secondary', help=item.name,
                     on_click=show_ticker, args=(item.symbol,))


def render_stock_details(item, figures):
    """The details of the selected ticker, with its main figures in the `figures` container of the sidebar."""
    if item is None:
        st.title('Welcome to StockAnalyst')
        st.info('You are not following any tickers yet. Add one to watch in the sidebar, or record the stocks you '
                'own in the Transactions tab of My portfolio.')
        return

    symbol = item.symbol
    try:
        updated_at = services().tickers.last_updated(symbol)
    except StorageUnavailable as e:
        st.error(f'Could not connect to the database. Start it with `make db-up`.\n\n{e}')
        return
    if updated_at is None:
        st.error(str(TickerNotLoaded(symbol)))
        return
    st.sidebar.caption(f'{symbol} data loaded: {updated_at.astimezone():%d %b %Y %H:%M}')

    price_date = services().tickers.last_price_date(symbol)
    if price_date:
        st.sidebar.caption(f'{symbol} latest price: {price_date:%d %b %Y}')
    info = load('company_info', symbol)
    if info is None or not info.is_known():
        st.error(f'No data found for "{symbol}".')
        return

    render_header(symbol, info, price_date)
    with figures:
        render_key_figures(info)
    details, glance = st.columns([3.4, 1], gap='medium')
    with glance:
        render_at_a_glance(symbol, info, item)
    with details:
        render_tabs(symbol, info)


def render_tabs(symbol, info):
    sections = {
        'Chart': lambda: render_chart(symbol),
        'Technical': lambda: render_technical(symbol, info.identity.currency),
        'Profile': lambda: render_profile(info),
        'Financials': lambda: render_financials(symbol),
        'Dividends': lambda: render_dividends(symbol, info),
        'Analysts': lambda: render_analysts(symbol, info),
        'Holders': lambda: render_holders(symbol),
        'News': lambda: render_news(symbol),
    }
    for tab, render in zip(st.tabs(list(sections)), sections.values()):
        with tab:
            render()


def page_alerts():
    customer = st.session_state.customer
    st.title('Alerts')
    st.caption('Your tickers, owned and under observation, placed by the entry criteria they meet: the best matches are '
               'at the top right. A mechanical check of your criteria, not investment advice.')
    with st.spinner('Checking your tickers…'):
        alerts = services().customers.alerts(customer)
    if not alerts:
        st.info('No tickers to check yet. Add some to your observation list in My tickers.')
        return
    with st.sidebar:
        st.divider()
        st.container(key='main_figure').metric('All criteria met', sum(a.screen.verdict == ALL_MET for a in alerts))
        cols = st.columns(2)
        cols[0].metric('Entry signal', sum(a.entry_signal for a in alerts),
                       help=f'At least {MIN_TIMING} timing signals met, whatever the fundamentals')
        cols[1].metric('Tickers checked', len(alerts))
    render_alerts(alerts)


def select_alert(symbol):
    st.session_state.selected_alert = symbol


@st.fragment
def render_alerts(alerts):
    """A fragment, so that selecting a ticker doesn't check all of them again."""
    by_symbol = {a.symbol: a for a in alerts}
    left, right = st.columns([1.8, 1], gap='medium')
    with left:
        grid = st.container()
        details = st.container()
    if st.session_state.get('selected_alert') not in by_symbol:
        select_alert(alerts[0].symbol)
    with grid:
        marks = [Mark(a.symbol, a.name or a.symbol, a.timing_met, a.fundamentals_met, a.entry_signal) for a in alerts]
        chosen = alerts_grid(marks, st.session_state.selected_alert, len(alerts[0].screen.group(TIMING)), MIN_TIMING,
                             key='alerts_grid')
    if chosen and chosen != st.session_state.selected_alert:
        select_alert(chosen)
        st.rerun(scope='fragment')  # the grid has already been drawn with the previous one
    selected = by_symbol[st.session_state.selected_alert]
    with details:
        st.subheader(plain(f'{selected.symbol}, {selected.name}' if selected.name else selected.symbol))
        render_screen(selected.screen)
    with right:
        render_ranking(alerts, selected.symbol)


def render_ranking(alerts, selected):
    st.subheader('Ranking')
    for i, a in enumerate(alerts, 1):
        with st.container(border=a.entry_signal, key=f'alert_{"entry_" if a.entry_signal else ""}{a.symbol}'):
            cols = st.columns([0.5, 3.4, 1.3], vertical_alignment='center', gap='xsmall')
            cols[0].markdown(f':gray[{i}]')
            with cols[1].container(gap=None):
                notes = ' · owned' * a.owned + ' · selected' * (a.symbol == selected)
                st.button(f'**{a.symbol}**' + (f' :gray[{notes.strip()}]' if notes else ''), key=f'select_alert_{a.symbol}',
                          type='primary' if a.symbol == selected else 'tertiary', help=a.name,
                          on_click=select_alert, args=(a.symbol,))
                st.markdown(f'{verdict_text(a.screen.verdict)}  \n:small[:gray[{a.timing_met}/'
                            f'{len(a.screen.group(TIMING))} timing, {a.fundamentals_met}/'
                            f'{len(a.screen.group(FUNDAMENTAL))} fundamentals]]')
            open_button(cols[2], a, f'open_alert_{a.symbol}')
    st.caption('All criteria met first, then by timing signals, then by fundamentals. Framed tickers have an entry '
               f'signal: at least {MIN_TIMING} timing signals, whatever the fundamentals.')


def page_profile():
    customer = st.session_state.customer

    st.title('My profile')
    account = {
        'Name': customer.name or '–',
        'Email': customer.email,
        'Member since': f'{customer.created_at.astimezone():%Y-%m-%d}' if customer.created_at else '–',
        'Signed in': f'{customer.last_login_at.astimezone():%Y-%m-%d %H:%M}' if customer.last_login_at else '–',
    }
    with st.container(border=True):
        for col, (label, value) in zip(st.columns([2, 3, 1.5, 1.5]), account.items()):
            col.caption(label)
            col.markdown(f'**{value}**')
    st.caption('Signed in with your Google account. Your name and email come from Google.')


TICKER_HELP = 'Any Yahoo Finance symbol. Madrid-listed stocks end in .MC, e.g. TEF.MC. Crypto looks like BTC-EUR.'


def ticker_cells(cols, item):
    """Fill the first four columns of a list row: ticker, name, price and day change."""
    cols[0].markdown(f'**{item.symbol}**')
    cols[1].write(item.name or '–')
    cols[2].write(f'{fmt_num(item.price)} {item.currency or ""}'.strip())
    if item.change is None:
        cols[3].write('–')
    else:
        cols[3].markdown(f':{"green" if item.change >= 0 else "red"}[{item.change:+.2%}]')


def header_row(widths, labels, gap='small'):
    for col, label in zip(st.columns(widths, gap=gap), labels):
        if label:
            col.markdown(f'**{label}**')


def open_button(col, item, key):
    if col.button('Open', key=key):
        open_ticker(item.symbol)


def open_ticker(symbol):
    show_ticker(symbol)
    st.switch_page(PAGES['stock'])


def remove_button(col, customer, item, key, transactions=0, label='Remove'):
    """Stop following a ticker; asks for confirmation when that deletes transactions."""
    def remove():
        services().customers.unwatch(customer, item.symbol)
        if st.session_state.get('current_symbol') == item.symbol:
            st.session_state.current_symbol = None
        st.rerun()

    if not transactions:
        if col.button(label, key=key, help=f'Stop following {item.symbol}'):
            remove()
        return
    with col.popover(label, width='stretch', help=f'Stop following {item.symbol}'):
        st.write(f'Stop following {item.symbol} and delete its {transactions} '
                 f'transaction{"s" if transactions != 1 else ""}? This can\'t be undone.')
        if st.button(f'Delete {item.symbol}', key=key, type='primary'):
            remove()


def run_action(symbol, action):
    """Run a customer action that may download `symbol`; returns its result, or None after showing an error."""
    try:
        with st.spinner(f'Loading {symbol}…'):
            result = action()
    except TickerNotFound:
        st.error(f'No data found for "{symbol}". Check the symbol on finance.yahoo.com.')
        return None
    except ValueError as e:
        message = str(e)
        st.error(message[:1].upper() + message[1:] + '.')
        return None
    st.cache_data.clear()
    return result


def render_transactions_section(customer):
    """Record purchases and sales, and the history of all of them."""
    st.caption('Record your purchases and sales; your holdings, average cost, gains and dividends are calculated '
               'from them.')
    render_transaction_form(customer)
    render_transactions(customer)


def render_transaction_form(customer):
    customers = services().customers
    with st.form('record_transaction', clear_on_submit=True):
        c = st.columns([2, 1.1, 1.4, 1.3, 1.6, 1.2], vertical_alignment='bottom')
        symbol = c[0].text_input('Ticker', key='tx_symbol', placeholder='e.g. TEF.MC', help=TICKER_HELP)
        side = c[1].selectbox('Type', ['Buy', 'Company equity', 'Scrip dividend', 'Sell'], key='tx_side',
                               help='Company equity: shares bought through a company equity plan (e.g. an employee stock '
                                    'purchase plan). Scrip dividend: new shares received instead of a cash dividend; '
                                    'they cost nothing.')
        # No limits on the fields: beyond them the browser sends the previous value instead. The service checks them.
        day = c[2].date_input('Date', value=date.today(), min_value=date.min, max_value=date.max, key='tx_date',
                              format='YYYY-MM-DD')
        shares = c[3].number_input('Shares', value=None, step=1.0, format='%.8g', key='tx_shares',
                                   placeholder='e.g. 100')
        price = c[4].number_input('Price per share', value=None, format='%.4f', key='tx_price',
                                  placeholder="Day's close",
                                  help="In the ticker's currency. Leave empty to use that day's closing price. For a "
                                       'scrip dividend, what each share received was worth.')
        submitted = c[5].form_submit_button('Record', type='primary', width='stretch')
    if not submitted:
        return
    symbol = symbol.strip().upper()
    if not symbol:
        st.error('Enter a ticker.')
        return
    company_equity, scrip_dividend = side == 'Company equity', side == 'Scrip dividend'
    t = run_action(symbol, lambda: customers.record(customer, symbol, SELL if side == 'Sell' else BUY, shares, day,
                                                    price, company_equity, scrip_dividend))
    if t and t.scrip_dividend:
        st.success(f'Received {t.shares:,.8g} {t.symbol} as a scrip dividend on {t.trade_date}, worth {t.price:,.4f} '
                   'each.')
    elif t:
        verb = 'Bought (company equity)' if t.company_equity else 'Bought' if t.side == BUY else 'Sold'
        st.success(f'{verb} {t.shares:,.8g} {t.symbol} on {t.trade_date} at {t.price:,.4f}.')


def split_label(ratio):
    """'3:1' for a 3-for-1 split, '1:4' for a 1-for-4 reverse split, else the ratio."""
    if ratio >= 1:
        return f'{ratio:g}:1' if ratio == round(ratio) else f'{ratio:.6g}'
    return f'1:{1 / ratio:g}' if abs(1 / ratio - round(1 / ratio)) < 1e-6 else f'{ratio:.6g}'


def render_transactions(customer):
    customers = services().customers
    transactions = customers.transactions(customer)
    scrip = services().portfolio.scrip_purchase_ids(customer) if transactions else set()
    st.markdown(f'**Transaction history** ({len(transactions)})')
    with st.container():
        if not transactions:
            st.write('No transactions yet.')
            return
        widths = [1.2, 1.1, 1.4, 1.1, 1.2, 1.4, 0.9]
        header_row(widths, ['Date', 'Ticker', 'Type', 'Shares', 'Price', 'Amount', ''])
        for t in transactions:  # oldest first
            cols = st.columns(widths, vertical_alignment='center')
            cols[0].write(f'{t.trade_date:%Y-%m-%d}')
            cols[1].markdown(f'**{t.symbol}**')
            if t.split:
                cols[2].markdown(':orange[Split]', help=f'Stock split {split_label(t.split_ratio)}: shares '
                                 f'{"added" if t.side == BUY else "removed"} at no cost')
            elif t.id in scrip:
                cols[2].markdown(':violet[Scrip]', help='Shares received as a scrip dividend')
            elif t.company_equity:
                cols[2].markdown(':blue[Company equity]', help='Shares bought through a company equity plan')
            else:
                cols[2].markdown(':green[Buy]' if t.side == BUY else ':red[Sell]')
            cols[3].write(f'{t.signed_shares:+,.8g}' if t.split else f'{t.shares:,.8g}')
            cols[4].write('–' if t.split else f'{t.price:,.4f}')
            cols[5].write('–' if t.split else f'{t.amount:,.2f}')
            if t.split:
                continue
            if cols[6].button('Delete', key=f'delete_tx_{t.id}'):
                try:
                    customers.delete_transaction(customer, t.id)
                except OversoldError as e:
                    st.error(f"Can't delete it: a later sale needs these shares ({e}).")
                else:
                    st.rerun()
        st.caption('Prices and amounts are in each ticker\'s currency, as recorded. **Scrip**: shares received as a '
                   'scrip dividend, recorded with the Scrip dividend type, or the purchase of the same stock worth closest '
                   'to a dividend, around its ex-dividend date, if that dividend is marked as scrip in the Dividend history of My portfolio (change '
                   'it there to Cash to make it a normal purchase). They count as free shares: their amount is not '
                   'money invested and adds no cost. To correct a '
                   'transaction, delete it and record it again. **Company equity**: shares bought through a company equity plan; '
                   'they count as a normal purchase at the price recorded. **Split**: shares a stock split added to '
                   '(or a reverse split removed from) the shares you held the day before, rounded down to whole shares; '
                   'they come from the split itself, cost nothing and can\'t be deleted.')


def main():
    st.set_page_config(page_title='StockAnalyst', page_icon=':chart_with_upwards_trend:', layout='wide',
                       initial_sidebar_state=SIDEBAR_WIDTH)
    st.html(f'<style>{theme.CSS}</style>')

    identity = current_identity()
    if identity is None:
        render_sign_in()
        st.stop()

    try:
        customer = signed_in_customer(identity)
    except StorageUnavailable as e:
        st.error(f'Could not connect to the database. Start it with `make db-up`.\n\n{e}')
        st.stop()

    PAGES['portfolio'] = st.Page(page_portfolio, title='My portfolio', icon=':material/donut_small:', default=True)
    PAGES['stock'] = st.Page(page_tickers, title='My tickers', icon=':material/monitoring:', url_path='stock')
    PAGES['alerts'] = st.Page(page_alerts, title='Alerts', icon=':material/notifications:', url_path='alerts')
    PAGES['profile'] = st.Page(page_profile, title='My profile', icon=':material/person:', url_path='profile')
    page = st.navigation(list(PAGES.values()))

    with st.sidebar:
        st.caption(f'Signed in as {customer.display_name}')
        st.button('Log out', on_click=st.logout)

    try:
        page.run()
    except StorageUnavailable as e:
        st.error(f'Could not connect to the database. Start it with `make db-up`.\n\n{e}')
