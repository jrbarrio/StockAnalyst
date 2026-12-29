"""docs/spec/copilot/copilot.md, with a stand-in for the language model: see conversations.py."""

import re
from zipfile import ZipFile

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
    'scenario, path, tabs',
    [
        ('investor', '/', ['Value', 'Transactions']),
        ('scrip', '/', ['Dividends']),
        ('watcher', '/stock?symbol=ACME.MC', ['Chart', 'Profile']),
        ('screener', '/alerts', [None]),
    ],
)
def test_the_pages_fit_beside_it(sign_in, subtests, scenario, path, tabs):
    app = sign_in(scenario, path=path)
    app.page.set_viewport_size(NARROWEST_BESIDE)
    app.copilot_button.click()
    for tab in tabs:
        with subtests.test(tab=tab):
            if tab:
                app.open_tab(tab)
            app.settle()
            app.let_charts_redraw()
            page, panel = app.main.bounding_box(), app.copilot.bounding_box()
            assert page['x'] + page['width'] <= panel['x'] and panel['width'] == 400
            assert app.main.evaluate('main => main.scrollWidth <= main.clientWidth')
            name = f'copilot-beside-{path.split("?")[0].strip("/")}{tab or ""}'.lower()
            app.page.screenshot(path=app.screenshots / f'{name}.png')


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


# --- Exporting ---------------------------------------------------------------------


@pytest.mark.spec('COP-22')
@pytest.mark.parametrize('format_', ['CSV', 'Excel', 'PDF'])
def test_export_the_same_file_as_the_page(sign_in, format_):
    app = sign_in('scrip', path='/alerts')
    app.ask_copilot(f'In {format_}')
    expect(app.proposal).to_contain_text("isn't protected")
    expect(app.proposal.get_by_role('button', name='Download')).not_to_be_focused()
    app.page.screenshot(path=app.screenshots / f'copilot-export-{format_}.png'.lower())
    file = app.downloaded_with(app.proposal.get_by_role('button', name='Download'))
    expect(app.conversation).to_contain_text('You have the file.')
    content = readable(file)
    app.open()
    app.open_tab('Transactions')
    same = app.export(format_)
    assert (file.name, content) == (same.name, readable(same))


def readable(file):
    """What a file has, without the moment when it was made."""
    if file.suffix == '.xlsx':
        with ZipFile(file) as parts:
            return {name: parts.read(name) for name in parts.namelist() if name != 'docProps/core.xml'}
    if file.suffix == '.pdf':
        return re.sub(rb'/(CreationDate|ModDate|ID) ?[(\[].*?[)\]]', b'', file.read_bytes(), flags=re.DOTALL)
    return file.read_bytes()


@pytest.mark.spec('COP-22')
def test_a_file_that_is_not_wanted(sign_in):
    app = sign_in('investor')
    files = downloads(app)
    app.ask_copilot('In CSV')
    app.answer_proposal('Cancel')
    expect(app.proposal).to_contain_text('No file was downloaded.')
    assert files == []


@pytest.mark.spec('COP-22')
def test_the_format_is_asked_for(sign_in):
    app = sign_in('investor')
    app.ask_copilot('My portfolio as a file')
    expect(app.conversation).to_contain_text('CSV, Excel or PDF?')
    expect(app.conversation.get_by_role('group')).to_have_count(0)
    app.ask_copilot('In CSV')
    assert app.downloaded_with(app.proposal.get_by_role('button', name='Download')).suffix == '.csv'


@pytest.mark.spec('COP-23', 'EXP-11', 'EXP-15')
def test_export_without_an_exchange_rate(sign_in):
    app = sign_in('rateless', path='/alerts')
    app.ask_copilot('In Excel')
    app.answer_proposal('Download')
    expect(app.proposal.get_by_role('alert')).to_contain_text('make load TICKERS=')
    expect(app.proposal.get_by_role('button')).to_have_count(0)
    expect(app.conversation).to_contain_text('There is no file.')
    app.ask_copilot('In CSV')
    assert app.downloaded_with(app.proposal.get_by_role('button', name='Download')).suffix == '.csv'


@pytest.mark.spec('COP-19', 'COP-22')
def test_a_headline_that_asks_for_a_file_downloads_nothing(sign_in):
    """Even with a model that obeys it."""
    app = sign_in('tricked')
    files = downloads(app)
    app.ask_copilot('What do they say of TRICK.MC?')
    expect(app.proposal).to_contain_text('Download this file?')
    app.page.wait_for_timeout(300)
    app.answer_proposal('Cancel')
    assert files == []


@pytest.mark.spec('ARC-09', 'COP-23')
@pytest.mark.parametrize('size', [PHONE, NARROWEST_BESIDE], ids=['phone', 'computer'])
def test_the_card_of_an_export_is_in_view(sign_in, size):
    """With a conversation longer than the screen, and only with the keyboard."""
    app = sign_in('investor', path='/alerts')
    app.page.set_viewport_size(size)
    for asked in range(1, 9):
        app.ask_copilot(EVOLUTION)
        expect(app.conversation.get_by_text('in the month.')).to_have_count(asked)
    assert app.conversation.evaluate('log => log.scrollHeight > log.clientHeight')
    busy = {'code': 'files_busy', 'reason': 'files_busy', 'values': {}}
    app.page.route('**/api/export/csv?*', lambda route: route.fulfill(status=503, json=busy), times=1)

    app.ask_copilot('In CSV')
    download = app.proposal.get_by_role('button', name='Download')
    expect(download).to_be_in_viewport(ratio=1)
    tab_to(app, 'Download')
    app.page.keyboard.press('Enter')
    expect(app.proposal.get_by_role('alert')).to_be_in_viewport(ratio=1)
    expect(download).to_be_in_viewport(ratio=1)
    app.page.screenshot(path=app.screenshots / f'copilot-export-busy-{size["width"]}.png')
    expect(download).to_be_enabled()
    with app.page.expect_download():
        tab_to(app, 'Download')
        app.page.keyboard.press('Enter')
    expect(app.proposal).to_contain_text('Downloaded')
    expect(app.conversation.get_by_text('You have the file.')).to_be_in_viewport(ratio=1)


def downloads(app):
    files = []
    app.page.on('download', files.append)
    return files


@pytest.mark.spec('COP-17', 'COP-22')
@pytest.mark.parametrize('size', [PHONE, {'width': 1366, 'height': 768}], ids=['phone', 'computer'])
@pytest.mark.parametrize('question', ['In CSV, and sell a share', 'In CSV'])
def test_a_double_click_answers_only_what_was_read(sign_in, size, question):
    """What it shows next, another card or why the first one failed, comes up under the pointer."""
    app = sign_in('investor', path='/alerts')
    app.page.set_viewport_size(size)
    for asked in range(1, 4):
        app.ask_copilot(EVOLUTION)
        expect(app.conversation.get_by_text('in the month.')).to_have_count(asked)
    sent = []
    app.page.on('request', lambda request: sent.append(f'{request.method} {request.url.removeprefix(app.url)}'))
    if question == 'In CSV':
        busy = {'code': 'files_busy', 'reason': 'files_busy', 'values': {}}
        app.page.route('**/api/export/csv?*', lambda route: route.fulfill(status=503, json=busy))
    app.ask_copilot(question)
    app.proposal.get_by_role('button', name='Download').click(click_count=2, delay=20)
    app.page.wait_for_timeout(150)
    box = app.proposal.get_by_role('button').first.bounding_box()
    app.page.mouse.click(box['x'] + 10, box['y'] + 10)
    app.page.wait_for_timeout(700)
    assert [request for request in sent if 'export' in request or 'transactions' in request and 'POST' in request] == [
        'GET /api/export/csv?language=en'
    ]
    expect(app.proposal.get_by_role('button').first).to_be_enabled()
