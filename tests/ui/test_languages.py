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
READ_CUT = """() => [...document.querySelectorAll('main *, aside *')]
    .filter(e => !e.closest('svg, .js-plotly-plot, .map') && e.clientWidth && e.scrollWidth > e.clientWidth + 1
        && ['hidden', 'clip'].includes(getComputedStyle(e).overflowX))
    .map(e => e.innerText)
    .concat(document.documentElement.scrollWidth > innerWidth ? ['the page is wider than the screen'] : [])"""
SIZES = {'computer': (1280, 900), 'phone': (390, 844)}
YAHOO = ('Total Revenue', 'Net Income', 'insiders', 'institutions')


def choose_spanish(app):
    app.main.locator('label').get_by_text('Español').click()
    expect(app.page.locator('html')).to_have_attribute('lang', 'es')
    app.settle()


@pytest.fixture
def in_spanish(sign_in):
    def signed_in(scenario, path='/'):
        app = sign_in(scenario, path='/profile')
        choose_spanish(app)
        if path != '/profile':
            app.open(path)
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
    app.main.locator('label').get_by_text('Español').click()
    expect(app.main).to_contain_text('The app does not answer')
    app.page.unroute('**/api/session/language')
    app.main.get_by_role('button', name='Try again').click()
    app.settle()
    expect(app.main.get_by_role('heading', level=1)).to_have_text('My profile')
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

    app.go_to_link('My profile')
    choose_spanish(app)
    expect(app.proposal).to_contain_text('¿Registrar esta operación?')
    expect(app.conversation).to_contain_text('Buy 3 FLAT.MC at 9.5')  # as it was written
    app.go_to_link('Mi cartera')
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


@pytest.mark.spec('EXP-19', 'EXP-20', 'IMP-31')
@pytest.mark.parametrize('format_', ['CSV', 'Excel'])
def test_a_file_in_spanish_is_imported_with_the_page_in_english(in_spanish, sign_in, format_):
    app = in_spanish('scrip')
    app.open_tab('Operaciones')
    buttons = buttons_of(app)
    content = app.downloaded_with(buttons.filter(has_text=format_)).read_bytes()
    rows = app.downloaded_with(buttons.filter(has_text='CSV')).read_bytes()
    assert rows.decode('utf-8-sig').startswith('Fecha;Ticker;Nombre;Tipo;Acciones;Precio;Divisa;Importe')
    app.page.context.clear_cookies()

    app = sign_in('newcomer')
    app.open_tab('Transactions')
    app.choose_file(content)
    app.confirm_import()
    assert app.export('CSV').read_bytes().splitlines()[0].decode('utf-8-sig').startswith('Date;Ticker')
    app.go_to_link('My profile')
    choose_spanish(app)
    app.go_to_link('Mi cartera')
    app.open_tab('Operaciones')
    assert app.downloaded_with(buttons_of(app).filter(has_text='CSV')).read_bytes() == rows


def buttons_of(app):
    return app.panel.get_by_role('group', name='Exportar').get_by_role('button')


@pytest.mark.spec('IMP-31')
def test_what_a_file_lacks_is_named_in_the_language_of_the_page(in_spanish):
    app = in_spanish('investor')
    app.open_tab('Operaciones')
    app.panel.get_by_role('button', name='Importar', exact=True).click()
    panel = app.panel.get_by_role('region', name='Importar operaciones')
    file = {'name': 'mine.csv', 'mimeType': 'text/csv', 'buffer': b'Date;Ticker;Type;Shares\n2025-03-03;FLAT.MC;Buy;1'}
    panel.locator('input[type=file]').set_input_files(file)
    expect(panel.get_by_role('alert')).to_contain_text('Precio, Divisa, Importe')
