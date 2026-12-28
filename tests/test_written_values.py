"""docs/spec/portfolio/export-and-import.md: numbers and dates that can be read, and those that can't."""

from datetime import date
from decimal import Decimal

import pytest

from stockanalyst.domain.written_values import (
    DAY_FIRST,
    MONTH_FIRST,
    Style,
    Unreadable,
    date_order_of,
    decimal_mark_of,
    is_product,
    read_date,
    read_number,
)


@pytest.mark.parametrize(
    'text, mark, value',
    [
        ('10,35', ',', '10.35'),
        ('10.35', '.', '10.35'),
        ('1.234,56', ',', '1234.56'),
        ('1,234.56', '.', '1234.56'),
        ('1727,325', ',', '1727.325'),  # with thousands, it would be 1,727,325
        ('0,727', ',', '0.727'),
        ('1,7270', ',', '1.7270'),
        ('1.234.567', ',', '1234567'),
        ('\u00a01.234,5\u00a0', ',', '1234.5'),
        ('-3,5', ',', '-3.5'),
    ],
)
def test_numbers_that_can_only_be_read_in_one_way(text, mark, value):
    assert decimal_mark_of(text) == mark
    assert read_number(text, Style(decimal_mark=mark)) == Decimal(value)


@pytest.mark.parametrize('text, comma, point', [('1,727', '1.727', '1727'), ('12.345', '12345', '12.345')])
def test_a_number_with_two_meanings_is_read_as_the_rest_of_the_file(text, comma, point):
    assert decimal_mark_of(text) is None
    assert read_number(text, Style(decimal_mark=',')) == Decimal(comma)
    assert read_number(text, Style(decimal_mark='.')) == Decimal(point)


def test_without_anything_that_tells_it_is_not_guessed():
    with pytest.raises(Unreadable, match='number_in_two_ways .*with_decimals=1,7270 without_decimals=1727'):
        read_number('1,727', Style())
    assert read_number('1727', Style()) == 1727  # nothing to guess here


@pytest.mark.parametrize('text', ['1,2E+05', '1E5', '1.2e-7'])
def test_numbers_that_have_lost_digits(text):
    with pytest.raises(Unreadable, match='digits_lost'):
        read_number(text, Style(decimal_mark=','))


@pytest.mark.parametrize(
    'text', ['', 'ten', '1,23,4', '1.23,456', '5,', ',5', '10 €', '٣', '1 234', '9' * 50, 'NaN', '--1']
)
def test_what_is_not_a_number(text):
    assert decimal_mark_of(text) is None
    with pytest.raises(Unreadable, match='not_a_number'):
        read_number(text, Style(decimal_mark=','))


@pytest.mark.parametrize(
    'text, order, day',
    [
        ('25/02/2021', DAY_FIRST, date(2021, 2, 25)),
        ('02/25/2021', MONTH_FIRST, date(2021, 2, 25)),
        ('25-2-21', DAY_FIRST, date(2021, 2, 25)),
        ('25.02.2021', DAY_FIRST, date(2021, 2, 25)),
    ],
)
def test_dates_that_can_only_be_read_in_one_way(text, order, day):
    assert date_order_of(text) == order
    assert read_date(text, Style(date_order=order)) == day


@pytest.mark.parametrize('text', ['2021-02-15', '2021/2/15', ' 2021-02-15 ', '15/02/2021'])
def test_dates_that_need_nothing_else(text):
    assert read_date(text, Style(date_order=DAY_FIRST)) == date(2021, 2, 15)


def test_a_date_with_two_meanings():
    assert date_order_of('03/02/2021') is None
    assert read_date('03/02/2021', Style(date_order=DAY_FIRST)) == date(2021, 2, 3)
    assert read_date('03/02/2021', Style(date_order=MONTH_FIRST)) == date(2021, 3, 2)
    with pytest.raises(Unreadable, match='date_in_two_ways') as told:
        read_date('03/02/2021', Style())
    assert told.value.values['dates'] == [date(2021, 2, 3), date(2021, 3, 2)]
    assert read_date('03/03/2021', Style()) == date(2021, 3, 3)  # the same in both


@pytest.mark.parametrize('text', ['', 'yesterday', '2021-02-30', '31/31/2021', '2021-02', '44242', '15/02-2021'])
def test_what_is_not_a_date(text):
    with pytest.raises(Unreadable, match='not_a_date'):
        read_date(text, Style(date_order=DAY_FIRST))


@pytest.mark.parametrize(
    'amount, shares, price, fits',
    [
        ('138186', '80', '1727.325', True),
        ('138186', '80', '1727325', False),
        ('5.18', '3', '1.727', True),
        ('5.2', '3', '1.727', True),
        ('5181', '3', '1.727', False),
        ('5.19', '3', '1.727', False),
        ('0.13', '1', '0.125', True),  # a half can be rounded up
        ('0.12', '1', '0.125', True),  # or to the even digit
        ('0', '1', '0.4', False),  # rounded to 0, it proves nothing
        ('0', '10', '0', True),
    ],
)
def test_the_amount_is_the_product_as_far_as_it_is_written(amount, shares, price, fits):
    assert is_product(Decimal(amount), Decimal(shares), Decimal(price)) == fits
