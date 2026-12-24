"""What the Postgres adapter does without a database."""

from decimal import Decimal

import pytest

from stockanalyst.adapters.postgres_customers import exact


@pytest.mark.parametrize('number', ['100000000.1', '123456789012.1234', '1234567890.1234567', '1E-8', '0.0'])
def test_a_number_keeps_every_digit(number):
    assert exact(float(number)) == Decimal(number)
