"""What a customer sees and does in the app: the only part of the UI tests that knows its HTML."""

import re
import time
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import expect

VIEWPORT = {'width': 1500, 'height': 1000}

READ_CHART = """chart => ({
    title: chart._fullLayout.title.text,
    shapes: (chart._fullLayout.shapes || []).map(shape => shape.y0),
    traces: chart._fullData.map(trace => ({
        name: trace.name, type: trace.type, mode: trace.mode, stackgroup: trace.stackgroup,
        x: Array.from(trace.x || []), y: Array.from(trace.y || trace.close || []),
        labels: Array.from(trace.labels || []), values: Array.from(trace.values || []),
        color: trace.marker && (trace.marker.color || trace.marker.colors),
        lineColor: trace.line && trace.line.color,
        pattern: trace.marker && trace.marker.pattern && trace.marker.pattern.shape,
    })),
})"""

# The text of each cell, or the option chosen in it.
READ_TABLE = """table => [...table.rows].map(row => [...row.cells].map(
    cell => (cell.querySelector('select')?.selectedOptions[0].text ?? cell.innerText).trim()))"""

# The texts inside the figures that are wider than their box.
CUT_TEXTS = """(sidebar, [labels, values]) => {
    const amounts = document.createTreeWalker(sidebar, NodeFilter.SHOW_TEXT, node =>
        node.parentElement.closest(values) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_SKIP);
    while (amounts.nextNode()) amounts.currentNode.textContent = '+1,234,567.89 EUR';  // larger than the scenario's
    return [labels, values].flatMap(part => [...sidebar.querySelectorAll(`${part}, ${part} *`)])
        .filter(e => getComputedStyle(e).overflow === 'hidden' && !e.closest('svg') && e.scrollWidth > e.clientWidth)
        .map(e => e.innerText);
}"""


def plain_number(text):
    """A cell with a number, without its format: '1.0000' and '1' are the same."""
    return f'{float(text.replace(",", "")):.8g}' if re.fullmatch(r'-?[\d,]+(\.\d+)?', text) else text


class AppPage:
    def __init__(self, page, url, screenshots):
        self.page = page
        page.set_default_timeout(10_000)
        self.url = url
        self.screenshots = screenshots

    # --- Moving around ------------------------------------------------------------

    def open(self, path='/'):
        self.page.goto(self.url + path)
        self.settle()

    def go_to(self, title):
        self.go_to_link(title)
        expect(self.main.get_by_role('heading', level=1)).to_be_visible()
        self.settle()

    def go_to_link(self, title):
        if title == 'My profile':
            return self.account_option(title).click()
        self.sidebar.get_by_role('link', name=title).click()

    def open_tab(self, name):
        self.page.get_by_role('tab', name=name, exact=True).click()
        self.settle()

    def settle(self):
        """Wait until the page has reacted to an action and has nothing left to load."""
        self.page.wait_for_timeout(50)  # React takes a moment to ask for what an action needs
        expect(self.page.locator('#page[aria-busy="false"]')).to_be_visible(timeout=20_000)

    @property
    def root(self):
        """The element with the background of the page."""
        return self.page.locator('body')

    @property
    def sidebar(self):
        return self.page.locator('aside')

    @property
    def main(self):
        return self.page.get_by_role('main')

    @property
    def panel(self):
        """The open tab."""
        return self.page.get_by_role('tabpanel')

    def ticker_url(self, symbol):
        """The address of the page after opening a ticker."""
        return f'{self.url}/stock?symbol={symbol}'

    # --- The bar at the top -------------------------------------------------------

    @property
    def bar(self):
        return self.page.get_by_role('banner')

    @property
    def bar_problem(self):
        """What the bar says that couldn't be done."""
        return self.page.locator('.bar-problem')

    @property
    def language_button(self):
        return self.bar.get_by_role('button', name=re.compile('^(Language|Idioma): '))

    def language_option(self, name):
        """Opens the menu of languages if it is closed."""
        if self.language_button.get_attribute('aria-expanded') == 'false':
            self.language_button.click()
        return self.bar.get_by_role('group').get_by_role('button', name=name, exact=True)

    def choose_language(self, name):
        self.language_option(name).click()

    @property
    def account_button(self):
        """There is one only if somebody is signed in."""
        return self.bar.get_by_role('button', name=re.compile('^(Account|Cuenta): '))

    @property
    def account_menu(self):
        return self.bar.get_by_role('group', name=re.compile('^(Account|Cuenta)$'))

    def account_option(self, name):
        """Opens the menu if it is closed."""
        if not self.account_menu.is_visible():
            self.account_button.click()
        return self.account_menu.get_by_role('button', name=name, exact=True)

    def log_out(self):
        self.account_option(re.compile('^(Log out|Cerrar sesión)$')).click()

    @property
    def sign_in_button(self):
        return self.bar.get_by_role('button', name=re.compile('^(Sign in|Iniciar sesión) '))

    def wait_until_presses_count(self):
        """Those at the place where something was just chosen are ignored for a moment (ARC-17)."""
        self.page.wait_for_timeout(500)

    # --- Figures and messages -----------------------------------------------------

    def _metric(self, label, area=None):
        return (
            (area or self.main)
            .locator('.metric')
            .filter(has=self.page.locator('.metric-label').get_by_text(label, exact=True))
            .filter(visible=True)
        )

    def metric(self, label):
        """The value of a figure in the main area."""
        return self._metric(label).locator('.metric-value')

    def delta(self, label):
        return self._metric(label).locator('.metric-delta')

    def side_metric(self, label):
        """The value of one of the page's main figures, which are in the sidebar."""
        return self._metric(label, self.sidebar).locator('.metric-value')

    def side_delta(self, label):
        return self._metric(label, self.sidebar).locator('.metric-delta')

    def side_metric_help(self, label):
        return self._help(self._metric(label, self.sidebar))

    def _help(self, element):
        element.get_by_role('button', name='Help').hover()
        tooltip = self.page.get_by_role('tooltip')
        expect(tooltip).to_be_visible()
        text = tooltip.inner_text()
        self.page.mouse.move(0, 0)
        expect(tooltip).to_have_count(0)
        return text

    def cut_figures_with_large_amounts(self):
        """The texts of the sidebar's figures that would be cut if the amounts were large. It changes the page."""
        return self.sidebar.evaluate(CUT_TEXTS, ['.metric-label', '.metric-value'])

    @property
    def alert(self):
        """The message boxes in view in the main area: errors, warnings, information and successes."""
        return self.main.locator('.message').filter(visible=True)

    @property
    def side_alert(self):
        return self.sidebar.locator('.message')

    @property
    def command(self):
        """The commands quoted in the sidebar."""
        return self.sidebar.locator('code').filter(visible=True)

    @property
    def crash(self):
        return self.page.get_by_text('Something went wrong')

    # --- Charts and tables --------------------------------------------------------

    def chart(self, index=0):
        """The data of a chart in the open tab, as the browser drew it."""
        chart = self.panel.locator('.js-plotly-plot').nth(index)
        expect(chart.locator('.main-svg').first).to_be_visible()
        self.settle()
        return chart.evaluate(READ_CHART)

    def traces(self, index=0):
        return {trace['name']: trace for trace in self.chart(index)['traces']}

    @contextmanager
    def redrawing(self, index=0):
        """Waits until what is done inside has changed the data of a chart, which is drawn just after the page settles."""

        def drawn():
            self.chart(index)
            chart = self.panel.locator('.js-plotly-plot').nth(index)
            return chart.evaluate(f'chart => JSON.stringify(({READ_CHART})(chart))')

        before = drawn()
        yield
        deadline = time.monotonic() + 10
        while drawn() == before:
            assert time.monotonic() < deadline, 'the chart still shows the same'

    def list_rows(self, first_header):
        """Every row, header included, of the list whose first column is titled `first_header`."""
        self.settle()
        table = (
            self.main.get_by_role('table')
            .filter(visible=True)
            .filter(has=self.page.locator('th:first-child', has_text=re.compile(f'^{re.escape(first_header)}$')))
        )
        return table.first.evaluate(READ_TABLE)

    def grid(self, index=0):
        """The rows of a data table in the open tab, with its numbers as plain_number."""
        self.settle()
        rows = self.panel.locator('table.grid').nth(index).evaluate(READ_TABLE)
        return [[plain_number(cell) for cell in row] for row in rows]

    def split_help(self):
        """The help texts of the splits in the transaction history."""
        cells = self.panel.get_by_role('cell').filter(has_text=re.compile(r'^Split(, not counted)?$'))
        return [self._help(cell) for cell in cells.all()]

    # --- Files --------------------------------------------------------------------

    @property
    def export_button(self):
        return self.bar.get_by_role('button', name=re.compile('^(Export|Preparing|Preparando)'))

    @property
    def export_menu(self):
        return self.bar.get_by_role('group', name=re.compile('^Export'))

    def open_export_menu(self):
        if not self.export_menu.is_visible():
            self.export_button.click()
        expect(self.export_menu).to_be_visible()

    def export_option(self, format_):
        """Opens the menu if it is closed."""
        self.open_export_menu()
        return self.export_menu.get_by_role('button', name=re.compile(f'^{format_}'))

    def export(self, format_):
        """The path of the file downloaded, which keeps its name."""
        file = self.downloaded_with(self.export_option(format_))
        self.wait_until_presses_count()  # the next one can be of the same format
        return file

    def downloaded_with(self, button):
        with self.page.expect_download() as downloading:
            button.click()
        download = downloading.value
        path = Path(download.path()).with_name(download.suggested_filename)
        download.save_as(path)
        return path

    @property
    def import_panel(self):
        return self.panel.get_by_role('region', name='Import transactions')

    def choose_file(self, content, name='mine.csv'):
        """Open the import, unless it is open, and choose a file with this content."""
        if not self.import_panel.is_visible():
            self.panel.get_by_role('button', name='Import', exact=True).click()
        chooser = self.import_panel.locator('input[type=file]')
        chooser.set_input_files({'name': name, 'mimeType': 'text/csv', 'buffer': content})

    def confirm_import(self):
        self.import_panel.get_by_role('button', name=re.compile('^Add ')).click()
        expect(self.import_panel).to_contain_text('Added ')
        self.settle()

    # --- Copilot ------------------------------------------------------------------

    @property
    def copilot(self):
        return self.page.get_by_role('region', name='Copilot')

    @property
    def copilot_button(self):
        return self.page.get_by_role('button', name='Copilot', exact=True)

    @property
    def conversation(self):
        return self.copilot.get_by_role('log')

    @property
    def copilot_tools_used(self):
        return self.conversation.locator('.tool-used')

    @property
    def proposal(self):
        """The last card with which the Copilot has asked to confirm something."""
        return self.conversation.get_by_role('group').last

    def answer_proposal(self, button):
        self.proposal.get_by_role('button', name=button, exact=True).click()
        expect(self.copilot.get_by_role('button', name='Stop')).to_have_count(0)
        self.settle()

    def ask_copilot(self, question):
        """Opens the panel if it is closed."""
        if not self.copilot.is_visible():
            self.copilot_button.click()
        self.copilot.get_by_label('Question', exact=True).fill(question)
        self.copilot.get_by_role('button', name='Send', exact=True).click()

    # --- Parts of a page ----------------------------------------------------------

    @property
    def map_scale(self):
        return self.panel.locator('.map-scale')

    @property
    def glance_panel(self):
        return self.main.locator('.glance')

    def glance(self):
        """{label: value} of the At a glance panel."""
        names, values = (self.glance_panel.locator(tag).all_inner_texts() for tag in ('dt', 'dd'))
        return dict(zip(names, values, strict=True))

    @property
    def ranking(self):
        """The tickers of the alerts ranking, in order."""
        return self.main.locator('.alert-row')

    def ranking_text(self, row):
        """(verdict, how many criteria are met) of a ticker of the ranking."""
        return row.locator('.verdict').inner_text(), row.locator('.counts').inner_text()

    @property
    def ticker_buttons(self):
        """The tickers of the open lists of the sidebar."""
        return self.sidebar.locator('.ticker-button').filter(visible=True)

    def select_ticker(self, symbol):
        self.sidebar.locator(f'.ticker-button[data-symbol="{symbol}"]').filter(visible=True).click()
        self.settle()

    @property
    def remove_buttons(self):
        return self.sidebar.locator('.remove-button').filter(visible=True)

    @property
    def removal(self):
        """What asks for confirmation before removing a ticker."""
        return self.page.get_by_role('alertdialog')

    @property
    def _date(self):
        return self.panel.get_by_label('Date', exact=True)

    def shown_date(self):
        """The date in the transaction form, as year, month and day."""
        return tuple(self._date.input_value().split('-'))

    # --- Acting -------------------------------------------------------------------

    def choose(self, option, control=None):
        """Press a segmented control's or radio button's option in the open tab. `control` is its label, needed when
        others have the same option."""
        area = self.panel.get_by_role('radiogroup', name=control, exact=True) if control else self.panel
        area.locator('label').get_by_text(option, exact=True).filter(visible=True).first.click()
        self.settle()

    def select(self, label, option):
        """Choose an option of a menu."""
        self.main.get_by_role('combobox', name=re.compile(label)).filter(visible=True).select_option(label=option)
        self.settle()

    def enter_date(self, day):
        """Fill in the date of the transaction form."""
        self._date.fill(f'{day}')

    def record(self, symbol, kind, shares, price=None, day=None):
        """Fill in and send the transaction form."""
        self.panel.get_by_label('Ticker', exact=True).fill(symbol)
        if kind != 'Buy':
            self.select('Type', kind)
        if day is not None:
            self.enter_date(day)
        if shares is not None:
            self.panel.get_by_label('Shares', exact=True).fill(str(shares))
        if price is not None:
            self.panel.get_by_label('Price per share', exact=True).fill(str(price))
        self.panel.get_by_role('button', name='Record', exact=True).click()
        self.settle()

    @property
    def type_list(self):
        """The types into which a transaction can be changed, once asked for."""
        return self.panel.get_by_role('group', name=re.compile('^Type of'))

    def open_type_list(self, row):
        """`row` is its place among those of the history that can be changed, from 0."""
        self.panel.get_by_role('button', name='Change type').nth(row).click()
        expect(self.type_list).to_be_visible()

    def change_type(self, row, kind):
        self.open_type_list(row)
        self.type_list.get_by_role('button', name=kind, exact=True).click()
        self.settle()

    @property
    def split_questions(self):
        """The questions about purchases that look like the shares of a split."""
        return self.panel.get_by_role('group', name=re.compile('^Split of'))

    def split_button(self, action, symbol):
        """The button, Count or Don't count, of the split of a ticker."""
        return self.panel.get_by_role('button', name=re.compile(f'^{action} the split of {re.escape(symbol)}'))

    def type_help(self, row):
        """The help of the type shown in a row of the history, from 0."""
        return self._help(self.panel.locator('table.list tbody tr').nth(row).locator('td').nth(2))

    def _received_as(self, row):
        return self.panel.locator('table.payments tbody tr').nth(row).locator('td').last

    def receive_as(self, option, row):
        """Choose how a payment of the dividend history (from 0) was received."""
        self._received_as(row).get_by_role('combobox').select_option(label=option)
        self.settle()

    def why_not_receive_in_cash(self, row):
        """What the page says when a payment recorded as scrip is asked for in cash."""
        cell = self._received_as(row)
        expect(cell.get_by_role('combobox')).to_be_disabled()
        return self._help(cell)

    def expand(self, title):
        """Open a collapsible section, in the sidebar or the main area."""
        self.page.locator('summary').filter(has_text=title).filter(visible=True).click()
        self.settle()

    # --- Screenshots --------------------------------------------------------------

    def let_charts_redraw(self):
        """After the window or the page has changed size."""
        if self.page.locator('.js-plotly-plot, .holdings-map').count():
            self.page.wait_for_timeout(400)

    def capture(self, name):
        """Save a screenshot of the whole page. The page scrolls inside the window, so the window grows to fit it."""
        self.settle()
        height = self.main.evaluate('main => main.offsetTop + main.scrollHeight')
        self.page.set_viewport_size({**VIEWPORT, 'height': max(height, VIEWPORT['height'])})
        self.let_charts_redraw()
        self.page.screenshot(path=self.screenshots / f'{name}.png')
        self.page.set_viewport_size(VIEWPORT)
