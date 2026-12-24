"""How to find things in the React client's HTML."""
import re

from playwright.sync_api import expect

from tests.ui.app_page import CUT_TEXTS, AppPage, plain_number

# The text of each cell, or the option chosen in it.
READ_TABLE = '''table => [...table.rows].map(row => [...row.cells].map(
    cell => (cell.querySelector('select')?.selectedOptions[0].text ?? cell.innerText).trim()))'''


class ReactPage(AppPage):
    # --- Moving around ---------------------------------------------------------

    def settle(self):
        self.page.wait_for_timeout(50)  # React takes a moment to ask for what an action needs
        expect(self.page.locator('#page[aria-busy="false"]')).to_be_visible(timeout=20_000)

    @property
    def root(self):
        return self.page.locator('body')

    @property
    def sidebar(self):
        return self.page.locator('aside')

    @property
    def main(self):
        return self.page.get_by_role('main')

    def ticker_url(self, symbol):
        return f'{self.url}/stock?symbol={symbol}'

    # --- Figures and messages --------------------------------------------------

    def _metric(self, label, area=None):
        return (area or self.main).locator('.metric').filter(
            has=self.page.locator('.metric-label').get_by_text(label, exact=True)).filter(visible=True)

    def metric(self, label):
        return self._metric(label).locator('.metric-value')

    def delta(self, label):
        return self._metric(label).locator('.metric-delta')

    def side_metric(self, label):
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
        return self.sidebar.evaluate(CUT_TEXTS, ['.metric-label', '.metric-value'])

    @property
    def alert(self):
        return self.main.locator('.message').filter(visible=True)

    @property
    def side_alert(self):
        return self.sidebar.locator('.message')

    @property
    def command(self):
        return self.sidebar.locator('code').filter(visible=True)

    @property
    def traceback(self):
        return self.page.get_by_text('Something went wrong')

    # --- Tables ----------------------------------------------------------------

    def list_rows(self, first_header):
        self.settle()
        table = self.main.get_by_role('table').filter(visible=True).filter(
            has=self.page.locator('th:first-child', has_text=re.compile(f'^{re.escape(first_header)}$')))
        return table.first.evaluate(READ_TABLE)

    def grid(self, index=0):
        self.settle()
        rows = self.panel.locator('table.grid').nth(index).evaluate(READ_TABLE)
        return [[plain_number(cell) for cell in row] for row in rows]

    def split_help(self):
        cells = self.panel.get_by_role('cell').filter(has_text=re.compile(r'^Split$'))
        return [self._help(cell) for cell in cells.all()]

    # --- Parts of a page -------------------------------------------------------

    @property
    def map_scale(self):
        return self.panel.locator('.map-scale')

    @property
    def glance_panel(self):
        return self.main.locator('.glance')

    def glance(self):
        names, values = (self.glance_panel.locator(tag).all_inner_texts() for tag in ('dt', 'dd'))
        return dict(zip(names, values, strict=True))

    @property
    def ranking(self):
        return self.main.locator('.alert-row')

    def ranking_text(self, row):
        return row.locator('.verdict').inner_text(), row.locator('.counts').inner_text()

    @property
    def ticker_buttons(self):
        return self.sidebar.locator('.ticker-button').filter(visible=True)

    def select_ticker(self, symbol):
        self.sidebar.locator(f'.ticker-button[data-symbol="{symbol}"]').filter(visible=True).click()
        self.settle()

    @property
    def remove_buttons(self):
        return self.sidebar.locator('.remove-button').filter(visible=True)

    @property
    def removal(self):
        return self.page.get_by_role('alertdialog')

    @property
    def _date(self):
        return self.panel.get_by_label('Date', exact=True)

    def shown_date(self):
        return tuple(self._date.input_value().split('-'))

    # --- Acting ----------------------------------------------------------------

    def choose(self, option, control=None):
        area = self.panel.get_by_role('radiogroup', name=control, exact=True) if control else self.panel
        area.locator('label').get_by_text(option, exact=True).filter(visible=True).first.click()
        self.settle()

    def select(self, label, option):
        self.main.get_by_role('combobox', name=re.compile(label)).filter(visible=True).select_option(label=option)
        self.settle()

    def enter_date(self, day):
        self._date.fill(f'{day}')

    def _received_as(self, row):
        return self.panel.locator('table.payments tbody tr').nth(row).locator('td').last

    def receive_as(self, option, row):
        self._received_as(row).get_by_role('combobox').select_option(label=option)
        self.settle()

    def why_not_receive_in_cash(self, row):
        cell = self._received_as(row)
        expect(cell.get_by_role('combobox')).to_be_disabled()
        return self._help(cell)

    def expand(self, title):
        self.page.locator('summary').filter(has_text=title).filter(visible=True).click()
        self.settle()
