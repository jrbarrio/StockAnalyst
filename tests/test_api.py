"""The API over the in-memory adapters: the session, who may ask for what, and the errors."""

import json
from dataclasses import replace
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from stockanalyst.adapters.api.app import SESSION_COOKIE, create_app
from stockanalyst.adapters.api.settings import Settings, load_settings
from stockanalyst.application.copilot import CopilotService
from stockanalyst.application.customers import CustomerService
from stockanalyst.application.loader import TickerLoader
from stockanalyst.application.portfolio import PortfolioService
from stockanalyst.application.service import TickerService
from stockanalyst.bootstrap import Services
from stockanalyst.domain.errors import StorageUnavailable
from stockanalyst.domain.models import CompanyInfo, Identity
from tests.fakes import FakeChatModel, FakeCustomerRepository, FakeProvider, FakeRepository, daily_prices, snapshot

APP_URL = 'http://localhost:8501'
NOW = datetime(2026, 9, 27, 12, 0, tzinfo=UTC)
ANA = {'sub': 'sub-ana', 'email': 'ana@example.com', 'name': 'Ana'}
LUIS = {'sub': 'sub-luis', 'email': 'luis@example.com', 'name': 'Luis'}


class Google:
    """Stands in for the sign-in library: whoever comes back from Google is `claims`."""

    def __init__(self, claims=None, error=None):
        self.claims, self.error = claims, error

    async def authorize_access_token(self, request):
        if self.error:
            raise self.error
        return {'userinfo': self.claims}


@pytest.fixture
def services():
    def clock():
        return NOW

    repository = FakeRepository(clock)
    for symbol in ('TEF.MC', 'IBE.MC'):
        repository.save(snapshot(symbol))
    tickers = TickerService(repository, clock)
    loader = TickerLoader(repository, FakeProvider({'SAN.MC': snapshot('SAN.MC')}))
    customers = CustomerService(FakeCustomerRepository(clock), tickers, loader)
    portfolio = PortfolioService(customers, tickers, clock=clock)
    return Services(tickers, customers, portfolio, loader, CopilotService(FakeChatModel(), clock))


@pytest.fixture
def settings(tmp_path):
    (tmp_path / 'index.html').write_text('<title>client</title>')
    (tmp_path / 'assets').mkdir()
    (tmp_path / 'assets' / 'app-1a2b.js').write_text('// code')
    return Settings(APP_URL, 'id', 'secret', 'cookie-secret', 'https://idp.example/metadata', tmp_path)


@pytest.fixture
def app(services, settings):
    return create_app(services, settings)


def browser(app):
    return TestClient(app, base_url=APP_URL, headers={'Origin': APP_URL}, follow_redirects=False)


@pytest.fixture
def sign_in(app):
    """A browser in which somebody has signed in."""

    def signed_in(claims=ANA):
        app.state.google = Google(claims)
        client = browser(app)
        assert client.get('/oauth2callback').headers['location'] == '/'
        return client

    return signed_in


def code(response):
    return response.status_code, response.json()['code']


# --- Session -----------------------------------------------------------------------


def test_the_session_says_who_is_signed_in(app, sign_in):
    assert browser(app).get('/api/session').json() == {
        'sign_in_configured': True,
        'copilot_configured': True,
        'customer': None,
    }
    assert sign_in().get('/api/session').json()['customer'] == {
        'id': 1,
        'display_name': 'Ana',
        'name': 'Ana',
        'email': 'ana@example.com',
        'created_at': '2026-09-27T12:00:00Z',
        'last_login_at': '2026-09-27T12:00:00Z',
    }


def test_scripts_cannot_read_the_cookie_and_it_is_not_sent_from_other_sites(app):
    app.state.google = Google(ANA)
    cookie = browser(app).get('/oauth2callback').headers['set-cookie'].lower()
    assert 'httponly' in cookie and 'samesite=lax' in cookie


@pytest.mark.parametrize('path', ['/api/anything', '/api/openapi.json'])
def test_without_a_session_nothing_else_is_answered(app, path):
    assert code(browser(app).get(path)) == (401, 'not_signed_in')


def test_a_changed_cookie_is_not_a_session(app, sign_in):
    client = sign_in()
    signed = client.cookies[SESSION_COOKIE]
    client.cookies.clear()
    client.cookies.set(SESSION_COOKIE, ('A' if signed[0] != 'A' else 'B') + signed[1:])
    assert client.get('/api/session').json()['customer'] is None


def test_a_customer_that_no_longer_exists_has_to_sign_in_again(services, sign_in):
    client = sign_in()
    services.customers.repository.customers.clear()
    assert client.get('/api/session').json()['customer'] is None
    assert code(client.get('/api/openapi.json')) == (401, 'not_signed_in')


def test_a_page_of_another_customer_is_refused(app, services, sign_in):
    client = sign_in(ANA)
    page = {'X-Customer': str(client.get('/api/session').json()['customer']['id'])}
    assert client.get('/api/transactions', headers=page).status_code == 200

    app.state.google = Google(LUIS)  # signs in from another tab
    client.get('/oauth2callback')
    for path in ('/api/transactions', '/api/session'):
        assert code(client.get(path, headers=page)) == (409, 'customer_changed')
    assert code(client.post('/api/watchlist', json={'symbol': 'TEF.MC'}, headers=page)) == (409, 'customer_changed')
    assert client.get('/api/watchlist').json() == []


def test_logging_out_ends_the_session(sign_in):
    client = sign_in()
    assert client.post('/logout').status_code == 204
    assert client.get('/api/session').json()['customer'] is None


def test_a_sign_in_without_an_email_starts_no_session(app, services):
    app.state.google = Google({'sub': 'sub-ana'})
    client = browser(app)
    assert client.get('/oauth2callback').headers['location'] == '/?sign_in=no_email'
    assert client.get('/api/session').json()['customer'] is None
    assert services.customers.repository.customers == {}


def test_a_rejected_sign_in_goes_back_to_the_page(app):
    app.state.google = Google(error=RuntimeError('mismatching state'))
    assert browser(app).get('/oauth2callback').headers['location'] == '/?sign_in=failed'


def test_claims_of_another_shape_are_rejected(app):
    app.state.google = Google(claims='not claims')
    assert browser(app).get('/oauth2callback').headers['location'] == '/?sign_in=failed'


def test_a_sign_in_that_was_not_started_here_is_rejected(app):  # with the real library
    assert browser(app).get('/oauth2callback?code=1&state=2').headers['location'] == '/?sign_in=failed'


@pytest.mark.parametrize(
    'error, result', [(StorageUnavailable('connection refused'), 'no_database'), (RuntimeError('unexpected'), 'failed')]
)
def test_a_sign_in_that_cannot_be_stored_starts_no_session(app, services, monkeypatch, error, result):
    def unavailable(identity):
        raise error

    monkeypatch.setattr(services.customers, 'sign_in', unavailable)
    app.state.google = Google(ANA)
    client = browser(app)
    assert client.get('/oauth2callback').headers['location'] == f'/?sign_in={result}'
    assert client.get('/api/session').json()['customer'] is None


@pytest.mark.parametrize(
    'changes',
    [{'client_id': 'REPLACE_WITH_CLIENT_ID'}, {'cookie_secret': 'REPLACE_WITH_A_LONG'}, {'client_secret': ''}],
)
def test_nobody_can_sign_in_until_google_is_configured(services, changes):
    settings = Settings(APP_URL, client_id='id', client_secret='s', cookie_secret='c', metadata_url='m')
    client = browser(create_app(services, replace(settings, **changes)))
    assert client.get('/api/session').json()['sign_in_configured'] is False
    assert client.get('/login').headers['location'] == '/'


def test_settings_come_from_the_secrets_file(tmp_path, monkeypatch):
    monkeypatch.setenv('SECRETS_FILE', str(tmp_path / 'secrets.toml'))
    monkeypatch.setenv('APP_URL', 'http://localhost:9000/')
    assert load_settings() == Settings('http://localhost:9000')  # no file
    (tmp_path / 'secrets.toml').write_text(
        '[auth]\ncookie_secret = "c"\n[auth.google]\nclient_id = "id"\nclient_secret = "s"\nserver_metadata_url = "m"\n'
    )
    assert load_settings() == Settings('http://localhost:9000', 'id', 's', 'c', 'm')


# --- Requests that other sites or apps cause -----------------------------------------


@pytest.mark.parametrize('origin', [None, 'null', 'http://localhost:9999', 'https://evil.example'])
def test_changes_are_only_accepted_from_the_app(sign_in, origin):
    client = sign_in()
    client.headers.pop('Origin')
    headers = {'Origin': origin} if origin else {}
    assert code(client.post('/logout', headers=headers)) == (403, 'forbidden_origin')
    assert client.get('/api/session').json()['customer'] is not None


@pytest.mark.parametrize('host', ['evil.example', 'localhost:9999', 'localhost'])
def test_other_addresses_are_rejected(sign_in, host):
    assert code(sign_in().get('/api/session', headers={'Host': host})) == (403, 'forbidden_origin')


# --- Errors ------------------------------------------------------------------------


def test_unknown_operations(sign_in):
    assert code(sign_in().get('/api/nothing')) == (404, 'not_found')


def test_an_unavailable_database_gives_its_reason(services, sign_in, monkeypatch):
    client = sign_in()

    def find(*args):
        raise StorageUnavailable('connection refused')

    monkeypatch.setattr(services.customers, 'find', find)
    response = client.get('/api/session')
    assert code(response) == (503, 'storage_unavailable')
    assert 'connection refused' in response.json()['message'] and '`make db-up`' in response.json()['message']


def test_unexpected_errors_show_no_details(services, sign_in, monkeypatch):
    client = sign_in()

    def find(*args):
        raise RuntimeError('password=secret')

    monkeypatch.setattr(services.customers, 'find', find)
    response = client.get('/api/session')
    assert code(response) == (500, 'internal') and 'secret' not in response.text
    assert 'content-security-policy' in response.headers


# --- The client's files ------------------------------------------------------------


@pytest.mark.parametrize('path', ['/', '/stock', '/alerts', '/profile'])
def test_the_pages_return_the_client(app, path):
    response = browser(app).get(path)
    assert response.text == '<title>client</title>'
    assert response.headers['cache-control'] == 'no-cache'
    assert "default-src 'self'" in response.headers['content-security-policy']


def test_built_files_are_kept_by_the_browser(app):
    assert 'immutable' in browser(app).get('/assets/app-1a2b.js').headers['cache-control']
    assert browser(app).get('/assets/../index.html').status_code == 404
    assert code(browser(app).get('/other')) == (404, 'not_found')


def test_the_description_that_the_client_is_built_with_is_up_to_date():
    from stockanalyst.adapters.api.describe import description
    from stockanalyst.adapters.api.settings import PROJECT

    written = json.loads((PROJECT / 'frontend' / 'openapi.json').read_text())
    assert written == description(), 'run: make api-types'


# --- Alerts ------------------------------------------------------------------------


def test_alerts(sign_in):
    client = sign_in()
    assert client.get('/api/alerts').json() == {
        'alerts': [],
        'totals': {'all_met': 0, 'entry_signals': 0, 'checked': 0},
    }


# --- My tickers --------------------------------------------------------------------


def follow(client, symbol):
    return client.post('/api/watchlist', json={'symbol': symbol})


def test_follow_and_stop_following(sign_in):
    client = sign_in()
    assert follow(client, ' tef.mc ').json() == {'symbol': 'TEF.MC'}
    assert follow(client, 'SAN.MC').json() == {'symbol': 'SAN.MC'}  # downloaded
    assert client.get('/api/watchlist').json() == [
        {'symbol': 'SAN.MC', 'name': 'SAN.MC Inc.', 'owned': False, 'change': None, 'transactions': 0},
        {'symbol': 'TEF.MC', 'name': 'TEF.MC Inc.', 'owned': False, 'change': None, 'transactions': 0},
    ]
    assert client.delete('/api/watchlist/TEF.MC?transactions=0').status_code == 204
    assert [ticker['symbol'] for ticker in client.get('/api/watchlist').json()] == ['SAN.MC']


@pytest.mark.parametrize(
    'symbol, expected',
    [
        ('NOSUCH', (404, 'ticker_not_found')),
        ('', (422, 'invalid_input')),
        ('A\x00B', (422, 'invalid_input')),
        ('A' * 1000, (422, 'invalid_input')),
        (None, (422, 'invalid_input')),
    ],
)
def test_tickers_that_cannot_be_followed(sign_in, symbol, expected):
    client = sign_in()
    assert code(follow(client, symbol)) == expected
    assert client.get('/api/watchlist').json() == []


TICKER_PATHS = [
    '',
    '/prices',
    '/technical',
    '/indicators',
    '/statements/cashflow/annual',
    '/dividends',
    '/analysts',
    '/holders',
    '/news',
]


@pytest.mark.parametrize('path', TICKER_PATHS)
def test_only_followed_tickers_can_be_seen(sign_in, path):
    ana, luis = sign_in(ANA), sign_in(LUIS)
    follow(ana, 'TEF.MC')
    assert ana.get(f'/api/tickers/tef.mc{path}').status_code == 200
    assert code(luis.get(f'/api/tickers/TEF.MC{path}')) == (404, 'ticker_not_found')


@pytest.mark.parametrize('path', ['/prices?period=3y', '/indicators?period=', '/statements/other/annual'])
def test_unknown_options(sign_in, path):
    client = sign_in()
    follow(client, 'TEF.MC')
    assert code(client.get(f'/api/tickers/TEF.MC{path}')) == (422, 'invalid_input')


def test_missing_values_are_null(services, sign_in):
    prices = daily_prices()
    prices.iloc[-1, prices.columns.get_loc('volume')] = float('nan')
    services.tickers.repository.save(snapshot('TEF.MC', prices))
    client = sign_in()
    follow(client, 'TEF.MC')
    shown = client.get('/api/tickers/TEF.MC/prices?period=max').json()
    assert shown['averages']['lines'][2]['values'][198:200] == [None, 10.0]
    assert client.get('/api/tickers/TEF.MC/prices?period=1mo').json()['volume'][-2:] == [1000.0, None]


def test_a_part_that_fails_does_not_hide_the_rest_of_the_ticker(services, sign_in, monkeypatch):
    client = sign_in()
    follow(client, 'TEF.MC')

    def dividend_screen(symbol):
        raise RuntimeError('unexpected data')

    monkeypatch.setattr(services.tickers, 'dividend_screen', dividend_screen)
    details = client.get('/api/tickers/TEF.MC').json()['details']
    assert (details['glance']['screen'], details['glance']['trend']) == (None, 'mixed')


# --- My portfolio ------------------------------------------------------------------


def record(client, **changes):
    return client.post(
        '/api/transactions',
        json={'symbol': 'TEF.MC', 'type': 'buy', 'date': '2026-01-05', 'shares': 10, 'price': 8, **changes},
    )


def test_an_empty_portfolio(sign_in):
    client = sign_in()
    for path in ('portfolio', 'dividends', 'dividends/projection'):
        assert client.get(f'/api/{path}').json() is None
    assert client.get('/api/transactions').json() == []


def test_a_purchase_and_what_it_is_worth(sign_in):
    client = sign_in()
    response = record(client)
    assert (response.status_code, response.json()) == (
        201,
        {'symbol': 'TEF.MC', 'type': 'buy', 'date': '2026-01-05', 'shares': 10.0, 'price': 8.0},
    )
    portfolio = client.get('/api/portfolio?period=max').json()
    assert (portfolio['figures']['value'], portfolio['figures']['total_gain']) == (100.0, 20.0)
    assert portfolio['holdings'][0]['weight'] == 1
    assert portfolio['chart']['total'][-1] == 100


@pytest.mark.parametrize('type_', ['buy', 'company_equity', 'scrip', 'sell'])
def test_types_of_transaction(sign_in, type_):
    client = sign_in()
    record(client)
    record(client, type=type_, date='2026-01-06')
    assert client.get('/api/transactions').json()[1]['type'] == type_


@pytest.mark.parametrize(
    'changes, expected, message',
    [
        ({'shares': None}, (422, 'invalid_input'), 'Enter how many shares (more than 0).'),
        ({'shares': 1e-9}, (422, 'invalid_input'), 'Enter how many shares (more than 0).'),  # stored as 0
        ({'shares': 1e300}, (422, 'invalid_input'), 'Check these values: shares.'),
        ({'shares': 'NaN'}, (422, 'invalid_input'), 'Check these values: shares.'),
        ({'price': -1}, (422, 'invalid_input'), "The price can't be negative."),
        ({'date': '2026-09-28'}, (422, 'invalid_input'), "The date can't be in the future."),
        ({'date': '1999-12-31'}, (422, 'invalid_input'), "The date can't be before 01 Jan 2000."),
        ({'type': 'gift'}, (422, 'invalid_input'), 'Check these values: type.'),
        ({'type': 'sell'}, (409, 'oversold'), None),
        ({'symbol': 'NOSUCH'}, (404, 'ticker_not_found'), None),
    ],
)
def test_rejected_transactions_store_nothing(sign_in, changes, expected, message):
    client = sign_in()
    response = record(client, **changes)
    assert code(response) == expected
    assert message in (None, response.json()['message'])
    assert client.get('/api/transactions').json() == []


def test_a_ticker_with_transactions_the_customer_was_not_told_about_is_not_removed(sign_in):
    client = sign_in()
    record(client)
    response = client.delete('/api/watchlist/TEF.MC?transactions=0')
    assert (
        code(response) == (409, 'transactions_changed')
        and 'now has 1 recorded transaction.' in response.json()['message']
    )
    assert code(client.delete('/api/watchlist/TEF.MC')) == (422, 'invalid_input')
    assert len(client.get('/api/transactions').json()) == 1
    assert client.delete('/api/watchlist/TEF.MC?transactions=1').status_code == 204
    assert client.get('/api/transactions').json() == []


def test_a_purchase_that_a_sale_needs_cannot_be_deleted(sign_in):
    client = sign_in()
    record(client)
    record(client, type='sell', date='2026-02-05')
    bought, sold = client.get('/api/transactions').json()
    response = client.delete(f'/api/transactions/{bought["id"]}')
    assert code(response) == (409, 'oversold') and 'a later sale needs these shares' in response.json()['message']
    assert client.delete(f'/api/transactions/{sold["id"]}').status_code == 204
    assert client.get('/api/transactions').json() == [bought]


def test_customers_cannot_change_each_others_data(services, sign_in):
    prices = daily_prices()
    prices.loc['2026-03-02', 'dividends'] = 0.5
    services.tickers.repository.save(snapshot('TEF.MC', prices))
    ana, luis = sign_in(ANA), sign_in(LUIS)
    record(ana)
    kept = [ana.get(f'/api/{path}').json() for path in ('transactions', 'dividends')]
    assert kept[1]['payments'][0]['amount'] == 5

    luis.delete(f'/api/transactions/{kept[0][0]["id"]}')
    luis.delete('/api/watchlist/TEF.MC?transactions=0')
    change = {'kind': 'scrip'}
    assert code(luis.put('/api/dividends/TEF.MC/2026-03-02', json=change)) == (422, 'invalid_input')
    record(luis)
    assert luis.put('/api/dividends/TEF.MC/2026-03-02', json=change).status_code == 204
    assert luis.get('/api/dividends').json()['payments'][0]['kind'] == 'scrip'
    assert [ana.get(f'/api/{path}').json() for path in ('transactions', 'dividends')] == kept


def test_a_missing_exchange_rate(services, sign_in):
    dollars = snapshot('AAPL')
    dollars.info = CompanyInfo(identity=Identity(long_name='Apple', currency='USD'))
    services.tickers.repository.save(dollars)
    client = sign_in()
    assert record(client, symbol='AAPL').status_code == 201
    response = client.get('/api/portfolio')
    assert code(response) == (409, 'exchange_rate_not_loaded')
    assert 'make load TICKERS="USDEUR=X"' in response.json()['message']
    assert len(client.get('/api/transactions').json()) == 1


@pytest.mark.parametrize(
    'method, path',
    [
        ('delete', 'transactions/99999999999999999999'),
        ('delete', 'transactions/0'),
        ('delete', 'watchlist/%00?transactions=0'),
        ('put', 'dividends/%00/2026-03-02'),
        ('put', 'dividends/TEF.MC/yesterday'),
    ],
)
def test_addresses_the_database_cannot_hold(sign_in, method, path):
    body = {'json': {'kind': 'cash'}} if method == 'put' else {}
    assert code(getattr(sign_in(), method)(f'/api/{path}', **body)) == (422, 'invalid_input')
