"""docs/spec/portfolio/export-and-import.md"""

import pytest
from playwright.sync_api import expect

from tests.ui.files import readable
from tests.ui.market import TODAY, trading_day

PHONE = {'width': 390, 'height': 844}
COMPUTER = {'width': 1280, 'height': 900}
TITLES = 'Date;Ticker;Name;Type;Shares;Price;Currency;Amount'


@pytest.fixture
def transactions(sign_in):
    """Opens the Transactions tab for a scenario."""

    def opened(scenario, **options):
        app = sign_in(scenario, **options)
        app.open_tab('Transactions')
        return app

    return opened


@pytest.mark.spec('EXP-01', 'EXP-02', 'EXP-07', 'EXP-08')
def test_export_to_csv(transactions):
    app = transactions('scrip')
    file = app.export('CSV')
    assert file.name == f'stockanalyst-{TODAY}.csv'
    lines = file.read_bytes().decode('utf-8-sig').splitlines()
    assert lines[0] == 'Date;Ticker;Name;Type;Shares;Price;Currency;Amount'
    assert f'{trading_day(95)};FLAT.MC;Flat Iberia;Scrip dividend;5;10;EUR;50' in lines
    assert f'{trading_day(500)};DIVI.MC;Dividend Iberia;Buy;2;20;EUR;40' in lines


@pytest.mark.spec('EXP-01', 'EXP-12', 'EXP-16')
def test_the_same_files_from_every_tab_and_from_no_other_page(sign_in, subtests):
    app = sign_in('scrip')
    files = {}
    for tab in ['Value', 'Transactions', 'Dividends']:
        app.open_tab(tab)
        for format_ in ['CSV', 'Excel', 'PDF']:
            with subtests.test(tab=tab, format=format_):
                file = app.export(format_)
                assert (file.name, readable(file)) == files.setdefault(format_, (file.name, readable(file)))
    assert [name for name, _ in files.values()] == [
        f'stockanalyst-{TODAY}.{ending}' for ending in ('csv', 'xlsx', 'pdf')
    ]
    for page in ['My tickers', 'Alerts', 'My profile']:
        with subtests.test(page=page):
            app.go_to_link(page)
            app.settle()
            expect(app.language_button).to_be_visible()
            expect(app.export_button).to_have_count(0)


@pytest.mark.spec('EXP-01')
@pytest.mark.parametrize('size', [PHONE, COMPUTER], ids=['phone', 'computer'])
def test_the_notice_is_read_before_choosing(sign_in, size):
    app = sign_in('investor')
    app.page.set_viewport_size(size)
    app.open_export_menu()
    notice = app.export_menu.get_by_text("aren't protected")
    expect(notice).to_be_in_viewport(ratio=1)


@pytest.mark.spec('EXP-01', 'EXP-06', 'ARC-09')
@pytest.mark.parametrize('size', [PHONE, COMPUTER], ids=['phone', 'computer'])
def test_a_failure_is_in_view_at_the_end_of_a_long_history(transactions, size):
    app = transactions('longbonus')
    app.page.set_viewport_size(size)
    app.main.evaluate('main => main.scrollTo(0, main.scrollHeight)')
    scrolled = app.main.evaluate('main => main.scrollTop')
    assert scrolled > size['height']
    busy = {'code': 'files_busy', 'reason': 'files_busy', 'values': {}}
    app.page.route('**/api/export/xlsx?*', lambda route: route.fulfill(status=503, json=busy), times=1)
    app.export_option('Excel').click()
    expect(app.bar_problem).to_contain_text('The Excel file was not downloaded.')
    expect(app.bar_problem).to_be_in_viewport(ratio=1)
    app.settle()
    assert app.main.evaluate('main => main.scrollTop') == scrolled
    app.page.screenshot(path=app.screenshots / f'not-exported-{size["width"]}.png')
    app.wait_until_presses_count()
    assert app.export('Excel').suffix == '.xlsx'
    expect(app.bar_problem).to_have_count(0)


@pytest.mark.spec('EXP-06')
def test_there_is_nothing_to_export_without_transactions(transactions):
    app = transactions('watcher')
    expect(app.panel).to_contain_text('No transactions yet')
    app.open_export_menu()
    expect(app.export_menu).to_have_text('There is nothing to export yet.')
    expect(app.export_menu.get_by_role('button')).to_have_count(0)
    app.page.screenshot(path=app.screenshots / 'nothing-to-export.png')
    app.page.keyboard.press('Escape')
    app.record('FLAT.MC', 'Buy', 3, 5)
    app.export_button.click()
    expect(app.export_menu.get_by_role('button')).to_have_count(3)


@pytest.mark.spec('EXP-06')
def test_transactions_deleted_in_another_tab_cannot_be_exported(transactions):
    app = transactions('beginner')
    app.page.evaluate("""async () => {
        const [{id}] = await (await fetch('/api/transactions')).json();
        await fetch(`/api/transactions/${id}`, {method: 'DELETE'});
    }""")
    app.export_option('CSV').click()
    expect(app.panel).to_contain_text('No transactions yet')
    expect(app.bar_problem).to_contain_text('no transactions to export')
    app.open_export_menu()
    expect(app.export_menu).to_have_text('There is nothing to export yet.')


@pytest.mark.spec('EXP-11', 'EXP-15', 'CUR-05')
def test_only_the_csv_does_not_need_the_exchange_rates(transactions):
    app = transactions('rateless')
    app.export_option('Excel').click()
    expect(app.bar_problem).to_contain_text('make load TICKERS=')
    lines = app.export('CSV').read_text('utf-8-sig').splitlines()
    assert lines[1].endswith(';SWISS.SW;Rateless AG;Buy;10;90;CHF;900')


# --- Importing -------------------------------------------------------------------


def file_of(*rows):
    return '\n'.join([TITLES, *rows]).encode()


def bought(symbol, shares=10, days=100):
    return f'{trading_day(days)};{symbol};;Buy;{shares};5;EUR;{shares * 5}'


@pytest.mark.spec('EXP-12', 'EXP-13', 'IMP-01', 'IMP-02', 'IMP-14', 'IMP-21', 'IMP-23', 'IMP-25')
@pytest.mark.parametrize('format_', ['CSV', 'Excel'])
def test_an_exported_portfolio_is_the_same_once_imported(sign_in, format_):
    app = sign_in('scrip')
    figures = shown_figures(app)
    app.open_tab('Transactions')
    content = app.export(format_).read_bytes()
    rows = app.export('CSV').read_bytes()
    app.page.context.clear_cookies()

    app = sign_in('newcomer')
    app.open_tab('Transactions')
    app.choose_file(content)
    expect(app.import_panel.get_by_role('button', name='Add ')).to_be_visible()
    app.capture('import_preview')
    app.confirm_import()
    assert app.export('CSV').read_bytes() == rows
    app.choose_file(content, 'the same file')
    expect(app.import_panel).to_contain_text('there is nothing to add')
    app.open()
    assert shown_figures(app) == figures


def shown_figures(app):
    app.open_tab('Dividends')
    dividends = app.panel.inner_text()
    app.open_tab('Value')
    return dividends, app.sidebar.inner_text().partition('Log out')[2], app.panel.inner_text()


@pytest.mark.spec('IMP-02', 'IMP-11', 'IMP-23')
def test_wrong_rows(transactions):
    app = transactions('newcomer')
    app.choose_file(file_of(bought('FLAT.MC'), bought('FLAT.MC', 0), bought('FLAT.MC').replace('Buy', 'Gift')))
    wrong = app.import_panel.get_by_role('table', name='What is wrong (2)')
    expect(wrong).to_contain_text('Row 3')
    expect(wrong).to_contain_text('"Gift" is not a type')
    expect(app.import_panel.get_by_role('button', name='Add ')).to_have_count(0)
    app.capture('import_wrong_rows')
    app.choose_file(file_of(bought('FLAT.MC')))
    app.confirm_import()
    expect(app.panel).to_contain_text('Transaction history (1)')


@pytest.mark.spec('IMP-27')
def test_a_price_a_thousand_times_too_large(transactions):
    app = transactions('newcomer')
    app.choose_file(file_of(f'{trading_day(100)};FLAT.MC;;Buy;3;10125;EUR;30375'))
    expect(app.import_panel).to_contain_text('Check the price in row 2')
    expect(app.import_panel).to_contain_text('that day it closed at 10.0000')


@pytest.mark.spec('IMP-17', 'IMP-18', 'IMP-20')
def test_tickers_that_are_not_stored(transactions):
    app = transactions('newcomer')
    app.choose_file(file_of(bought('FILED.MC'), bought('NOWHERE.MC')))
    expect(app.import_panel).to_contain_text('Yahoo Finance has no data for "NOWHERE.MC"')
    app.choose_file(file_of(bought('FILED.MC')))
    app.confirm_import()
    app.go_to('My tickers')
    expect(app.sidebar).to_contain_text('FILED.MC')


@pytest.mark.spec('IMP-19', 'IMP-24')
def test_a_change_while_the_preview_is_open(transactions):
    app = transactions('newcomer')
    app.choose_file(file_of(bought('FLAT.MC'), bought('ACME.MC')))
    expect(app.import_panel.get_by_role('button', name='Add 2 transactions')).to_be_visible()
    app.record('FLAT.MC', 'Buy', 10, 5, trading_day(100))
    app.import_panel.get_by_role('button', name='Add 2 transactions').click()
    expect(app.import_panel).to_contain_text('has changed since the file was checked')
    app.import_panel.get_by_role('button', name='Add 1 transaction').click()
    expect(app.panel).to_contain_text('Transaction history (2)')


@pytest.mark.spec('EXP-16')
def test_the_pdf_is_only_for_reading(transactions):
    app = transactions('scrip')
    file = app.export('PDF')
    assert file.name == f'stockanalyst-{TODAY}.pdf'
    app.choose_file(file.read_bytes(), file.name)
    expect(app.import_panel.get_by_role('alert')).to_contain_text("A PDF can't be imported")


@pytest.mark.spec('IMP-03')
def test_a_file_of_another_kind(transactions):
    app = transactions('newcomer')
    app.choose_file(b'%PDF-1.7', 'portfolio.csv')
    expect(app.import_panel.get_by_role('alert')).to_contain_text("A PDF can't be imported")


@pytest.mark.spec('IMP-21', 'IMP-23')
def test_importing_on_a_phone(transactions):
    app = transactions('investor')
    app.page.set_viewport_size(PHONE)
    app.choose_file(file_of(bought('FLAT.MC'), bought('ACME.MC', days=90)))
    expect(app.import_panel.get_by_role('button', name='Add 2 transactions')).to_be_visible()
    assert app.main.evaluate('main => main.scrollWidth <= main.clientWidth')
    app.page.screenshot(path=app.screenshots / 'import_phone.png')


@pytest.mark.spec('IMP-21')
def test_importing_only_with_the_keyboard(transactions):
    app = transactions('newcomer')
    app.page.on('filechooser', lambda _: None)  # from now on: started just before the key, it can be late and miss it
    keyboard = app.page.keyboard
    app.panel.get_by_role('button', name='Import', exact=True).focus()
    keyboard.press('Enter')
    expect(app.import_panel).to_be_focused()
    keyboard.press('Tab')
    with app.page.expect_file_chooser() as choosing:
        keyboard.press('Enter')
    choosing.value.set_files({'name': 'mine.csv', 'mimeType': 'text/csv', 'buffer': file_of(bought('FLAT.MC'))})
    confirm = app.import_panel.get_by_role('button', name='Add 1 transaction')
    expect(confirm).to_be_visible()
    for _ in range(6):
        if confirm.evaluate('button => button === document.activeElement'):
            break
        keyboard.press('Tab')
    keyboard.press('Enter')
    expect(app.import_panel).to_contain_text('Added 1 transaction.')
    keyboard.press('Tab')
    keyboard.press('Enter')
    expect(app.panel.get_by_role('button', name='Import', exact=True)).to_be_focused()


@pytest.mark.spec('IMP-29', 'IMP-14')
def test_a_file_exported_before_a_type_was_changed(transactions):
    app = transactions('scrip')
    content = app.export('CSV').read_bytes()
    app.change_type(3, 'Buy')
    app.panel.get_by_role('button', name='Import').click()
    app.choose_file(content)
    expect(app.import_panel).to_contain_text('already recorded with another type')
    expect(app.import_panel).to_contain_text('Scrip dividend (already recorded as Buy)')
    expect(app.import_panel).to_contain_text('Already recorded, and skipped (3)')
    app.capture('import-recorded-with-another-type')
    expect(app.import_panel.get_by_role('button', name='Add 1 transaction')).to_be_enabled()
    app.import_panel.get_by_role('button', name='Cancel').click()
    expect(app.panel).to_contain_text('Transaction history (4)')


@pytest.mark.spec('IMP-30', 'SPL-09')
def test_a_file_with_the_shares_of_a_split(transactions):
    app = transactions('bonus')
    app.choose_file(file_of(f'{trading_day(350)};BONUS.MC;;Buy;260;2,4;EUR;624'))
    expect(app.import_panel).to_contain_text('like shares that a split already adds')
    expect(app.import_panel).to_contain_text(f'260 (like the split of {trading_day(365)})')
    app.capture('import-shares-of-a-split')
    app.import_panel.get_by_role('button', name='Add 1 transaction').click()
    expect(app.split_questions).to_have_count(1)
