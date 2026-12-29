"""Fixtures of the UI tests, and the summary of the spec rules they check."""

import re
from collections import defaultdict
from urllib.parse import urlparse
from uuid import uuid4

import pytest
from playwright.sync_api import expect

from tests.ui.app_page import VIEWPORT, AppPage
from tests.ui.identity_provider import CLIENT_ID, IdentityProvider
from tests.ui.server import PROJECT, AppServer

SCREENSHOTS = PROJECT / 'tests' / 'ui' / 'screenshots'
RULE = re.compile(r'\*\*([A-Z]+-\d+)\*\*')


@pytest.fixture(scope='session')
def identity_provider():
    provider = IdentityProvider()
    yield provider
    provider.close()


@pytest.fixture(scope='session')
def start_app(identity_provider, tmp_path_factory):
    """Starts the app, over in-memory data unless told otherwise; it is stopped at the end of the session."""
    servers = []

    def start(client_id=CLIENT_ID, in_memory=True, **environment):
        server = AppServer(
            tmp_path_factory.mktemp('app'), client_id, identity_provider.metadata_url, in_memory, **environment
        )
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
    return {
        **browser_context_args,
        'viewport': VIEWPORT,
        'color_scheme': 'light',
        'locale': 'en-GB',
        'timezone_id': 'UTC',
    }


@pytest.fixture(autouse=True)
def local_requests_only(context):
    """The tests must never reach the real Google, Yahoo or anything else."""
    context.route(lambda url: urlparse(url).hostname != 'localhost', lambda route: route.abort())


@pytest.fixture
def app_page(page):
    SCREENSHOTS.mkdir(parents=True, exist_ok=True)
    return lambda server: AppPage(page, server.url, SCREENSHOTS)


@pytest.fixture
def visit(app_page):
    """Opens a server's app without signing in."""

    def open_app(server):
        app = app_page(server)
        app.open()
        return app

    return open_app


@pytest.fixture
def new_customer(identity_provider):
    """Who signs in next: somebody with the data of a scenario (see market.SCENARIOS)."""

    def chosen(scenario, **claims):
        identity_provider.user = {
            'sub': f'{scenario}:{uuid4().hex}',
            'email': f'{scenario}@example.com',
            'name': f'{scenario.title()} Example',
            **claims,
        }

    return chosen


@pytest.fixture
def sign_in(page, app_page, in_memory_app, new_customer):
    """Signs in a new customer without drawing the sign-in page, which test_accounts.py uses."""

    def signed_in(scenario, path='/', server=None, **claims):
        new_customer(scenario, **claims)
        app = app_page(server or in_memory_app)
        assert page.context.request.get(f'{app.url}/login').ok
        app.open(path)
        expect(app.sidebar.get_by_role('button', name='Log out')).to_be_visible(timeout=20_000)
        return app

    return signed_in


@pytest.fixture(autouse=True)
def no_unexpected_errors(page):
    """No page may end up showing that something went wrong."""
    yield
    if not page.is_closed():
        expect(AppPage(page, '', None).crash).to_have_count(0)


# ---------------------------------------------------------------------------
# Spec rules: each test names those it checks with @pytest.mark.spec('TX-03').
# ---------------------------------------------------------------------------


def spec_rules():
    """{rule id: document} for every rule in docs/spec."""
    folder = PROJECT / 'docs' / 'spec'
    return {
        rule: str(path.relative_to(folder))
        for path in sorted(folder.rglob('*.md'))
        for rule in RULE.findall(path.read_text())
    }


def pytest_configure(config):
    config.addinivalue_line('markers', 'spec(*rules): ids of the rules in docs/spec that the test checks')


def pytest_collection_modifyitems(items):
    known = spec_rules()
    for item in items:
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
