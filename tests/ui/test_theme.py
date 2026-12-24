"""docs/spec/system/architecture.md: the look shared by every page."""
import tomllib

import pytest

from tests.ui.server import PROJECT

THEME = tomllib.loads((PROJECT / '.streamlit' / 'config.toml').read_text())['theme']


@pytest.mark.spec('ARC-08')
@pytest.mark.parametrize('color_scheme', ['light', 'dark'])
def test_one_dark_theme_with_the_apps_own_font(visit, in_memory_app, page, color_scheme):
    page.emulate_media(color_scheme=color_scheme)
    outside = []
    page.on('requestfailed', lambda request: outside.append(request.url))  # local_requests_only aborts them
    app = visit(in_memory_app)

    assert hex_color(app.page.get_by_test_id('stApp'), 'backgroundColor') == THEME['backgroundColor']
    app.page.wait_for_function("document.fonts.check('16px \"Red Hat Text\"')")
    assert app.page.evaluate("[...document.fonts].some(f => f.family.includes('Red Hat Text') && f.status === 'loaded')")
    assert not [url for url in outside if 'font' in url]


@pytest.mark.spec('ARC-08')
def test_text_on_the_primary_colour_is_dark(visit, in_memory_app):
    button = visit(in_memory_app).main.get_by_role('button', name='Sign in with Google')
    assert hex_color(button, 'backgroundColor') == THEME['primaryColor']
    assert hex_color(button.get_by_text('Sign in with Google'), 'color') == THEME['backgroundColor']


@pytest.mark.spec('ARC-08')
def test_text_on_the_tags_is_dark(sign_in):
    app = sign_in('watcher', path='/stock')
    assert hex_color(app.panel.get_by_text('SMA 50', exact=True).first, 'color') == THEME['backgroundColor']


@pytest.mark.spec('ARC-10')
@pytest.mark.parametrize('scenario, path, selector', [
    ('newcomer', '/', '[data-testid="stAlert"] p'), ('newcomer', '/stock', '[data-testid="stSidebar"] code')])
def test_messages_and_commands_can_be_read(sign_in, scenario, path, selector):
    text = sign_in(scenario, path=path).page.locator(selector).filter(visible=True).first
    assert text.evaluate(CONTRAST) >= 4.5


# Of a text with the backgrounds behind it, as WCAG defines it. Both the text and the backgrounds may be translucent.
CONTRAST = '''node => {
    const rgba = text => { const [r, g, b, a = 1] = text.match(/[\\d.]+/g).map(Number); return [r, g, b, a]; };
    const over = (top, below) => below.map((value, i) => value * (1 - top[3]) + top[i] * top[3]);
    const luminance = color => color.map(v => v / 255).map(v => v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)
        .reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0);
    const layers = [], text = rgba(getComputedStyle(node).color);
    for (let e = node; e; e = e.parentElement) {
        layers.unshift(rgba(getComputedStyle(e).backgroundColor));
        text[3] *= getComputedStyle(e).opacity;
    }
    const background = layers.reduce((below, top) => over(top, below), [255, 255, 255]);
    const [dark, light] = [background, over(text, background)].map(luminance)
        .sort((a, b) => a - b);
    return (light + 0.05) / (dark + 0.05);
}'''


def hex_color(element, name):
    """A computed colour as #rrggbb."""
    return element.evaluate('''(node, name) => '#' + getComputedStyle(node)[name]
        .match(/\\d+/g).slice(0, 3).map(n => Number(n).toString(16).padStart(2, '0')).join('')''', name)
