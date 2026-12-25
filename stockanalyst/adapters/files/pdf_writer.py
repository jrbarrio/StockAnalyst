"""The portfolio as a report to read: a page with the map of the holdings and the value over time, and then the tables.

Lengths are in millimetres, on landscape A4 pages."""

import math
import unicodedata
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from itertools import batched, zip_longest
from pathlib import Path

from fontTools.ttLib import TTFont
from fpdf import FPDF

from stockanalyst.domain.portfolio import chart_dates
from stockanalyst.domain.portfolio_file import RECEIVED, type_of
from stockanalyst.domain.treemap import treemap

FONTS = Path(__file__).with_name('fonts')
FONT = 'RedHatText'
WIDTH, HEIGHT, MARGIN = 297, 210, 14
RIGHT, BOTTOM = WIDTH - MARGIN, HEIGHT - 18

INK, MUTED, WHITE = '#23263B', '#666A85', '#FFFFFF'
BANNER_TEXT, GOLD, BADGE = '#AEB2CC', '#F0C46A', '#3A3F5C'
UP, DOWN = '#14735A', '#B23A28'
STRIPE, GRID = '#F3F4F9', '#D9DAE4'
VALUE_LINE, VALUE_AREA, INVESTED_LINE = '#3A62C4', '#E1EAFD', '#9A6A00'
MAP_FALL, MAP_ZERO, MAP_RISE = '#F0A498', '#E5E6EE', '#6FD6B8'
MAP_LIMIT = 0.6  # the gain at which the colours are at their strongest, as on the page (VAL-11)

ROW = 6.4  # height of the rows of the tables
TITLE = 13  # height of the title of a table with those of its columns
SPLIT = 180  # where the dividends begin, beside the transactions
NOTHING = '–'
LETTERS = set(TTFont(FONTS / f'{FONT}-Regular.ttf').getBestCmap() or ())


class PdfWriter:
    shows_value = True

    def write(self, portfolio):
        report = Report(portfolio)
        report.write_summary()
        report.write_tables()
        return bytes(report.output())


@dataclass(frozen=True)
class Column:
    title: str
    width: float
    align: str = 'L'
    bold: bool = False


class Report(FPDF):
    def __init__(self, portfolio):
        super().__init__(orientation='landscape', format='A4')
        self.portfolio = portfolio
        self.history = portfolio.history
        self.base = portfolio.history.base_currency
        self.exported = f'{portfolio.exported_on:%d %b %Y}'
        for style, name in (('', 'Regular'), ('B', 'Bold')):
            self.add_font(FONT, style, FONTS / f'{FONT}-{name}.ttf')
        self.set_auto_page_break(False)
        self.c_margin = 0
        self.set_title(f'StockAnalyst portfolio, {self.exported}')
        self.set_creator('StockAnalyst')
        self.set_lang('en')
        self.set_creation_date(datetime.combine(portfolio.exported_on, time(), UTC))

    def footer(self):
        self.put(f'StockAnalyst portfolio · exported {self.exported}', MARGIN, HEIGHT - 9, 7, MUTED)
        self.set_text_color(MUTED)
        self.set_xy(RIGHT - 40, HEIGHT - 11.6)
        self.cell(40, 4, f'Page {self.page_no()} of {{nb}}', align='R')  # only a cell can have the number of pages

    # --- Text ----------------------------------------------------------------------

    def put(self, text, x, y, size, color=INK, bold=False, align='L', width=None):
        """Write a line with its baseline at `y`, cut to `width`. With align='R', it ends at `x`."""
        self.set_font(FONT, 'B' if bold else '', size)
        text = self.cut(self.readable(text), width)
        self.set_text_color(color)
        self.text(x - self.get_string_width(text) if align == 'R' else x, y, text)

    def width_of(self, text, size, bold=False):
        self.set_font(FONT, 'B' if bold else '', size)
        return self.get_string_width(self.readable(text))

    def cut(self, text, width):
        if width is None or self.get_string_width(text) <= width:
            return text
        while text and self.get_string_width(f'{text}…') > width:
            text = text[:-1]
        return f'{text.rstrip()}…'

    def readable(self, text):
        """fpdf2 leaves out the letters that the font lacks: here they lose their accent or stroke, or become `?`."""
        return ''.join(c if ord(c) in LETTERS else self.plain(c) for c in text)

    def plain(self, letter):
        name = unicodedata.name(letter, '').partition(' WITH ')[0]
        try:
            base = unicodedata.lookup(name)
        except KeyError:
            return '?'
        return base if ord(base) in LETTERS else '?'

    # --- Summary -------------------------------------------------------------------

    def write_summary(self):
        self.add_page()
        self.write_banner()
        top, height = 57, 122
        self.put('Holdings', MARGIN, top - 10, 11, bold=True)
        note = 'Size: value. Colour: price gain since purchase, without dividends.'
        self.put(note, MARGIN, top - 5, 7, MUTED)
        self.draw_map(MARGIN, top - 2, 127, height)
        left = 160
        self.put('Value over time', left, top - 10, 11, bold=True)
        self.draw_value(left, top - 2, RIGHT - left, height)

    def write_banner(self):
        history = self.history
        first_day = self.portfolio.transactions[0].trade_date
        self.set_fill_color(INK)
        self.rect(MARGIN, 12, RIGHT - MARGIN, 23, style='F', round_corners=True, corner_radius=2)
        self.draw_badge(MARGIN + 5, 17)
        self.put(f'My portfolio on {history.as_of or self.portfolio.exported_on:%d %b %Y}', 29, 20.5, 8, BANNER_TEXT)
        value = f'{history.current_value:,.2f} {self.base}'
        size = min(19, 19 * 105 / self.width_of(value, 19, bold=True))  # a very large one is written smaller
        self.put(value, 29, 29, size, GOLD, bold=True)
        figures = [
            ('Total gain', f'{history.total_gain:+,.2f}', change(history.total_return)),
            ('Net invested', f'{history.net_invested:,.2f}', f'since {first_day:%d %b %Y}'),
            (
                'Dividends collected',
                f'{history.total_dividends:,.2f}',
                f'{history.dividends_last_year:,.2f} in 12 months',
            ),
            ('Dividend yield', part(history.dividend_yield, 2), 'on the current value'),
        ]
        for number_, (label, figure, note) in enumerate(figures):
            x = 142 + 36 * number_
            self.put(label, x, 19, 7, BANNER_TEXT, width=34)
            self.put(figure, x, 25, min(11, 11 * 34 / self.width_of(figure, 11, bold=True)), WHITE, bold=True)
            self.put(note, x, 30.5, 7, BANNER_TEXT, width=34)

    def draw_badge(self, x, y):
        """The icon of the app (frontend/src/icon.svg), 7 mm wide."""
        self.set_fill_color(BADGE)
        self.rect(x, y, 7, 7, style='F', round_corners=True, corner_radius=1.4)
        self.set_draw_color(GOLD)
        self.set_line_width(0.6)
        self.polyline([(x + a * 7 / 24, y + b * 7 / 24) for a, b in ((4, 17), (9, 12), (13, 15), (20, 7))])

    def draw_map(self, left, top, width, height):
        gap = 0.7
        held = [h for h in self.history.holdings if h.base_value]
        if not held:
            self.put('There are no holdings now.', left, top + 6, 8, MUTED)
            return
        for holding, place in zip(held, treemap([h.base_value for h in held], width + gap, height + gap), strict=True):
            tile = place.width - gap, place.height - gap
            if min(tile) <= 0.1:
                continue
            self.set_fill_color(map_color(holding.unrealized_return))
            x, y = left + place.x, top + place.y
            self.rect(x, y, *tile, style='F', round_corners=min(tile) > 4, corner_radius=0.8)
            self.write_tile(holding, x, y, *tile)

    def write_tile(self, holding, x, y, width, height):
        """Only the lines that fit whole: without its ticker, the figures of a tile mean nothing."""
        value = f'{holding.base_value:,.0f} {self.base} · {part(self.history.weight(holding))}'
        lines = [
            (holding.symbol, 8, True, 4.5),
            (change(holding.unrealized_return), 11, True, 10),
            (value, 7, False, 15),
        ]
        for text, size, bold, baseline in lines:
            if baseline + 1 > height or self.width_of(text, size, bold) > width - 3:
                return
            self.put(text, x + 2, y + baseline, size, bold=bold)

    def draw_value(self, left, top, width, height):
        days = chart_dates(self.history.values.index, 'max')
        if len(days) < 2:
            self.put('There are not enough days to draw it yet.', left, top - 3, 7, MUTED)
            return
        value, invested = self.history.total[days].tolist(), self.history.invested_over_time[days].tolist()
        ticks = axis_ticks(min(0, *value, *invested), max(*value, *invested))
        labels = 12  # millimetres
        first, last = days[0], days[-1]

        def across(day):
            return left + labels + (width - labels) * ((day - first) / (last - first))

        def down(amount):
            return top + 3 + (height - 9) * (1 - (amount - ticks[0]) / (ticks[-1] - ticks[0]))

        def line(amounts):
            return [(across(day), down(amount)) for day, amount in zip(days, amounts, strict=True)]

        self.set_fill_color(VALUE_AREA)
        self.polygon([(across(first), down(0)), *line(value), (across(last), down(0))], style='F')
        self.set_line_width(0.15)
        self.set_draw_color(GRID)
        for tick in ticks:
            self.line(left + labels, down(tick), left + width, down(tick))
            self.put(short(tick), left + labels - 2, down(tick) + 1, 8, MUTED, align='R')
        for day, label in day_labels(first.date(), last.date()):
            x = across(type(first)(day)) - self.width_of(label, 8) / 2
            self.put(label, min(x, left + width - self.width_of(label, 8)), top + height - 1, 8, MUTED)
        self.set_line_width(0.45)
        self.draw_line(line(invested), INVESTED_LINE, dashed=True)
        self.draw_line(line(value), VALUE_LINE)
        self.write_legend(left, top - 3)

    def draw_line(self, points, color, dashed=False):
        self.set_draw_color(color)
        self.set_dash_pattern(*((1.2, 0.8) if dashed else ()))
        self.polyline(points)
        self.set_dash_pattern()

    def write_legend(self, x, y):
        self.draw_line([(x, y - 0.9), (x + 4, y - 0.9)], VALUE_LINE)
        self.put('Value', x + 5.5, y, 7, MUTED)
        self.draw_line([(x + 16, y - 0.9), (x + 20, y - 0.9)], INVESTED_LINE, dashed=True)
        self.put(f'Net invested, in {self.base}', x + 21.5, y, 7, MUTED)

    # --- Tables --------------------------------------------------------------------

    def write_tables(self):
        self.add_page()
        y = self.write_holdings(MARGIN + 6)
        rows, dividends = self.transaction_rows(), self.dividend_rows()
        if y + TITLE + 3 * ROW > BOTTOM:
            self.add_page()
            y = MARGIN + 6
        notes = self.notes()
        space = 6 + 4 * len(notes)  # for the notes, below the last dividends
        dividend_pages = in_pages(dividends, y, space)
        for page, (left, right) in enumerate(zip_longest(in_pages(rows, y), dividend_pages, fillvalue=[])):
            if page:
                self.add_page()
                y = MARGIN + 6
            if left:
                self.write_table('Transactions', TRANSACTION_COLUMNS, left, MARGIN, y)
            below = self.write_table('Dividends marked by hand', DIVIDEND_COLUMNS, right, SPLIT, y) if right else y
            if page == len(dividend_pages) - 1:
                for line, note in enumerate(notes):
                    self.put(note, SPLIT, below + 4 * line, 7, MUTED)

    def write_holdings(self, y):
        base = self.base
        columns = [
            Column('Ticker', 24, bold=True),
            Column('Name', 58),
            Column('Shares', 20, 'R'),
            Column('Avg cost', 21, 'R'),
            Column('Price', 21, 'R'),
            Column('Currency', 18, 'R'),
            Column(f'Cost ({base})', 24, 'R'),
            Column(f'Value ({base})', 24, 'R'),
            Column('Weight', 15, 'R'),
            Column(f'Dividends ({base})', 26, 'R'),
            Column('Price gain', 18, 'R'),
        ]
        rows = [
            [
                held.symbol,
                self.portfolio.stocks[held.symbol].name,
                shares(held.shares),
                number(held.position.avg_cost),
                number(held.price),
                self.portfolio.stocks[held.symbol].currency,
                number(held.base_cost),
                number(held.base_value),
                part(self.history.weight(held)),
                number(held.dividends),
                change(held.unrealized_return),
            ]
            for held in self.history.holdings
        ]
        for page, shown in enumerate(in_pages(rows, y)):
            if page:
                self.add_page()
                y = MARGIN + 6
            y = self.write_table('Holdings', columns, shown, MARGIN, y)
        return y

    def write_table(self, title, columns, rows, x, y):
        """Returns where what comes below begins."""
        self.put(title, x, y, 11, bold=True)
        width = sum(column.width for column in columns)
        y += TITLE - ROW + 1
        self.write_row([column.title for column in columns], columns, x, y - 1.5, MUTED, heading=True)
        self.set_draw_color(INK)
        self.set_line_width(0.25)
        self.line(x, y, x + width, y)
        for row, values in enumerate(rows):
            if row % 2:
                self.set_fill_color(STRIPE)
                self.rect(x, y, width, ROW, style='F')
            self.write_row(values, columns, x, y + 4.3, INK)
            y += ROW
        return y + 9

    def write_row(self, values, columns, x, baseline, color, heading=False):
        size = 7 if heading else 8
        for text, column in zip(values, columns, strict=True):
            shown = color
            if column.title == 'Price gain' and text[0] in '+-':
                shown = UP if text[0] == '+' else DOWN
            at = x + column.width if column.align == 'R' else x
            bold = column.bold and not heading
            if column.align == 'R':  # a figure is never cut, but written smaller
                fitting = size * (column.width - 1) / self.width_of(text, size)
                self.put(text, at, baseline, min(size, fitting), shown, align='R')
            else:
                self.put(text, at, baseline, size, shown, bold=bold, width=column.width - 2)
            x += column.width

    def transaction_rows(self):
        return [
            [
                f'{t.trade_date:%d %b %Y}',
                t.symbol,
                type_of(t).value,
                shares(t.shares),
                price(t.price),
                number(t.amount),
                self.portfolio.stocks[t.symbol].currency,
            ]
            for t in self.portfolio.transactions
        ]

    def dividend_rows(self):
        return [[f'{d.ex_date:%d %b %Y}', d.symbol, RECEIVED[d.kind]] for d in self.portfolio.dividends]

    def notes(self):
        in_pence = any(stock.currency == 'GBp' for stock in self.portfolio.stocks.values())
        return [
            f'Prices and amounts are in the currency of each stock{"; GBp is pence" if in_pence else ""}.',
            'Shares added by splits are not listed.',
            '',
            'This PDF is for reading. To import the portfolio into StockAnalyst,',
            'export it as CSV or Excel.',
        ]


TRANSACTION_COLUMNS = [
    Column('Date', 25),
    Column('Ticker', 25, bold=True),
    Column('Type', 28),
    Column('Shares', 20, 'R'),
    Column('Price', 23, 'R'),
    Column('Amount', 25, 'R'),
    Column('Currency', 15, 'R'),
]
DIVIDEND_COLUMNS = [Column('Ex-dividend date', 40), Column('Ticker', 35, bold=True), Column('Received as', 28)]


def in_pages(rows, y, space=0):
    """The rows of a table that begins at `y`, divided into those that fit in each page."""

    def capacity(top):
        return max(int((BOTTOM - space - top - TITLE) // ROW), 1)

    first = capacity(y)
    return [rows[:first], *(list(page) for page in batched(rows[first:], capacity(MARGIN + 6), strict=False))]


# --- Figures ---------------------------------------------------------------------


def number(value):
    return NOTHING if value is None else f'{value:,.2f}'


def price(value):
    """With the decimals that it has, and at least two."""
    whole, _, decimals = f'{value:,.8f}'.partition('.')
    return f'{whole}.{decimals.rstrip("0").ljust(2, "0")}'


def shares(value):
    return f'{value:,.8f}'.rstrip('0').rstrip('.')


def part(value, digits=1):
    return NOTHING if value is None else f'{value:.{digits}%}'


def change(value):
    return NOTHING if value is None else f'{value:+.1%}'


def short(amount):
    for size, suffix in ((1e12, 'T'), (1e9, 'B'), (1e6, 'M'), (1e3, 'k')):
        if abs(amount) >= size:
            return f'{amount / size:,.4g}{suffix}'
    return f'{amount:.4g}'


def axis_ticks(low, high):
    """About four round amounts from `low`, at most 0, to `high`."""
    rough = (high - low) / 4 or 1
    power = 10 ** math.floor(math.log10(rough))
    step = next(size * power for size in (1, 1.5, 2, 2.5, 3, 4, 5, 7.5, 10) if size * power >= rough * 0.999)
    return [step * n for n in range(math.floor(low / step), max(math.ceil(high / step), 1) + 1)]


def day_labels(first: date, last: date):
    """(day, label) of the axis: the beginning of each year or, with less than two, of some months."""
    years = [date(year, 1, 1) for year in range(first.year + 1, last.year + 1)]
    if len(years) >= 2:
        return [(day, f'{day.year}') for day in years[:: math.ceil(len(years) / 10)]]
    months = [date(first.year + n // 12, n % 12 + 1, 1) for n in range(first.month, first.month + 24)]
    months = [day for day in months if day <= last]
    if not months:
        return [(first, f'{first:%d %b %Y}')]
    return [(day, f'{day:%b %Y}') for day in months[:: math.ceil(len(months) / 6)]]


def map_color(gain):
    """From grey at 0 to full red or green at MAP_LIMIT and beyond; grey without a value."""
    strength = min(abs(gain or 0) / MAP_LIMIT, 1)
    full = MAP_RISE if (gain or 0) > 0 else MAP_FALL
    zero, strongest = ([int(color[at : at + 2], 16) for at in (1, 3, 5)] for color in (MAP_ZERO, full))
    return tuple(round(a + (b - a) * strength) for a, b in zip(zero, strongest, strict=True))
