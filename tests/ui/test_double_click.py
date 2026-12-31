"""A double click on a button that sends something sends one thing, whatever comes up under the pointer. A new button of that
kind goes in PRESSES, or in CLOSING if it is over the page and closes when pressed; those of the Copilot's cards are in test_copilot.py."""

import re
from urllib.parse import urlparse

import pytest
from playwright.sync_api import expect

from tests.ui.market import trading_day

PHONE = {'width': 390, 'height': 844}
LONG_FILE = 'Date;Ticker;Name;Type;Shares;Price;Currency;Amount\n' + ''.join(
    f'{trading_day(100 + n)};FLAT.MC;;Buy;3;5;EUR;15\n' for n in range(40)
)


def record(app):
    app.panel.get_by_label('Ticker', exact=True).fill('FLAT.MC')
    app.panel.get_by_label('Shares', exact=True).fill('3')
    return app.panel.get_by_role('button', name='Record', exact=True)


def change_type(app):
    app.open_type_list(3)
    return app.type_list.get_by_role('button').first


def delete(app):
    return app.panel.get_by_role('button', name='Delete').nth(3)


def answer_about_a_split(app):
    app.record('BONUS.MC', 'Buy', 260, 2.4, day=trading_day(350))
    app.record('FIFTH.MC', 'Buy', 160, 2.4, day=trading_day(350))
    expect(app.split_questions).to_have_count(2)
    return app.split_questions.first.get_by_role('button').first


def stop_counting_a_split(app):
    return app.split_button("Don't count", 'BONUS.MC')


def add_an_import(app):
    app.choose_file(LONG_FILE.encode())
    return app.import_panel.get_by_role('button', name='Add ')


def add_a_ticker(app):
    app.expand('Observation')
    app.sidebar.get_by_role('textbox', name='Add a ticker').fill('FLAT.MC')
    return app.sidebar.get_by_role('button', name='Add to observation')


def stop_following(app):
    app.expand('Observation')
    return app.remove_buttons.first


def known(gap, strict=True):
    return pytest.mark.xfail(reason=gap, strict=strict, raises=AssertionError)


PRESSES = [
    pytest.param(record, 'longbonus', marks=pytest.mark.spec('TX-15')),
    pytest.param(change_type, 'longbonus', marks=pytest.mark.spec('TX-22')),
    pytest.param(delete, 'longbonus', marks=[pytest.mark.spec('TX-11'), known('GAP-21')]),
    pytest.param(answer_about_a_split, 'bonus', marks=[pytest.mark.spec('SPL-14'), known('GAP-21')]),
    # On a phone the button that takes its place isn't under the pointer.
    pytest.param(stop_counting_a_split, 'longbonus', marks=[pytest.mark.spec('SPL-15'), known('GAP-21', strict=False)]),
    pytest.param(add_an_import, 'longbonus', marks=pytest.mark.spec('IMP-24')),
    pytest.param(add_a_ticker, 'investor', marks=pytest.mark.spec('WAT-07')),
    pytest.param(stop_following, 'watcher', marks=[pytest.mark.spec('WAT-10'), known('GAP-21')]),
]


@pytest.mark.parametrize('phone', [False, True], ids=['computer', 'phone'])
@pytest.mark.parametrize('button_of, scenario', PRESSES)
def test_a_double_click_sends_one_thing(sign_in, button_of, scenario, phone):
    in_sidebar = button_of in (add_a_ticker, stop_following)
    app = sign_in(scenario, path='/stock' if in_sidebar else '/')
    if phone:
        app.page.set_viewport_size(PHONE)
    if in_sidebar and phone:
        app.page.get_by_role('button', name='Open menu').click()
    elif not in_sidebar:
        app.open_tab('Transactions')
    button = button_of(app)
    expect(button).to_be_enabled()
    sent = []
    app.page.on(
        'request',
        lambda request: (
            sent.append(f'{request.method} {request.url}')
            if request.method != 'GET' or '/api/export' in request.url
            else None
        ),
    )
    button.scroll_into_view_if_needed()
    box = button.bounding_box()
    middle = box['x'] + box['width'] / 2, box['y'] + box['height'] / 2
    app.page.mouse.click(*middle)
    app.page.wait_for_timeout(150)
    app.settle()  # on a slow computer too, the second click comes when the buttons can be pressed again
    app.page.mouse.click(*middle)
    app.page.wait_for_timeout(300)
    app.settle()
    assert len(sent) == 1, sent


def choose_language(name):
    return lambda app: app.language_option(name)


def account(name):
    return lambda app: app.account_option(name)


def export(format_):
    return lambda app: app.export_option(format_)


def close_a_problem_of_the_bar(app):
    failure = {'code': 'changes_busy', 'reason': 'changes_busy', 'values': {}}
    app.page.route('**/api/session/language', lambda route: route.fulfill(status=503, json=failure))
    app.choose_language('Español')
    return app.bar_problem.get_by_role('button', name='Close')


CLOSING = [
    pytest.param(export('CSV'), ['GET csv'], id='CSV', marks=pytest.mark.spec('EXP-01', 'ARC-17')),
    pytest.param(export('Excel'), ['GET xlsx'], id='Excel', marks=pytest.mark.spec('EXP-01', 'ARC-17')),
    pytest.param(export('PDF'), ['GET pdf'], id='PDF', marks=pytest.mark.spec('EXP-01', 'ARC-17')),
    pytest.param(
        choose_language('Español'), ['PUT language'], id='Español', marks=pytest.mark.spec('ACC-15', 'ARC-17')
    ),
    pytest.param(choose_language('English'), [], id='English', marks=pytest.mark.spec('ACC-15', 'ARC-17')),
    pytest.param(account('Log out'), ['POST logout'], id='Log out', marks=pytest.mark.spec('ACC-08', 'ARC-17')),
    pytest.param(close_a_problem_of_the_bar, [], id='close', marks=pytest.mark.spec('ARC-09', 'ARC-17')),
]
# Moves the page so that the first of these is at the point: what is beneath each button depends on the fonts and the width.
BRING_TO = """(main, [selector, x, y]) => {
    const element = main.querySelector(selector);
    element.scrollIntoView({block: 'center', inline: 'end'});
    const box = element.getBoundingClientRect();
    main.style.translate = `${x - box.x - box.width / 2}px ${y - box.y - box.height / 2}px`;
    return element.contains(document.elementFromPoint(x, y));
}"""
# The time that the page reads in the presses: a busy computer can take longer than a double click to send the second one.
PRESS_AT = """time => Object.defineProperty(Event.prototype, 'timeStamp', {configurable: true, get: () => time})"""


@pytest.mark.parametrize('phone', [False, True], ids=['computer', 'phone'])
@pytest.mark.parametrize('tab, beneath', [('Value', '.holdings-map button'), ('Transactions', '.row-actions button')])
@pytest.mark.parametrize('answered', [False, True], ids=['waiting', 'answered'])
@pytest.mark.parametrize('button_of, requests', CLOSING)
def test_a_double_click_does_not_press_what_was_beneath(sign_in, button_of, requests, answered, tab, beneath, phone):
    """The second click comes before or after the answer to what the first one asked for."""
    app = sign_in('longbonus')
    app.page.set_viewport_size(PHONE if phone else {'width': 900, 'height': 700})
    app.open_tab(tab)
    button = button_of(app)
    expect(button).to_be_visible()
    box = button.bounding_box()
    x, y = box['x'] + box['width'] / 2, box['y'] + box['height'] / 2
    sent, held, files = [], [], []
    app.page.on('download', files.append)

    def notice(request):
        path = urlparse(request.url).path
        if request.method != 'GET' or '/api/export/' in path:
            sent.append(f'{request.method} {path.rpartition("/")[2]}')

    def answer(route):
        if '/logout' in route.request.url:  # refused, as otherwise the page is loaded again
            route.fulfill(status=403, json={'code': 'forbidden_origin', 'reason': 'foreign_request', 'values': {}})
        elif '/api/export/' in route.request.url:  # the real one can take longer than a double click
            route.fulfill(body='the file', headers={'Content-Disposition': 'attachment; filename="mine"'})
        else:
            route.fulfill(status=204)

    def receive(route):
        if answered:
            answer(route)
        else:
            held.append(route)

    app.page.on('request', notice)
    app.page.route(re.compile('/api/export/|/api/session/language|/logout'), receive)
    now = app.page.evaluate('performance.now()')
    app.page.evaluate(PRESS_AT, now)
    app.page.mouse.click(x, y)
    app.page.wait_for_timeout(150)
    asks_for_a_file = [request for request in requests if request.startswith('GET')]
    for _ in range(100):  # a busy computer takes longer
        if answered and len(files) < len(asks_for_a_file):
            app.page.wait_for_timeout(50)
    assert len(files) == (len(asks_for_a_file) if answered else 0)
    assert app.main.evaluate(BRING_TO, [beneath, x, y]), 'nothing to press, and this would prove nothing'
    app.page.evaluate(PRESS_AT, now + 300)
    app.page.mouse.click(x, y)
    app.page.wait_for_timeout(300)
    for route in held:
        answer(route)
    app.settle()
    expect(button).to_have_count(0)
    assert sent == requests
    expect(app.page).to_have_url(f'{app.url}/')  # a tile opens another page
    expect(app.page.locator('[popover]')).to_have_count(0)  # and Change type, a list
