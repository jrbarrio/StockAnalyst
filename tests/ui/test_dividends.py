"""docs/spec/dividends/dividends-received.md and future-dividends.md (portfolio projection)

The scrip customer bought 100 FLAT.MC 800 days ago, which paid 0.50 per share 465 and 100 days ago, and recorded 5
shares as the scrip dividend of the latest. They bought 50 DIVI.MC 600 days ago, which paid 1.00 per share 515 and 150
days ago, and 2 more for 40 EUR 15 days after the first of those: that looks like its scrip shares.
"""

from datetime import date

import pandas as pd
import pytest
from playwright.sync_api import expect

from stockanalyst.domain.dates import timestamp
from tests.ui.market import TODAY, trading_day

CASH, SCRIP = 'Cash', 'Scrip (shares)'


@pytest.fixture
def dividends(sign_in):
    def opened(scenario='scrip'):
        app = sign_in(scenario)
        app.open_tab('Dividends')
        return app

    return opened


def received(app):
    """{(ex-dividend date, ticker): how it was received}"""
    return {(row[0], row[1]): row[-1] for row in app.grid()[1:]}


@pytest.mark.spec('DIV-01', 'DIV-02', 'DIV-03', 'DIV-04', 'DIV-05', 'DIV-06', 'DIV-13')
def test_dividend_history(dividends):
    app = dividends()
    assert app.grid()[1:] == [
        [f'{trading_day(515)}', 'DIVI.MC', '50', '1', '50', SCRIP],  # suggested by the purchase of 2
        [f'{trading_day(465)}', 'FLAT.MC', '100', '0.5', '50', CASH],
        [f'{trading_day(150)}', 'DIVI.MC', '52', '1', '52', CASH],
        [f'{trading_day(100)}', 'FLAT.MC', '100', '0.5', '50', SCRIP],  # recorded
    ]
    expect(app.panel).to_contain_text('4 payments: 102.00 EUR collected in cash; 100.00 EUR taken as scrip shares')
    expect(app.panel).to_contain_text('1 of the scrip ones are suggested')
    app.capture('dividends')


@pytest.mark.spec('DIV-08', 'DIV-11')
def test_figures(dividends):
    app = dividends()
    expect(app.metric('Dividends collected')).to_have_text('102.00 EUR')
    expect(app.metric('Last 12 months')).to_have_text('52.00 EUR')
    expect(app.metric('Received as shares')).to_have_text('100.00 EUR')
    expect(app.metric('Dividend yield')).to_have_text('2.37%')  # 52 / (105 × 11 + 52 × 20)


@pytest.mark.spec('DIV-09', 'DIV-10', 'POS-04', 'TX-13')
def test_scrip_shares_are_free(sign_in):
    app = sign_in('scrip')
    expect(app.side_metric('Net invested')).to_have_text('2,000.00 EUR')
    holdings = {row[0].split()[0]: row for row in app.list_rows('Ticker')[1:]}
    assert (holdings['FLAT.MC'][2], holdings['FLAT.MC'][8]) == ('9.52 EUR', '5')  # 1,000 / 105
    assert (holdings['DIVI.MC'][2], holdings['DIVI.MC'][8]) == ('19.23 EUR', '2')  # 1,000 / 52
    app.open_tab('Transactions')
    assert [row[2] for row in app.list_rows('Date')[1:]] == ['Buy', 'Buy', 'Scrip', 'Scrip']


@pytest.mark.spec('DIV-04', 'DIV-07', 'DIV-10', 'TX-13')
def test_change_how_a_dividend_was_received(dividends):
    app = dividends()
    suggested = (f'{trading_day(515)}', 'DIVI.MC')
    app.receive_as(CASH, row=0)
    expect(app.metric('Dividends collected')).to_have_text('152.00 EUR')
    assert received(app)[suggested] == CASH

    app.open_tab('Value')
    expect(app.side_metric('Net invested')).to_have_text('2,040.00 EUR')  # the 2 shares are a normal purchase again
    app.open_tab('Transactions')
    assert [row[2] for row in app.list_rows('Date')[1:]] == ['Buy', 'Buy', 'Buy', 'Scrip']


@pytest.mark.spec('DIV-07', 'DIV-16')
def test_a_recorded_scrip_dividend_cannot_be_changed_to_cash(dividends):
    app = dividends()
    assert 'delete the Scrip dividend transaction' in app.why_not_receive_in_cash(row=3)
    expect(app.metric('Dividends collected')).to_have_text('102.00 EUR')
    app.capture('dividend-recorded-as-scrip')


@pytest.mark.spec('DIV-13')
def test_filter_the_history_by_ticker(dividends):
    app = dividends()
    app.select('Ticker', 'FLAT.MC · Flat Iberia')
    expect(app.panel).to_contain_text('2 payments')
    assert {symbol for _, symbol in received(app)} == {'FLAT.MC'}


@pytest.mark.spec('DIV-12')
def test_yearly_chart(dividends):
    app = dividends()
    per_year = {}
    for days, symbol, amount in [
        (515, 'DIVI.MC', 50),
        (465, 'FLAT.MC', 50),
        (150, 'DIVI.MC', 52),
        (100, 'FLAT.MC', 50),
    ]:
        pattern = '/' if days in (515, 100) else ''
        key = (symbol, pattern, str(trading_day(days).year))
        per_year[key] = per_year.get(key, 0) + amount
    drawn = {
        (t['name'], t['pattern'] or '', str(x)): y for t in app.chart()['traces'] for x, y in zip(t['x'], t['y']) if y
    }
    assert drawn == per_year

    app.choose('Total')
    traces = app.traces()
    assert sum(traces['Cash']['y']) == pytest.approx(102)
    assert sum(traces['Scrip']['y']) == pytest.approx(100)
    app.capture('dividends-yearly-totals')


def projected():
    """[(date, symbol, amount)] (FUT-01 to FUT-04): the last 12 months again, on the shares held now."""
    end = date(TODAY.year + 1, 12, 31)
    payments = [
        ((timestamp(trading_day(days)) + pd.DateOffset(years=years)).date(), symbol, amount)
        for days, symbol, amount in [(100, 'FLAT.MC', 52.5), (150, 'DIVI.MC', 52.0)]
        for years in (1, 2)
    ]
    return sorted(p for p in payments if TODAY <= p[0] <= end)


@pytest.mark.spec('DIV-14', 'FUT-01', 'FUT-02', 'FUT-03', 'FUT-04', 'FUT-06', 'FUT-07')
def test_projection(dividends):
    app = dividends()
    expected = projected()
    total = sum(amount for *_, amount in expected)
    expect(app.metric(f'Expected to Dec {TODAY.year + 1}')).to_have_text(f'{total:,.2f} EUR')
    expect(app.metric('Next 12 months')).to_have_text('104.50 EUR')
    expect(app.metric('Forward yield')).to_have_text('4.76%')  # 104.50 / 2,195
    expect(app.metric('Next payment')).to_have_text(f'{expected[0][2]:,.2f} EUR')

    months = bars(app.chart(1))
    assert months == {(symbol, f'{day:%b %Y}'): amount for day, symbol, amount in expected}
    app.choose('Year')
    assert sum(bars(app.chart(1)).values()) == pytest.approx(total)

    app.expand('Expected payments')
    assert [row[:2] for row in app.grid(1)[1:]] == [[f'{day}', symbol] for day, symbol, _ in expected]


def bars(chart):
    return {(t['name'], str(x)): y for t in chart['traces'] if t['type'] == 'bar' for x, y in zip(t['x'], t['y']) if y}


@pytest.mark.spec('FUT-08')
def test_projection_without_dividends(dividends):
    app = dividends('splits')
    expect(app.alert).to_contain_text('None of your current holdings paid dividends in the last 12 months')
