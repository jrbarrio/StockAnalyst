"""Choosing whether a split counts, when its shares are already recorded or were never received."""

import random
from dataclasses import astuple
from datetime import date, timedelta

import pytest

from stockanalyst.domain.errors import (
    ImportChanged,
    InvalidInput,
    PortfolioChanged,
    QuestionChanged,
    SplitNotFound,
)
from stockanalyst.domain.portfolio import BUY, SELL, OversoldError, TransactionType, split_questions
from tests.portfolios import ANA, LUIS, in_memory_services, stock

SPLIT = date(2020, 11, 16)
RATIO = 1.043478  # that of SAN.MC: 6,000 shares become 6,260
RECORDED = date(2020, 12, 3)


@pytest.fixture
def services():
    services = in_memory_services()
    services.tickers.repository.save(stock('SAN.MC', splits={str(SPLIT): RATIO}, dividends={'2020-06-01': 0.1}))
    return services


@pytest.fixture
def ana(services):
    ana = services.customers.sign_in(ANA)
    buy(services, ana, 6000, date(2020, 1, 13))
    return ana


def buy(services, customer, shares, day=RECORDED, symbol='SAN.MC', price=2.4, **flags):
    return services.customers.record(customer, symbol, BUY, shares, day, price, **flags)


def held(services, customer, symbol='SAN.MC'):
    return services.customers.positions(customer)[symbol].shares


def asked(services, customer):
    """{split date: id of the purchase that the app asks about}"""
    questions = split_questions(*services.customers.recorded_and_splits(customer))
    return {day: purchase.id for (_, day), purchase in questions.items()}


def figures(services, customer):
    history = services.portfolio.history(customer, 'max')
    return (
        [astuple(holding) for holding in history.holdings],
        (history.total_gain, history.realized_gain, history.net_invested, history.total_dividends),
        history.values.to_dict(),
    )


# --- What each choice does --------------------------------------------------------------------------


def test_shares_recorded_by_hand_count_once(services, ana):
    purchase = buy(services, ana, 260)
    assert held(services, ana) == 6520  # until the customer chooses
    assert asked(services, ana) == {SPLIT: purchase.id}
    split = services.customers.count_split(ana, 'SAN.MC', SPLIT, False, purchase.id)
    assert (split.counts, split.transaction.shares) == (False, 260)
    assert held(services, ana) == 6260
    assert asked(services, ana) == {}


def test_two_real_purchases_are_kept_and_not_asked_about_again(services, ana):
    purchase = buy(services, ana, 260)
    services.customers.count_split(ana, 'SAN.MC', SPLIT, True, purchase.id)
    assert held(services, ana) == 6520
    assert asked(services, ana) == {}


def test_shares_that_were_never_received(services, ana):
    services.customers.count_split(ana, 'san.mc', SPLIT, False)
    assert held(services, ana) == 6000
    services.customers.count_split(ana, 'SAN.MC', SPLIT, True)
    assert held(services, ana) == 6260


def test_the_value_before_the_split_is_the_same(services, ana):
    before = services.portfolio.history(ana, 'max').values.loc[: str(SPLIT - timedelta(days=1))]
    services.customers.count_split(ana, 'SAN.MC', SPLIT, False)
    after = services.portfolio.history(ana, 'max').values.loc[: str(SPLIT - timedelta(days=1))]
    assert len(before) and before.equals(after)


def test_a_dividend_before_the_split_is_the_same(services, ana):
    [before] = services.portfolio.dividend_payments(ana)
    services.customers.count_split(ana, 'SAN.MC', SPLIT, False)
    assert services.portfolio.dividend_payments(ana) == [before]
    assert before.per_share == pytest.approx(0.1 * RATIO)


@pytest.mark.parametrize('by_hand, second', [(0, 50), (50, 52)])
def test_a_later_split_applies_to_the_shares_left(services, by_hand, second):
    services.tickers.repository.save(stock('VID.MC', splits={'2021-11-03': 1.05, '2022-12-02': 1.05}))
    ana = services.customers.sign_in(ANA)
    buy(services, ana, 1000, date(2020, 1, 13), 'VID.MC')
    if by_hand:
        buy(services, ana, by_hand, date(2021, 11, 10), 'VID.MC')
    services.customers.count_split(ana, 'VID.MC', date(2021, 11, 3), False)
    assert held(services, ana, 'VID.MC') == 1000 + by_hand + second


def test_the_choice_is_only_of_one_customer(services, ana):
    luis = services.customers.sign_in(LUIS)
    buy(services, luis, 6000, date(2020, 1, 13))
    services.customers.count_split(ana, 'SAN.MC', SPLIT, False)
    assert held(services, luis) == 6260


def test_unfollowing_the_ticker_forgets_the_choice(services, ana):
    services.customers.count_split(ana, 'SAN.MC', SPLIT, False)
    services.customers.unwatch(ana, 'SAN.MC', agreed=1)
    buy(services, ana, 6000, date(2020, 1, 13))
    assert held(services, ana) == 6260


def test_a_split_that_yahoo_moves_counts_again(services, ana):
    services.customers.count_split(ana, 'SAN.MC', SPLIT, False)
    services.tickers.repository.save(stock('SAN.MC', splits={'2020-11-17': RATIO}))
    assert held(services, ana) == 6260


def test_the_split_still_does_not_count_without_the_purchase(services, ana):
    purchase = buy(services, ana, 260)
    services.customers.count_split(ana, 'SAN.MC', SPLIT, False, purchase.id)
    services.customers.delete_transaction(ana, purchase.id)
    assert held(services, ana) == 6000


# --- When it asks -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    'shares, day, asks',
    [
        (260, SPLIT, True),
        (260, SPLIT - timedelta(days=1), False),
        (260, SPLIT + timedelta(days=60), True),
        (260, SPLIT + timedelta(days=61), False),
        (259, RECORDED, True),
        (261, RECORDED, True),
        (258.9, RECORDED, False),
        (262, RECORDED, False),
    ],
)
def test_the_limits_of_the_question(services, ana, shares, day, asks):
    # The day before the split, it would also change what the split adds.
    buy(services, ana, shares, day)
    assert bool(asked(services, ana)) is asks


def test_a_normal_purchase_after_a_split(services):
    services.tickers.repository.save(stock('MCM.MC', splits={'2026-10-09': 1.2}))
    ana = services.customers.sign_in(ANA)
    buy(services, ana, 800, date(2026, 6, 15), 'MCM.MC')
    buy(services, ana, 400, date(2026, 11, 2), 'MCM.MC')
    assert asked(services, ana) == {}


@pytest.mark.parametrize('shares, asks', [(1, True), (2, False), (0.5, False)])
def test_one_share_of_difference_is_too_much_for_a_split_that_added_one(services, shares, asks):
    ana = services.customers.sign_in(ANA)
    buy(services, ana, 23, date(2020, 1, 13))
    assert held(services, ana) == 23  # 23.99 rounds down
    buy(services, ana, 2, date(2020, 1, 14))
    assert held(services, ana) == 26
    buy(services, ana, shares)
    assert bool(asked(services, ana)) is asks


@pytest.mark.parametrize('type_, asks', [('scrip', True), ('company_equity', False), ('sell', False)])
def test_the_types_that_it_asks_about(services, ana, type_, asks):
    purchase = buy(services, ana, 260)
    services.customers.change_type(ana, purchase.id, TransactionType(type_))
    assert bool(asked(services, ana)) is asks


def test_the_closest_purchase_and_then_the_oldest(services, ana):
    buy(services, ana, 261, SPLIT)
    buy(services, ana, 260, date(2020, 12, 10))
    closest = buy(services, ana, 260, date(2020, 12, 1))
    assert asked(services, ana) == {SPLIT: closest.id}


@pytest.mark.parametrize('counted', [True, False])
def test_a_purchase_is_only_of_the_last_split_before_it(services, counted):
    services.tickers.repository.save(stock('VID.MC', splits={'2021-11-03': 1.05, '2021-12-01': 1.05}))
    ana = services.customers.sign_in(ANA)
    buy(services, ana, 1000, date(2020, 1, 13), 'VID.MC')
    purchase = buy(services, ana, 51, date(2021, 12, 10), 'VID.MC')  # they add 50 and 52: it looks like both
    assert asked(services, ana) == {date(2021, 12, 1): purchase.id}
    services.customers.count_split(ana, 'VID.MC', date(2021, 12, 1), counted)
    assert asked(services, ana) == {}  # nor about the first one


# --- What is refused --------------------------------------------------------------------------------


def test_a_choice_that_leaves_a_sale_without_shares_changes_nothing(services, ana):
    services.customers.record(ana, 'SAN.MC', SELL, 6260, date(2021, 1, 5), 3)
    with pytest.raises(OversoldError):
        services.customers.count_split(ana, 'SAN.MC', SPLIT, False)
    assert services.customers.repository.split_choices(ana.id) == {}


def test_counting_a_split_can_also_leave_a_sale_without_shares(services):
    services.tickers.repository.save(stock('ODD.MC', splits={'2021-03-01': 1.2, '2022-03-01': 0.25}))
    ana = services.customers.sign_in(ANA)
    buy(services, ana, 2.5, date(2020, 1, 13), 'ODD.MC')
    services.customers.count_split(ana, 'ODD.MC', date(2021, 3, 1), False)
    assert held(services, ana, 'ODD.MC') == pytest.approx(0.625)
    services.customers.record(ana, 'ODD.MC', SELL, 0.625, date(2022, 6, 1), 3)
    with pytest.raises(OversoldError):  # 3 shares, a whole number, are rounded down to 0
        services.customers.count_split(ana, 'ODD.MC', date(2021, 3, 1), True)


def test_a_reverse_split_always_counts(services):
    services.tickers.repository.save(stock('COL.MC', splits={'2021-03-01': 0.1}))
    ana = services.customers.sign_in(ANA)
    buy(services, ana, 100, date(2020, 1, 13), 'COL.MC')
    with pytest.raises(InvalidInput):
        services.customers.count_split(ana, 'COL.MC', date(2021, 3, 1), False)
    services.customers.repository.splits[ana.id] = {('COL.MC', date(2021, 3, 1)): False}  # Yahoo corrected its ratio
    assert held(services, ana, 'COL.MC') == 10


@pytest.mark.parametrize(
    'symbol, day', [('SAN.MC', RECORDED), ('SAN.MC', date(2011, 1, 17)), ('TEF.MC', SPLIT), ('NOSUCH', SPLIT)]
)
def test_a_split_of_no_shares_of_the_customer(services, ana, symbol, day):
    with pytest.raises(SplitNotFound):
        services.customers.count_split(ana, symbol, day, False)


@pytest.mark.parametrize('change', ['deleted', 'of another type', 'answered', 'another one'])
def test_an_answer_about_a_purchase_that_has_changed(services, ana, change):
    purchase = buy(services, ana, 260)
    asked_about = purchase.id
    if change == 'deleted':
        services.customers.delete_transaction(ana, purchase.id)
    elif change == 'of another type':
        services.customers.change_type(ana, purchase.id, TransactionType.COMPANY_EQUITY)
    elif change == 'answered':
        services.customers.count_split(ana, 'SAN.MC', SPLIT, True, purchase.id)
    else:
        asked_about += 1
    before = held(services, ana)
    with pytest.raises(QuestionChanged):
        services.customers.count_split(ana, 'SAN.MC', SPLIT, False, asked_about)
    assert held(services, ana) == before


# --- Changes at the same time -----------------------------------------------------------------------


@pytest.fixture
def meanwhile(services, monkeypatch):
    """Makes another change just after what is recorded is read, as another tab can."""
    repository = services.customers.repository
    read = repository.split_choices

    def arrange(change):
        def read_once(customer_id):
            choices = read(customer_id)
            monkeypatch.setattr(repository, 'split_choices', read)
            change()
            return choices

        monkeypatch.setattr(repository, 'split_choices', read_once)

    return arrange


@pytest.fixture
def split_stops_counting(services, ana, meanwhile):
    """Leaves 6,000 shares of the 6,260, during the next change."""
    key = 'SAN.MC', SPLIT
    return lambda: meanwhile(lambda: services.customers.repository.splits.update({ana.id: {key: False}}))


def test_a_sale_is_checked_with_the_new_choice(services, ana, split_stops_counting):
    split_stops_counting()
    with pytest.raises(OversoldError):
        services.customers.record(ana, 'SAN.MC', SELL, 6260, date(2021, 1, 5), 3)


def test_a_deletion_is_checked_with_the_new_choice(services, ana, split_stops_counting):
    other = buy(services, ana, 100)
    services.customers.record(ana, 'SAN.MC', SELL, 6100, date(2021, 1, 5), 3)
    split_stops_counting()
    with pytest.raises(OversoldError):
        services.customers.delete_transaction(ana, other.id)


def test_a_change_of_type_is_checked_with_the_new_choice(services, ana, split_stops_counting):
    other = buy(services, ana, 6100)
    split_stops_counting()
    with pytest.raises(OversoldError):
        services.customers.change_type(ana, other.id, TransactionType.SELL)


def test_a_choice_is_checked_with_a_new_sale(services, ana, meanwhile):
    meanwhile(lambda: services.customers.record(ana, 'SAN.MC', SELL, 6260, date(2021, 1, 5), 3))
    with pytest.raises(OversoldError):
        services.customers.count_split(ana, 'SAN.MC', SPLIT, False)


def test_removing_a_ticker_notices_the_new_choice(services, ana):
    repository = services.customers.repository
    checked = repository.recorded(ana.id)
    services.customers.count_split(ana, 'SAN.MC', SPLIT, False)
    with pytest.raises(PortfolioChanged):
        repository.remove_from_watchlist(ana.id, 'SAN.MC', checked)


CONTENT = b'Date;Ticker;Name;Type;Shares;Price;Currency;Amount\n2021-01-05;SAN.MC;;Sell;%d;10;EUR;%d\n'


def test_an_import_is_refused_if_a_choice_has_changed(services, ana, split_stops_counting):
    content = CONTENT % (1, 10)
    agreed = services.importing.check(ana, content).plan.fingerprint
    split_stops_counting()
    with pytest.raises(ImportChanged):
        services.importing.record(ana, content, agreed)


def test_an_import_is_checked_with_the_choices(services, ana):
    content = CONTENT % (6260, 62600)
    assert services.importing.check(ana, content).plan.ready
    services.customers.count_split(ana, 'SAN.MC', SPLIT, False)
    [problem] = services.importing.check(ana, content).plan.problems
    assert (problem.reason, problem.values['held']) == ('oversold', 6000)


# --- Any portfolio ----------------------------------------------------------------------------------


@pytest.mark.parametrize('seed', range(30))
def test_not_counting_a_split_and_counting_it_again_gives_the_same_figures(seed):
    rng = random.Random(seed)
    services = in_memory_services()
    days = sorted(rng.sample(range(100, 1500), 3))
    start = date(2020, 6, 1)
    splits = {}
    for days_after in days:
        day = start + timedelta(days=days_after)
        splits[str(day - timedelta(days=max(0, day.weekday() - 4)))] = rng.choice([1.02, 1.05, 1.2, 2.0, 0.5])
    services.tickers.repository.save(stock('SAN.MC', splits=splits))
    ana = services.customers.sign_in(ANA)
    for _ in range(rng.randint(1, 8)):
        shares = rng.choice([rng.randint(1, 500), round(rng.uniform(0.1, 50), 4)])
        buy(services, ana, shares, start + timedelta(days=rng.randint(0, 1600)))
    before, shares = figures(services, ana), held(services, ana)
    for split in services.customers.recorded_and_splits(ana)[1]:
        if not split.adds:
            continue
        services.customers.count_split(ana, *split.key, False)
        assert held(services, ana) != shares
        services.customers.count_split(ana, *split.key, True)
        assert figures(services, ana) == before
