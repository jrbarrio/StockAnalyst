"""docs/spec/tickers/followed-tickers.md"""
import re

import pytest
from playwright.sync_api import expect

from tests.ui.market import trading_day

RED, GREEN = 'red', 'green'


@pytest.fixture
def tickers(sign_in):
    def opened(scenario):
        app = sign_in(scenario, path='/')
        app.go_to('My tickers')
        return app
    return opened


def add(app, symbol):
    app.sidebar.get_by_role('textbox', name='Add a ticker').fill(symbol)
    app.sidebar.get_by_role('button', name='Add to observation').click()
    app.settle()


def buttons(app):
    """The symbols listed in the open lists of the sidebar."""
    texts = app.sidebar.locator('[class*="st-key-select_"] button').filter(visible=True).all_inner_texts()
    return [text.split()[0] for text in texts]


@pytest.mark.spec('WAT-01', 'WAT-12', 'WAT-13', 'WAT-14')
def test_lists(tickers):
    app = tickers('investor')
    assert buttons(app) == []  # both lists start closed
    app.expand('My tickers (2)')
    app.expand('Observation (1)')
    assert buttons(app) == ['FLAT.MC', 'USCO', 'ACME.MC']
    expect(app.main.get_by_role('heading', level=1)).to_have_text('Flat Iberia')
    expect(app.sidebar).to_contain_text(re.compile(r'FLAT.MC data loaded: \d\d \w{3} \d{4} \d\d:\d\d'))
    expect(app.sidebar).to_contain_text(f'FLAT.MC latest price: {trading_day(0):%d %b %Y}')

    rise = app.sidebar.get_by_text('+10.00%', exact=True).filter(visible=True)
    fall = app.sidebar.get_by_text('-2.00%', exact=True).filter(visible=True)
    assert hue(rise) == GREEN and hue(fall) == RED
    app.capture('tickers-lists')


def hue(text):
    red, green, _ = map(int, re.findall(r'\d+', text.evaluate('node => getComputedStyle(node).color'))[:3])
    if abs(red - green) < 50:
        return None  # neither: the colour of normal text, light or dark
    return RED if red > green else GREEN


@pytest.mark.spec('WAT-12', 'WAT-13')
def test_select_a_ticker(tickers):
    app = tickers('watcher')
    expect(app.main.get_by_role('heading', level=1)).to_have_text('Acme Iberia, S.A.')  # no ticker is owned
    app.expand('Observation (3)')
    assert buttons(app) == ['ACME.MC', 'FLAT.MC', 'USCO']
    app.sidebar.locator('.st-key-select_USCO button').filter(visible=True).click()
    expect(app.main.get_by_role('heading', level=1)).to_have_text('Dollar Company')


@pytest.mark.spec('WAT-13')
def test_welcome_without_tickers(tickers):
    app = tickers('newcomer')
    expect(app.alert).to_contain_text('You are not following any tickers yet')
    app.capture('tickers-welcome')


@pytest.mark.spec('WAT-03', 'WAT-04', 'WAT-05', 'WAT-08')
def test_add_a_ticker_that_is_not_stored(tickers):
    app = tickers('newcomer')
    app.expand('Observation (0)')
    add(app, '  newco.st ')
    expect(app.main.get_by_role('heading', level=1)).to_have_text('New Company AB')
    expect(app.sidebar).to_contain_text('Observation (1)')

    # Its exchange rate was downloaded too: a purchase can be valued.
    app.go_to('My portfolio')
    app.open_tab('Transactions')
    app.record('NEWCO.ST', 'Buy', 10, 100)
    app.open_tab('Value')
    expect(app.side_metric('Value')).to_have_text('100.00 EUR')


@pytest.mark.spec('WAT-04', 'WAT-06', 'WAT-07')
def test_additions_that_change_nothing(tickers):
    app = tickers('watcher')
    app.expand('Observation (3)')
    add(app, '   ')
    expect(app.sidebar).to_contain_text('Observation (3)')
    add(app, 'NOSUCH')
    expect(app.sidebar.get_by_test_id('stAlert')).to_contain_text('No data found for "NOSUCH"')
    app.capture('ticker-not-found')
    expect(app.sidebar).to_contain_text('Observation (3)')
    add(app, 'usco')
    expect(app.sidebar).to_contain_text('Observation (3)')


@pytest.mark.spec('WAT-02')
def test_tickers_move_between_the_lists(tickers):
    app = tickers('watcher')
    for kind, owned, observed in [('Buy', 1, 2), ('Sell', 0, 3)]:
        app.go_to('My portfolio')
        app.open_tab('Transactions')
        app.record('USCO', kind, 3, 50)
        app.go_to('My tickers')
        expect(app.sidebar).to_contain_text(f'My tickers ({owned})')
        expect(app.sidebar).to_contain_text(f'Observation ({observed})')


@pytest.mark.spec('WAT-09', 'WAT-10')
def test_remove_a_ticker_without_transactions(tickers):
    app = tickers('investor')
    app.expand('My tickers (2)')
    app.expand('Observation (1)')
    remove = app.sidebar.locator('[class*="st-key-remove_observation_"] button').filter(visible=True)
    expect(remove).to_have_count(1)  # not for the owned ones
    remove.click()
    expect(app.sidebar).to_contain_text('Observation (0)')


@pytest.mark.spec('WAT-10', 'WAT-11')
def test_removing_a_ticker_with_transactions_asks_first(tickers):
    app = tickers('soldout')
    app.expand('Observation (1)')
    app.sidebar.get_by_test_id('stPopover').get_by_role('button').filter(visible=True).click()
    popover = app.page.get_by_test_id('stPopoverBody')
    expect(popover).to_contain_text('delete its 2 transactions?')
    app.capture('ticker-removal')
    popover.get_by_role('button', name='Delete FLAT.MC').click()
    expect(app.sidebar).to_contain_text('Observation (0)')

    app.go_to('My portfolio')
    expect(app.alert).to_contain_text('Your portfolio is empty')
    app.go_to('My tickers')
    app.expand('Observation (0)')
    add(app, 'FLAT.MC')  # still stored
    expect(app.main.get_by_role('heading', level=1)).to_have_text('Flat Iberia')
