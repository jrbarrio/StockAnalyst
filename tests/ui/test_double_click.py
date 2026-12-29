"""A double click on a button that sends something sends one thing, whatever comes up under the pointer. A new button of that
kind goes in PRESSES, or in CLOSING if it is over the page and closes when pressed; those of the Copilot's cards are in test_copilot.py."""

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


def export(app):
    return app.export_buttons.first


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
    pytest.param(export, 'longbonus', marks=[pytest.mark.spec('EXP-01'), known('GAP-22')]),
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


def choose_language(app):
    return app.language_option('Español')


def close_a_problem_of_the_bar(app):
    failure = {'code': 'changes_busy', 'reason': 'changes_busy', 'values': {}}
    app.page.route('**/api/session/language', lambda route: route.fulfill(status=503, json=failure))
    app.choose_language('Español')
    return app.bar_problem.get_by_role('button', name='Close')


CLOSING = [
    pytest.param(choose_language, ['PUT'], marks=pytest.mark.spec('ACC-15', 'ARC-17')),
    pytest.param(close_a_problem_of_the_bar, [], marks=pytest.mark.spec('ARC-09', 'ARC-17')),
]
# Scrolls the page until one of these is at the point.
BRING_TO = """(main, [selector, x, y]) => [...main.querySelectorAll(selector)].some(element => {
    element.scrollIntoView({block: 'center', inline: 'end'});
    const box = element.getBoundingClientRect();
    main.scrollBy(0, box.top + box.height / 2 - y);
    return document.elementsFromPoint(x, y).some(beneath => beneath.matches(selector));
})"""


@pytest.mark.parametrize('phone', [False, True], ids=['computer', 'phone'])
@pytest.mark.parametrize('tab, beneath', [('Value', '.holdings-map button'), ('Transactions', '.row-actions button')])
@pytest.mark.parametrize('button_of, methods', CLOSING)
def test_a_double_click_does_not_press_what_was_beneath(sign_in, button_of, methods, tab, beneath, phone):
    app = sign_in('longbonus')
    app.page.set_viewport_size(PHONE if phone else {'width': 900, 'height': 700})
    app.open_tab(tab)
    button = button_of(app)
    expect(button).to_be_visible()
    box = button.bounding_box()
    y = box['y'] + box['height'] / 2
    problem = app.bar_problem.bounding_box() if app.bar_problem.count() else None
    y_after = y + (problem['height'] if problem else 0)  # the page moves up when it goes
    points = [box['x'] + part * box['width'] / 10 for part in range(1, 10)]
    x = next((x for x in points if app.main.evaluate(BRING_TO, [beneath, x, y_after])), None)
    assert x is not None, f'no {beneath} can be under the button, and this would prove nothing'
    sent = []
    app.page.on('request', lambda request: sent.append(request.method) if request.method != 'GET' else None)
    app.page.mouse.click(x, y)
    app.page.wait_for_timeout(150)
    app.page.mouse.click(x, y)
    app.page.wait_for_timeout(300)
    app.settle()
    expect(button).to_have_count(0)
    assert sent == methods
    expect(app.page).to_have_url(f'{app.url}/')  # a tile opens another page
    expect(app.page.locator('[popover]')).to_have_count(0)  # and Change type, a list
