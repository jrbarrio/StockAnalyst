"""Changing the type of a recorded transaction."""

import random
from concurrent.futures import ThreadPoolExecutor
from dataclasses import astuple
from datetime import date, timedelta
from threading import Event
from time import sleep

import pytest

from stockanalyst.application.turns import MOST_AT_ONCE
from stockanalyst.domain.errors import (
    ChangesBusy,
    ImportChanged,
    PortfolioChanged,
    TransactionNotFound,
    TransactionsChanged,
)
from stockanalyst.domain.portfolio import BUY, CASH, SCRIP, SELL, OversoldError, TransactionType
from tests.portfolios import ANA, LUIS, in_memory_services, stock

EX_DATE = date(2025, 6, 2)
NEXT_EX_DATE = date(2025, 7, 1)
TYPES = list(TransactionType)
CHANGES = [(old, new) for old in TYPES for new in TYPES if old is not new]


@pytest.fixture
def services():
    services = in_memory_services()
    services.tickers.repository.save(stock('TEF.MC', dividends={'2025-06-02': 0.5}))
    return services


@pytest.fixture
def ana(services):
    """Has had 100 shares, which earned 50 on EX_DATE, since January."""
    ana = services.customers.sign_in(ANA)
    services.customers.record(ana, 'TEF.MC', BUY, 100, date(2025, 1, 7), 8)
    return ana


def record(services, customer, type_, shares=5, day=date(2025, 6, 10), price=10):
    return services.customers.record(
        customer,
        'TEF.MC',
        SELL if type_ is TransactionType.SELL else BUY,
        shares,
        day,
        price,
        company_equity=type_ is TransactionType.COMPANY_EQUITY,
        scrip_dividend=type_ is TransactionType.SCRIP,
    )


def figures(services, customer):
    """Everything calculated from the transactions."""
    history = services.portfolio.history(customer, 'max')
    return {
        'holdings': [astuple(holding) for holding in history.holdings],
        'gains': (history.total_gain, history.realized_gain, history.net_invested, history.total_dividends),
        'payments': [(p.ex_date, p.amount, p.kind) for p in history.payments],
        'scrip': services.portfolio.scrip_purchase_ids(customer),
    }


@pytest.mark.parametrize('shares', [5, 1], ids=['worth its dividend', 'worth much less'])
@pytest.mark.parametrize('old, new', CHANGES)
def test_a_changed_transaction_is_like_one_recorded_with_that_type(services, ana, old, new, shares):
    luis = services.customers.sign_in(LUIS)
    recorded = record(services, ana, old, shares)
    change = services.customers.change_type(ana, recorded.id, new)
    assert change.transaction == recorded.with_type(new)  # with everything else as it was
    assert services.customers.transactions(ana)[1] == change.transaction

    services.customers.record(luis, 'TEF.MC', BUY, 100, date(2025, 1, 7), 8)
    record(services, luis, new, shares)
    if change.marked_as_cash:
        services.customers.set_dividend_kind(luis, 'TEF.MC', change.marked_as_cash, CASH)
    changed, expected = figures(services, ana), figures(services, luis)
    assert len(changed.pop('scrip')) == len(expected.pop('scrip'))
    assert changed == expected


@pytest.mark.parametrize('old, new', CHANGES)
def test_changing_back_gives_the_previous_figures(services, ana, old, new):
    recorded = record(services, ana, old)
    if (old, new) == (TransactionType.BUY, TransactionType.SCRIP):  # it ends as a purchase that isn't recognized
        services.customers.set_dividend_kind(ana, 'TEF.MC', EX_DATE, CASH)
    before = figures(services, ana)
    services.customers.change_type(ana, recorded.id, new)
    services.customers.change_type(ana, recorded.id, old)
    assert figures(services, ana) == before


@pytest.mark.parametrize('chosen', [None, SCRIP, CASH])
def test_a_scrip_dividend_changed_to_buy_leaves_its_dividend_in_cash(services, ana, chosen):
    if chosen:
        services.customers.set_dividend_kind(ana, 'TEF.MC', EX_DATE, chosen)
    recorded = record(services, ana, TransactionType.SCRIP)
    change = services.customers.change_type(ana, recorded.id, TransactionType.BUY)
    assert change.marked_as_cash == (None if chosen == CASH else EX_DATE)
    assert change.recognized_for is None
    after = figures(services, ana)
    assert after['payments'] == [(EX_DATE, 50, CASH)] and after['scrip'] == set()


@pytest.mark.parametrize('chosen', [None, SCRIP])
def test_changing_a_purchase_by_accident_leaves_that_of_the_dividend_as_it_was(services, ana, chosen):
    shares = record(services, ana, TransactionType.BUY)
    if chosen:
        services.customers.set_dividend_kind(ana, 'TEF.MC', EX_DATE, chosen)
    other = record(services, ana, TransactionType.BUY, shares=200, day=date(2025, 6, 12))
    before, kinds = figures(services, ana), services.customers.dividend_kinds(ana)
    assert before['scrip'] == {shares.id}
    services.customers.change_type(ana, other.id, TransactionType.SCRIP)
    change = services.customers.change_type(ana, other.id, TransactionType.BUY)
    assert (change.marked_as_cash, change.recognized_for) == (None, None)
    assert (figures(services, ana), services.customers.dividend_kinds(ana)) == (before, kinds)


def test_a_dividend_of_another_scrip_transaction_is_not_marked(services, ana):
    recorded = record(services, ana, TransactionType.SCRIP)
    other = record(services, ana, TransactionType.SCRIP, shares=2)
    change = services.customers.change_type(ana, recorded.id, TransactionType.BUY)
    assert (change.marked_as_cash, change.recognized_for) == (None, None)
    assert services.customers.dividend_kinds(ana) == {}
    assert services.portfolio.scrip_purchase_ids(ana) == {other.id}


@pytest.mark.parametrize('old', [TransactionType.SELL, TransactionType.COMPANY_EQUITY])
def test_other_types_changed_to_buy_can_be_recognized_and_it_is_told(services, ana, old):
    recorded = record(services, ana, old)
    change = services.customers.change_type(ana, recorded.id, TransactionType.BUY)
    assert (change.marked_as_cash, change.recognized_for) == (None, EX_DATE)
    assert services.customers.dividend_kinds(ana) == {}


def test_a_scrip_dividend_changed_to_buy_can_be_recognized_for_another_dividend(services, ana):
    services.tickers.repository.save(stock('TEF.MC', dividends={'2025-06-02': 0.01, '2025-07-01': 0.5}))
    recorded = record(services, ana, TransactionType.SCRIP, day=NEXT_EX_DATE - timedelta(days=15))
    change = services.customers.change_type(ana, recorded.id, TransactionType.BUY)
    assert (change.marked_as_cash, change.recognized_for) == (None, NEXT_EX_DATE)
    assert services.customers.dividend_kinds(ana) == {}


def test_a_recognized_purchase_becomes_a_recorded_one_and_then_a_normal_one(services, ana):
    recorded = record(services, ana, TransactionType.BUY)
    before = figures(services, ana)
    assert before['scrip'] == {recorded.id}
    services.customers.change_type(ana, recorded.id, TransactionType.SCRIP)
    assert figures(services, ana) == before
    services.customers.change_type(ana, recorded.id, TransactionType.BUY)
    assert figures(services, ana)['scrip'] == set()


def test_the_type_that_it_already_has_changes_nothing(services, ana, monkeypatch):
    recorded = record(services, ana, TransactionType.BUY)
    monkeypatch.setattr(services.customers.repository, 'change_type', None)
    change = services.customers.change_type(ana, recorded.id, TransactionType.BUY)
    assert (change.transaction, change.recognized_for) == (recorded, EX_DATE)


def test_a_purchase_sold_later_can_become_a_scrip_dividend_but_not_a_sale(services, ana):
    recorded = record(services, ana, TransactionType.BUY)
    services.customers.record(ana, 'TEF.MC', SELL, 105, date(2025, 8, 1), 12)
    before = services.customers.transactions(ana)
    with pytest.raises(OversoldError):
        services.customers.change_type(ana, recorded.id, TransactionType.SELL)
    assert services.customers.transactions(ana) == before
    services.customers.change_type(ana, recorded.id, TransactionType.SCRIP)
    assert services.customers.positions(ana)['TEF.MC'].shares == 0


def test_more_shares_can_become_fewer_after_a_split(services):
    """10.75 and a sale of 0.25 leave 10.5, which a 1-for-4 turns into 2.625: enough to sell 2.5. As a purchase they
    make 11, whose 2.75 are rounded down to 2."""
    services.tickers.repository.save(stock('TEF.MC', splits={'2025-09-01': 0.25}))
    ana = services.customers.sign_in(ANA)
    services.customers.record(ana, 'TEF.MC', BUY, 10.75, date(2025, 1, 7), 8)
    small = record(services, ana, TransactionType.SELL, shares=0.25)
    services.customers.record(ana, 'TEF.MC', SELL, 2.5, date(2025, 10, 1), 30)
    with pytest.raises(OversoldError):
        services.customers.change_type(ana, small.id, TransactionType.BUY)


def test_a_transaction_that_is_not_there_or_is_not_theirs(services, ana):
    recorded = record(services, ana, TransactionType.BUY)
    luis = services.customers.sign_in(LUIS)
    with pytest.raises(TransactionNotFound):
        services.customers.change_type(luis, recorded.id, TransactionType.SCRIP)
    services.customers.delete_transaction(ana, recorded.id)
    with pytest.raises(TransactionNotFound):
        services.customers.change_type(ana, recorded.id, TransactionType.SCRIP)


def test_no_exchange_rate_is_needed(services, ana):
    services.tickers.repository.save(stock('TEF.MC', currency='USD', dividends={'2025-06-02': 0.5}))
    recorded = record(services, ana, TransactionType.SCRIP)
    assert services.customers.change_type(ana, recorded.id, TransactionType.BUY).marked_as_cash == EX_DATE


# --- Something else changes between the check and the saving ----------------------------------------


@pytest.fixture
def meanwhile(services, monkeypatch):
    """Makes another change just after what is recorded is read, as another tab can."""
    repository = services.customers.repository
    read = repository.dividend_kinds

    def arrange(change):
        def read_once(customer_id):
            kinds = read(customer_id)
            monkeypatch.setattr(repository, 'dividend_kinds', read)
            change()
            return kinds

        monkeypatch.setattr(repository, 'dividend_kinds', read_once)

    return arrange


@pytest.fixture
def become_a_sale(services, ana, meanwhile):
    """A purchase of 50 shares that becomes a sale during the next change, so 50 are left."""
    bought = record(services, ana, TransactionType.BUY, shares=50)
    return lambda: meanwhile(lambda: services.customers.change_type(ana, bought.id, TransactionType.SELL))


def test_a_sale_is_checked_with_the_new_type(services, ana, become_a_sale):
    become_a_sale()
    with pytest.raises(OversoldError):
        record(services, ana, TransactionType.SELL, shares=60, day=date(2025, 8, 1))


def test_a_deletion_is_checked_with_the_new_type(services, ana, become_a_sale):
    other = record(services, ana, TransactionType.BUY, shares=10, day=date(2025, 7, 1))
    services.customers.record(ana, 'TEF.MC', SELL, 60, date(2025, 8, 1), 12)
    become_a_sale()
    with pytest.raises(OversoldError):
        services.customers.delete_transaction(ana, other.id)
    assert len(services.customers.transactions(ana)) == 4


def test_another_change_of_type_is_checked_with_the_new_type(services, ana, become_a_sale):
    other = record(services, ana, TransactionType.BUY, shares=60, day=date(2025, 7, 1))
    become_a_sale()
    with pytest.raises(OversoldError):
        services.customers.change_type(ana, other.id, TransactionType.SELL)


def test_removing_a_ticker_is_checked_again(services, ana, become_a_sale, monkeypatch):
    become_a_sale()
    removals = []
    remove = services.customers.repository.remove_from_watchlist
    monkeypatch.setattr(
        services.customers.repository,
        'remove_from_watchlist',
        lambda *args, **checked: removals.append(args) or remove(*args, **checked),
    )
    services.customers.unwatch(ana, 'TEF.MC', agreed=2)
    assert len(removals) == 2
    with pytest.raises(TransactionsChanged):
        services.customers.unwatch(ana, 'TEF.MC', agreed=2)


def test_an_import_is_refused_if_a_type_has_changed(services, ana, become_a_sale):
    content = b'Date;Ticker;Name;Type;Shares;Price;Currency;Amount\n2025-08-01;TEF.MC;;Buy;1;10;EUR;10\n'
    agreed = services.importing.check(ana, content).plan.fingerprint
    become_a_sale()
    with pytest.raises(ImportChanged):
        services.importing.record(ana, content, agreed)
    assert len(services.customers.transactions(ana)) == 2


def test_the_dividend_is_decided_with_the_choices_there_are(services, ana, meanwhile):
    recorded = record(services, ana, TransactionType.SCRIP, shares=1)  # too few to be recognized without a choice
    meanwhile(lambda: services.customers.set_dividend_kind(ana, 'TEF.MC', EX_DATE, SCRIP))
    change = services.customers.change_type(ana, recorded.id, TransactionType.BUY)
    assert change.marked_as_cash == EX_DATE
    assert services.customers.dividend_kinds(ana) == {('TEF.MC', EX_DATE): CASH}


# --- Many at once -----------------------------------------------------------------------------------


def test_the_changes_of_a_customer_take_turns_and_too_many_are_refused(services, ana, monkeypatch):
    recorded = [record(services, ana, TransactionType.BUY, day=date(2025, 8, n)) for n in range(1, MOST_AT_ONCE + 2)]
    luis = services.customers.sign_in(LUIS)
    started, go_on, preparations = Event(), Event(), []
    read = services.customers.repository.transactions

    def slow(customer_id):
        if customer_id == ana.id:
            preparations.append(1)
            started.set()
            go_on.wait(5)
        return read(customer_id)

    monkeypatch.setattr(services.customers.repository, 'transactions', slow)
    with ThreadPoolExecutor() as pool:
        changes = [
            pool.submit(services.customers.change_type, ana, t.id, TransactionType.COMPANY_EQUITY)
            for t in recorded[:MOST_AT_ONCE]
        ]
        started.wait(5)
        while sum(count for _, count in services.customers.turns._turns.values()) < MOST_AT_ONCE:
            sleep(0.001)
        for refused in (
            lambda: services.customers.change_type(ana, recorded[-1].id, TransactionType.SELL),
            lambda: services.customers.delete_transaction(ana, recorded[-1].id),
            lambda: record(services, ana, TransactionType.BUY),
            lambda: services.customers.set_dividend_kind(ana, 'TEF.MC', EX_DATE, CASH),
        ):
            with pytest.raises(ChangesBusy):
                refused()
        assert record(services, luis, TransactionType.BUY).id  # another customer doesn't wait
        go_on.set()
        assert all(change.result().transaction.company_equity for change in changes)
    assert len(preparations) == MOST_AT_ONCE  # none started again
    services.customers.delete_transaction(ana, recorded[-1].id)


def test_a_change_gives_up_if_what_is_recorded_does_not_stop_changing(services, ana, monkeypatch):
    def changed(*args, **checked):
        raise PortfolioChanged

    monkeypatch.setattr(services.customers.repository, 'delete_transaction', changed)
    with pytest.raises(ChangesBusy):
        services.customers.delete_transaction(ana, 1)


# --- Random portfolios ------------------------------------------------------------------------------


def next_weekday(day):
    return day + timedelta(days=7 - day.weekday() if day.weekday() > 4 else 0)


@pytest.mark.parametrize('days_between_dividends', [182, 30])
def test_any_scrip_dividend_can_become_a_purchase_and_go_back(days_between_dividends):
    chance = random.Random(7)
    for _ in range(30):
        services = in_memory_services()
        ex_dates = [
            next_weekday(date(2024, 1, 2) + timedelta(days=days_between_dividends * n + chance.randint(1, 10)))
            for n in range(1, 5)
        ]
        dividends = {str(day): chance.choice([0.1, 0.2, 0.5]) for day in ex_dates}
        services.tickers.repository.save(stock('TEF.MC', dividends=dividends))
        ana = services.customers.sign_in(ANA)
        services.customers.record(ana, 'TEF.MC', BUY, 100, date(2024, 1, 2), 10)
        for _ in range(chance.randint(1, 5)):
            day = chance.choice(ex_dates) + timedelta(days=chance.randint(-15, 60))
            worth = 100 * chance.choice([0.1, 0.2, 0.5]) * chance.uniform(0.4, 1.6)
            record(services, ana, chance.choice([TransactionType.SCRIP, TransactionType.BUY]), worth / 10, day)
        for day in ex_dates:
            if chance.random() < 0.25:
                services.customers.set_dividend_kind(ana, 'TEF.MC', day, chance.choice([CASH, SCRIP]))

        before = figures(services, ana)
        for scrip in [t for t in services.customers.transactions(ana) if t.scrip_dividend]:
            change = services.customers.change_type(ana, scrip.id, TransactionType.BUY)
            own = min(ex_dates, key=lambda day: (abs((scrip.trade_date - day).days), day))
            assert change.recognized_for != own
            assert (scrip.id in services.portfolio.scrip_purchase_ids(ana)) == (change.recognized_for is not None)
            services.customers.change_type(ana, scrip.id, TransactionType.SCRIP)
            assert figures(services, ana) == before
        for bought in [t for t in services.customers.transactions(ana) if t.type is TransactionType.BUY]:
            before = figures(services, ana)
            services.customers.change_type(ana, bought.id, TransactionType.SCRIP)
            change = services.customers.change_type(ana, bought.id, TransactionType.BUY)
            if change.marked_as_cash:
                assert bought.id in before['scrip']  # the customer has said that it isn't
            else:
                assert figures(services, ana) == before
