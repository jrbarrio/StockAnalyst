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
    rows = app.list_rows('#')[1:]
    assert [(row[1], row[3], row[4], row[6]) for row in rows] == [
        ('VALUE.MC · owned', '3/4', '4/4', ALL_MET),
        ('ADIP.MC', '3/4', '0/4', NOT_MET),
        ('PEND.MC', '1/4', '4/4', PENDING),
        ('ADULL.MC', '1/4', '0/4', NOT_MET),
    ]  # UNKNOWN.MC has no data
    for label, value in {'All criteria met': '1', 'Entry signal': '2', 'Tickers checked': '4'}.items():
        expect(app.metric(label)).to_have_text(value)
    assert [is_framed(app, symbol) for symbol in ('VALUE.MC', 'ADIP.MC', 'PEND.MC', 'ADULL.MC')] == [
        True, True, False, False]
    expect(app.main).to_contain_text('not investment advice')
    app.capture('alerts')


def is_framed(app, symbol):
    """Whether something between the ticker's row and the page draws a border."""
    return app.main.get_by_text(symbol, exact=True).evaluate('''node => {
        for (let e = node; e && e.dataset.testid !== 'stMain'; e = e.parentElement)
            if (parseFloat(getComputedStyle(e).borderTopWidth) > 0) return true;
        return false;
    }''')


@pytest.mark.spec('ALR-10')
def test_open_a_ticker(sign_in):
    app = sign_in('screener', path='/alerts')
    app.main.get_by_role('button', name='Open').nth(2).click()
    expect(app.main.get_by_role('heading', level=1)).to_have_text('Pending Iberia')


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
