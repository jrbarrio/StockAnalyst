"""docs/spec/alerts/dividend-value-criteria.md

VALUE.MC and ADIP.MC rose for years, fell sharply and rebounded on the last day; PEND.MC and ADULL.MC just rose.
VALUE.MC and PEND.MC have ratios and dividends that meet the fundamentals; the other two don't.
"""
import pytest
from playwright.sync_api import expect

ALL_MET, PENDING, NOT_MET = ('All criteria met', 'Fundamentals met, timing signals pending', 'Fundamentals not met')


@pytest.mark.spec('ALR-05', 'ALR-06', 'ALR-07', 'ALR-08', 'ALR-09')
def test_ranking(sign_in):
    app = sign_in('screener', path='/alerts')
    assert ranking(app) == [
        ('VALUE.MC · owned · selected', ALL_MET, '3/4 timing, 4/4 fundamentals'),
        ('ADIP.MC', NOT_MET, '3/4 timing, 0/4 fundamentals'),
        ('PEND.MC', PENDING, '1/4 timing, 4/4 fundamentals'),
        ('ADULL.MC', NOT_MET, '1/4 timing, 0/4 fundamentals'),
    ]  # UNKNOWN.MC has no data
    for label, value in {'All criteria met': '1', 'Entry signal': '2', 'Tickers checked': '4'}.items():
        expect(app.side_metric(label)).to_have_text(value)
    assert [is_framed(row) for row in rows(app).all()] == [True, True, False, False]
    expect(app.main).to_contain_text('not investment advice')
    app.capture('alerts')


@pytest.mark.spec('ALR-08', 'ALR-12')
def test_grid(sign_in):
    app = sign_in('screener', path='/alerts')
    assert {symbol: position(app, symbol) for symbol in ('VALUE.MC', 'ADIP.MC', 'PEND.MC', 'ADULL.MC')} == {
        'VALUE.MC': (3, 4), 'ADIP.MC': (3, 0), 'PEND.MC': (1, 4), 'ADULL.MC': (1, 0)}
    expect(in_grid(app)).to_have_count(4)
    assert [has_visible_border(in_grid(app, symbol)) for symbol in ('VALUE.MC', 'ADIP.MC', 'PEND.MC', 'ADULL.MC')] == [
        True, True, False, False]
    expect(in_grid(app, 'ADIP.MC')).to_have_accessible_name(
        'ADIP.MC: Dip Iberia, 3 timing signals and 0 fundamentals met, entry signal')
    highlighted = app.main.locator('.alerts-grid .cell.all')
    assert [(cell.get_attribute('data-timing'), cell.get_attribute('data-fundamentals'))
            for cell in highlighted.all()] == [('2', '4'), ('3', '4'), ('4', '4')]


@pytest.mark.spec('ALR-13')
@pytest.mark.parametrize('act', ['click', 'Enter'])
def test_select_a_ticker_in_the_grid(sign_in, act):
    app = sign_in('screener', path='/alerts')
    expect(criteria(app)).to_have_text('VALUE.MC, Value Iberia')  # the first of the ranking
    expect(app.main.get_by_text('✓ Payout ratio under 80%')).to_be_visible()

    ticker = in_grid(app, 'ADIP.MC')
    ticker.click() if act == 'click' else ticker.press(act)
    expect(criteria(app)).to_have_text('ADIP.MC, Dip Iberia')
    expect(app.main.get_by_text('✗ Payout ratio under 80%')).to_be_visible()
    expect(app.main.get_by_text('✓ RSI recovering from oversold')).to_be_visible()
    expect(ticker).to_have_attribute('aria-pressed', 'true')
    expect(in_grid(app, 'VALUE.MC')).to_have_attribute('aria-pressed', 'false')
    expect(ticker).to_be_focused()  # so the keyboard goes on from there


@pytest.mark.spec('ALR-13')
def test_select_a_ticker_in_the_ranking(sign_in):
    app = sign_in('screener', path='/alerts')
    rows(app).nth(2).get_by_role('button', name='PEND.MC').click()
    expect(criteria(app)).to_have_text('PEND.MC, Pending Iberia')
    expect(in_grid(app, 'PEND.MC')).to_have_attribute('aria-pressed', 'true')
    expect(rows(app).get_by_role('button').filter(has_text='selected')).to_have_text(['PEND.MC · selected'])


@pytest.mark.spec('ALR-12')
def test_a_cell_grows_to_show_all_its_tickers(sign_in):
    app = sign_in('crowd', path='/alerts')
    expect(in_grid(app)).to_have_count(41)
    assert len({position(app, symbol) for symbol in in_grid(app).all_inner_texts()}) == 1
    outside = app.main.locator('.alerts-grid').evaluate('''grid => [...grid.querySelectorAll('.ticker')].filter(ticker => {
        const inner = ticker.getBoundingClientRect(), cell = ticker.parentElement.getBoundingClientRect();
        return inner.bottom > cell.bottom || inner.right > cell.right;
    }).length''')
    assert outside == 0
    app.capture('alerts-crowded')


@pytest.mark.spec('ALR-10')
def test_open_a_ticker(sign_in):
    app = sign_in('screener', path='/alerts')
    app.main.get_by_role('button', name='Open').nth(2).click()
    expect(app.main.get_by_role('heading', level=1)).to_have_text('Pending Iberia')


def rows(app):
    """The tickers of the ranking, in order."""
    return app.main.locator('[class*="st-key-alert_"]')


def ranking(app):
    expect(rows(app).first).to_be_visible()
    found = []
    for row in rows(app).all():
        verdict, counts = row.get_by_test_id('stMarkdown').filter(has_text='timing,').inner_text().split('\n')
        found.append((row.get_by_role('button').first.inner_text(), verdict, counts))
    return found


def in_grid(app, symbol=None):
    tickers = app.main.locator('.alerts-grid .ticker')
    return tickers.filter(has_text=symbol) if symbol else tickers


def position(app, symbol):
    """(timing signals, fundamentals) of the cell the ticker is in."""
    return tuple(in_grid(app, symbol).evaluate(
        'ticker => [Number(ticker.parentElement.dataset.timing), Number(ticker.parentElement.dataset.fundamentals)]'))


def criteria(app):
    """The title of the selected ticker's criteria."""
    return app.main.get_by_role('heading', level=3).first


def is_framed(row):
    return row.evaluate('row => [row, row.parentElement].some(e => parseFloat(getComputedStyle(e).borderTopWidth) > 0)')


def has_visible_border(element):
    return element.evaluate("e => getComputedStyle(e).borderTopColor !== 'rgba(0, 0, 0, 0)'")


@pytest.mark.spec('ALR-01', 'ALR-02', 'ALR-05')
def test_criteria_in_the_technical_tab(sign_in):
    app = sign_in('screener', path='/stock')  # VALUE.MC, the only one owned
    app.open_tab('Technical')
    expect(app.panel).to_contain_text('Dividend value criteria: All criteria met (4/4 fundamentals, 3/4 timing signals)')
    for met in ('Yield above its 5-year average', 'Payout ratio under 80%', 'Dividends every year for 5 years, no cuts',
                'P/E under 20', 'RSI recovering from oversold', 'Price near or below the lower Bollinger band',
                'Pullback toward a rising SMA 200'):
        expect(app.panel.get_by_text(f'✓ {met}')).to_be_visible()
    expect(app.panel.get_by_text('✗ EMA 12 above EMA 26')).to_be_visible()
    app.capture('ticker-criteria-met')


@pytest.mark.spec('ALR-03')
def test_criteria_without_data(sign_in):
    app = sign_in('investor', path='/stock')  # FLAT.MC has no ratios
    app.open_tab('Technical')
    expect(app.panel.get_by_text('– P/E under 20')).to_be_visible()
    expect(app.panel).to_contain_text('Fundamentals not met')


def test_no_tickers(sign_in):
    app = sign_in('newcomer', path='/alerts')
    expect(app.alert).to_contain_text('No tickers to check yet')
