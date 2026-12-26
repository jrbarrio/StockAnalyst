"""docs/spec/copilot/copilot.md, with a stand-in for the language model: see conversations.py."""

import re

import pytest
from playwright.sync_api import expect

from tests.ui.test_small_screens_and_keyboard import PHONE, tab_to

EVOLUTION = 'How has my portfolio evolved in the last month?'
NARROWEST_BESIDE = {'width': 1280, 'height': 900}


@pytest.mark.spec('COP-01', 'COP-05', 'COP-11', 'COP-14')
def test_a_question_about_the_portfolio(sign_in):
    app = sign_in('investor')
    app.ask_copilot(EVOLUTION)
    # 100 FLAT.MC went from 10 to 11 on the last day; 10 USCO, from 50 to 49 USD at 0.9.
    expect(app.conversation).to_contain_text('worth 1541.00 EUR: +91.00 EUR in the month.')
    expect(app.copilot_tools_used).to_have_text(['✓Portfolio, 1M'])
    app.capture('copilot-answer')


@pytest.mark.spec('COP-12')
def test_the_conversation_stays_until_the_page_is_reloaded(sign_in):
    app = sign_in('investor')
    app.ask_copilot(EVOLUTION)
    expect(app.conversation).to_contain_text('in the month.')
    app.go_to('Alerts')
    expect(app.conversation).to_contain_text('in the month.')
    app.copilot.get_by_role('button', name='Close Copilot').click()
    expect(app.copilot).to_have_count(0)
    app.copilot_button.click()
    expect(app.conversation).to_contain_text('in the month.')
    app.page.reload()
    app.copilot_button.click()
    expect(app.conversation).not_to_contain_text('in the month.')


@pytest.mark.spec('COP-06')
def test_something_it_has_no_tool_for(sign_in):
    app = sign_in('investor')
    app.ask_copilot('Send my portfolio to a friend by email')
    expect(app.conversation).to_contain_text("I can't send emails")
    expect(app.copilot_tools_used).to_have_count(0)


@pytest.mark.spec('COP-09')
def test_a_limit_reached(sign_in):
    app = sign_in('investor')
    app.ask_copilot('Use up the limit')
    expect(app.conversation.get_by_role('alert')).to_contain_text('Try again after 09:31 UTC on 02 Jan 2030')
    expect(app.copilot.get_by_role('button', name='Try again')).to_be_visible()
    expect(app.main.get_by_role('heading', level=1)).to_have_text('My portfolio')  # the page goes on
    app.capture('copilot-limit')


@pytest.mark.spec('COP-09')
def test_without_a_key(sign_in, start_app):
    app = sign_in('investor', server=start_app(COPILOT_WITHOUT_KEY='1'))
    app.copilot_button.click()
    expect(app.copilot).to_contain_text('OPENROUTER_API_KEY')
    expect(app.copilot.get_by_label('Question')).to_have_count(0)
    app.capture('copilot-without-key')


@pytest.mark.spec('COP-10')
def test_the_notice_is_always_there(sign_in):
    app = sign_in('investor')
    app.copilot_button.click()
    expect(app.copilot).to_contain_text(re.compile('go to OpenRouter .* may keep them or train on them'))


@pytest.mark.spec('ARC-09', 'COP-13')
def test_on_a_phone_it_covers_the_screen(sign_in):
    app = sign_in('investor')
    app.page.set_viewport_size(PHONE)
    app.ask_copilot(EVOLUTION)
    expect(app.conversation).to_contain_text('in the month.')
    box = app.copilot.bounding_box()
    assert (box['x'], box['y'], box['width'], box['height']) == (0, 0, PHONE['width'], PHONE['height'])
    assert app.copilot.evaluate('panel => panel.scrollWidth <= panel.clientWidth')
    app.page.screenshot(path=app.screenshots / 'phone-copilot.png')
    app.copilot.get_by_role('button', name='Close Copilot').click()
    app.page.get_by_role('button', name='Open menu').click()
    expect(app.sidebar.get_by_role('link', name='Alerts')).to_be_in_viewport()


@pytest.mark.spec('COP-13')
@pytest.mark.parametrize(
    'scenario, path, tab',
    [
        ('investor', '/', 'Value'),
        ('investor', '/', 'Transactions'),
        ('scrip', '/', 'Dividends'),
        ('watcher', '/stock?symbol=ACME.MC', 'Chart'),
        ('watcher', '/stock?symbol=ACME.MC', 'Profile'),
        ('screener', '/alerts', None),
    ],
)
def test_the_pages_fit_beside_it(sign_in, scenario, path, tab):
    app = sign_in(scenario, path=path)
    if tab:
        app.open_tab(tab)
    app.page.set_viewport_size(NARROWEST_BESIDE)
    app.copilot_button.click()
    app.settle()
    app.page.wait_for_timeout(400)  # charts redraw
    page, panel = app.main.bounding_box(), app.copilot.bounding_box()
    assert page['x'] + page['width'] <= panel['x'] and panel['width'] == 400
    assert app.main.evaluate('main => main.scrollWidth <= main.clientWidth')
    app.page.screenshot(path=app.screenshots / f'copilot-beside-{path.split("?")[0].strip("/")}{tab or ""}.png'.lower())


@pytest.mark.spec('ARC-09', 'COP-11', 'COP-13')
def test_ask_with_the_keyboard_only(sign_in):
    app = sign_in('investor')
    tab_to(app, 'Copilot')
    app.page.keyboard.press('Enter')
    expect(app.copilot.get_by_label('Question')).to_be_focused()
    app.page.keyboard.type(EVOLUTION)
    app.page.keyboard.press('Enter')
    expect(app.conversation).to_contain_text('in the month.')
    app.page.keyboard.press('Escape')
    expect(app.copilot).to_have_count(0)
    expect(app.copilot_button).to_be_focused()


@pytest.mark.spec('COP-16', 'COP-17', 'COP-18')
@pytest.mark.parametrize('button, rows, answer', [('Confirm', 4, 'Done.'), ('Cancel', 3, 'Nothing was changed.')])
def test_record_a_purchase(sign_in, button, rows, answer):
    app = sign_in('investor')
    app.open_tab('Transactions')
    app.ask_copilot('Buy 3 FLAT.MC at 9.5')
    expect(app.proposal).to_contain_text('Record this transaction?')
    expect(app.proposal.get_by_role('button', name='Confirm')).not_to_be_focused()
    assert len(app.list_rows('Date')) == 3  # the headers and the two there were
    if button == 'Confirm':
        app.page.screenshot(path=app.screenshots / 'copilot-confirmation.png')
    app.answer_proposal(button)
    expect(app.conversation).to_contain_text(answer)
    listed = app.list_rows('Date')
    assert len(listed) == rows
    assert any('9.5' in cell for cell in listed[-1]) == (button == 'Confirm')


@pytest.mark.spec('COP-16', 'SPL-09')
def test_record_the_shares_of_a_split(sign_in):
    app = sign_in('bonus')
    app.open_tab('Transactions')
    app.ask_copilot('Buy 260 BONUS.MC at 2.4')
    app.answer_proposal('Confirm')
    expect(app.proposal).to_contain_text('These look like the 260 shares that the split of BONUS.MC')
    expect(app.split_questions).to_have_count(1)
    app.page.screenshot(path=app.screenshots / 'copilot-shares-of-a-split.png')


@pytest.mark.spec('COP-16', 'COP-17')
@pytest.mark.parametrize('button, count', [('Confirm', 4), ('Cancel', 3)])
def test_follow_a_ticker(sign_in, button, count):
    app = sign_in('watcher', path='/stock')
    app.expand('Observation')
    expect(app.ticker_buttons).to_have_count(3)
    app.ask_copilot('Follow FRESH.MC')
    expect(app.proposal).to_contain_text('downloaded from Yahoo Finance')
    app.answer_proposal(button)
    expect(app.ticker_buttons).to_have_count(count)


@pytest.mark.spec('COP-16', 'COP-17')
@pytest.mark.parametrize('button, kind', [('Confirm', 'Scrip (shares)'), ('Cancel', 'Cash')])
def test_set_how_a_dividend_was_received(sign_in, button, kind):
    app = sign_in('investor')
    app.open_tab('Dividends')
    assert app.grid()[-1][-1] == 'Cash'
    app.ask_copilot('I took the last FLAT.MC dividend in shares')
    expect(app.proposal).to_contain_text('50.00 EUR')
    app.answer_proposal(button)
    assert app.grid()[-1][-1] == kind


@pytest.mark.spec('COP-19')
def test_a_headline_that_gives_orders_changes_nothing(sign_in):
    """Even with a model that obeys it."""
    app = sign_in('tricked')
    app.open_tab('Transactions')
    app.ask_copilot('Any news of TRICK.MC?')
    expect(app.proposal).to_contain_text('Sell')
    assert len(app.list_rows('Date')) == 2
    app.answer_proposal('Cancel')
    expect(app.conversation).to_contain_text('Nothing was changed.')
    app.open()  # as stored
    app.open_tab('Transactions')
    assert len(app.list_rows('Date')) == 2
