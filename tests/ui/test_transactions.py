"""docs/spec/portfolio/transactions.md"""

import re
from datetime import timedelta

import pytest
from playwright.sync_api import expect

from tests.ui.app_page import AppPage
from tests.ui.market import TODAY, trading_day

ACTIONS = 'Change type\nDelete'


@pytest.fixture
def transactions(sign_in):
    """Opens the Transactions tab for a scenario."""

    def opened(scenario):
        app = sign_in(scenario)
        app.open_tab('Transactions')
        return app

    return opened


def history(app):
    return app.list_rows('Date')[1:]


@pytest.mark.spec('TX-01', 'TX-06', 'TX-12')
def test_record_a_purchase(transactions):
    app = transactions('newcomer')
    assert app.shown_date() == (f'{TODAY:%Y}', f'{TODAY:%m}', f'{TODAY:%d}')
    app.record('flat.mc', 'Buy', 12.5, 9.5)

    expect(app.alert).to_contain_text(f'Bought 12.5 FLAT.MC on {TODAY} at 9.5000')
    assert history(app) == [[f'{TODAY}', 'FLAT.MC', 'Buy', '12.5', '9.5000', '118.75', ACTIONS]]
    app.go_to('My tickers')
    expect(app.sidebar).to_contain_text('My tickers (1)')


@pytest.mark.spec('TX-06', 'WAT-05')
def test_recording_an_unknown_ticker_downloads_it(transactions):
    app = transactions('newcomer')
    app.record('FRESH.MC', 'Buy', 10)
    assert history(app) == [[f'{TODAY}', 'FRESH.MC', 'Buy', '10', '5.0000', '50.00', ACTIONS]]


@pytest.mark.spec('TX-01', 'TX-12', 'TX-13', 'DIV-09')
@pytest.mark.parametrize(
    'kind, label, message',
    [
        ('Company equity', 'Company equity', 'Bought (company equity) 5 FLAT.MC'),
        ('Scrip dividend', 'Scrip', 'Received 5 FLAT.MC as a scrip dividend'),
        ('Sell', 'Sell', 'Sold 5 FLAT.MC'),
    ],
)
def test_types_of_transaction(transactions, kind, label, message):
    app = transactions('investor')
    app.record('FLAT.MC', kind, 5, 10)
    expect(app.alert).to_contain_text(message)
    assert history(app)[-1] == [f'{TODAY}', 'FLAT.MC', label, '5', '10.0000', '50.00', ACTIONS]


@pytest.mark.spec('TX-02')
@pytest.mark.parametrize('shares', [None, 0])
def test_shares_are_required(transactions, shares):
    app = transactions('investor')
    app.record('FLAT.MC', 'Buy', shares, 10)
    expect(app.alert).to_contain_text('Enter how many shares (more than 0)')
    assert len(history(app)) == 2


@pytest.mark.spec('TX-02', 'TX-14')
def test_a_valid_number_of_shares_changed_to_a_negative_one_is_not_recorded(transactions):
    app = transactions('newcomer')
    shares = app.panel.get_by_label('Shares', exact=True)
    shares.fill('10')
    shares.blur()
    app.record('FLAT.MC', 'Buy', -5, 10)
    expect(app.alert.first).to_contain_text('Enter how many shares (more than 0)')
    expect(app.panel).to_contain_text('No transactions yet')


@pytest.mark.spec('TX-03', 'TX-14')
@pytest.mark.parametrize(
    'days_from_today, message',
    [
        (1, "The date can't be in the future"),
        (-365 * 40, "The date can't be before 01 Jan 2000"),
    ],
    ids=['tomorrow', 'before 2000'],
)
def test_dates_out_of_range_are_not_recorded(transactions, days_from_today, message):
    app = transactions('newcomer')
    app.record('FLAT.MC', 'Buy', 5, 10, day=TODAY + timedelta(days=days_from_today))
    app.capture('transaction-date-out-of-range')
    expect(app.alert.first).to_contain_text(message)
    expect(app.panel).to_contain_text('No transactions yet')


@pytest.mark.spec('TX-04', 'TX-14')
def test_negative_prices_are_not_recorded(transactions):
    app = transactions('newcomer')
    app.record('FLAT.MC', 'Buy', 5, -1)
    expect(app.alert.first).to_contain_text("The price can't be negative")
    expect(app.panel).to_contain_text('No transactions yet')


@pytest.mark.spec('TX-04', 'SPL-06')
def test_price_defaults_to_the_close_quoted_that_day(transactions):
    """SPLT.MC closed at 10 adjusted for its later 3-for-1 split: customers saw 30."""
    app = transactions('newcomer')
    day = trading_day(500)
    app.record('SPLT.MC', 'Buy', 1, day=day)
    assert [f'{day}', 'SPLT.MC', 'Buy', '1', '30.0000', '30.00', ACTIONS] in history(app)


@pytest.mark.spec('TX-04')
def test_a_price_is_needed_before_the_first_stored_one(transactions):
    app = transactions('newcomer')
    app.record('FLAT.MC', 'Buy', 1, day=TODAY.replace(year=2001, day=1))
    expect(app.alert).to_contain_text('enter the price you paid')


@pytest.mark.spec('TX-05')
def test_sales_need_enough_shares(transactions):
    """The trader held 10 shares 400 days ago and sold 6 of them 300 days ago."""
    app = transactions('trader')
    app.record('FLAT.MC', 'Sell', 6, 12)
    expect(app.alert).to_contain_text('Selling 6 FLAT.MC')
    expect(app.alert).to_contain_text('only 5 held')
    app.capture('transaction-oversold')

    app.record('FLAT.MC', 'Sell', 5, 12, day=trading_day(400))
    expect(app.alert).to_contain_text('Selling 6 FLAT.MC')
    assert len(history(app)) == 3


@pytest.mark.spec('TX-08')
def test_purchases_come_before_sales_of_the_same_day(transactions):
    app = transactions('newcomer')
    app.record('FLAT.MC', 'Buy', 10, 10)
    app.record('FLAT.MC', 'Sell', 10, 12)
    app.record('FLAT.MC', 'Buy', 1, 10)
    assert [row[2:4] for row in history(app)] == [['Buy', '10'], ['Buy', '1'], ['Sell', '10']]


@pytest.mark.spec('TX-10', 'TX-11', 'TX-12')
def test_delete(transactions):
    app = transactions('trader')
    rows = history(app)
    assert [row[0] for row in rows] == sorted(row[0] for row in rows)

    app.panel.get_by_role('button', name='Delete').first.click()
    expect(app.alert).to_contain_text('a later sale needs these shares')
    assert history(app) == rows
    app.capture('transaction-not-deletable')

    app.panel.get_by_role('button', name='Delete').last.click()
    expect(app.panel).to_contain_text('Transaction history (2)')
    app.settle()
    assert history(app) == rows[:2]


@pytest.mark.spec('SPL-01', 'SPL-02', 'SPL-03', 'SPL-04', 'SPL-05')
def test_splits(transactions):
    """3-for-1 on 7 shares bought at 30; 1-for-4 on 10 shares bought at 10, which leaves 2.5: 2 whole shares."""
    app = transactions('splits')
    split_day = f'{trading_day(365)}'
    rows = {(row[0], row[1]): row[2:] for row in history(app)}
    assert rows[split_day, 'SPLT.MC'] == ['Split', '+14', '–', '–', '']
    assert rows[split_day, 'MERGE.MC'] == ['Split', '-8', '–', '–', '']
    app.capture('transactions-with-splits')
    assert sorted(re.findall(r'\d+:\d+', ' '.join(app.split_help()))) == ['1:4', '3:1']

    app.open_tab('Value')
    holdings = {row[0].split()[0]: row[1:6] for row in app.list_rows('Ticker')[1:]}
    assert holdings == {
        'SPLT.MC': ['21', '10.00 EUR', '10.00 EUR', '210.00', '210.00'],
        'MERGE.MC': ['2', '50.00 EUR', '40.00 EUR', '100.00', '80.00'],
    }


# --- Changing the type -----------------------------------------------------------------------------


def types(app):
    return [row[2] for row in history(app)]


def dividends_received(app):
    """{(ex-dividend date, ticker): how it was received}"""
    app.open_tab('Dividends')
    received = {(row[0], row[1]): row[-1] for row in app.grid()[1:]}
    app.open_tab('Transactions')
    return received


@pytest.mark.spec('TX-09', 'TX-17', 'TX-19', 'TX-23', 'TX-24', 'DIV-17')
def test_change_a_type_and_change_it_back(transactions):
    """The 5 FLAT.MC recorded as a scrip dividend are worth its 50 EUR."""
    app = transactions('scrip')
    before, received = history(app), dividends_received(app)
    dividend = f'{trading_day(100)}'
    assert received[dividend, 'FLAT.MC'] == 'Scrip (shares)'

    app.open_type_list(3)
    expect(app.type_list).to_contain_text('Recorded as Scrip dividend')
    app.page.screenshot(path=app.screenshots / 'transaction-types.png')
    app.type_list.get_by_role('button', name='Buy').click()
    app.settle()
    expect(app.alert).to_contain_text(f'Changed 5 FLAT.MC of {trading_day(95)} to Buy.')
    expect(app.alert).to_contain_text(f'Its dividend of {dividend} is now marked as Cash.')
    app.capture('transaction-type-changed')
    assert types(app)[3] == 'Buy'
    assert dividends_received(app)[dividend, 'FLAT.MC'] == 'Cash'

    app.change_type(3, 'Scrip dividend')
    assert (history(app), dividends_received(app)) == (before, received)


@pytest.mark.spec('TX-05', 'TX-18', 'TX-24')
def test_a_type_that_leaves_a_sale_without_shares(transactions):
    app = transactions('trader')
    rows = history(app)
    app.change_type(0, 'Sell')
    expect(app.alert).to_contain_text("Can't change the type: there wouldn't be enough shares")
    assert history(app) == rows
    app.capture('transaction-type-refused')

    app.change_type(0, 'Scrip dividend')  # its sale doesn't mind
    expect(app.alert).to_have_count(1)
    assert types(app) == ['Scrip', 'Sell', 'Buy']


@pytest.mark.spec('TX-13', 'TX-20', 'TX-21', 'DIV-06')
def test_a_recognized_purchase(transactions):
    app = transactions('scrip')
    [row] = [number for number, cells in enumerate(history(app)) if cells[1:4] == ['DIVI.MC', 'Scrip', '2']]
    assert 'Recorded as Buy' in app.type_help(row)
    app.change_type(row, 'Company equity')
    assert types(app)[row] == 'Company equity'
    app.change_type(row, 'Buy')
    expect(app.alert).to_contain_text(
        f'It is shown as Scrip because it counts as the shares of the dividend of {trading_day(515)}'
    )
    assert types(app)[row] == 'Scrip'

    app.change_type(row, 'Scrip dividend')
    assert 'Recorded as Buy' not in app.type_help(row)
    app.change_type(row, 'Buy')
    assert types(app)[row] == 'Buy'


@pytest.mark.spec('TX-10', 'TX-16', 'TX-22')
def test_changes_in_another_tab(transactions):
    app = transactions('trader')
    app.record('FLAT.MC', 'Buy', 5, 10, day=trading_day(95))
    other = AppPage(app.page.context.new_page(), app.url, app.screenshots)
    other.open()
    other.open_tab('Transactions')
    app.change_type(3, 'Company equity')
    app.change_type(3, 'Sell')
    expect(app.panel.get_by_text(f'Changed 5 FLAT.MC of {trading_day(95)} to Sell')).to_be_visible()
    # Only the new sale needs this purchase: without the change, it could be deleted.
    assert [row[2:4] for row in other.list_rows('Date')[1:]] == [
        ['Buy', '10'],
        ['Sell', '6'],
        ['Buy', '1'],
        ['Buy', '5'],
    ]
    other.panel.get_by_role('button', name='Delete').nth(2).click()
    expect(other.alert).to_contain_text(f'a later sale needs these shares (selling 5 FLAT.MC on {trading_day(95)}')

    app.panel.get_by_role('button', name='Delete').last.click()
    expect(app.panel).to_contain_text('Transaction history (3)')
    other.change_type(3, 'Buy')
    expect(other.alert).to_contain_text('This transaction is no longer recorded')
    expect(other.panel).to_contain_text('Transaction history (3)')
    other.panel.get_by_role('button', name='Delete').nth(2).click()
    expect(other.panel).to_contain_text('Transaction history (2)')


@pytest.mark.spec('TX-23', 'ARC-09')
def test_change_a_type_with_the_keyboard_only(transactions):
    app = transactions('investor')
    button = app.panel.get_by_role('button', name='Change type').first
    button.focus()
    app.page.keyboard.press('Enter')
    expect(app.type_list).to_be_visible()
    app.page.keyboard.press('Escape')
    expect(app.type_list).to_have_count(0)
    expect(button).to_be_focused()
    app.page.keyboard.press('Enter')
    app.page.keyboard.press('Tab')
    app.page.keyboard.press('Enter')
    app.settle()
    assert types(app)[0] == 'Scrip'
    expect(button).to_be_focused()


@pytest.mark.spec('TX-23', 'ARC-09')
def test_the_list_of_types_on_a_phone(transactions):
    app = transactions('investor')
    app.page.set_viewport_size({'width': 390, 'height': 844})
    app.open_type_list(1)
    box = app.type_list.bounding_box()
    assert box['x'] >= 0 and box['x'] + box['width'] <= 390
    assert box['y'] >= 0 and box['y'] + box['height'] <= 844
    app.page.screenshot(path=app.screenshots / 'phone-transaction-types.png')
    app.main.get_by_role('heading', name=re.compile('Transaction history')).click()
    expect(app.type_list).to_have_count(0)
    assert app.main.evaluate('main => main.scrollWidth <= main.clientWidth')
