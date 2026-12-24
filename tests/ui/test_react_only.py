"""What only the React client does: docs/spec/tickers/ticker-details.md and system/architecture.md"""
import pytest
from playwright.sync_api import expect


@pytest.fixture(autouse=True)
def only_react(ui):
    if ui != 'react':
        pytest.skip('only in React')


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
    app.page.route('**/api/tickers/*/news', lambda route: route.fulfill(json=[
        {'id': str(n), 'title': f'<b>Headline</b> {n}', 'url': url, 'provider': None, 'published_at': None}
        for n, url in enumerate(['javascript:document.title="run"', 'https://news.example/1', None])]))
    app.open_tab('News')
    expect(app.panel).to_contain_text('<b>Headline</b> 0')
    expect(app.panel.get_by_role('link')).to_have_text(['<b>Headline</b> 1'])


@pytest.mark.spec('ARC-12')
def test_a_tab_that_fails_does_not_affect_the_others(sign_in):
    app = sign_in('watcher', path='/stock')
    app.page.route('**/api/tickers/*/holders', lambda route: route.fulfill(status=500, json={
        'code': 'internal', 'message': 'It failed.'}))
    app.open_tab('Holders')
    expect(app.alert).to_contain_text('It failed.')
    app.open_tab('News')
    expect(app.panel).to_contain_text('Acme headline 00')


@pytest.mark.spec('ARC-04')
def test_trying_again_after_an_outage(sign_in):
    app = sign_in('watcher', path='/')
    app.page.route('**/api/watchlist', lambda route: route.fulfill(status=503, json={
        'code': 'storage_unavailable', 'message': 'Could not connect to the database.'}))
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
