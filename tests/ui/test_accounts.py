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
        expect(app.account_button).to_be_visible(timeout=20_000)
        app.settle()
        return app

    return signed_in


@pytest.mark.spec('ACC-01', 'ACC-02')
def test_every_page_asks_visitors_to_sign_in(visit, in_memory_app, subtests):
    app = visit(in_memory_app)
    for path in PATHS:
        with subtests.test(path=path):
            app.open(path)
            expect(app.sign_in_button).to_have_text('Sign in with Google')
            expect(app.main.get_by_role('button')).to_have_count(0)
            expect(app.page.get_by_role('link', name='My portfolio')).to_have_count(0)
    app.capture('sign-in')


@pytest.mark.spec('ACC-03')
def test_sign_in_page_explains_how_to_configure_google(visit, start_app):
    app = visit(start_app(client_id='REPLACE_WITH_CLIENT_ID'))

    expect(app.alert).to_contain_text('Google sign-in is not configured yet')
    expect(app.alert).to_contain_text('secrets.toml')
    expect(app.sign_in_button).to_have_count(0)
    app.capture('sign-in-not-configured')


@pytest.mark.spec('ACC-05', 'ACC-08', 'ACC-11')
def test_first_sign_in_registers_the_customer(sign_in):
    app = sign_in('newcomer', name='Ada Example', email='ada@example.com')
    expect(app.account_button).to_have_accessible_name('Account: Ada Example')

    app.go_to('My profile')
    for text in ('Ada Example', 'ada@example.com', 'Member since', 'Signed in'):
        expect(app.main.get_by_text(text, exact=True)).to_be_visible()
    expect(app.main.get_by_text(f'{TODAY}', exact=True)).to_be_visible()
    expect(app.main.get_by_role('textbox')).to_have_count(0)  # read-only
    app.capture('profile')


@pytest.mark.spec('ACC-08')
def test_the_account_menu_has_the_email_of_a_customer_without_a_name(sign_in):
    app = sign_in('newcomer', name=None, email='noname@example.com')
    expect(app.account_button).to_have_accessible_name('Account: noname@example.com')


@pytest.mark.spec('ACC-04', 'ACC-05', 'ACC-08')
def test_a_customer_is_recognized_by_subject_when_the_email_changes(sign_in):
    subject = f'investor:{uuid4().hex}'
    app = sign_in('investor', sub=subject, email='old@example.com', name='Old Name')
    app.log_out()
    expect(app.bar.get_by_role('button', name='Sign in with Google')).to_be_visible()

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
    expect(app.account_button).to_have_accessible_name('Account: Has Email')


@pytest.mark.spec('ACC-06', 'ACC-16', 'ARC-09')
@pytest.mark.parametrize('language', ['English', 'Español'])
def test_the_sign_in_fits_on_the_smallest_phone(visit, in_memory_app, language):
    app = visit(in_memory_app)
    app.page.set_viewport_size({'width': 360, 'height': 740})
    app.choose_language(language)
    for address in ('/', '/?sign_in=no_email'):  # its button is the longest
        app.open(address)
        language_box, button = app.language_button.bounding_box(), app.sign_in_button.bounding_box()
        assert language_box['x'] >= 0
        assert language_box['x'] + language_box['width'] <= button['x']
        assert button['x'] + button['width'] <= 360
        assert app.sign_in_button.evaluate('button => button.scrollWidth <= button.clientWidth')
    app.page.screenshot(path=app.screenshots / f'sign-in-phone-{language[:2].lower()}.png')


@pytest.mark.spec('ACC-08', 'ACC-11')
@pytest.mark.parametrize('phone', [False, True], ids=['computer', 'phone'])
def test_the_account_menu_on_every_page(sign_in, subtests, phone):
    app = sign_in('investor')
    if phone:
        app.page.set_viewport_size({'width': 390, 'height': 844})
    for path in PATHS:
        with subtests.test(path=path):
            app.open(path)
            app.account_button.click()
            expect(app.account_menu).to_contain_text('Signed in as Investor Example')
            expect(app.account_menu).to_be_in_viewport(ratio=1)
            app.account_option('My profile').click()
            expect(app.main.get_by_role('heading', level=1)).to_have_text('My profile')
            app.wait_until_presses_count()
    app.account_button.click()
    app.page.screenshot(path=app.screenshots / f'account-{"phone" if phone else "computer"}.png')
    app.log_out()
    expect(app.sign_in_button).to_be_visible()


@pytest.mark.spec('ACC-08', 'ARC-17')
@pytest.mark.parametrize('path', PATHS)
def test_the_account_menu_with_the_keyboard_only(sign_in, path):
    app = sign_in('investor')
    app.open(path)
    app.account_button.focus()
    for key in ('Enter', 'Enter'):  # opens the menu, and chooses the first option
        app.page.keyboard.press(key)
    expect(app.main.get_by_role('heading', level=1)).to_have_text('My profile')
    expect(app.account_button).to_be_focused()
    app.open(path)
    app.account_button.focus()
    for key in ('Enter', 'ArrowUp'):  # from the first option to the last
        app.page.keyboard.press(key)
    expect(app.account_option('Log out')).to_be_focused()
    app.page.keyboard.press('Enter')
    expect(app.sign_in_button).to_be_visible()


@pytest.mark.spec('ACC-08')
def test_a_very_long_name_fits_in_the_menu(sign_in):
    app = sign_in('newcomer', name='Wolfeschlegelsteinhausenbergerdorff' * 4)
    app.page.set_viewport_size({'width': 360, 'height': 740})
    app.account_button.click()
    expect(app.account_menu).to_be_in_viewport(ratio=1)
    assert app.account_menu.evaluate('menu => menu.scrollWidth <= menu.clientWidth')


@pytest.mark.spec('ACC-08')
@pytest.mark.parametrize('width', [360, 1280])
def test_a_second_click_on_log_out_does_not_start_a_sign_in(sign_in, width):
    app = sign_in('investor')
    app.page.set_viewport_size({'width': width, 'height': 740})
    asked = []
    app.page.on('request', lambda request: asked.append(request.url.removeprefix(app.url)))
    box = app.account_option('Log out').bounding_box()
    point = box['x'] + box['width'] / 2, box['y'] + box['height'] / 2
    app.page.mouse.click(*point)
    expect(app.sign_in_button).to_be_visible()  # as soon as there is something to press
    app.page.mouse.click(*point)
    app.page.wait_for_timeout(300)
    assert asked.count('/logout') == 1
    assert [address for address in asked if address.startswith('/login')] == []
    signing_in = app.sign_in_button.bounding_box()
    assert box['y'] > signing_in['y'] + signing_in['height']


@pytest.mark.spec('ACC-08')
def test_without_a_network_a_log_out_is_not_left_for_later(sign_in):
    app = sign_in('investor')
    option = app.account_option('Log out')
    app.page.context.set_offline(True)
    option.click()
    expect(app.alert).to_contain_text('The app does not answer')
    app.page.context.set_offline(False)
    app.page.wait_for_timeout(500)
    app.main.get_by_role('button', name='Try again').click()
    app.settle()
    app.page.reload()
    expect(app.account_button).to_be_visible()


@pytest.mark.spec('ACC-12')
def test_a_page_kept_by_the_browser_is_loaded_again(sign_in):
    """This browser keeps none when it is automated, so the test only tells the page that it was kept."""
    app = sign_in('investor', path='/profile')
    app.page.context.clear_cookies()  # as after logging out
    app.page.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))")
    expect(app.sign_in_button).to_be_visible()
    expect(app.main).not_to_contain_text('investor@example.com')
