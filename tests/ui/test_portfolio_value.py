"""docs/spec/portfolio/valuation-and-gains.md and growth-rates.md

The investor bought 100 FLAT.MC at 8 EUR 800 days ago and 10 USCO at 40 USD 400 days ago, at 0.8 EUR/USD. FLAT.MC has
always closed at 10 and closed at 11 on the last day; it paid 0.50 per share 465 and 100 days ago. USCO has always closed
at 50 and closed at 49 on the last day, at 0.9 EUR/USD since 300 days ago. So:

    value          100 × 11 + 10 × 49 × 0.9     = 1,100 + 441 = 1,541
    net invested   100 × 8 + 10 × 40 × 0.8      =   800 + 320 = 1,120
    a year ago     100 × 10 + 10 × 50 × 0.8     = 1,000 + 400 = 1,400
"""
from datetime import date

import pandas as pd
import pytest
from playwright.sync_api import expect

from tests.ui.market import TODAY, trading_day, trading_days, wednesday

AS_OF = trading_day(0)


def percent(rate):
    return f'{rate:+.2%}'


def annual_rate(flows):
    """The rate at which the present value of [(date, amount)] is zero, found by halving an interval (GRW-01)."""
    first = min(day for day, _ in flows)
    low, high = -0.99, 10.0
    for _ in range(100):
        rate = (low + high) / 2
        value = sum(amount / (1 + rate) ** ((day - first).days / 365) for day, amount in flows)
        low, high = (rate, high) if value > 0 else (low, rate)
    return rate


@pytest.mark.spec('GAIN-01', 'CUR-01', 'CUR-02', 'VAL-01', 'VAL-03')
def test_figures(sign_in):
    app = sign_in('investor')
    expect(app.main).to_contain_text(f'Values as of {AS_OF:%d %b %Y}')

    expect(app.metric('Value')).to_have_text('1,541.00 EUR')
    expect(app.metric(f'Day change ({AS_OF:%d %b})')).to_have_text('+91.00 EUR')  # 100 × 1 - 10 × 1 × 0.9
    expect(app.delta(f'Day change ({AS_OF:%d %b})')).to_contain_text('+6.28%')    # of 1,450
    expect(app.metric('Net invested')).to_have_text('1,120.00 EUR')
    expect(app.metric('Dividends collected')).to_have_text('100.00 EUR')
    expect(app.metric('Total gain')).to_have_text('+521.00 EUR')                  # 1,541 + 100 - 1,120
    expect(app.delta('Total gain')).to_contain_text('+46.52%')
    expect(app.metric('Gain (1Y)')).to_have_text('+191.00 EUR')                   # 1,541 - 1,400 + 50
    expect(app.delta('Gain (1Y)')).to_contain_text('+13.64%')
    expect(app.metric('Dividends (1Y)')).to_have_text('50.00 EUR')
    expect(app.metric('Dividend yield')).to_have_text('3.24%')                    # 50 / 1,541
    app.capture('portfolio-value')


@pytest.mark.spec('GRW-01', 'GRW-02', 'GRW-04', 'GRW-05', 'GAIN-04')
def test_growth_rates(sign_in):
    app = sign_in('investor')
    first = trading_day(800)
    year_ago = (pd.Timestamp(AS_OF) - pd.DateOffset(years=1)).date()
    last_flows = [(trading_day(100), 50), (AS_OF, 1541)]
    all_flows = [(first, -800), (trading_day(465), 50), (trading_day(400), -320), *last_flows]

    expect(app.metric('Growth (last 12 months)')).to_have_text(percent(annual_rate([(year_ago, -1400), *last_flows])))
    expect(app.metric('Annualized growth')).to_have_text(percent(annual_rate(all_flows)))
    expect(app.metric('Gain on invested (last 12 months)')).to_have_text(percent(191 / 1120))
    years = (AS_OF - first).days / 365
    expect(app.metric('Annualized gain on invested')).to_have_text(percent((1 + 521 / 1120) ** (1 / years) - 1))


@pytest.mark.spec('GRW-01', 'GRW-07', 'GRW-08', 'VAL-06')
def test_a_portfolio_started_today(sign_in):
    app = sign_in('beginner')
    expect(app.metric('Growth (last 12 months)')).to_have_text('–')
    expect(app.metric('Gain on invested (last 12 months)')).to_have_text('–')
    assert 'can look extreme' in app.metric_help('Annualized growth')

    expect(app.alert).to_contain_text('record your real purchase dates')
    assert all('markers' in trace['mode'] for trace in app.chart()['traces'])
    app.capture('portfolio-started-today')


@pytest.mark.spec('GAIN-02', 'GAIN-03', 'POS-01', 'POS-02')
def test_total_gain_explains_its_parts(sign_in):
    """Bought 10 at 10, sold 6 at 12, bought 1 at 10: 5 shares at 10 worth 11, and 2.50 + 5.00 in dividends."""
    app = sign_in('trader')
    expect(app.metric('Net invested')).to_have_text('38.00 EUR')
    expect(app.metric('Total gain')).to_have_text('+24.50 EUR')
    explanation = app.metric_help('Total gain')
    for part in ('scrip shares (0.00 EUR)', '(+5.00 EUR)', 'collected (7.50 EUR)', 'sold (+12.00 EUR)'):
        assert part in explanation


@pytest.mark.spec('VAL-08', 'VAL-09')
def test_holdings_table(sign_in):
    app = sign_in('investor')
    header, *holdings = app.list_rows('Ticker')
    assert header == ['Ticker', 'Name', 'Shares', 'Avg cost', 'Price', 'Purchase value (EUR)', 'Value (EUR)', 'Weight',
                      'Cash dividends (EUR)', 'Scrip shares', 'Gain', 'Day', '1Y', '']
    assert holdings == [
        ['FLAT.MC', 'Flat Iberia', '100', '8.00 EUR', '11.00 EUR', '800.00', '1,100.00', '71.4%', '100.00', '–',
         '+37.50%', '+10.00%', '+15.00%', 'Open'],
        ['USCO', 'Dollar Company', '10', '40.00 USD', '49.00 USD', '320.00', '441.00', '28.6%', '–', '–',
         '+22.50%', '-2.00%', '+10.25%', 'Open'],
    ]


@pytest.mark.spec('VAL-08')
def test_a_holding_opens_its_ticker(sign_in):
    app = sign_in('investor')
    app.main.get_by_role('button', name='Open').nth(1).click()
    expect(app.main.get_by_role('heading', name='Dollar Company')).to_be_visible()
    expect(app.page).to_have_url(f'{app.url}/stock')


@pytest.mark.spec('VAL-05')
def test_chart_views(sign_in):
    app = sign_in('investor')
    last = {name: trace['y'][-1] for name, trace in app.traces().items()}
    assert last == pytest.approx({'Value of your stocks': 1541, 'Value + dividends': 1641, 'Net invested': 1120,
                                  'Dividends collected': 100})

    app.choose('By stock')
    traces = app.traces()
    assert [name for name, t in traces.items() if t['stackgroup']] == ['USCO', 'FLAT.MC']  # largest on top
    assert traces['FLAT.MC']['y'][-1] == pytest.approx(1100)
    assert traces['USCO']['y'][-1] == pytest.approx(441)
    assert {'Value + dividends', 'Net invested', 'Dividends collected'} <= set(traces)
    app.capture('portfolio-by-stock')

    app.choose('Gain')
    assert app.traces()['Gain']['y'][-1] == pytest.approx(521)
    app.capture('portfolio-gain')


@pytest.mark.spec('VAL-07')
def test_allocation_uses_the_colours_of_the_value_chart(sign_in):
    app = sign_in('investor')
    app.choose('By stock')
    by_stock, donut = app.traces(0), app.chart(1)['traces'][0]
    assert dict(zip(donut['labels'], donut['values'])) == pytest.approx({'FLAT.MC': 1100, 'USCO': 441})
    colours = dict(zip(donut['labels'], donut['color']))
    assert colours == {symbol: by_stock[symbol]['lineColor'] for symbol in colours}
    assert len(set(colours.values())) == 2


@pytest.mark.spec('VAL-04')
@pytest.mark.parametrize('period, offset', [
    ('1M', pd.DateOffset(months=1)), ('3M', pd.DateOffset(months=3)), ('6M', pd.DateOffset(months=6)),
    ('2Y', pd.DateOffset(years=2)),
])
def test_periods_count_back_from_the_valuation_date(sign_in, period, offset):
    app = sign_in('investor')
    app.choose(period)
    expect(app.metric(f'Gain ({period})')).to_be_visible()
    days = trading_days()
    expected = days[days >= pd.Timestamp(AS_OF) - offset]
    drawn = app.traces()['Value of your stocks']['x']
    assert (day(drawn[0]), day(drawn[-1]), len(drawn)) == (expected[0].date(), AS_OF, len(expected))


@pytest.mark.spec('VAL-04')
def test_long_periods_have_weekly_points(sign_in):
    app = sign_in('investor')
    app.choose('Max')
    expect(app.metric('Gain (Max)')).to_be_visible()
    drawn = pd.DatetimeIndex(app.traces()['Value of your stocks']['x'])
    assert set(drawn.to_series().diff().dropna().dt.days) == {7}


@pytest.mark.spec('GAIN-01')
def test_gain_over_the_whole_history_counts_the_first_purchase_once(sign_in):
    """100 shares bought at 10 on a Wednesday, still worth 10, and 50 EUR in dividends."""
    app = sign_in('midweek')
    expect(app.metric('Total gain')).to_have_text('+50.00 EUR')
    app.choose('Max')
    app.capture('portfolio-max')
    expect(app.metric('Gain (Max)')).to_have_text('+50.00 EUR')


@pytest.mark.spec('GAIN-01')
def test_dividend_figures_do_not_depend_on_weekly_points(sign_in):
    """The dividend is from the last trading day, so it is in the last 12 months whatever period is shown."""
    app = sign_in('midweek')
    expect(app.metric('Dividend yield')).to_have_text('5.00%')
    app.choose('Max')
    expect(app.metric('Dividends (Max)')).to_have_text('50.00 EUR')
    expect(app.metric('Dividend yield')).to_have_text('5.00%')


@pytest.mark.spec('VAL-05')
def test_gain_chart_starts_at_zero_with_weekly_points(sign_in):
    app = sign_in('midweek')
    app.choose('Max')
    app.choose('Gain')
    assert app.traces()['Gain']['y'][0] == pytest.approx(0)


@pytest.mark.spec('VAL-01', 'VAL-02')
def test_valued_on_the_latest_date_with_prices_for_every_stock(sign_in):
    app = sign_in('late')
    as_of = trading_days()[-6].date()
    expect(app.main).to_contain_text(f'Values as of {as_of:%d %b %Y}')
    expect(app.main).to_contain_text('newer prices are waiting for LATE.MC')
    expect(app.metric('Value')).to_have_text('200.00 EUR')  # FLAT.MC at 10, not at its newer 11
    app.capture('portfolio-waiting-for-prices')

    app.open_tab('Transactions')
    app.record('LATE.MC', 'Buy', 10, 10)
    app.open_tab('Value')
    expect(app.metric('Value')).to_have_text('300.00 EUR')


@pytest.mark.spec('CUR-01', 'CUR-03')
def test_quotes_in_pence(sign_in):
    app = sign_in('pence')
    expect(app.metric('Value')).to_have_text('60.00 EUR')         # 10 × 500p at 1.2 EUR/GBP
    expect(app.metric('Net invested')).to_have_text('48.00 EUR')  # 10 × 400p


@pytest.mark.spec('CUR-05')
def test_a_missing_exchange_rate_leaves_only_the_transactions(sign_in):
    app = sign_in('rateless')
    expect(app.alert).to_contain_text('CHFEUR=X')
    expect(app.alert).to_contain_text('make load TICKERS="CHFEUR=X"')
    app.capture('portfolio-without-exchange-rate')
    app.open_tab('Dividends')
    expect(app.alert).to_contain_text('make load TICKERS="CHFEUR=X"')

    app.open_tab('Transactions')
    app.record('SWISS.SW', 'Buy', 1, 95)
    expect(app.alert).to_contain_text('Bought 1 SWISS.SW')
    expect(app.panel).to_contain_text('Transaction history (2)')


@pytest.mark.spec('POS-03', 'GRW-06')
def test_everything_sold(sign_in):
    """Bought 10 at 10 and sold them at 12, after 5 EUR in dividends."""
    app = sign_in('soldout')
    expect(app.metric('Value')).to_have_text('0.00 EUR')
    expect(app.metric('Total gain')).to_have_text('+25.00 EUR')
    expect(app.metric('Annualized gain on invested')).to_have_text('–')
    expect(app.alert).to_contain_text('You hold no shares right now')
    app.capture('portfolio-everything-sold')

    app.open_tab('Transactions')
    app.record('FLAT.MC', 'Buy', 10, 11)
    app.open_tab('Value')
    assert app.list_rows('Ticker')[1][3] == '11.00 EUR'  # the earlier cost is gone


def test_an_empty_portfolio_explains_how_to_start(sign_in):
    app = sign_in('newcomer')
    expect(app.alert).to_contain_text('Record the stocks you have bought in the Transactions tab')
    app.capture('portfolio-empty')


def day(text):
    return date.fromisoformat(str(text)[:10])
