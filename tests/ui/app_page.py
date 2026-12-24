"""What a customer sees and does in the app, whatever draws it. Each UI has a subclass that finds things in its HTML."""
import re
from abc import ABC, abstractmethod

from playwright.sync_api import expect

VIEWPORT = {'width': 1500, 'height': 1000}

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

# The texts inside the figures that are wider than their box.
CUT_TEXTS = '''(sidebar, [labels, values]) => {
    const amounts = document.createTreeWalker(sidebar, NodeFilter.SHOW_TEXT, node =>
        node.parentElement.closest(values) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_SKIP);
    while (amounts.nextNode()) amounts.currentNode.textContent = '+1,234,567.89 EUR';  // larger than the scenario's
    return [labels, values].flatMap(part => [...sidebar.querySelectorAll(`${part}, ${part} *`)])
        .filter(e => getComputedStyle(e).overflow === 'hidden' && !e.closest('svg') && e.scrollWidth > e.clientWidth)
        .map(e => e.innerText);
}'''


def plain_number(text):
    """A cell with a number, without the format each UI gives it: '1.0000' and '1' are the same."""
    return f'{float(text.replace(",", "")):.8g}' if re.fullmatch(r'-?[\d,]+(\.\d+)?', text) else text


class AppPage(ABC):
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
        self.go_to_link(title)
        expect(self.main.get_by_role('heading', level=1)).to_be_visible()
        self.settle()

    def go_to_link(self, title):
        self.sidebar.get_by_role('link', name=title).click()

    def open_tab(self, name):
        self.page.get_by_role('tab', name=name, exact=True).click()
        self.settle()

    @abstractmethod
    def settle(self):
        """Wait until the page has reacted to an action and has nothing left to load."""

    @property
    @abstractmethod
    def root(self):
        """The element with the background of the page."""

    @property
    @abstractmethod
    def sidebar(self): ...

    @property
    @abstractmethod
    def main(self): ...

    @property
    def panel(self):
        """The open tab."""
        return self.page.get_by_role('tabpanel')

    @abstractmethod
    def ticker_url(self, symbol):
        """The address of the page after opening a ticker."""

    # --- Figures and messages --------------------------------------------------

    @abstractmethod
    def metric(self, label):
        """The value of a figure in the main area."""

    @abstractmethod
    def delta(self, label): ...

    @abstractmethod
    def side_metric(self, label):
        """The value of one of the page's main figures, which are in the sidebar."""

    @abstractmethod
    def side_delta(self, label): ...

    @abstractmethod
    def side_metric_help(self, label): ...

    @abstractmethod
    def cut_figures_with_large_amounts(self):
        """The texts of the sidebar's figures that would be cut if the amounts were large. It changes the page."""

    @property
    @abstractmethod
    def alert(self):
        """The message boxes in view in the main area: errors, warnings, information and successes."""

    @property
    @abstractmethod
    def side_alert(self): ...

    @property
    @abstractmethod
    def command(self):
        """The commands quoted in the sidebar."""

    @property
    @abstractmethod
    def traceback(self): ...

    # --- Charts and tables -----------------------------------------------------

    def chart(self, index=0):
        """The data of a chart in the open tab, as the browser drew it."""
        chart = self.panel.locator('.js-plotly-plot').nth(index)
        expect(chart.locator('.main-svg').first).to_be_visible()
        self.settle()
        return chart.evaluate(READ_CHART)

    def traces(self, index=0):
        return {trace['name']: trace for trace in self.chart(index)['traces']}

    @abstractmethod
    def list_rows(self, first_header):
        """Every row, header included, of the list whose first column is titled `first_header`."""

    @abstractmethod
    def grid(self, index=0):
        """The rows of a data table in the open tab, with its numbers as plain_number."""

    @abstractmethod
    def split_help(self):
        """The help texts of the splits in the transaction history."""

    # --- Parts of a page -------------------------------------------------------

    @property
    @abstractmethod
    def map_scale(self): ...

    @property
    @abstractmethod
    def glance_panel(self): ...

    @abstractmethod
    def glance(self):
        """{label: value} of the At a glance panel."""

    @property
    @abstractmethod
    def ranking(self):
        """The tickers of the alerts ranking, in order."""

    @abstractmethod
    def ranking_text(self, row):
        """(verdict, how many criteria are met) of a ticker of the ranking."""

    @property
    @abstractmethod
    def ticker_buttons(self):
        """The tickers of the open lists of the sidebar."""

    @abstractmethod
    def select_ticker(self, symbol): ...

    @property
    @abstractmethod
    def remove_buttons(self): ...

    @property
    @abstractmethod
    def removal(self):
        """What asks for confirmation before removing a ticker."""

    @abstractmethod
    def shown_date(self):
        """The date in the transaction form, as year, month and day."""

    # --- Acting ----------------------------------------------------------------

    @abstractmethod
    def choose(self, option, control=None):
        """Press a segmented control's or radio button's option in the open tab. `control` is its label, needed when
        others have the same option."""

    @abstractmethod
    def select(self, label, option):
        """Choose an option of a menu."""

    @abstractmethod
    def enter_date(self, day):
        """Fill in the date of the transaction form."""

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

    @abstractmethod
    def receive_as(self, option, row):
        """Choose how a payment of the dividend history (from 0) was received."""

    @abstractmethod
    def why_not_receive_in_cash(self, row):
        """What the page says when a payment recorded as scrip is asked for in cash."""

    @abstractmethod
    def expand(self, title):
        """Open a collapsible section, in the sidebar or the main area."""

    # --- Screenshots -----------------------------------------------------------

    def capture(self, name):
        """Save a screenshot of the whole page. The page scrolls inside the window, so the window grows to fit it."""
        self.settle()
        height = self.main.evaluate('main => main.scrollHeight')
        self.page.set_viewport_size({**VIEWPORT, 'height': max(height, VIEWPORT['height'])})
        self.page.wait_for_timeout(400)  # charts redraw
        self.page.screenshot(path=self.screenshots / f'{name}.png')
        self.page.set_viewport_size(VIEWPORT)
