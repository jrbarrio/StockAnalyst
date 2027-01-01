"""docs/spec/tickers/ticker-details.md, technical-analysis.md and the next dividend of future-dividends.md"""

from datetime import date, timedelta
from itertools import pairwise

import pandas as pd
import pytest
from playwright.sync_api import expect

from stockanalyst.domain.dates import timestamp
from tests.ui.market import TODAY, trading_day, trading_days, waving, yearly


@pytest.fixture
def acme(sign_in):
    """The page of a ticker with every kind of data, on the given tab."""

    def opened(tab):
        app = sign_in('watcher', path='/stock')
        if tab != 'Chart':
            app.open_tab(tab)
        return app

    return opened


@pytest.fixture
def details(sign_in):
    def opened(scenario, symbol, tab=None):
        app = sign_in(scenario, path='/stock')
        app.expand('Observation')
        app.select_ticker(symbol)
        if tab:
            app.open_tab(tab)
        return app

    return opened


def dates(values):
    return [date.fromisoformat(str(v)[:10]) for v in values]


@pytest.mark.spec('TKD-02', 'TKD-03')
def test_header(acme):
    app = acme('Chart')
    expect(app.main.get_by_role('heading', level=1)).to_have_text('Acme Iberia, S.A.')
    expect(app.main).to_contain_text(
        f'ACME.MC · Madrid · EUR · Industrials · Tools · Prices as of {trading_day(0):%d %b %Y}'
    )
    expect(app.side_delta('Price')).to_contain_text('+0.50 (+2.50%)')
    figures = {
        'Price': '20.50',
        'Market cap': '4.56B',
        'P/E (trailing)': '12.34',
        'P/E (forward)': '11.22',
        'Dividend yield': '4.35%',
        'Beta': '0.85',
        '52-week low': '15.25',
        '52-week high': '22.75',
        'Volume': '1.50M',
        'Avg volume': '2.50M',
        'EPS (trailing)': '1.66',
        'Price / book': '1.75',
    }
    for label, value in figures.items():
        expect(app.side_metric(label)).to_have_text(value)


NOTHING_KNOWN = {
    'At a glance': '–',
    'Timing signals': '–',
    'Fundamentals': '–',
    'Trend': '–',
    'RSI (14)': '–',
    '12-month technical target': '–',
    'Next dividend': '–',
    'Ex-dividend date': '–',
}


@pytest.mark.spec('TKD-21', 'FUT-10', 'ALR-05')
def test_at_a_glance_for_an_observed_ticker(acme):
    app = acme('Chart')
    facts = app.glance()
    target = facts.pop('12-month technical target')
    assert target.split()[1] == 'EUR' and target.endswith('%)')
    assert facts == {
        'At a glance': 'All criteria met',
        'Timing signals': '2 of 4',
        'Fundamentals': '4 of 4',
        'Trend': 'Mixed',
        'RSI (14)': facts['RSI (14)'],
        'Next dividend': '0.2200 EUR',
        'Ex-dividend date': f'{TODAY + timedelta(days=20):%d %b %Y}',
        'You hold': 'No shares',
    }
    expect(app.glance_panel).to_contain_text('not investment advice')

    app.open_tab('Technical')  # the same readings
    expect(app.metric('Trend')).to_have_text(facts['Trend'])
    expect(app.metric('Technical target (12M)')).to_have_text(target.split(' (')[0])
    expect(app.metric('RSI (14)')).to_have_text(facts['RSI (14)'].split(',')[0])


@pytest.mark.spec('TKD-21', 'FUT-11', 'WAT-12')
def test_at_a_glance_for_owned_tickers(sign_in):
    app = sign_in('investor', path='/stock')
    facts = app.glance()
    assert facts['You hold'] == '100 shares, 1,100.00 EUR'
    assert facts['Next dividend (estimated)'] == '0.5000 EUR'

    app.expand('My tickers')
    app.select_ticker('USCO')
    facts = app.glance()
    assert facts['You hold'] == '10 shares, 490.00 USD'  # in the ticker's currency
    assert (facts['Next dividend'], facts['Ex-dividend date']) == ('–', '–')  # it pays none


@pytest.mark.spec('TKD-04', 'TKD-06', 'TKD-07', 'TKD-08')
def test_price_chart(acme):
    app = acme('Chart')
    traces = app.traces()
    assert {name: t['type'] for name, t in traces.items()} == {
        'Price': 'candlestick',
        'SMA 50': 'scatter',
        'SMA 200': 'scatter',
        'Volume': 'bar',
    }
    days = trading_days()
    shown = days[days >= timestamp(TODAY) - pd.DateOffset(years=1)]
    assert dates(traces['Price']['x']) == [d.date() for d in shown]
    assert traces['SMA 200']['y'][0] == pytest.approx(waving().rolling(200).mean()[shown[0]])  # from the left edge
    assert traces['SMA 200']['y'][-1] == pytest.approx(waving().iloc[-200:].mean())

    closes = waving()[shown]
    expect(app.metric('Return over period')).to_have_text(f'{closes.iloc[-1] / closes.iloc[0] - 1:+.2%}')
    expect(app.metric('High')).to_have_text(f'{closes.max() * 1.01:,.2f}')
    expect(app.metric('Low')).to_have_text(f'{closes.min() * 0.99:,.2f}')
    expect(app.metric('Last close')).to_have_text(f'{closes.iloc[-1]:,.2f}')
    app.capture('ticker-chart')

    app.choose('Line')
    assert app.traces()['Close']['type'] == 'scatter'
    app.expand('Price table')
    newest = [row[0][:10] for row in app.grid()[1:4]]
    assert newest == [f'{d:%Y-%m-%d}' for d in shown[::-1][:3]]


@pytest.mark.spec('TKD-04', 'TKD-05')
def test_chart_periods(acme, subtests):
    app = acme('Chart')
    today, days = timestamp(TODAY), trading_days()
    for period, start, weekly in (
        ('1M', today - pd.DateOffset(months=1), False),
        ('YTD', pd.Timestamp(TODAY.year, 1, 1), False),
        ('5Y', today - pd.DateOffset(years=5), False),
        ('10Y', today - pd.DateOffset(years=10), True),
        ('Max', pd.Timestamp(2000, 1, 1), True),
    ):
        with subtests.test(period=period):
            with app.redrawing():
                app.choose(period)
            drawn = dates(app.traces()['Price']['x'])
            first = days[days >= start][0]
            assert drawn[0] == ((first - pd.Timedelta(days=first.weekday())) if weekly else first).date()
            if weekly:
                assert {d.weekday() for d in drawn} == {0}
                assert {(b - a).days for a, b in pairwise(drawn)} == {7}


@pytest.mark.spec('TKD-09', 'TKD-10')
def test_profile(acme):
    app = acme('Profile')
    for text in ('Acme makes everything a coyote needs.', 'Industrials', 'Tools', 'Spain', '12,345'):
        expect(app.panel).to_contain_text(text)
    expect(app.panel.get_by_role('link', name='https://acme.example')).to_be_visible()
    statistics = {
        'Enterprise value': '5.50B',
        'EV / EBITDA': '6.78',
        'EV / revenue': '1.11',
        'Price / sales': '0.95',
        'PEG ratio': '1.45',
        'Profit margin': '12.34%',
        'Operating margin': '15.67%',
        'Return on assets': '4.56%',
        'Return on equity': '17.89%',
        'Revenue growth': '3.21%',
        'Total cash': '750.00M',
        'Total debt': '1.69B',
        'Debt / equity': '65.40',
        'Current ratio': '1.23',
        'Free cash flow': '321.00M',
    }
    for label, value in statistics.items():
        expect(app.panel.get_by_role('row').filter(has_text=label)).to_contain_text(value)
    app.capture('ticker-profile')


STATEMENTS = {
    'Income statement': ['Total Revenue', 'Gross Profit', 'Operating Income', 'EBITDA', 'Net Income'],
    'Balance sheet': [
        'Total Assets',
        'Total Liabilities Net Minority Interest',
        'Stockholders Equity',
        'Total Debt',
        'Cash And Cash Equivalents',
    ],
    'Cash flow': ['Operating Cash Flow', 'Capital Expenditure', 'Free Cash Flow', 'Cash Dividends Paid'],
}


@pytest.mark.spec('TKD-11', 'TKD-12')
def test_financials(acme, subtests):
    app = acme('Financials')
    years = ['2022-12-31', '2023-12-31', '2024-12-31', '2025-12-31']
    quarters = ['2025-12-31', '2025-09-30', '2025-06-30', '2025-03-31']
    for statement, lines in STATEMENTS.items():
        with subtests.test(statement=statement):
            if statement != 'Income statement':  # the one shown first
                with app.redrawing():
                    app.choose('Annual')
                with app.redrawing():
                    app.choose(statement)
            traces = app.traces()
            assert list(traces) == lines
            assert traces[lines[0]]['x'] == years  # oldest first
            header, *rows = app.grid()
            assert header[1:] == years[::-1]  # newest first
            assert len(rows) == len(lines) + 1  # every line, not only those charted
            app.capture(f'ticker-financials-{statement.split()[0].lower()}')

            with app.redrawing():
                app.choose('Quarterly')
            assert app.grid()[0][1:] == quarters


@pytest.mark.spec('TKD-14', 'TKD-15', 'TKD-16', 'FUT-09', 'FUT-10')
def test_dividends(acme):
    app = acme('Dividends')
    announced, paid = TODAY + timedelta(days=20), TODAY + timedelta(days=30)
    figures = {
        'Last dividend': '0.2000',
        'Annual rate': '0.3000',
        '5y avg yield': '3.95%',
        'Payout ratio': '45.00%',
        'Ex-dividend date': f'{announced}',
        'Next dividend': '0.2200',
        'Next ex-dividend date': f'{announced}',
        'Payment date': f'{paid}',
    }
    for label, value in figures.items():
        expect(app.metric(label)).to_have_text(value)
    app.expand('All dividend payments')
    assert [row[0] for row in app.grid(0)[1:3]] == [f'{trading_day(60)}', f'{trading_day(240)}']
    assert app.grid(1)[1:] == [[f'{trading_day(1100)}', '2']]
    app.capture('ticker-dividends')


@pytest.mark.spec('TKD-13')
def test_dividend_ranges(acme, subtests):
    app = acme('Dividends')
    payments = [*yearly(0.20, 60, years=21), *yearly(0.10, 240, years=21)]
    for years in (1, 2, 5, 10, 20):
        with subtests.test(years=years):
            with app.redrawing():
                app.choose(f'{years}Y')
            bars = app.chart()['traces'][0]
            if years < 5:  # one bar per payment
                since = (timestamp(TODAY) - pd.DateOffset(years=years)).date()
                assert sorted(dates(bars['x'])) == sorted(d for d in payments if d > since)
            else:
                shown = [int(x) for x in bars['x']]  # the current year has no bar until its first payment
                assert shown == sorted({d.year for d in payments if d.year > TODAY.year - years})
                colours = dict(zip(shown, bars['color'], strict=True))
                current = colours.pop(TODAY.year, None)
                assert len(set(colours.values())) == 1
                assert current not in colours.values()  # the incomplete year is grey


@pytest.mark.spec('TKD-15', 'FUT-11')
def test_an_estimated_dividend_is_marked_so(details):
    app = details('watcher', 'FLAT.MC', 'Dividends')
    expect(app.metric('Next dividend (estimated)')).to_have_text('0.5000')
    expected = (pd.Timestamp(trading_day(100)) + pd.DateOffset(years=1)).date()
    expect(app.metric('Next ex-dividend date')).to_have_text(f'{expected}')
    expect(app.metric('Payment date')).to_have_text('–')


@pytest.mark.xfail(reason='GAP-11', strict=True)
@pytest.mark.spec('TKD-15', 'FUT-09')
def test_the_first_dividend_of_a_company_is_shown_when_announced(sign_in):
    app = sign_in('firstdividend', path='/stock')
    app.open_tab('Dividends')
    app.capture('ticker-first-dividend')
    expect(app.metric('Next ex-dividend date')).to_have_text(f'{TODAY + timedelta(days=20)}', timeout=3000)


@pytest.mark.spec('TKD-17', 'TKD-18')
def test_analysts(acme):
    app = acme('Analysts')
    for label, value in {
        'Consensus': 'Strong Buy',
        'Analysts': '18',
        'Target (mean)': '25.00',
        'Target (low)': '18.00',
        'Target (high)': '30.00',
    }.items():
        expect(app.metric(label)).to_have_text(value)
    expect(app.delta('Target (mean)')).to_contain_text('+25.0% vs price')
    chart = app.chart()
    assert [t['name'] for t in chart['traces']] == ['Strong buy', 'Buy', 'Hold', 'Sell', 'Strong sell']
    assert chart['traces'][0]['x'] == ['3 months ago', '2 months ago', '1 month ago', 'This month']
    assert chart['traces'][0]['y'] == [2, 3, 4, 5]
    app.capture('ticker-analysts')


@pytest.mark.spec('TKD-19')
def test_holders(acme):
    app = acme('Holders')
    assert dict(row for row in app.grid(0)[1:]) == {'insidersPercentHeld': '0.05', 'institutionsPercentHeld': '0.6'}
    assert [row[0] for row in app.grid(1)[1:]] == ['Fund 0', 'Fund 1', 'Fund 2']
    app.capture('ticker-holders')


@pytest.mark.spec('TKD-20')
def test_news(acme):
    app = acme('News')
    headlines = app.panel.get_by_role('link')
    expect(headlines).to_have_text([f'Acme headline {n:02}' for n in range(15)])
    expect(headlines.first).to_have_attribute('href', 'https://news.example/0')
    expect(app.panel).to_contain_text('Example Wire · 2026-01-01 00:00')
    app.capture('ticker-news')


@pytest.mark.spec('TKD-01')
def test_a_ticker_without_price_or_name(details):
    app = details('sparse', 'UNKNOWN.MC')
    expect(app.alert).to_contain_text('No data found for "UNKNOWN.MC"')


SECTION_MESSAGES = {
    'Chart': 'No price history',
    'Technical': 'No price history to analyse',
    'Profile': 'No summary available',
    'Financials': 'No data returned',
    'Dividends': 'No dividend history',
    'Analysts': 'No analyst recommendations',
    'Holders': 'Not available',
    'News': 'No recent news',
}


@pytest.mark.spec('TKD-01')
def test_sections_without_data_show_a_message(sign_in):
    app = sign_in('sparse', path='/stock')
    expect(app.main.get_by_role('heading', level=1)).to_have_text('Sparse Iberia')
    expect(app.side_metric('Price')).to_have_text('–')
    assert app.glance() == {**NOTHING_KNOWN, 'You hold': 'No shares'}
    for tab, message in SECTION_MESSAGES.items():
        app.open_tab(tab)
        expect(app.panel).to_contain_text(message)
    app.capture('ticker-without-data')


@pytest.mark.spec('TEC-02', 'TEC-03', 'TEC-05', 'TEC-06', 'TEC-08', 'TEC-10', 'TEC-13')
def test_technical_signals(details):
    """After closing at 10 for years, FLAT.MC jumped to 11 on the last day."""
    app = details('watcher', 'FLAT.MC', 'Technical')
    figures = {
        'Trend': 'Bullish',
        'RSI (14)': '100.0',
        'EMA 12/26': 'Bullish',
        'Bollinger (20, 2σ)': 'Above the upper band',
        'Technical target (12M)': '11.00 EUR',
        'Return': '+10.0%',
        'Max drawdown': '0.0%',
        'Sortino ratio': '–',
    }
    for label, value in figures.items():
        expect(app.metric(label)).to_have_text(value)
    expect(app.delta('RSI (14)')).to_contain_text('Overbought')
    expect(app.panel).to_contain_text('Key risk: RSI is overbought')


@pytest.mark.spec('TEC-01', 'TEC-09', 'TEC-12', 'TEC-13')
def test_technical_chart(acme):
    app = acme('Technical')
    chart = app.chart()
    traces = {t['name']: t for t in chart['traces']}
    assert set(traces) == {
        'Bollinger upper',
        'Bollinger lower',
        'Close',
        'EMA 12',
        'EMA 26',
        'SMA 50',
        'SMA 200',
        'RSI 14',
        'ADX 14',
    }
    assert sorted(chart['shapes']) == [25, 30, 70]
    assert traces['SMA 50']['y'][-1] == pytest.approx(waving().iloc[-50:].mean())
    expect(app.panel).to_contain_text('The trend is')
    expect(app.panel).to_contain_text('not investment advice')
    for metric in ('Return', 'Volatility', 'Sharpe ratio', 'Sortino ratio', 'Max drawdown', 'Avg drawdown'):
        expect(app.metric(metric)).to_be_visible()
    app.capture('ticker-technical')

    with app.redrawing():
        app.choose('10Y')
    drawn = dates(app.traces()['Close']['x'])
    assert (drawn[-1] - drawn[-2]).days in (1, 3)  # always daily
