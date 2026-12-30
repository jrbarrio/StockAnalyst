"""docs/spec/system/languages.md, and the language in docs/spec/accounts/sign-in-and-profile.md"""

import re
import unicodedata
from uuid import uuid4

import pytest
from playwright.sync_api import expect

from tests.ui.market import trading_day

ENGLISH = re.compile(
    r'\b(the|and|of|your|you|with|for|not|from|shares|price|gain|value|yes|loading|open|show|overbought|oversold|bullish|bearish|mixed|strong|weak|buy|hold|sell|cash|met)\b',
    re.IGNORECASE,
)
# What the page shows, without what Yahoo or the customer wrote, and with the texts for screen readers.
READ_TEXTS = """() => {
    const page = document.body.cloneNode(true);
    page.querySelectorAll('[lang=en], code, script, style, .question, option[value*=".MC"]').forEach(e => e.remove());
    const labelled = [...page.querySelectorAll('[aria-label], [placeholder], [title]')].flatMap(
        e => ['aria-label', 'placeholder', 'title'].map(name => e.getAttribute(name) ?? ''));
    const walker = document.createTreeWalker(page, NodeFilter.SHOW_TEXT);
    const texts = [];
    while (walker.nextNode()) texts.push(walker.currentNode.textContent);
    return [...texts, ...labelled];
}"""
# Texts cut by their box, and what makes the page wider than the screen.
READ_CUT = """() => [...document.querySelectorAll('main *, aside *, header *')]
    .filter(e => !e.closest('svg, .js-plotly-plot, .map') && e.clientWidth && e.scrollWidth > e.clientWidth + 1
        && ['hidden', 'clip'].includes(getComputedStyle(e).overflowX))
    .map(e => e.innerText)
    .concat(document.documentElement.scrollWidth > innerWidth ? ['the page is wider than the screen'] : [])
    .concat([...document.querySelectorAll('header button')].filter(e => e.clientWidth).map(e => e.getBoundingClientRect())
        .some(box => box.left < 0 || box.right > innerWidth) ? ['the bar is wider than the screen'] : [])"""
SIZES = {'computer': (1280, 900), 'phone': (390, 844)}
SMALLEST = (360, 740)
YAHOO = ('Total Revenue', 'Net Income', 'insiders', 'institutions')


def choose_spanish(app):
    change_language(app, 'Español', 'es')


def change_language(app, name, code):
    app.choose_language(name)
    expect(app.page.locator('html')).to_have_attribute('lang', code)
    app.settle()


@pytest.fixture
def in_spanish(sign_in):
    def signed_in(scenario, path='/'):
        app = sign_in(scenario, path=path)
        choose_spanish(app)
        return app

    return signed_in


def left_in_english(app, known=()):
    texts = [text.strip() for text in app.page.evaluate(READ_TEXTS)]
    assert len(texts) > 10
    return [text for text in texts if ENGLISH.search(text) and not any(name in text for name in known)]


TABS = {
    '/': ['Valor', 'Operaciones', 'Dividendos'],
    '/stock?symbol=ACME.MC': [
        'Gráfico',
        'Técnico',
        'Perfil',
        'Cuentas',
        'Dividendos',
        'Analistas',
        'Accionistas',
        'Noticias',
    ],
    '/alerts': [None],
    '/profile': [None],
}


@pytest.mark.spec('LAN-01', 'LAN-06')
@pytest.mark.parametrize('size', SIZES)
@pytest.mark.parametrize('path', TABS)
def test_every_page_is_in_spanish_and_fits(in_spanish, subtests, path, size):
    app = in_spanish('investor', path)
    app.open(path)
    width, height = SIZES[size]
    for tab in TABS[path]:
        with subtests.test(tab=tab):
            app.page.set_viewport_size({'width': width, 'height': height})
            if tab:
                app.open_tab(tab)
                for section in app.panel.locator('summary').all():
                    section.click()
                app.settle()
            assert left_in_english(app, YAHOO) == []
            assert app.page.evaluate(READ_CUT) == []
            name = f'{path[1:6]}-{tab or ""}'.strip('-').lower()
            name = unicodedata.normalize('NFD', name).encode('ascii', 'ignore').decode()
            whole = app.main.evaluate('main => main.offsetTop + main.scrollHeight')
            app.page.set_viewport_size({'width': width, 'height': max(height, whole)})
            app.let_charts_redraw()
            app.page.screenshot(path=app.screenshots / f'es-{name}-{size}.png')


@pytest.mark.spec('ACC-15', 'LAN-02')
@pytest.mark.parametrize('path', TABS)
def test_the_language_changes_with_any_page_open(sign_in, path):
    """With every tab opened before, as they stay as they were left."""
    app = sign_in('investor', path=path)
    if TABS[path] != [None]:
        expect(app.main.get_by_role('tab')).to_have_count(len(TABS[path]))
    for tab in app.main.get_by_role('tab').all():
        tab.click()
        app.settle()
        for section in app.panel.locator('summary').all():
            section.click()
        app.let_charts_redraw()
    asked = []
    app.page.on('request', lambda request: asked.append(f'{request.method} {request.url.removeprefix(app.url)}'))
    choose_spanish(app)
    app.let_charts_redraw()
    assert left_in_english(app, YAHOO) == []
    assert asked == ['PUT /api/session/language']


@pytest.mark.spec('ARC-09', 'ACC-15')
@pytest.mark.parametrize('size', [*SIZES.values(), SMALLEST], ids=[*SIZES, 'smallest'])
def test_the_menu_of_languages_fits(sign_in, size):
    app = sign_in('investor')
    app.page.set_viewport_size({'width': size[0], 'height': size[1]})
    whole = size == SIZES['computer']
    for name, code in {'Español': 'es', 'English': 'en'}.items():
        change_language(app, name, code)
        expect(app.language_button.get_by_text(name if whole else code.upper(), exact=True)).to_be_visible()
        expect(app.language_option(name)).to_have_attribute('aria-current', 'true')
        expect(app.language_option(name)).to_be_in_viewport(ratio=1)
        assert app.page.evaluate(READ_CUT) == []
        button, menu = app.language_button.bounding_box(), app.bar.get_by_role('group').bounding_box()
        assert menu['y'] >= button['y'] + button['height']
        assert menu['x'] + menu['width'] == pytest.approx(button['x'] + button['width'], abs=1)
        app.page.screenshot(path=app.screenshots / f'languages-{code}-{size[0]}.png')
        app.page.keyboard.press('Escape')
        expect(app.language_button).to_be_focused()


WITH_THE_COPILOT = (1280, 900)
IS_UNCOVERED = """button => {
    const box = button.getBoundingClientRect();
    return [box.left + 3, box.right - 3].every(
        x => button.contains(document.elementFromPoint(x, box.top + box.height / 2)));
}"""


@pytest.mark.spec('ARC-09', 'EXP-01')
@pytest.mark.parametrize(
    'size', [SMALLEST, SIZES['phone'], (769, 900), WITH_THE_COPILOT], ids=lambda size: f'{size[0]}'
)
def test_the_bar_of_the_portfolio_fits(sign_in, size):
    """Also with the menu open and while a file is prepared."""
    app = sign_in('investor')
    app.page.set_viewport_size({'width': size[0], 'height': size[1]})
    if size == WITH_THE_COPILOT:
        app.copilot_button.click()
        expect(app.copilot).to_be_visible()
    held = []
    app.page.route('**/api/export/csv?*', held.append)
    for name, code, busy in [('Español', 'es', 'Preparando…'), ('English', 'en', 'Preparing…')]:
        change_language(app, name, code)
        assert_the_bar_fits(app)
        app.open_export_menu()
        expect(app.export_menu).to_be_in_viewport(ratio=1)
        assert app.export_menu.evaluate(
            'menu => [...menu.querySelectorAll("*")].every('
            'e => e.scrollWidth <= e.clientWidth + 1 || getComputedStyle(e).display === "inline")'
        )
        app.page.screenshot(path=app.screenshots / f'export-{code}-{size[0]}.png')
        app.export_option('CSV').click()
        expect(app.export_button).to_be_disabled()
        whole = app.bar.evaluate('bar => bar.clientWidth - 2 * parseFloat(getComputedStyle(bar).paddingLeft)') >= 500
        expect(app.export_button.get_by_text(busy, exact=True)).to_be_visible(visible=whole)
        assert_the_bar_fits(app)
        app.page.screenshot(path=app.screenshots / f'exporting-{code}-{size[0]}.png')
        with app.page.expect_download():
            held.pop().continue_()
        expect(app.export_button).to_be_enabled()
        app.wait_until_presses_count()


def assert_the_bar_fits(app):
    assert app.page.evaluate(READ_CUT) == []
    buttons = [button for button in app.bar.get_by_role('button').all() if button.is_visible()]
    boxes = [button.bounding_box() for button in buttons]
    ends = [box['x'] + box['width'] for box in boxes]
    assert all(end <= box['x'] for end, box in zip(ends, boxes[1:], strict=False)), boxes
    bar = app.bar.bounding_box()
    assert boxes[0]['x'] >= bar['x'] and ends[-1] <= bar['x'] + bar['width']
    assert all(button.evaluate(IS_UNCOVERED) for button in buttons)


@pytest.mark.spec('ARC-09', 'ACC-15')
@pytest.mark.parametrize('size', SIZES)
def test_a_failure_is_in_view_wherever_the_page_is(sign_in, size):
    app = sign_in('longbonus')
    width, height = SIZES[size]
    app.page.set_viewport_size({'width': width, 'height': height})
    app.open_tab('Transactions')
    app.main.evaluate('main => main.scrollTo(0, main.scrollHeight)')
    scrolled = app.main.evaluate('main => main.scrollTop')
    assert scrolled > height
    failure = {'code': 'changes_busy', 'reason': 'changes_busy', 'values': {}}
    app.page.route('**/api/session/language', lambda route: route.fulfill(status=503, json=failure))
    app.choose_language('Español')
    expect(app.bar_problem).to_contain_text('The language was not changed.')
    expect(app.bar_problem).to_be_in_viewport(ratio=1)
    app.page.screenshot(path=app.screenshots / f'language-not-changed-{size}.png')
    assert app.main.evaluate('main => main.scrollTop') == scrolled
    app.page.unroute('**/api/session/language')
    app.wait_until_presses_count()
    choose_spanish(app)
    expect(app.bar_problem).to_have_count(0)


@pytest.mark.spec('ARC-17')
def test_the_menu_with_the_keyboard_only(sign_in):
    app = sign_in('investor')
    english, spanish = (
        app.bar.get_by_role('group').get_by_role('button', name=name) for name in ('English', 'Español')
    )
    keyboard = app.page.keyboard
    app.language_button.focus()
    for key in ('Enter', 'Space'):
        for _ in range(4):  # held down
            keyboard.down(key)
        keyboard.up(key)
        expect(english).to_be_focused()
        keyboard.press('Escape')
        expect(app.language_button).to_be_focused()
    keyboard.press('Enter')
    keyboard.press('ArrowDown')
    expect(spanish).to_be_focused()
    expect(app.page.locator('html')).to_have_attribute('lang', 'en')
    for _ in range(4):
        keyboard.down('Enter')
    keyboard.up('Enter')
    expect(app.page.locator('html')).to_have_attribute('lang', 'es')
    expect(app.bar.get_by_role('group')).to_have_count(0)
    expect(app.language_button).to_be_focused()


@pytest.mark.spec('LAN-03', 'LAN-05')
def test_figures_and_dates_in_spanish(in_spanish):
    app = in_spanish('investor')
    expect(app.side_metric('Valor')).to_have_text('1.541,00 EUR')
    chart = app.panel.locator('.js-plotly-plot').first
    expect(chart.locator('.main-svg').first).to_be_visible()
    chart.hover(position={'x': 400, 'y': 200})
    expect(chart.locator('.hoverlayer')).to_contain_text(
        re.compile(r'\d\d [a-z]{3} 20\d\d')
    )  # by itself, Plotly adds a comma
    app.open_tab('Operaciones')
    expect(app.panel.locator('table.list')).to_contain_text(re.compile(r'20\d\d-\d\d-\d\d'))


@pytest.mark.spec('ACC-15', 'LAN-02')
def test_the_account_keeps_the_language_and_the_next_visitor_does_not(sign_in):
    subject = f'investor:{uuid4().hex}'
    app = sign_in('investor', path='/profile', sub=subject)
    choose_spanish(app)
    expect(app.main.get_by_role('heading', level=1)).to_have_text('Mi perfil')
    app.page.reload()
    expect(app.main.get_by_role('heading', level=1)).to_have_text('Mi perfil')
    app.sidebar.get_by_role('button', name='Cerrar sesión').click()
    expect(app.main.get_by_role('button', name='Sign in with Google')).to_be_visible()  # that of the browser
    app.main.get_by_role('button', name='Sign in with Google').click()
    expect(app.sidebar.get_by_role('button', name='Cerrar sesión')).to_be_visible()


@pytest.mark.spec('ACC-14', 'ACC-15')
def test_the_language_chosen_before_signing_in(visit, in_memory_app, identity_provider):
    identity_provider.user = {'sub': f'newcomer:{uuid4().hex}', 'email': 'new@example.com', 'name': 'New'}
    app = visit(in_memory_app)
    choose_spanish(app)
    app.main.get_by_role('button', name='Iniciar sesión con Google').click()
    expect(app.sidebar.get_by_role('button', name='Cerrar sesión')).to_be_visible(timeout=20_000)
    assert app.page.evaluate("sessionStorage.getItem('language')") is None


@pytest.mark.spec('ACC-14')
@pytest.mark.parametrize('locale, button', [('es-MX', 'Iniciar sesión con Google'), ('fr-FR', 'Sign in with Google')])
def test_a_visitor_sees_the_language_of_the_browser(browser, in_memory_app, locale, button):
    context = browser.new_context(locale=locale)
    page = context.new_page()
    page.goto(in_memory_app.url)
    expect(page.get_by_role('button', name=button)).to_be_visible()
    context.close()


@pytest.mark.spec('ACC-15')
def test_a_language_that_cannot_be_saved(sign_in):
    app = sign_in('investor', path='/profile')
    app.page.route('**/api/session/language', lambda route: route.abort())
    app.choose_language('Español')
    expect(app.main).to_contain_text('The app does not answer')
    expect(app.bar_problem).to_have_count(0)
    app.page.unroute('**/api/session/language')
    app.main.get_by_role('button', name='Try again').click()
    app.settle()
    expect(app.main.get_by_role('heading', level=1)).to_have_text('My profile')
    app.wait_until_presses_count()
    choose_spanish(app)


@pytest.mark.spec('LAN-02')
def test_what_is_half_done_goes_on_in_the_other_language(sign_in):
    app = sign_in('investor')
    app.open_tab('Transactions')
    app.panel.get_by_label('Ticker', exact=True).fill('FLAT.MC')
    app.panel.get_by_label('Shares', exact=True).fill('3')
    rows = f'Date;Ticker;Name;Type;Shares;Price;Currency;Amount\n{trading_day(100)};FLAT.MC;;Buy;3;5;EUR;15\n'
    app.choose_file(rows.encode())
    expect(app.import_panel.get_by_role('button', name='Add 1 transaction')).to_be_visible()
    app.ask_copilot('Buy 3 FLAT.MC at 9.5')
    expect(app.proposal).to_contain_text('Record this transaction?')

    choose_spanish(app)
    expect(app.proposal).to_contain_text('¿Registrar esta operación?')
    expect(app.conversation).to_contain_text('Buy 3 FLAT.MC at 9.5')  # as it was written
    expect(app.panel.get_by_label('Ticker', exact=True)).to_have_value('FLAT.MC')
    expect(app.panel.get_by_label('Acciones', exact=True)).to_have_value('3')
    preview = app.panel.get_by_role('region', name='Importar operaciones')
    expect(preview.get_by_role('button', name='Añadir 1 operación')).to_be_visible()
    assert left_in_english(app, ['Buy 3 FLAT.MC']) == []
    app.page.screenshot(path=app.screenshots / 'es-half-done.png')
    app.proposal.get_by_role('button', name='Confirmar').click()
    expect(app.proposal).to_contain_text('Hecho')


@pytest.mark.spec('LAN-01', 'TX-26')
def test_an_error_and_a_number_in_spanish(in_spanish):
    app = in_spanish('investor')
    app.open_tab('Operaciones')
    record = app.panel.get_by_role('button', name='Registrar', exact=True)
    app.panel.get_by_label('Ticker', exact=True).fill('FLAT.MC')
    app.panel.get_by_label('Acciones', exact=True).fill('1.234')
    record.click()
    expect(app.alert.first).to_contain_text('escribe 1,2340 o 1234')
    app.panel.get_by_label('Acciones', exact=True).fill('5000')
    app.panel.get_by_label('Tipo', exact=True).select_option(label='Venta')
    record.click()
    expect(app.alert.first).to_contain_text('No tienes tantas acciones: vendes 5000 FLAT.MC')


@pytest.mark.spec('TX-26')
def test_a_number_typed_before_changing_the_language_is_not_read_in_another_way(in_spanish):
    app = in_spanish('newcomer')
    app.open_tab('Operaciones')
    app.panel.get_by_label('Ticker', exact=True).fill('FLAT.MC')
    app.panel.get_by_label('Acciones', exact=True).fill('1.234')
    app.panel.get_by_label('Precio por acción', exact=True).fill('10,35')
    change_language(app, 'English', 'en')
    record = app.panel.get_by_role('button', name='Record', exact=True)
    record.click()
    expect(app.alert.first).to_contain_text('Shares: "1.234" can be read in two ways: write 1.2340 or 1234.')
    expect(app.panel).to_contain_text('No transactions yet')
    app.panel.get_by_label('Shares', exact=True).fill('1234')
    record.click()
    expect(app.alert).to_contain_text('Bought 1,234 FLAT.MC')
    expect(app.alert).to_contain_text('at 10.3500')


@pytest.mark.spec('EXP-19', 'EXP-20', 'IMP-31')
@pytest.mark.parametrize('format_', ['CSV', 'Excel'])
def test_a_file_in_spanish_is_imported_with_the_page_in_english(in_spanish, sign_in, format_):
    app = in_spanish('scrip')
    app.open_tab('Operaciones')
    content = app.export(format_).read_bytes()
    rows = app.export('CSV').read_bytes()
    assert rows.decode('utf-8-sig').startswith('Fecha;Ticker;Nombre;Tipo;Acciones;Precio;Divisa;Importe')
    app.page.context.clear_cookies()

    app = sign_in('newcomer')
    app.open_tab('Transactions')
    app.choose_file(content)
    app.confirm_import()
    assert app.export('CSV').read_bytes().splitlines()[0].decode('utf-8-sig').startswith('Date;Ticker')
    choose_spanish(app)
    assert app.export('CSV').read_bytes() == rows


@pytest.mark.spec('IMP-31')
def test_what_a_file_lacks_is_named_in_the_language_of_the_page(in_spanish):
    app = in_spanish('investor')
    app.open_tab('Operaciones')
    app.panel.get_by_role('button', name='Importar', exact=True).click()
    panel = app.panel.get_by_role('region', name='Importar operaciones')
    file = {'name': 'mine.csv', 'mimeType': 'text/csv', 'buffer': b'Date;Ticker;Type;Shares\n2025-03-03;FLAT.MC;Buy;1'}
    panel.locator('input[type=file]').set_input_files(file)
    expect(panel.get_by_role('alert')).to_contain_text('Precio, Divisa, Importe')
