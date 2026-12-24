"""What a customer sees and does in the app, in terms of the page rather than of Streamlit's HTML."""
import re

from playwright.sync_api import expect

VIEWPORT = {'width': 1500, 'height': 1000}
GRID_ROW_HEIGHT = 35

READ_CHART = '''chart => ({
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
})'''


class AppPage:
    def __init__(self, page, url, screenshots):
        self.page = page
        page.set_default_timeout(10_000)
        self.url = url
        self.screenshots = screenshots

    # --- Moving around ---------------------------------------------------------

    def open(self, path='/'):
        self.page.goto(self.url + path)
        self.settle()

    def go_to(self, title):
        self.sidebar.get_by_role('link', name=title).click()
        expect(self.main.get_by_role('heading', level=1)).to_be_visible()
        self.settle()

    def open_tab(self, name):
        self.page.get_by_role('tab', name=name, exact=True).click()
        self.settle()

    def settle(self):
        """Wait until the script has started (it takes a moment to react to an action) and finished."""
        self.page.wait_for_timeout(250)
        expect(self.page.locator('[data-testid="stApp"][data-test-script-state="notRunning"]')).to_be_visible(
            timeout=20_000)

    @property
    def sidebar(self):
        return self.page.get_by_test_id('stSidebar')

    @property
    def main(self):
        return self.page.get_by_test_id('stMain')

    @property
    def panel(self):
        """The open tab."""
        return self.page.get_by_role('tabpanel')

    # --- Reading ---------------------------------------------------------------

    def _metric(self, label, area=None):
        return (area or self.main).get_by_test_id('stMetric').filter(
            has=self.page.get_by_test_id('stMetricLabel').get_by_text(label, exact=True)).filter(visible=True)

    def metric(self, label):
        """The value of a figure in the main area."""
        return self._metric(label).get_by_test_id('stMetricValue')

    def delta(self, label):
        return self._metric(label).get_by_test_id('stMetricDelta')

    def side_metric(self, label):
        """The value of one of the page's main figures, which are in the sidebar."""
        return self._metric(label, self.sidebar).get_by_test_id('stMetricValue')

    def side_delta(self, label):
        return self._metric(label, self.sidebar).get_by_test_id('stMetricDelta')

    @property
    def alert(self):
        """The message boxes in view: errors, warnings, information and successes."""
        return self.main.get_by_test_id('stAlert').filter(visible=True)

    def side_metric_help(self, label):
        self._metric(label, self.sidebar).get_by_test_id('stTooltipIcon').hover()
        tooltip = self.page.get_by_test_id('stTooltipContent')
        expect(tooltip).to_be_visible()
        text = tooltip.inner_text()
        self.page.mouse.move(0, 0)
        expect(tooltip).to_be_hidden()
        return text

    def chart(self, index=0):
        """The data of a chart in the open tab, as the browser drew it."""
        chart = self.panel.locator('.js-plotly-plot').nth(index)
        expect(chart.locator('.main-svg').first).to_be_visible()
        self.settle()
        return chart.evaluate(READ_CHART)

    def traces(self, index=0):
        return {trace['name']: trace for trace in self.chart(index)['traces']}

    def cells(self, row):
        return [cell.inner_text().strip() for cell in row.get_by_test_id('stColumn').all()]

    def list_rows(self, first_header):
        """Every row, header included, of the list whose first column is titled `first_header`."""
        self.settle()
        header = self.main.get_by_test_id('stHorizontalBlock').filter(visible=True).filter(
            has=self.page.get_by_test_id('stColumn').first.get_by_text(first_header, exact=True))
        columns = header.first.get_by_test_id('stColumn').count()
        rows = [self.cells(row) for row in self.main.get_by_test_id('stHorizontalBlock').filter(visible=True).all()]
        return [row for row in rows if len(row) == columns]

    def grid(self, index=0):
        """The rows of a data table in the open tab. It is drawn on a canvas, with a hidden copy for screen readers."""
        grid = self.panel.get_by_test_id('stDataFrame').nth(index)
        grid.scroll_into_view_if_needed()
        expect(grid.locator('tbody tr').first).to_be_attached()
        self.settle()
        return grid.locator('table').evaluate(
            'table => [...table.rows].map(row => [...row.cells].map(cell => cell.textContent.trim()))')

    # --- Acting ----------------------------------------------------------------

    def choose(self, option, control=None):
        """Press a segmented control's or radio button's option in the open tab. `control` is its label, needed when
        others have the same option."""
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

    def record(self, symbol, kind, shares, price=None, day=None):
        """Fill in and send the transaction form."""
        self.panel.get_by_label('Ticker', exact=True).fill(symbol)
        if kind != 'Buy':
            self.select('Type', kind)
        if day is not None:
            self.panel.get_by_test_id('stDateInput').get_by_role('spinbutton').first.click()
            self.page.keyboard.type(f'{day:%Y%m%d}', delay=30)
        if shares is not None:
            self.panel.get_by_label('Shares', exact=True).fill(str(shares))
        if price is not None:
            self.panel.get_by_label('Price per share', exact=True).fill(str(price))
        self.panel.get_by_role('button', name='Record', exact=True).click()
        self.settle()

    def choose_in_last_column(self, row, option):
        """Choose an option in the last cell of a row (from 0) of the open tab's first data table."""
        grid = self.panel.get_by_test_id('stDataFrame').first
        self._centre(grid)
        box = grid.bounding_box()
        self.page.mouse.dblclick(box['x'] + box['width'] - 60, box['y'] + GRID_ROW_HEIGHT * (row + 1.5))
        self.page.get_by_role('option', name=option, exact=True).click()
        self.settle()

    def _centre(self, element):
        """Scroll first: menus close when the page scrolls, and the header covers what is at the top."""
        element.evaluate("element => element.scrollIntoView({block: 'center'})")
        self.page.wait_for_timeout(200)

    def expand(self, title):
        """Open a collapsible section, in the sidebar or the main area."""
        self.page.get_by_test_id('stExpander').locator('summary').filter(has_text=title).filter(visible=True).click()
        self.settle()

    # --- Screenshots -----------------------------------------------------------

    def capture(self, name):
        """Save a screenshot of the whole page. The page scrolls inside the window, so the window grows to fit it."""
        self.settle()
        height = self.main.evaluate('main => main.scrollHeight')
        self.page.set_viewport_size({**VIEWPORT, 'height': max(height, VIEWPORT['height'])})
        self.page.wait_for_timeout(400)  # charts redraw
        self.page.screenshot(path=self.screenshots / f'{name}.png')
        self.page.set_viewport_size(VIEWPORT)
