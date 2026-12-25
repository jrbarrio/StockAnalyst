"""Numbers and dates written as text by a spreadsheet in any language. The same text can mean two things, so how a file
writes them is decided from all of its values, and what remains in doubt is an error, never a guess."""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

NUMBER = re.compile(r'[+-]?\d[\d.,]{0,39}', re.ASCII)
SCIENTIFIC = re.compile(r'[+-]?\d[\d.,]*[eE][+-]?\d+', re.ASCII)
YEAR_FIRST = re.compile(r'(\d{4})([-/.])(\d{1,2})\2(\d{1,2})', re.ASCII)
YEAR_LAST = re.compile(r'(\d{1,2})([-/.])(\d{1,2})\2(\d{4}|\d{2})', re.ASCII)
LONGEST_QUOTE = 40
DAY_FIRST, MONTH_FIRST = 'day first', 'month first'


class Unreadable(ValueError):
    """A value that can't be read, or that can be read in two ways. The message is written for the customer."""


@dataclass(frozen=True)
class Style:
    """How a file writes its values. None: nothing in it tells."""

    decimal_mark: str | None = None
    date_order: str | None = None


def trimmed(text):
    return text.strip()  # also the no-break spaces of some spreadsheets


def quoted(text):
    return f'"{text}"' if len(text) <= LONGEST_QUOTE else f'"{text[:LONGEST_QUOTE]}…"'


# --- Numbers -------------------------------------------------------------------


def grouped(whole, mark):
    """Whether `mark` separates thousands in `whole`, as in 1.234.567."""
    first, *groups = whole.split(mark)
    return 1 <= len(first) <= 3 and first[0] != '0' and all(len(group) == 3 for group in groups)


def possible_marks(text):
    """The decimal marks, ',' or '.', with which `text` is a number."""
    if not NUMBER.fullmatch(text):
        return set()
    digits = text.lstrip('+-')
    marks = set()
    for mark, thousands in ((',', '.'), ('.', ',')):
        whole, found, decimals = digits.partition(mark)
        if found and not (whole and decimals.isdigit()):
            continue
        if whole.isdigit() or grouped(whole, thousands):
            marks.add(mark)
    return marks


def decimal_mark_of(text):
    """The decimal mark that `text` proves, or None if it could be read with both or with neither."""
    marks = possible_marks(trimmed(text))
    return marks.pop() if len(marks) == 1 else None


def read_number(text, style):
    text = trimmed(text)
    if SCIENTIFIC.fullmatch(text):
        raise Unreadable(f'{quoted(text)} has lost digits: write the whole number')
    marks = possible_marks(text)
    if not marks:
        raise Unreadable(f'{quoted(text)} is not a number')
    if text.lstrip('+-').isdigit():
        return Decimal(text)
    if style.decimal_mark is None:
        whole, decimals = re.split('[.,]', text)
        raise Unreadable(
            f'{quoted(text)} can be read in two ways: write {text}0 if it has decimals, or {whole}{decimals} if it does not'
        )
    if style.decimal_mark not in marks:
        raise Unreadable(f'{quoted(text)} is not a number')
    thousands = '.' if style.decimal_mark == ',' else ','
    return Decimal(text.replace(thousands, '').replace(style.decimal_mark, '.'))


def is_product(amount, first, second):
    """Whether `amount` is first x second, rounded to the decimals that it is written with."""
    if not amount and first * second:
        return False  # rounded to nothing, it proves nothing
    half = Decimal((0, (5,), amount.as_tuple().exponent - 1))
    return abs(first * second - amount) <= half


# --- Dates ---------------------------------------------------------------------


def calendar_date(year, month, day):
    try:
        return date(int(year) + (2000 if len(year) == 2 else 0), int(month), int(day))
    except ValueError:
        return None


def possible_dates(text):
    """{order: date} for each order of day and month with which `text` is a date."""
    if match := YEAR_FIRST.fullmatch(text):
        year, _, month, day = match.groups()
        found = calendar_date(year, month, day)
        return dict.fromkeys((DAY_FIRST, MONTH_FIRST), found) if found else {}
    if match := YEAR_LAST.fullmatch(text):
        first, _, second, year = match.groups()
        dates = {DAY_FIRST: calendar_date(year, second, first), MONTH_FIRST: calendar_date(year, first, second)}
        return {order: found for order, found in dates.items() if found}
    return {}


def date_order_of(text):
    """The order of day and month that `text` proves, or None if it could be read with both or with neither."""
    dates = possible_dates(trimmed(text))
    return next(iter(dates)) if len(dates) == 1 else None


def read_date(text, style):
    text = trimmed(text)
    dates = possible_dates(text)
    if not dates:
        raise Unreadable(f'{quoted(text)} is not a date such as 2021-02-15')
    if len(set(dates.values())) == 1 and len(dates) == 2:
        return dates[DAY_FIRST]
    if style.date_order is None:
        raise Unreadable(
            f'{quoted(text)} can be read in two ways: write it as {dates[DAY_FIRST]} or {dates[MONTH_FIRST]}'
        )
    if style.date_order not in dates:
        raise Unreadable(f'{quoted(text)} is not a date such as 2021-02-15')
    return dates[style.date_order]
