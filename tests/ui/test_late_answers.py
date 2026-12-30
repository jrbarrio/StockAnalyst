"""What ends late leaves the customer where they are, and gives the focus back to who is still waiting for it."""

import pytest
from playwright.sync_api import expect

from tests.ui.market import trading_day

ROW = f'Date;Ticker;Name;Type;Shares;Price;Currency;Amount\n{trading_day(100)};FLAT.MC;;Buy;3;5;EUR;15\n'


def export(app):
    app.export_option('PDF').click()


def log_out(app):
    app.log_out()


def change_type(app):
    app.open_type_list(3)
    app.type_list.get_by_role('button').first.click()


def stop_counting_a_split(app):
    app.split_button("Don't count", 'BONUS.MC').click()


def check_an_import(app):
    app.choose_file(ROW.encode())


# Each takes the focus from its button while it waits: whatever does so (`hasMovedOn`) goes here.
WAITS = [
    pytest.param(export, '**/api/export/**', marks=pytest.mark.spec('EXP-01', 'ARC-17')),
    pytest.param(log_out, '**/logout', marks=pytest.mark.spec('ACC-08', 'ARC-17')),
    pytest.param(change_type, '**/api/transactions/*/type', marks=pytest.mark.spec('TX-24', 'ARC-17')),
    pytest.param(stop_counting_a_split, '**/api/transactions/splits/**', marks=pytest.mark.spec('SPL-15')),
    pytest.param(check_an_import, '**/api/imports/check', marks=pytest.mark.spec('IMP-01')),
]


@pytest.mark.parametrize('moved_on', [False, True], ids=['waiting', 'moved on'])
@pytest.mark.parametrize('start, address', WAITS)
def test_the_focus_after_a_late_answer(sign_in, start, address, moved_on):
    app = sign_in('longbonus')
    app.open_tab('Transactions')
    held = []
    app.page.route(address, held.append)
    start(app)
    app.page.wait_for_timeout(200)
    assert len(held) == 1
    if moved_on:
        app.main.get_by_role('heading', level=1).click()
        app.page.keyboard.press('Space')
        app.page.wait_for_timeout(500)  # it scrolls little by little
    scrolled = app.main.evaluate('main => main.scrollTop')
    assert scrolled > 0 or not moved_on
    if start is log_out:  # otherwise the page is loaded again
        held.pop().fulfill(status=403, json={'code': 'forbidden_origin', 'reason': 'foreign_request', 'values': {}})
    else:
        held.pop().continue_()
    app.settle()
    focused = app.page.locator(':focus')
    if not moved_on:
        expect(focused).to_have_count(1)
        return
    expect(focused).to_have_count(0)
    app.page.keyboard.press('PageDown')
    app.page.wait_for_timeout(500)
    assert app.main.evaluate('main => main.scrollTop') > scrolled
    expect(app.page.locator('[popover]')).to_have_count(0)
