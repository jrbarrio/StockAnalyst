"""The portfolio as an Excel file: an overview to look at, and the data as tables to work with.

Names come from Yahoo: text is always written with write_string, so that one such as `=1+1` isn't a formula."""

import io
from dataclasses import dataclass
from datetime import UTC, datetime, time

import xlsxwriter

from stockanalyst.adapters.files.excel_reader import EX_DATE
from stockanalyst.adapters.files.excel_tables import DIVIDENDS, TRANSACTIONS
from stockanalyst.domain.file_reading import AMOUNT, CURRENCY, DATE, NAME, PRICE, RECEIVED_AS, SHARES, TICKER, TYPE
from stockanalyst.domain.portfolio_file import CHOICE_TYPES, RECEIVED, RowType, type_of

HOLDINGS, VALUE_HISTORY = 'Holdings', 'Value history'

INK, PALE, BRIGHT, GOLD, WHITE = '#23263B', '#AEB2CC', '#EEEEF7', '#F0C46A', '#FFFFFF'
GRAY, GRID, AXIS = '#666A85', '#DCDDE6', '#CFD1DE'
UP, DOWN = '#14735A', '#B23A28'
BARS, VALUE_LINE, INVESTED_LINE = '#6FD6B8', '#3A62C4', '#9A6A00'

DAY, MONEY, PRICE_PAID = 'dd mmm yyyy', '#,##0.00', '#,##0.00######'
PART, CHANGE = '0.0%', '+0.0%;-0.0%;0.0%'
MOST_BARS = 12
ROWS_TO_ADD = 1_000  # below the last one, that also have the list of types


class ExcelWriter:
    shows_value = True

    def write(self, portfolio):
        content = io.BytesIO()
        with xlsxwriter.Workbook(content, {'in_memory': True}) as book:
            book.set_properties({'created': datetime.combine(portfolio.exported_on, time(), UTC)})
            Report(book, portfolio).write()
        return content.getvalue()


class Report:
    def __init__(self, book, portfolio):
        self.book = book
        self.portfolio = portfolio
        self.history = portfolio.history
        self.base = portfolio.history.base_currency
        self.formats = {}

    def write(self):
        overview = self.book.add_worksheet('Overview')
        self.write_holdings()
        self.write_transactions()
        self.write_dividends()
        months = self.write_value_history()
        self.write_overview(overview, months)

    def format(self, **properties):
        """XlsxWriter needs a single object for the cells that look the same."""
        key = tuple(sorted(properties.items()))
        if key not in self.formats:
            self.formats[key] = self.book.add_format({'font_color': INK, **properties})
        return self.formats[key]

    # --- Overview ------------------------------------------------------------------

    def write_overview(self, sheet, months):
        sheet.hide_gridlines(2)
        sheet.set_landscape()
        sheet.set_paper(9)  # A4
        sheet.fit_to_pages(1, 1)
        sheet.set_column('A:A', 2)
        sheet.set_column('B:J', 15)
        sheet.set_column('K:K', 2)
        for row, height in ((1, 22), (2, 32), (3, 22)):
            sheet.set_row(row, height)
        history, first_day = self.history, self.portfolio.transactions[0].trade_date
        day = history.as_of or self.portfolio.exported_on
        gain = '+#,##0.00;-#,##0.00;0.00'
        last_year = f'{history.dividends_last_year:,.2f} in 12 months'
        self.write_figure(
            sheet,
            'B:D',
            f'My portfolio on {written(day)}',
            history.current_value,
            f'{MONEY}" {self.base}"',
            '',
            GOLD,
            22,
        )
        self.write_figure(sheet, 'E:F', 'Total gain', history.total_gain, gain, history.total_return)
        self.write_figure(sheet, 'G:H', 'Net invested', history.net_invested, MONEY, f'since {written(first_day)}')
        self.write_figure(sheet, 'I:J', 'Dividends collected', history.total_dividends, MONEY, last_year)
        if history.holdings:
            sheet.insert_chart('B6', self.holdings_chart())
        sheet.insert_chart('F6', self.value_chart(months))
        sheet.activate()

    def write_figure(self, sheet, columns, label, value, number_format, note, color=BRIGHT, size=15):
        first, last = columns.split(':')
        banner = {'bg_color': INK, 'indent': 1, 'valign': 'vcenter', 'align': 'left'}
        small = self.format(**banner | {'font_color': PALE, 'font_size': 10, 'num_format': '+0.0%;-0.0%;0.0%'})
        large = self.format(
            **banner | {'font_color': color, 'font_size': size, 'bold': True, 'num_format': number_format}
        )
        for row, content, style in ((2, label, small), (3, value, large), (4, note, small)):
            sheet.merge_range(f'{first}{row}:{last}{row}', '', style)
            put(sheet, row - 1, ord(first) - ord('A'), content, style)

    def holdings_chart(self):
        shown = min(len(self.history.holdings), MOST_BARS)
        chart = self.book.add_chart({'type': 'bar'})
        chart.add_series(
            {
                'name': f'Value ({self.base})',
                'categories': [HOLDINGS, 1, 0, shown, 0],
                'values': [HOLDINGS, 1, 7, shown, 7],
                'fill': {'color': BARS},
                'gap': 45,
                'data_labels': {'value': True, 'num_format': '#,##0', 'font': font()},
            }
        )
        largest = '' if shown == len(self.history.holdings) else f' (the {shown} largest)'
        chart.set_title(title(f'Holdings by value, in {self.base}{largest}'))
        chart.set_y_axis(
            {'reverse': True, 'major_tick_mark': 'none', 'num_font': font(bold=True), 'line': {'color': AXIS}}
        )
        chart.set_x_axis({'visible': False, 'min': 0, 'major_gridlines': {'visible': False}})
        chart.set_legend({'none': True})
        return finished(chart, 432)

    def value_chart(self, months):
        chart = self.book.add_chart({'type': 'line'})
        lines = (
            ('Value', 1, {'color': VALUE_LINE, 'width': 2}),
            ('Net invested', 2, {'color': INVESTED_LINE, 'width': 1.75, 'dash_type': 'dash'}),
        )
        for name, column, line in lines:
            chart.add_series(
                {
                    'name': name,
                    'categories': [VALUE_HISTORY, 1, 0, months, 0],
                    'values': [VALUE_HISTORY, 1, column, months, column],
                    'line': line,
                }
            )
        chart.set_title(title(f'Value over time, in {self.base}'))
        yearly = {'num_format': 'yyyy', 'major_unit': 1, 'major_unit_type': 'years'}
        dates = yearly if months > 12 else {'num_format': 'mmm yyyy'}
        chart.set_x_axis({'date_axis': True, **dates, 'num_font': font(GRAY), 'line': {'color': AXIS}})
        chart.set_y_axis(
            {
                'num_format': '#,##0',
                'num_font': font(GRAY),
                'line': {'none': True},
                'major_gridlines': {'visible': True, 'line': {'color': GRID}},
            }
        )
        chart.set_legend({'position': 'bottom', 'font': font(GRAY)})
        return finished(chart, 480)

    # --- Tables --------------------------------------------------------------------

    def write_holdings(self):
        base, history = self.base, self.history
        columns = [
            (TICKER, 11, {'bold': True}),
            (NAME, 32, {}),
            (SHARES, 10, {'align': 'right'}),
            ('Avg cost', 11, {'num_format': MONEY}),
            (PRICE, 11, {'num_format': MONEY}),
            (CURRENCY, 11, {'indent': 1}),
            (f'Cost ({base})', 13, {'num_format': MONEY}),
            (f'Value ({base})', 13, {'num_format': MONEY}),
            ('Weight', 9, {'num_format': PART}),
            (f'Dividends ({base})', 15, {'num_format': MONEY}),
            ('Price gain', 11, {'num_format': CHANGE}),
        ]
        rows = [
            [
                held.symbol,
                self.portfolio.stocks[held.symbol].name,
                held.shares,
                held.position.avg_cost,
                held.price,
                self.portfolio.stocks[held.symbol].currency,
                held.base_cost,
                held.base_value,
                history.weight(held),
                held.dividends,
                held.unrealized_return,
            ]
            for held in history.holdings
        ]
        sheet = self.write_table(HOLDINGS, 'Holdings', columns, rows)
        for criteria, color in (('<', DOWN), ('>', UP)):
            style = self.book.add_format({'font_color': color})
            sheet.conditional_format(
                1, 10, max(len(rows), 1), 10, {'type': 'cell', 'criteria': criteria, 'value': 0, 'format': style}
            )
        total = {'bold': True, 'top': 1, 'num_format': MONEY}
        totals = ['Total', *[None] * 5, *(sum(row[column] or 0 for row in rows) for column in (6, 7)), None]
        for column, value in enumerate([*totals, sum(row[9] for row in rows), None]):
            put(sheet, max(len(rows), 1) + 1, column, value, self.format(**total))

    def write_transactions(self):
        columns = [
            (DATE, 13, {'num_format': DAY, 'align': 'left'}),
            (TICKER, 11, {'bold': True}),
            (NAME, 32, {}),
            (TYPE, 16, {}),
            (SHARES, 10, {}),
            (PRICE, 13, {'num_format': PRICE_PAID}),
            (CURRENCY, 11, {'indent': 1}),
            (AMOUNT, 14, {'num_format': MONEY}),
        ]
        stocks = self.portfolio.stocks
        rows = [
            [
                t.trade_date,
                t.symbol,
                stocks[t.symbol].name,
                type_of(t).value,
                t.shares,
                t.price,
                stocks[t.symbol].currency,
                Formula(f'={TRANSACTIONS}[[#This Row],[{SHARES}]]*{TRANSACTIONS}[[#This Row],[{PRICE}]]', t.amount),
            ]
            for t in self.portfolio.transactions
        ]
        sheet = self.write_table(TRANSACTIONS, TRANSACTIONS, columns, rows)
        choose(sheet, 3, len(rows), [type_.value for type_ in RowType if type_ not in CHOICE_TYPES.values()])

    def write_dividends(self):
        columns = [
            (EX_DATE, 17, {'num_format': DAY, 'align': 'left'}),
            (TICKER, 11, {'bold': True}),
            (NAME, 34, {}),
            (RECEIVED_AS, 14, {}),
        ]
        rows = [
            [d.ex_date, d.symbol, self.portfolio.stocks[d.symbol].name, RECEIVED[d.kind]]
            for d in self.portfolio.dividends
        ]
        choose(self.write_table(DIVIDENDS, DIVIDENDS, columns, rows), 3, len(rows), list(RECEIVED.values()))

    def write_value_history(self):
        """Returns how many months it has."""
        columns = [
            (DATE, 13, {'num_format': DAY, 'align': 'left'}),
            (f'Value ({self.base})', 15, {'num_format': MONEY}),
            (f'Net invested ({self.base})', 18, {'num_format': MONEY}),
        ]
        rows = [[day.date(), value, invested] for day, value, invested in self.history.month_ends()]
        self.write_table(VALUE_HISTORY, 'ValueHistory', columns, rows)
        return max(len(rows), 1)

    def write_table(self, name, table_name, columns, rows):
        sheet = self.book.add_worksheet(name)
        sheet.hide_gridlines(2)
        sheet.set_landscape()
        sheet.set_paper(9)
        sheet.fit_to_pages(1, 0)
        sheet.repeat_rows(0)
        sheet.freeze_panes(1, 0)
        styles = [self.format(**look) for _, _, look in columns]
        headers = []
        for column, (header, width, look) in enumerate(columns):
            sheet.set_column(column, column, width)
            is_number = 'num_format' in look and look['num_format'] != DAY or header == SHARES
            align = 'right' if is_number else 'left'
            heading = self.format(bold=True, font_color=WHITE, bg_color=INK, align=align)
            headers.append({'header': header, 'header_format': heading, 'format': styles[column]})
        options = {'name': table_name, 'columns': headers, 'style': 'Table Style Light 1'}
        sheet.add_table(0, 0, max(len(rows), 1), len(columns) - 1, options)  # a table has at least a row
        for row, values in enumerate(rows, start=1):
            for column, value in enumerate(values):
                put(sheet, row, column, value, styles[column])
        return sheet


@dataclass(frozen=True)
class Formula:
    text: str
    value: float  # what it gives, for the programs that don't calculate


def put(sheet, row, column, value, style):
    if value is None:
        sheet.write_blank(row, column, None, style)
    elif isinstance(value, Formula):
        sheet.write_formula(row, column, value.text, style, value.value)
    elif isinstance(value, str):
        sheet.write_string(row, column, value, style)
    elif isinstance(value, (int, float)):
        sheet.write_number(row, column, value, style)
    else:
        sheet.write_datetime(row, column, value, style)


def choose(sheet, column, rows, options):
    """A list to choose the value of a column from, also in the rows that are added."""
    rule = {'validate': 'list', 'source': options, 'error_message': 'Choose one of the list.'}
    sheet.data_validation(1, column, rows + ROWS_TO_ADD, column, rule)


def written(day):
    return f'{day:%d %b %Y}'


def font(color=INK, **changes):
    return {'color': color, 'size': 10, **changes}


def title(text):
    return {'name': text, 'name_font': {'color': INK, 'size': 13, 'bold': True}, 'overlay': False}


def finished(chart, width):
    chart.set_size({'width': width, 'height': 380})
    chart.set_chartarea({'border': {'none': True}})
    return chart
