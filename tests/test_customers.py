from datetime import UTC, date, datetime

import pytest

from stockanalyst.application.customers import CustomerService
from stockanalyst.application.loader import TickerLoader
from stockanalyst.application.service import TickerService
from stockanalyst.domain.customers import VerifiedIdentity
from stockanalyst.domain.errors import InvalidInput, TickerNotFound, TickerNotLoaded, TransactionsChanged
from stockanalyst.domain.portfolio import BUY, SELL, OversoldError, TransactionType
from tests.fakes import FakeCustomerRepository, FakeProvider, FakeRepository, snapshot
from tests.portfolios import in_memory_services, stock

ANA = VerifiedIdentity('google', 'sub-ana', 'ana@example.com', 'Ana')
LUIS = VerifiedIdentity('google', 'sub-luis', 'luis@example.com', 'Luis')
NOW = datetime(2026, 12, 31, tzinfo=UTC)


@pytest.fixture
def setup():
    repository = FakeRepository(clock=lambda: NOW)
    for symbol in ['TEF.MC', 'SAN.MC', 'AAPL']:  # loaded beforehand by the loader
        repository.save(snapshot(symbol))
    return CustomerService(FakeCustomerRepository(), TickerService(repository, clock=lambda: NOW)), repository


def test_first_sign_in_registers_and_later_sign_ins_find_the_same_customer(setup):
    customers, _ = setup
    first = customers.sign_in(ANA)
    again = customers.sign_in(VerifiedIdentity('google', 'sub-ana', 'ana@new-domain.com', 'Ana'))
    assert again.id == first.id
    assert again.email == 'ana@new-domain.com'
    assert customers.sign_in(LUIS).id != first.id


def test_sign_in_requires_subject_and_email(setup):
    customers, _ = setup
    with pytest.raises(InvalidInput):
        customers.sign_in(VerifiedIdentity('google', '', 'x@example.com'))


def test_new_customer_has_an_empty_list(setup):
    customers, _ = setup
    assert customers.watchlist(customers.sign_in(ANA)) == []


def test_each_customer_has_their_own_list(setup):
    customers, _ = setup
    ana, luis = customers.sign_in(ANA), customers.sign_in(LUIS)
    customers.watch(ana, 'TEF.MC')
    customers.watch(ana, 'SAN.MC')
    customers.watch(luis, 'AAPL')
    assert customers.watchlist(ana) == ['TEF.MC', 'SAN.MC']
    assert customers.watchlist(luis) == ['AAPL']


def test_watch_normalizes_and_ignores_duplicates(setup):
    customers, _ = setup
    ana = customers.sign_in(ANA)
    assert customers.watch(ana, '  tef.mc ') == 'TEF.MC'
    customers.watch(ana, 'TEF.MC')
    assert customers.watchlist(ana) == ['TEF.MC']


def test_without_a_loader_watch_only_accepts_stored_tickers(setup):
    customers, _ = setup
    ana = customers.sign_in(ANA)
    with pytest.raises(TickerNotLoaded, match='update_db.py NOPE'):
        customers.watch(ana, 'NOPE')
    with pytest.raises(TickerNotLoaded):
        customers.record(ana, 'NOPE', BUY, 1, date(2026, 9, 1), 10)
    assert customers.watchlist(ana) == []


def test_watch_downloads_a_new_ticker_once_when_there_is_a_loader():
    repository = FakeRepository()
    provider = FakeProvider({'TEF.MC': snapshot('TEF.MC')})
    customers = CustomerService(FakeCustomerRepository(), TickerService(repository), TickerLoader(repository, provider))
    ana = customers.sign_in(ANA)
    customers.watch(ana, 'tef.mc')
    customers.watch(ana, 'TEF.MC')
    assert provider.fetched == ['TEF.MC'] and customers.watchlist(ana) == ['TEF.MC']
    with pytest.raises(TickerNotFound):
        customers.watch(ana, 'NOPE')
    assert customers.watchlist(ana) == ['TEF.MC']


def test_unwatch(setup):
    customers, _ = setup
    ana = customers.sign_in(ANA)
    customers.watch(ana, 'TEF.MC')
    customers.unwatch(ana, 'tef.mc', agreed=0)
    assert customers.watchlist(ana) == []


def test_loader_symbols_are_every_followed_ticker_once(setup):
    customers, _ = setup
    ana, luis = customers.sign_in(ANA), customers.sign_in(LUIS)
    customers.watch(ana, 'TEF.MC')
    customers.watch(ana, 'AAPL')
    customers.watch(luis, 'TEF.MC')
    assert customers.symbols_to_load() == ['AAPL', 'TEF.MC']


def test_watchlist_items_show_stored_name_and_price(setup):
    customers, _ = setup
    ana = customers.sign_in(ANA)
    customers.watch(ana, 'TEF.MC')
    [item] = customers.watchlist_items(ana)
    assert (item.symbol, item.name, item.price) == ('TEF.MC', 'TEF.MC Inc.', 10.0)
    assert item.change is None  # the fake snapshot has no previous close


def buy(customers, customer, symbol, shares, day=date(2026, 9, 1), price=10.0):
    return customers.record(customer, symbol, BUY, shares, day, price)


def test_purchases_put_tickers_in_the_portfolio(setup):
    customers, _ = setup
    ana = customers.sign_in(ANA)
    buy(customers, ana, 'tef.mc', 150)
    customers.watch(ana, 'SAN.MC')
    assert [(i.symbol, i.shares) for i in customers.portfolio(ana)] == [('TEF.MC', 150)]
    assert [i.symbol for i in customers.observation(ana)] == ['SAN.MC']


def test_buying_an_observed_ticker_moves_it_to_the_portfolio(setup):
    customers, _ = setup
    ana = customers.sign_in(ANA)
    customers.watch(ana, 'SAN.MC')
    buy(customers, ana, 'SAN.MC', 20)
    assert [i.symbol for i in customers.portfolio(ana)] == ['SAN.MC']
    assert customers.observation(ana) == []


def test_selling_everything_moves_a_holding_to_observation(setup):
    customers, _ = setup
    ana = customers.sign_in(ANA)
    buy(customers, ana, 'TEF.MC', 10)
    buy(customers, ana, 'TEF.MC', 5, day=date(2026, 9, 2))
    sale = customers.sell_all(ana, 'TEF.MC', date(2026, 9, 10), price=12)
    assert sale.shares == 15
    assert customers.portfolio(ana) == []
    assert [i.symbol for i in customers.observation(ana)] == ['TEF.MC']
    assert customers.positions(ana)['TEF.MC'].realized_gain == pytest.approx(30)


def test_price_defaults_to_that_days_close(setup):
    customers, _ = setup
    ana = customers.sign_in(ANA)
    t = customers.record(ana, 'TEF.MC', BUY, 3, date(2026, 9, 1))
    assert t.price == 10.0  # the fake snapshots close at 10


def test_cannot_sell_more_than_held_at_that_date(setup):
    customers, _ = setup
    ana = customers.sign_in(ANA)
    buy(customers, ana, 'TEF.MC', 10, day=date(2026, 9, 10))
    with pytest.raises(OversoldError):
        customers.record(ana, 'TEF.MC', SELL, 5, date(2026, 9, 5), 10)  # before the purchase
    with pytest.raises(OversoldError):
        customers.record(ana, 'TEF.MC', SELL, 11, date(2026, 9, 11), 10)


@pytest.mark.parametrize(
    'shares, day', [(0, date(2026, 9, 1)), (-1, date(2026, 9, 1)), (1, date(2027, 1, 1)), (1, date(1999, 12, 31))]
)
def test_invalid_transactions_are_rejected(setup, shares, day):
    customers, _ = setup
    ana = customers.sign_in(ANA)
    with pytest.raises(InvalidInput):
        customers.record(ana, 'TEF.MC', BUY, shares, day, 10)
    assert customers.transactions(ana) == []


def test_deleting_a_purchase_that_a_later_sale_needs_is_refused(setup):
    customers, _ = setup
    ana = customers.sign_in(ANA)
    purchase = buy(customers, ana, 'TEF.MC', 10)
    customers.record(ana, 'TEF.MC', SELL, 4, date(2026, 9, 5), 11)
    with pytest.raises(OversoldError):
        customers.delete_transaction(ana, purchase.id)
    extra = buy(customers, ana, 'TEF.MC', 1, day=date(2026, 9, 6))
    customers.delete_transaction(ana, extra.id)
    assert [i.shares for i in customers.portfolio(ana)] == [6]


def test_a_purchase_sold_meanwhile_is_not_deleted(setup, meanwhile):
    customers, _ = setup
    ana = customers.sign_in(ANA)
    purchase = buy(customers, ana, 'TEF.MC', 10)
    meanwhile(customers, lambda: customers.record(ana, 'TEF.MC', SELL, 10, date(2026, 9, 5), 11))
    with pytest.raises(OversoldError):
        customers.delete_transaction(ana, purchase.id)
    assert [t.side for t in customers.transactions(ana)] == [BUY, SELL]


def test_two_sales_of_the_same_shares_are_not_recorded(setup, meanwhile):
    customers, _ = setup
    ana = customers.sign_in(ANA)
    buy(customers, ana, 'TEF.MC', 10)
    meanwhile(customers, lambda: customers.record(ana, 'TEF.MC', SELL, 10, date(2026, 9, 5), 11))
    with pytest.raises(OversoldError):
        customers.record(ana, 'TEF.MC', SELL, 10, date(2026, 9, 5), 11)
    assert len(customers.transactions(ana)) == 2


def test_a_change_that_is_still_right_is_made(setup, meanwhile):
    customers, _ = setup
    ana = customers.sign_in(ANA)
    meanwhile(customers, lambda: buy(customers, ana, 'TEF.MC', 5))
    buy(customers, ana, 'TEF.MC', 10)
    assert [i.shares for i in customers.portfolio(ana)] == [15]


def test_a_transaction_recorded_meanwhile_is_not_deleted_with_its_ticker(setup, meanwhile):
    customers, _ = setup
    ana = customers.sign_in(ANA)
    buy(customers, ana, 'TEF.MC', 10)
    meanwhile(customers, lambda: buy(customers, ana, 'TEF.MC', 5))
    with pytest.raises(TransactionsChanged, match='now has 2'):
        customers.unwatch(ana, 'TEF.MC', agreed=1)
    assert len(customers.transactions(ana)) == 2


SPLIT = date(2025, 6, 2)
# Each one takes away 100 shares.
MEANWHILE = {
    'a purchase becomes a sale': lambda customers, ana, bought: customers.change_type(
        ana, bought.id, TransactionType.SELL
    ),
    'a split stops counting': lambda customers, ana, bought: customers.count_split(ana, 'TEF.MC', SPLIT, False),
}
# Each one needs some of those 100, given another purchase of 80 shares.
OPERATIONS = {
    'sale': lambda customers, ana, other: customers.record(ana, 'TEF.MC', SELL, 80, date(2025, 8, 1), 12),
    'deletion': lambda customers, ana, other: customers.delete_transaction(ana, other.id),
    'change of type': lambda customers, ana, other: customers.change_type(ana, other.id, TransactionType.SELL),
}


@pytest.mark.parametrize('change', MEANWHILE.values(), ids=MEANWHILE)
@pytest.mark.parametrize('operation', OPERATIONS.values(), ids=OPERATIONS)
def test_shares_that_are_gone_meanwhile_cannot_be_sold(meanwhile, operation, change):
    services = in_memory_services()
    services.tickers.repository.save(stock('TEF.MC', splits={str(SPLIT): 2.0}))
    customers = services.customers
    ana = customers.sign_in(ANA)
    buy(customers, ana, 'TEF.MC', 100, day=date(2025, 1, 7))  # 200 after the split
    bought = buy(customers, ana, 'TEF.MC', 50, day=date(2025, 7, 1))
    other = buy(customers, ana, 'TEF.MC', 80, day=date(2025, 7, 2))
    customers.record(ana, 'TEF.MC', SELL, 160, date(2025, 8, 1), 12)
    meanwhile(customers, lambda: change(customers, ana, bought))
    with pytest.raises(OversoldError):
        operation(customers, ana, other)
    assert len(customers.repository.transactions(ana.id)) == 4


def test_unwatch_deletes_the_tickers_transactions(setup):
    customers, _ = setup
    ana = customers.sign_in(ANA)
    buy(customers, ana, 'TEF.MC', 10)
    customers.unwatch(ana, 'TEF.MC', agreed=1)
    assert customers.transactions(ana) == []


def test_unwatch_deletes_only_as_many_transactions_as_agreed(setup):
    customers, _ = setup
    ana = customers.sign_in(ANA)
    buy(customers, ana, 'TEF.MC', 10)
    with pytest.raises(TransactionsChanged, match='TEF.MC now has 1 recorded transaction$'):
        customers.unwatch(ana, 'tef.mc', agreed=0)
    assert len(customers.transactions(ana)) == 1
    customers.unwatch(ana, 'tef.mc', agreed=1)
    assert customers.watchlist(ana) == []


def test_watching_an_owned_ticker_keeps_it_in_the_portfolio(setup):
    customers, _ = setup
    ana = customers.sign_in(ANA)
    buy(customers, ana, 'TEF.MC', 10)
    customers.watch(ana, 'TEF.MC')
    assert [(i.symbol, i.shares) for i in customers.portfolio(ana)] == [('TEF.MC', 10)]


def test_purchases_can_go_back_to_2000(setup):
    customers, _ = setup
    ana = customers.sign_in(ANA)
    t = customers.record(ana, 'TEF.MC', BUY, 10, date(2000, 1, 3), 15.2)
    assert t.trade_date == date(2000, 1, 3)


def test_company_equity_purchases_are_recorded_as_such(setup):
    customers, _ = setup
    ana = customers.sign_in(ANA)
    t = customers.record(ana, 'AAPL', BUY, 4, date(2026, 5, 15), 217.17, company_equity=True)
    assert customers.transactions(ana)[0].company_equity
    assert customers.positions(ana)['AAPL'].avg_cost == pytest.approx(217.17)  # a normal purchase otherwise
    assert not customers.record(ana, 'AAPL', BUY, 1, date(2026, 6, 1), 200).company_equity
    with pytest.raises(InvalidInput):
        customers.record(ana, 'AAPL', SELL, 1, date(2026, 7, 1), 250, company_equity=True)
    assert t.id
