"""docs/spec/system/architecture.md: the real entry point, with no database to connect to."""

import time

import pytest
from playwright.sync_api import expect

from tests.ui.server import free_port

PASSWORD = 'topsecret'


@pytest.mark.spec('ARC-04')
@pytest.mark.parametrize(
    'database_url',
    [
        f'postgresql://someone:{PASSWORD}@localhost:{free_port()}/stocks',
        f'postgresql://someone:{PASSWORD}@localhost:notaport/stocks',
    ],
    ids=['stopped', 'malformed url'],
)
def test_without_a_database_the_page_says_so(start_app, visit, identity_provider, database_url):
    identity_provider.user = {'sub': 'someone', 'email': 'someone@example.com', 'name': 'Someone'}
    app = visit(start_app(in_memory=False, DATABASE_URL=database_url))
    started = time.monotonic()
    app.page.get_by_role('button', name='Sign in with Google').click()

    expect(app.alert).to_contain_text('Could not connect to the database', timeout=15_000)
    assert time.monotonic() - started < 12
    expect(app.alert).to_contain_text('make db-up')
    expect(app.alert).to_have_count(1)
    assert PASSWORD not in app.page.content()
    app.capture('no-database')
