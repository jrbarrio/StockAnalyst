"""docs/spec/accounts/sign-in-and-profile.md"""

from uuid import uuid4

import pytest
from playwright.sync_api import expect

from tests.ui.market import TODAY

PATHS = ['/', '/stock', '/alerts', '/profile']


@pytest.fixture
def sign_in(visit, in_memory_app, new_customer):
    """As a customer does, with the button."""

    def signed_in(scenario, **claims):
        new_customer(scenario, **claims)
        app = visit(in_memory_app)
        app.page.get_by_role('button', name='Sign in with Google').click()
        expect(app.sidebar.get_by_role('button', name='Log out')).to_be_visible(timeout=20_000)
        app.settle()
        return app

    return signed_in


@pytest.mark.spec('ACC-01', 'ACC-02')
def test_every_page_asks_visitors_to_sign_in(visit, in_memory_app, subtests):
    app = visit(in_memory_app)
    for path in PATHS:
        with subtests.test(path=path):
            app.open(path)
            expect(app.main.get_by_role('button')).to_have_text(['Sign in with Google'])
            expect(app.page.get_by_role('link', name='My portfolio')).to_have_count(0)
    app.capture('sign-in')


@pytest.mark.spec('ACC-03')
def test_sign_in_page_explains_how_to_configure_google(visit, start_app):
    app = visit(start_app(client_id='REPLACE_WITH_CLIENT_ID'))

    expect(app.alert).to_contain_text('Google sign-in is not configured yet')
    expect(app.alert).to_contain_text('secrets.toml')
    expect(app.main.get_by_role('button')).to_have_count(0)
    app.capture('sign-in-not-configured')


@pytest.mark.spec('ACC-05', 'ACC-08', 'ACC-11')
def test_first_sign_in_registers_the_customer(sign_in):
    app = sign_in('newcomer', name='Ada Example', email='ada@example.com')
    expect(app.sidebar).to_contain_text('Signed in as Ada Example')

    app.go_to('My profile')
    for text in ('Ada Example', 'ada@example.com', 'Member since', 'Signed in'):
        expect(app.main.get_by_text(text, exact=True)).to_be_visible()
    expect(app.main.get_by_text(f'{TODAY}', exact=True)).to_be_visible()
    expect(app.main.get_by_role('textbox')).to_have_count(0)  # read-only
    app.capture('profile')


@pytest.mark.spec('ACC-08')
def test_sidebar_shows_the_email_of_a_customer_without_a_name(sign_in):
    app = sign_in('newcomer', name=None, email='noname@example.com')
    expect(app.sidebar).to_contain_text('Signed in as noname@example.com')


@pytest.mark.spec('ACC-04', 'ACC-05', 'ACC-08')
def test_a_customer_is_recognized_by_subject_when_the_email_changes(sign_in):
    subject = f'investor:{uuid4().hex}'
    app = sign_in('investor', sub=subject, email='old@example.com', name='Old Name')
    app.sidebar.get_by_role('button', name='Log out').click()
    expect(app.main.get_by_role('button', name='Sign in with Google')).to_be_visible()

    app = sign_in('investor', sub=subject, email='new@example.com', name='New Name')
    expect(app.side_metric('Value')).to_have_text('1,541.00 EUR')
    app.go_to('My profile')
    expect(app.main.get_by_text('new@example.com')).to_be_visible()
    expect(app.main.get_by_text('New Name')).to_be_visible()


@pytest.mark.spec('ACC-09', 'ACC-10')
def test_customers_do_not_see_each_others_data(sign_in):
    app = sign_in('investor')
    expect(app.side_metric('Value')).to_have_text('1,541.00 EUR')
    app.page.context.clear_cookies()

    app = sign_in('newcomer')
    expect(app.panel).to_contain_text('Your portfolio is empty')
    app.go_to('My tickers')
    expect(app.sidebar).to_contain_text('My tickers (0)')
    expect(app.sidebar).to_contain_text('Observation (0)')


@pytest.mark.spec('ACC-06')
def test_a_sign_in_without_an_email_is_rejected(visit, in_memory_app, identity_provider):
    identity_provider.user = {'sub': f'newcomer:{uuid4().hex}', 'name': 'No Email'}
    app = visit(in_memory_app)
    app.page.get_by_role('button', name='Sign in with Google').click()
    app.page.wait_for_url(lambda url: url.startswith(in_memory_app.url) and 'oauth2callback' not in url)
    app.settle()

    expect(app.page.get_by_role('link', name='My portfolio')).to_have_count(0)
    app.capture('sign-in-without-email')
    expect(app.alert).to_contain_text("didn't share an email address")
    identity_provider.user = {'sub': f'newcomer:{uuid4().hex}', 'name': 'Has Email', 'email': 'has@example.com'}
    app.page.get_by_role('button', name='Sign in with another account').click()
    expect(app.sidebar).to_contain_text('Signed in as Has Email')
