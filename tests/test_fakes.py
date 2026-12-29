"""The stand-ins that the other tests share."""

from tests.fakes import daily_prices


def test_prices_changed_by_a_test_do_not_reach_the_next_one():
    prices = daily_prices()
    prices['close'] = 99.0
    prices.loc[prices.index[0], 'dividends'] = 0.5
    assert set(daily_prices()['close']) == {10.0} and not daily_prices()['dividends'].any()
