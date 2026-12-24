"""Fixtures of the UI tests, and the summary of the spec rules they check."""
import re
from collections import defaultdict
from urllib.parse import urlparse
from uuid import uuid4

import pytest
from playwright.sync_api import expect

from tests.ui.app_page import VIEWPORT
from tests.ui.identity_provider import CLIENT_ID, IdentityProvider
from tests.ui.react_page import ReactPage
from tests.ui.server import PROJECT, ApiServer, StreamlitServer
from tests.ui.streamlit_page import StreamlitPage

SCREENSHOTS = PROJECT / 'tests' / 'ui' / 'screenshots'
UIS = {'streamlit': (StreamlitServer, StreamlitPage), 'react': (ApiServer, ReactPage)}
# Tests of the pages that React doesn't have yet, with the step of docs/changes/04-react-frontend that brings them.
NOT_IN_REACT_YET = {
    'test_open_a_ticker': 5, 'test_criteria_in_the_technical_tab': 5, 'test_criteria_without_data': 5,
    'test_tickers.py': 5, 'test_ticker_details.py': 5, 'test_portfolio_value.py': 6,
    'test_transactions.py': 7, 'test_dividends.py': 7, 'test_small_screens_and_keyboard.py': 7,
    'test_a_customer_is_recognized_by_subject_when_the_email_changes': 6, 'test_customers_do_not_see_each_others_data': 6,
    'test_text_on_the_tags_is_dark': 5, 'test_messages_and_commands_can_be_read': 6,
}
RULE = re.compile(r'\*\*([A-Z]+-\d+)\*\*')


def pytest_addoption(parser):
    parser.addoption('--ui', choices=list(UIS), default='streamlit', help='the UI to test')


@pytest.fixture(scope='session')
def ui(request):
    return request.config.getoption('--ui')


@pytest.fixture(scope='session')
def identity_provider():
    provider = IdentityProvider()
    yield provider
    provider.close()


@pytest.fixture(scope='session')
def start_app(ui, identity_provider, tmp_path_factory):
    """Starts the app, over in-memory data unless told otherwise; it is stopped at the end of the session."""
    server_class, _ = UIS[ui]
    servers = []

    def start(client_id=CLIENT_ID, in_memory=True, **environment):
        server = server_class(tmp_path_factory.mktemp('app'), client_id, identity_provider.metadata_url, in_memory,
                              **environment)
        servers.append(server)
        return server

    yield start
    for server in servers:
        server.stop()


@pytest.fixture(scope='session')
def in_memory_app(start_app):
    return start_app()


@pytest.fixture(scope='session')
def browser_context_args(browser_context_args):
    return {**browser_context_args, 'viewport': VIEWPORT, 'color_scheme': 'light', 'locale': 'en-GB', 'timezone_id': 'UTC'}


@pytest.fixture(autouse=True)
def local_requests_only(context):
    """The tests must never reach the real Google, Yahoo or anything else."""
    context.route(lambda url: urlparse(url).hostname != 'localhost', lambda route: route.abort())


@pytest.fixture
def visit(ui, page):
    """Opens a server's app without signing in."""
    _, page_class = UIS[ui]
    screenshots = SCREENSHOTS / ui
    screenshots.mkdir(parents=True, exist_ok=True)

    def open_app(server):
        app = page_class(page, server.url, screenshots)
        app.open()
        return app
    return open_app


@pytest.fixture
def sign_in(visit, in_memory_app, identity_provider):
    """Signs in a new customer with the data of a scenario (see market.SCENARIOS)."""
    def signed_in(scenario, path='/', server=None, **claims):
        identity_provider.user = {'sub': f'{scenario}:{uuid4().hex}', 'email': f'{scenario}@example.com',
                                  'name': f'{scenario.title()} Example', **claims}
        app = visit(server or in_memory_app)
        app.page.get_by_role('button', name='Sign in with Google').click()
        expect(app.sidebar.get_by_role('button', name='Log out')).to_be_visible(timeout=20_000)
        app.settle()
        if path != '/':
            app.open(path)
        return app
    return signed_in


@pytest.fixture(autouse=True)
def no_unexpected_errors(ui, page):
    """No page may end up showing a traceback, or that something went wrong."""
    yield
    if not page.is_closed():
        expect(UIS[ui][1](page, '', None).traceback).to_have_count(0)


# ---------------------------------------------------------------------------
# Spec rules: each test names those it checks with @pytest.mark.spec('TX-03').
# ---------------------------------------------------------------------------

def spec_rules():
    """{rule id: document} for every rule in docs/spec."""
    folder = PROJECT / 'docs' / 'spec'
    return {rule: str(path.relative_to(folder)) for path in sorted(folder.rglob('*.md'))
            for rule in RULE.findall(path.read_text())}


def pytest_configure(config):
    config.addinivalue_line('markers', 'spec(*rules): ids of the rules in docs/spec that the test checks')


def pytest_collection_modifyitems(config, items):
    known = spec_rules()
    for item in items:
        step = NOT_IN_REACT_YET.get(item.path.name) or NOT_IN_REACT_YET.get(item.originalname)
        if step and config.getoption('--ui') == 'react':
            item.add_marker(pytest.mark.skip(reason=f'not in React until step {step}'))
        rules = [rule for mark in item.iter_markers('spec') for rule in mark.args]
        if unknown := set(rules) - set(known):
            raise pytest.UsageError(f'{item.nodeid} names rules that are not in docs/spec: {sorted(unknown)}')
        item.user_properties.append(('spec', rules))


def pytest_terminal_summary(terminalreporter):
    outcomes, gaps = defaultdict(set), defaultdict(set)
    for outcome in ('passed', 'failed', 'error', 'xfailed'):
        for report in terminalreporter.stats.get(outcome, []):
            for rule in dict(getattr(report, 'user_properties', [])).get('spec', []):
                outcomes[rule].add(outcome)
                gaps[rule].add(getattr(report, 'wasxfail', ''))
    known = spec_rules()
    broken = sorted(rule for rule, seen in outcomes.items() if seen - {'passed'})
    terminalreporter.section('spec rules')
    terminalreporter.line(f'{len(outcomes)} of {len(known)} rules checked, {len(broken)} with failing checks')
    for rule in broken:
        terminalreporter.line(f'  {rule} ({known[rule]}) {" ".join(sorted(gaps[rule] - {""}))}'.rstrip())
    terminalreporter.line('not checked: ' + ', '.join(rule for rule in known if rule not in outcomes))
