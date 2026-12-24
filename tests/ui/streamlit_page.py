"""How to find things in Streamlit's HTML."""
import re

from playwright.sync_api import expect

from tests.ui.app_page import CUT_TEXTS, AppPage, plain_number

GRID_ROW_HEIGHT = 35


class StreamlitPage(AppPage):
    # --- Moving around ---------------------------------------------------------

    def settle(self):
        """Wait until the script has started (it takes a moment to react to an action) and finished."""
        self.page.wait_for_timeout(250)
        expect(self.page.locator('[data-testid="stApp"][data-test-script-state="notRunning"]')).to_be_visible(
            timeout=20_000)

    @property
    def root(self):
        return self.page.get_by_test_id('stApp')

    @property
    def sidebar(self):
        return self.page.get_by_test_id('stSidebar')

    @property
    def main(self):
        return self.page.get_by_test_id('stMain')

    def ticker_url(self, symbol):
        return f'{self.url}/stock'

    # --- Figures and messages --------------------------------------------------

    def _metric(self, label, area=None):
        return (area or self.main).get_by_test_id('stMetric').filter(
            has=self.page.get_by_test_id('stMetricLabel').get_by_text(label, exact=True)).filter(visible=True)

    def metric(self, label):
        return self._metric(label).get_by_test_id('stMetricValue')

    def delta(self, label):
        return self._metric(label).get_by_test_id('stMetricDelta')

    def side_metric(self, label):
        return self._metric(label, self.sidebar).get_by_test_id('stMetricValue')

    def side_delta(self, label):
        return self._metric(label, self.sidebar).get_by_test_id('stMetricDelta')

    def side_metric_help(self, label):
        return self._help(self._metric(label, self.sidebar))

    def _help(self, element):
        element.get_by_test_id('stTooltipIcon').hover()
        tooltip = self.page.get_by_test_id('stTooltipContent')
        expect(tooltip).to_be_visible()
        text = tooltip.inner_text()
        self.page.mouse.move(0, 0)
        expect(tooltip).to_have_count(0)
        return text

    def cut_figures_with_large_amounts(self):
        return self.sidebar.evaluate(CUT_TEXTS, ['[data-testid="stMetricLabel"]', '[data-testid="stMetricValue"]'])

    @property
    def alert(self):
        return self.main.get_by_test_id('stAlert').filter(visible=True)

    @property
    def side_alert(self):
        return self.sidebar.get_by_test_id('stAlert')

    @property
    def command(self):
        return self.sidebar.locator('code').filter(visible=True)

    @property
    def traceback(self):
        return self.page.get_by_test_id('stException')

    # --- Tables ----------------------------------------------------------------

    def _cells(self, row):
        return [cell.inner_text().strip() for cell in row.get_by_test_id('stColumn').all()]

    def list_rows(self, first_header):
        self.settle()
        header = self.main.get_by_test_id('stHorizontalBlock').filter(visible=True).filter(
            has=self.page.get_by_test_id('stColumn').first.get_by_text(first_header, exact=True))
        columns = header.first.get_by_test_id('stColumn').count()
        rows = [self._cells(row) for row in self.main.get_by_test_id('stHorizontalBlock').filter(visible=True).all()]
        return [row for row in rows if len(row) == columns]

    def grid(self, index=0):
        """It is drawn on a canvas, with a hidden copy for screen readers."""
        grid = self.panel.get_by_test_id('stDataFrame').nth(index)
        grid.scroll_into_view_if_needed()
        expect(grid.locator('tbody tr').first).to_be_attached()
        self.settle()
        rows = grid.locator('table').evaluate(
            'table => [...table.rows].map(row => [...row.cells].map(cell => cell.textContent.trim()))')
        return [[plain_number(cell) for cell in row] for row in rows]

    def split_help(self):
        labels = self.panel.get_by_text('Split', exact=True).filter(visible=True).all()
        cells = [label.locator('xpath=ancestor::*[@data-testid="stColumn"]') for label in labels]
        return [self._help(cell) for cell in cells if cell.get_by_test_id('stTooltipIcon').count()]

    # --- Parts of a page -------------------------------------------------------

    @property
    def map_scale(self):
        return self.panel.get_by_test_id('stHtml').filter(visible=True)

    @property
    def glance_panel(self):
        return self.main.locator('.st-key-at_a_glance')

    def glance(self):
        paragraphs = self.glance_panel.locator('[data-testid="stMarkdown"] p').all_inner_texts()
        return dict(text.split('\n', 1) for text in paragraphs if '\n' in text)  # not the note below them

    @property
    def ranking(self):
        return self.main.locator('[class*="st-key-alert_"]')

    def ranking_text(self, row):
        return tuple(row.get_by_test_id('stMarkdown').filter(has_text='timing,').inner_text().split('\n'))

    @property
    def ticker_buttons(self):
        return self.sidebar.locator('[class*="st-key-select_"] button').filter(visible=True)

    def select_ticker(self, symbol):
        key = f'st-key-select_{symbol.replace(".", "-")}'
        self.sidebar.locator(f'.{key} button').filter(visible=True).click()
        self.settle()

    @property
    def remove_buttons(self):
        return self.sidebar.locator('[class*="st-key-remove_observation_"] button, [data-testid="stPopover"] button').filter(
            visible=True)

    @property
    def removal(self):
        return self.page.get_by_test_id('stPopoverBody')

    @property
    def _date(self):
        return self.panel.get_by_test_id('stDateInput')

    def shown_date(self):
        return tuple(re.findall(r'\d+', self._date.inner_text()))

    # --- Acting ----------------------------------------------------------------

    def choose(self, option, control=None):
        area = self.panel
        if control:
            area = area.get_by_test_id('stButtonGroup').filter(has=self.page.get_by_text(control, exact=True))
        area.get_by_text(option, exact=True).filter(visible=True).first.click()
        self.settle()

    def select(self, label, option):
        menu = self.main.get_by_role('combobox', name=re.compile(label)).filter(visible=True)
        self._centre(menu)
        menu.click()
        self.page.get_by_role('option', name=option, exact=True).click()
        self.settle()

    def enter_date(self, day):
        self._date.get_by_role('spinbutton').first.click()
        self.page.keyboard.type(f'{day:%Y%m%d}', delay=30)

    def receive_as(self, option, row):
        grid = self.panel.get_by_test_id('stDataFrame').first
        self._centre(grid)
        box = grid.bounding_box()
        self.page.mouse.dblclick(box['x'] + box['width'] - 60, box['y'] + GRID_ROW_HEIGHT * (row + 1.5))
        self.page.get_by_role('option', name=option, exact=True).click()
        self.settle()

    def why_not_receive_in_cash(self, row):
        self.receive_as('Cash', row)
        return self.alert.inner_text()

    def _centre(self, element):
        """Scroll first: menus close when the page scrolls, and the header covers what is at the top."""
        element.evaluate("element => element.scrollIntoView({block: 'center'})")
        self.page.wait_for_timeout(200)

    def expand(self, title):
        self.page.get_by_test_id('stExpander').locator('summary').filter(has_text=title).filter(visible=True).click()
        self.settle()
