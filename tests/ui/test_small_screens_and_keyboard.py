"""docs/spec/system/architecture.md: the pages on a phone, and without a mouse."""

import pytest
from playwright.sync_api import expect

PHONE = {'width': 390, 'height': 844}
MIN_TAP = 24  # pixels, the minimum of WCAG 2.2


@pytest.mark.spec('ARC-09')
@pytest.mark.parametrize(
    'scenario, path, content',
    [
        ('investor', '/', '.holdings-map button'),
        ('investor', '/stock', None),
        ('screener', '/alerts', '.alerts-grid .ticker'),
    ],
)
def test_on_a_phone_only_tables_scroll_sideways(sign_in, scenario, path, content):
    app = sign_in(scenario, path=path)
    app.page.set_viewport_size(PHONE)
    app.open(path)
    items = app.main.locator(content) if content else app.glance_panel
    expect(items.first).to_be_visible()
    app.settle()
    assert app.main.evaluate('main => main.scrollWidth <= main.clientWidth')
    for box in (item.bounding_box() for item in items.all()):
        assert box['x'] >= 0 and box['x'] + box['width'] <= PHONE['width']
        assert min(box['width'], box['height']) >= MIN_TAP
    app.page.screenshot(path=app.screenshots / f'phone-{path.strip("/") or "portfolio"}.png')


@pytest.mark.spec('ARC-10')
@pytest.mark.parametrize(
    'scenario, path, tab',
    [
        ('investor', '/', 'Value'),
        ('scrip', '/', 'Dividends'),
        ('watcher', '/stock', 'Chart'),
        ('watcher', '/stock', 'Technical'),
        ('watcher', '/stock', 'Financials'),
        ('watcher', '/stock', 'Analysts'),
    ],
)
def test_on_a_phone_legends_do_not_cover_the_charts(sign_in, scenario, path, tab):
    app = sign_in(scenario, path=path)
    app.page.set_viewport_size(PHONE)
    app.open(path)
    app.open_tab(tab)
    app.chart()
    for chart in app.panel.locator('.js-plotly-plot').all():
        legend = chart.locator('.legend .bg').bounding_box()
        shown = chart.locator('[class^="x"][class$="tick"] text:visible')  # Plotly hides those that don't fit
        axis_labels = [label.bounding_box() for label in shown.all()]
        assert max(box['y'] + box['height'] for box in axis_labels) <= legend['y'] + 2
        assert legend['x'] + legend['width'] <= PHONE['width']
        assert chart.locator('.gtitle').count() == 0  # it is above, as text


@pytest.mark.spec('ARC-09', 'VAL-10')
def test_open_a_tile_with_the_keyboard_only(sign_in):
    app = sign_in('investor')
    expect(app.main.locator('.holdings-map button')).to_have_count(2)
    tab_to(app, 'Open USCO')
    app.page.keyboard.press('Enter')
    expect(app.main.get_by_role('heading', level=1)).to_have_text('Dollar Company')


@pytest.mark.spec('ARC-09', 'ALR-10', 'ALR-13')
def test_select_and_open_an_alert_with_the_keyboard_only(sign_in):
    app = sign_in('screener', path='/alerts')
    expect(app.main.locator('.alerts-grid .ticker')).to_have_count(4)
    tab_to(app, 'PEND.MC')
    app.page.keyboard.press('Enter')
    expect(app.main.get_by_role('heading', name='PEND.MC, Pending Iberia')).to_be_visible()
    app.settle()
    tab_to(app, 'PEND.MC')  # from the grid to its place in the ranking
    tab_to(app, 'Open')
    app.page.keyboard.press('Enter')
    expect(app.main.get_by_role('heading', level=1)).to_have_text('Pending Iberia')


def tab_to(app, name):
    """Press Tab until the focus is on the control whose name starts with `name`."""
    for _ in range(60):
        app.page.keyboard.press('Tab')
        focused = app.page.evaluate("""() => {
            let node = document.activeElement;
            while (node.shadowRoot?.activeElement) node = node.shadowRoot.activeElement;
            return node.getAttribute('aria-label') || node.innerText || '';
        }""")
        if focused.startswith(name):
            return
    raise AssertionError(f'{name} cannot be reached with Tab')
