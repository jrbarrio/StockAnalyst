"""A double click on a button that sends something sends one thing, whatever comes up under the pointer. A new button of that
kind goes in PRESSES; those of the Copilot's cards are in test_copilot.py."""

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


def choose_language(app):
    return app.main.locator('label').get_by_text('Español')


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
    pytest.param(choose_language, 'investor', marks=pytest.mark.spec('ACC-14')),
]


@pytest.mark.parametrize('phone', [False, True], ids=['computer', 'phone'])
@pytest.mark.parametrize('button_of, scenario', PRESSES)
def test_a_double_click_sends_one_thing(sign_in, button_of, scenario, phone):
    in_sidebar = button_of in (add_a_ticker, stop_following)
    in_profile = button_of is choose_language
    app = sign_in(scenario, path='/stock' if in_sidebar else '/profile' if in_profile else '/')
    if phone:
        app.page.set_viewport_size(PHONE)
    if in_sidebar and phone:
        app.page.get_by_role('button', name='Open menu').click()
    elif not in_sidebar and not in_profile:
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
