"""How the client handles addresses, failures, repeated clicks and text it doesn't expect, across docs/spec."""

from uuid import uuid4

import pytest
from playwright.sync_api import expect

from tests.ui.app_page import AppPage
from tests.ui.market import TODAY


def heading(app):
    return app.main.get_by_role('heading', level=1)


@pytest.mark.spec('TKD-22')
def test_the_address_keeps_the_ticker(sign_in):
    app = sign_in('watcher', path='/stock?symbol=USCO')
    expect(heading(app)).to_have_text('Dollar Company')
    app.page.reload()
    expect(heading(app)).to_have_text('Dollar Company')

    app.expand('Observation')
    app.select_ticker('FLAT.MC')
    expect(app.page).to_have_url(app.ticker_url('FLAT.MC'))
    app.page.go_back()
    expect(heading(app)).to_have_text('Dollar Company')

    app.go_to('Alerts')
    app.go_to('My tickers')
    expect(heading(app)).to_have_text('Dollar Company')


@pytest.mark.spec('TKD-22')
def test_the_address_of_a_ticker_not_followed_shows_the_default_one(sign_in):
    app = sign_in('watcher', path='/stock?symbol=VALUE.MC')
    expect(heading(app)).to_have_text('Acme Iberia, S.A.')


@pytest.mark.spec('TKD-20')
def test_only_web_addresses_are_links(sign_in):
    app = sign_in('watcher', path='/stock')
    app.page.route(
        '**/api/tickers/*/news',
        lambda route: route.fulfill(
            json=[
                {'id': str(n), 'title': f'<b>Headline</b> {n}', 'url': url, 'provider': None, 'published_at': None}
                for n, url in enumerate(['javascript:document.title="run"', 'https://news.example/1', None])
            ]
        ),
    )
    app.open_tab('News')
    expect(app.panel).to_contain_text('<b>Headline</b> 0')
    expect(app.panel.get_by_role('link')).to_have_text(['<b>Headline</b> 1'])


@pytest.mark.spec('ARC-12')
def test_a_tab_that_fails_does_not_affect_the_others(sign_in):
    app = sign_in('watcher', path='/stock')
    app.page.route(
        '**/api/tickers/*/holders',
        lambda route: route.fulfill(
            status=500, json={'code': 'internal', 'reason': 'not_accepted', 'values': {'detail': 'It failed'}}
        ),
    )
    app.open_tab('Holders')
    expect(app.alert).to_contain_text('It failed.')
    app.open_tab('News')
    expect(app.panel).to_contain_text('Acme headline 00')


@pytest.mark.spec('ARC-04')
def test_trying_again_after_an_outage(sign_in):
    app = sign_in('watcher', path='/')
    app.page.route(
        '**/api/watchlist',
        lambda route: route.fulfill(
            status=503,
            json={'code': 'storage_unavailable', 'reason': 'storage_unavailable', 'values': {'detail': 'refused'}},
        ),
    )
    app.go_to_link('My tickers')
    expect(app.alert).to_contain_text('Could not connect to the database.')
    app.page.unroute('**/api/watchlist')
    app.main.get_by_role('button', name='Try again').click()
    expect(heading(app)).to_have_text('Acme Iberia, S.A.')


@pytest.mark.spec('ACC-07')
def test_a_session_that_ends_goes_back_to_the_sign_in_page(sign_in):
    app = sign_in('watcher')
    app.page.context.clear_cookies()
    app.go_to_link('My tickers')
    expect(app.main.get_by_role('button', name='Sign in with Google')).to_be_visible()


@pytest.mark.spec('TX-15')
def test_a_double_click_records_once(sign_in):
    app = sign_in('newcomer')
    app.open_tab('Transactions')
    app.panel.get_by_label('Ticker', exact=True).fill('FLAT.MC')
    app.panel.get_by_label('Shares', exact=True).fill('5')
    app.panel.get_by_role('button', name='Record', exact=True).dblclick()
    app.settle()
    expect(app.panel).to_contain_text('Transaction history (1)')


@pytest.mark.spec('VAL-11')
def test_changing_the_colours_or_the_view_asks_the_server_for_nothing(sign_in):
    app = sign_in('investor')
    requests = []
    app.page.on('request', lambda request: requests.append(request.url))
    app.choose('Gain', 'Colour by')
    app.choose('By stock', 'Show')
    assert [url for url in requests if '/api/' in url] == []


@pytest.mark.spec('VAL-08')
def test_names_with_html_are_text_in_charts(sign_in):
    app = sign_in('markup')
    app.choose('By stock', 'Show')
    chart = app.panel.locator('.js-plotly-plot')
    expect(chart).to_be_visible()
    chart.hover(position={'x': 400, 'y': 200})
    hover = chart.locator('.hoverlayer')
    expect(hover).to_contain_text('<b>Bold</b> & *Sons* [A] $1$')


@pytest.mark.spec('TX-14')
def test_text_that_is_not_a_number_is_not_taken_as_an_empty_price(sign_in):
    app = sign_in('newcomer')
    app.open_tab('Transactions')
    app.panel.get_by_label('Ticker', exact=True).fill('FLAT.MC')
    app.panel.get_by_label('Shares', exact=True).fill('5')
    price = app.panel.get_by_label('Price per share', exact=True)
    price.press_sequentially('8e')
    app.panel.get_by_role('button', name='Record', exact=True).click()
    expect(app.alert.first).to_contain_text('Check these values: price per share.')
    expect(app.panel).to_contain_text('No transactions yet')

    price.fill('8')
    app.panel.get_by_role('button', name='Record', exact=True).click()
    expect(app.alert).to_contain_text('at 8.0000')


@pytest.mark.spec('TX-26')
def test_a_decimal_comma_is_not_dropped(sign_in):
    """A number field of a browser in English gave 1035."""
    app = sign_in('newcomer')
    app.open_tab('Transactions')
    app.record('FLAT.MC', 'Buy', '1,234', '10,35')
    expect(app.alert.first).to_contain_text('Shares: "1,234" can be read in two ways: write 1.2340 or 1234.')
    expect(app.panel).to_contain_text('No transactions yet')
    app.record('FLAT.MC', 'Buy', '1.2340', '10,35')
    expect(app.alert).to_contain_text('Bought 1.234 FLAT.MC')
    expect(app.alert).to_contain_text('at 10.3500')


@pytest.mark.spec('TX-27')
def test_a_transaction_half_entered_stays_while_visiting_other_pages(sign_in):
    app = sign_in('newcomer')
    app.open_tab('Transactions')
    app.panel.get_by_label('Ticker', exact=True).fill('FLAT.MC')
    app.panel.get_by_label('Shares', exact=True).fill('5')
    app.go_to_link('My profile')
    app.go_to_link('My portfolio')
    expect(app.panel.get_by_label('Ticker', exact=True)).to_have_value('FLAT.MC')
    app.panel.get_by_role('button', name='Record', exact=True).click()
    expect(app.panel).to_contain_text('Transaction history (1)')
    app.go_to_link('My profile')
    app.go_to_link('My portfolio')
    expect(app.panel.get_by_label('Ticker', exact=True)).to_have_value('')


@pytest.mark.spec('TX-12')
def test_huge_amounts_can_be_seen_and_deleted(sign_in):
    app = sign_in('newcomer')
    app.open_tab('Transactions')
    app.record('FLAT.MC', 'Buy', 10**12, 10**10)
    expect(app.panel).to_contain_text('10,000,000,000,000,000,000,000.00')
    app.page.reload()
    expect(app.side_metric('Net invested')).to_have_text('10,000,000,000,000,000,000,000.00 EUR')
    app.open_tab('Transactions')
    app.panel.get_by_role('button', name='Delete').click()
    expect(app.panel).to_contain_text('No transactions yet')


@pytest.mark.spec('WAT-10')
def test_a_ticker_with_transactions_the_page_does_not_know_is_not_removed(sign_in):
    app = sign_in('watcher', path='/stock?symbol=USCO')
    app.expand('Observation (3)')
    for side in ('buy', 'sell'):  # in another tab
        response = app.page.request.post(
            f'{app.url}/api/transactions',
            headers={'Origin': app.url},
            data={'symbol': 'USCO', 'type': side, 'date': f'{TODAY}', 'shares': 1, 'price': 50},
        )
        assert response.status == 201
    remove = app.sidebar.get_by_role('button', name='Stop following USCO')
    remove.click()
    expect(app.side_alert).to_contain_text('USCO now has 2 recorded transactions')
    remove.click()
    expect(app.removal).to_contain_text('delete its 2 transactions?')
    app.removal.get_by_role('button', name='Delete USCO').click()
    expect(app.sidebar).to_contain_text('Observation (2)')


@pytest.mark.spec('ALR-14')
def test_the_address_keeps_the_selected_alert(sign_in):
    app = sign_in('screener', path='/alerts')
    ticker = app.main.locator('.ticker[aria-pressed="false"]').first
    symbol = ticker.inner_text()
    ticker.click()
    expect(app.page).to_have_url(f'{app.url}/alerts?symbol={symbol}')
    app.page.reload()
    expect(app.main.locator('.ticker[aria-pressed="true"]')).to_have_text(symbol)


@pytest.mark.spec('ACC-13')
def test_a_page_of_the_previous_customer_changes_nothing(sign_in, context, in_memory_app, identity_provider):
    old = sign_in('investor')
    old.open_tab('Transactions')
    old.panel.get_by_label('Ticker', exact=True).fill('FLAT.MC')
    old.panel.get_by_label('Shares', exact=True).fill('5')
    context.clear_cookies()
    identity_provider.user = {'sub': f'newcomer:{uuid4().hex}', 'email': 'new@example.com', 'name': 'Newcomer Example'}
    new = AppPage(context.new_page(), in_memory_app.url, old.screenshots)
    new.open()
    new.page.get_by_role('button', name='Sign in with Google').click()
    expect(new.sidebar).to_contain_text('Signed in as Newcomer Example')

    old.panel.get_by_role('button', name='Record', exact=True).click()
    expect(old.alert).to_contain_text('Another account has signed in')
    new.open_tab('Transactions')
    expect(new.panel).to_contain_text('No transactions yet')
    old.main.get_by_role('button', name='Reload').click()
    expect(old.sidebar).to_contain_text('Signed in as Newcomer Example')
    expect(old.panel).to_contain_text('Your portfolio is empty')


@pytest.mark.spec('ACC-08')
def test_a_log_out_that_fails_says_so(sign_in):
    app = sign_in('investor')
    app.page.route('**/logout', lambda route: route.abort())
    app.sidebar.get_by_role('button', name='Log out').click()
    expect(app.alert).to_contain_text('The app does not answer')
    app.page.unroute('**/logout')
    app.main.get_by_role('button', name='Try again').click()
    app.sidebar.get_by_role('button', name='Log out').click()
    expect(app.main.get_by_role('button', name='Sign in with Google')).to_be_visible()


@pytest.mark.spec('TX-15')
def test_a_transaction_that_could_not_be_sent_stays_in_the_form(sign_in):
    app = sign_in('newcomer')
    app.open_tab('Transactions')
    app.page.route('**/api/transactions', lambda route: route.abort())
    app.panel.get_by_label('Ticker', exact=True).fill('FLAT.MC')
    app.panel.get_by_label('Shares', exact=True).fill('5')
    app.panel.get_by_role('button', name='Record', exact=True).click()
    expect(app.alert).to_contain_text('The app does not answer')
    app.page.unroute('**/api/transactions')
    app.main.get_by_role('button', name='Try again').click()
    expect(app.panel.get_by_label('Shares', exact=True)).to_have_value('5')
    app.panel.get_by_role('button', name='Record', exact=True).click()
    expect(app.panel).to_contain_text('Transaction history (1)')
    expect(app.panel.get_by_label('Shares', exact=True)).to_have_value('')
