from dataclasses import replace
from datetime import UTC, date, datetime

import pandas as pd
import pytest

from stockanalyst.application.customers import CustomerService
from stockanalyst.application.portfolio import PortfolioService
from stockanalyst.application.service import TickerService
from stockanalyst.domain.customers import VerifiedIdentity
from stockanalyst.domain.errors import ExchangeRateNotLoaded
from stockanalyst.domain.models import CompanyInfo, Identity, MarketData
from stockanalyst.domain.portfolio import (
    BUY,
    SELL,
    DividendPayment,
    GrowthRates,
    Holding,
    OversoldError,
    PaymentTotals,
    PortfolioHistory,
    Position,
    ProjectedDividend,
    Projection,
    Transaction,
    cash_flows,
    chart_dates,
    dividends_collected,
    growth_rates,
    money_weighted_return,
    payment_totals,
    position,
    rate_on,
    shares_held,
    split_factor,
    unadjust,
    value_history,
    xirr,
)
from tests.fakes import FakeCustomerRepository, FakeRepository, daily_prices, snapshot

NOW = datetime(2026, 9, 27, 12, 0, tzinfo=UTC)


def tx(symbol, day, side, shares, price, id=None):
    return Transaction(symbol, date.fromisoformat(day), side, shares, price, id=id)


def series(values, start='2026-09-21'):
    return pd.Series(values, index=pd.date_range(start, periods=len(values), freq='D'), dtype=float)


# --- Positions -------------------------------------------------------------------


def test_average_cost_and_realized_gain():
    trades = [
        tx('A', '2026-01-01', BUY, 10, 10),
        tx('A', '2026-02-01', BUY, 10, 20),
        tx('A', '2026-03-01', SELL, 5, 30),
    ]
    pos = position('A', trades)
    assert pos.shares == 15
    assert pos.avg_cost == 15  # (100 + 200) / 20, unchanged by the sale
    assert pos.realized_gain == 75  # 5 x (30 - 15)
    assert pos.cost_basis == 225


def test_selling_everything_resets_the_position():
    trades = [tx('A', '2026-01-01', BUY, 10, 10), tx('A', '2026-02-01', SELL, 10, 12)]
    pos = position('A', trades)
    assert (pos.shares, pos.avg_cost, pos.realized_gain) == (0, None, 20)


def test_overselling_is_an_error():
    with pytest.raises(OversoldError):
        position('A', [tx('A', '2026-01-02', BUY, 1, 1), tx('A', '2026-01-01', SELL, 1, 1)])


def test_the_shares_held_are_told_without_what_adding_fractions_leaves():
    bought = [tx('A', '2026-01-01', BUY, 0.1, 1), tx('A', '2026-01-02', BUY, 0.2, 1)]
    with pytest.raises(OversoldError) as oversold:
        position('A', [*bought, tx('A', '2026-01-03', SELL, 0.5, 1)])
    assert oversold.value.values['held'] == 0.3


def test_same_day_purchase_before_sale():
    assert position('A', [tx('A', '2026-01-01', SELL, 1, 2), tx('A', '2026-01-01', BUY, 1, 1)]).shares == 0


# --- Over time ---------------------------------------------------------------------


def test_shares_held_follow_the_trades():
    index = pd.date_range('2026-09-20', '2026-09-26')
    held = shares_held(
        [tx('A', '2026-09-21', BUY, 10, 1), tx('A', '2026-09-24', SELL, 4, 1), tx('A', '2026-09-26', BUY, 1, 1)], index
    )
    assert held['A'].tolist() == [0, 10, 10, 10, 6, 6, 7]


def test_value_history_uses_shares_held_each_day_and_converts_currency():
    trades = [tx('US', '2026-09-22', BUY, 2, 100), tx('EU', '2026-09-21', BUY, 10, 5)]
    closes = {'US': series([100, 100, 110, 120]), 'EU': series([5, 6, 6, 6])}
    fx = {'US': series([0.9, 0.9, 0.8, 0.8]), 'EU': None}
    values = value_history(trades, closes, fx, today=date(2026, 9, 24))
    assert values['EU'].tolist() == [50, 60, 60, 60]
    assert values['US'].tolist() == [0, 180, 176, 192]  # 2 x close x rate, from the purchase on


def test_prices_are_carried_over_days_without_trading():
    trades = [tx('STOCK', '2026-09-21', BUY, 1, 10), tx('COIN', '2026-09-21', BUY, 1, 100)]
    closes = {'STOCK': series([10, 11]), 'COIN': series([100, 101, 102, 103])}  # stock stops trading
    values = value_history(trades, closes, {'STOCK': None, 'COIN': None}, today=date(2026, 9, 24))
    assert values['STOCK'].tolist() == [10, 11, 11, 11]


def test_cash_flows_convert_at_the_trade_date_rate():
    fx = {'US': series([0.9, 0.8, 0.7]), 'EU': None}
    flows = cash_flows(
        [tx('US', '2026-09-22', BUY, 1, 100), tx('US', '2026-09-23', SELL, 1, 100), tx('EU', '2026-09-22', BUY, 2, 5)],
        fx,
    )
    assert flows.loc['2026-09-22', 'US'] == pytest.approx(80)
    assert flows.loc['2026-09-23', 'US'] == pytest.approx(-70)
    assert flows.loc['2026-09-22', 'EU'] == 10


def test_rate_on_uses_the_last_known_rate():
    fx = series([0.9, 0.8], start='2026-09-21')
    assert rate_on(fx, date(2026, 9, 25)) == 0.8
    assert rate_on(fx, date(2026, 1, 1)) == 0.9  # before the first rate: the first one
    assert rate_on(None, date(2026, 1, 1)) == 1.0


def test_period_gain_excludes_money_added_during_the_period():
    values = pd.DataFrame({'A': [100.0, 110.0, 260.0]}, index=pd.date_range('2026-09-21', periods=3))
    flows = pd.DataFrame({'A': [100.0, 140.0]}, index=pd.to_datetime(['2026-09-01', '2026-09-23']))
    history = PortfolioHistory('EUR', [], values, flows)
    gain, ret = history.period_gain()
    assert gain == 20  # 260 - 100 - 140 added
    assert ret == pytest.approx(20 / 240)  # relative to 100 at the start + 140 added
    assert history.net_invested == 240
    assert history.invested_over_time.tolist() == [100, 100, 240]
    assert history.gain_over_time.tolist() == [0, 10, 20]


def test_charts_of_long_periods_have_a_point_a_week_up_to_the_last_date():
    dates = pd.bdate_range('2026-09-01', '2026-09-24').drop('2026-09-10')  # a Thursday without trading
    assert list(chart_dates(dates, 'max')) == list(
        pd.to_datetime(['2026-09-03', '2026-09-09', '2026-09-17', '2026-09-24'])
    )
    assert list(chart_dates(dates, '1y')) == list(dates)
    assert chart_dates(dates[:0], 'max').empty


# --- Dividends and splits ---------------------------------------------------------


def test_dividends_go_to_shares_held_the_day_before_the_ex_date():
    trades = [
        tx('A', '2026-01-10', BUY, 100, 10),
        tx('A', '2026-06-01', BUY, 50, 10),  # bought on the ex-date
        tx('A', '2026-08-01', SELL, 150, 12),
    ]
    dividends = {
        'A': pd.Series(
            [0.5, 0.4, 0.3, 0.2], index=pd.to_datetime(['2026-01-05', '2026-06-01', '2026-07-01', '2026-09-01'])
        )
    }
    paid = dividends_collected(trades, dividends, {'A': None})['A']
    assert paid.to_dict() == {
        pd.Timestamp('2026-06-01'): 40.0,  # 100 shares; the 50 bought that day don't count
        pd.Timestamp('2026-07-01'): 45.0,
    }  # 150 shares; nothing before buying or after selling


def test_cost_in_base_currency_uses_each_purchase_rate():
    from stockanalyst.domain.portfolio import in_base_currency, positions

    fx = {'US': series([0.9, 0.8]), 'EU': None}
    trades = [
        tx('US', '2026-09-21', BUY, 1, 100),
        tx('US', '2026-09-22', BUY, 1, 100),
        tx('EU', '2026-09-21', BUY, 2, 5),
    ]
    base = positions(in_base_currency(trades, fx))
    assert base['US'].cost_basis == pytest.approx(170)  # 90 + 80, not 2 x 100 at today's rate
    assert base['EU'].cost_basis == 10


def test_foreign_dividends_convert_at_the_ex_date_rate():
    dividends = {'US': pd.Series([1.0], index=pd.to_datetime(['2026-09-23']))}
    paid = dividends_collected([tx('US', '2026-09-01', BUY, 10, 100)], dividends, {'US': series([0.9, 0.8, 0.7])})
    assert paid.loc['2026-09-23', 'US'] == pytest.approx(7.0)


def test_unadjust_restores_prices_quoted_before_a_split():
    splits = pd.Series([2.0, 1.5], index=pd.to_datetime(['2026-09-22', '2026-09-24']))
    adjusted = series([10, 20, 20, 30])  # 21st .. 24th
    assert split_factor(splits, adjusted.index).tolist() == [3.0, 1.5, 1.5, 1.0]
    assert unadjust(adjusted, splits).tolist() == [30, 30, 30, 30]
    assert unadjust(adjusted, None).tolist() == [10, 20, 20, 30]


def test_gains_include_dividends():
    values = pd.DataFrame({'A': [100.0, 100.0, 100.0]}, index=pd.date_range('2026-09-21', periods=3))
    flows = pd.DataFrame({'A': [100.0]}, index=pd.to_datetime(['2026-09-01']))
    dividends = pd.DataFrame({'A': [3.0, 5.0]}, index=pd.to_datetime(['2026-06-01', '2026-09-22']))
    holding = Holding('A', Position('A', 10, 10), price=10)
    history = PortfolioHistory('EUR', [holding], values, flows, dividends)
    assert history.total_dividends == 8
    assert history.total_gain == 8  # value unchanged, dividends earned
    assert history.period_gain() == (5, pytest.approx(0.05))  # only the dividend inside the period
    assert history.gain_over_time.tolist() == [3, 8, 8]
    assert history.value_with_dividends.tolist() == [103, 108, 108]
    assert history.dividends_by_year.to_dict() == {2026: 8}


def test_total_gain_is_scrip_value_plus_price_gain_plus_dividends_plus_sales():
    # Bought 15 at 10, sold 5 at 12 (10 realized), received 2 scrip shares; price now 12; 5 in cash dividends.
    holding = Holding('A', Position('A', 12, 100 / 12), price=12, scrip_shares=2, base_cost=100)
    flows = pd.DataFrame({'A': [150.0, -60.0]}, index=pd.to_datetime(['2026-01-05', '2026-06-01']))
    dividends = pd.DataFrame({'A': [5.0]}, index=pd.to_datetime(['2026-03-01']))
    history = PortfolioHistory('EUR', [holding], pd.DataFrame(), flows, dividends)
    assert history.scrip_value == 24  # 2 free shares at 12
    assert history.purchased_gain == 20  # 10 purchased shares worth 120, paid 100
    assert history.realized_gain == pytest.approx(10)
    assert history.total_gain == 24 + 20 + 5 + 10


# --- Growth rates ----------------------------------------------------------------


def daily(points, end='2026-09-25'):
    """A daily series from the first of `points` ({date: value}) to `end`, each value carried forward."""
    sparse = pd.Series({pd.Timestamp(d): v for d, v in points.items()}, dtype=float)
    return sparse.reindex(pd.date_range(sparse.index[0], end)).ffill()


def dated(points):
    return pd.Series({pd.Timestamp(d): v for d, v in points.items()}, dtype=float)


def test_xirr_of_one_investment_is_its_annual_growth():
    assert xirr([(date(2024, 1, 1), -100), (date(2025, 1, 1), 110)]) == pytest.approx(0.10 * 365 / 366, abs=1e-3)
    assert xirr([(date(2023, 1, 1), -100), (date(2025, 1, 1), 121)]) == pytest.approx(0.10, abs=1e-3)
    assert xirr([(date(2025, 1, 1), -100), (date(2026, 1, 1), 80)]) == pytest.approx(-0.20)


def test_xirr_needs_money_in_and_out():
    assert xirr([(date(2025, 1, 1), -100)]) is None
    assert xirr([(date(2025, 1, 1), -100), (date(2026, 1, 1), 0)]) is None


def test_deposits_are_not_growth():
    # 1000 invested, a further 1000 half a year later; nothing moves in price.
    values = daily({'2025-03-01': 1000, '2025-09-01': 2000}, end='2026-03-01')
    flows = dated({'2025-03-01': 1000, '2025-09-01': 1000})
    assert money_weighted_return(values, flows, pd.Series(dtype=float)) == pytest.approx(0, abs=1e-9)


def test_cash_dividends_are_growth():
    values = daily({'2025-03-01': 1000}, end='2026-03-01')
    flows = dated({'2025-03-01': 1000})
    dividends = dated({'2026-03-01': 50, '2026-06-01': 50})  # the second one is after the valuation date
    assert money_weighted_return(values, flows, dividends) == pytest.approx(0.05)


def test_twelve_month_growth_starts_from_the_value_a_year_ago():
    # Bought at 1000 in 2024; worth 1500 a year before the valuation date; 500 more added since; now 2200.
    values = daily({'2024-01-10': 1000, '2025-06-01': 1500, '2026-03-01': 2000, '2026-09-01': 2200})
    flows = pd.DataFrame({'A': [1000.0, 500.0]}, index=pd.to_datetime(['2024-01-10', '2026-03-01']))
    growth = growth_rates(values, flows, pd.DataFrame())
    expected = xirr([(date(2025, 9, 25), -1500), (date(2026, 3, 1), -500), (date(2026, 9, 25), 2200)])
    assert growth.last_12_months == pytest.approx(expected)
    assert 0.10 < growth.last_12_months < 0.13  # 200 earned on 1500 all year plus 500 for about half of it
    assert growth.annualized == pytest.approx(
        xirr([(date(2024, 1, 10), -1000), (date(2026, 3, 1), -500), (date(2026, 9, 25), 2200)])
    )
    assert (growth.since, growth.as_of) == (date(2024, 1, 10), date(2026, 9, 25))
    # On net invested: a year ago 1500 worth on 1000 invested (gain 500); now 2200 on 1500 (gain 700).
    assert growth.last_12_months_on_invested == pytest.approx((700 - 500) / 1000)
    years = (date(2026, 9, 25) - date(2024, 1, 10)).days / 365
    assert growth.annualized_on_invested == pytest.approx((1 + 700 / 1500) ** (1 / years) - 1)


def test_no_twelve_month_growth_for_a_younger_portfolio():
    values = daily({'2026-03-01': 1000, '2026-09-01': 1100})
    growth = growth_rates(values, dated({'2026-03-01': 1000}), pd.Series(dtype=float))
    assert growth.last_12_months is None
    assert growth.annualized > 0.1  # 10% in under seven months


def test_sales_count_as_money_taken_out():
    # Bought 1000; worth 1200 a year later, when half is sold for 600; the rest worth 720 a year after: +20% a year.
    values = daily({'2024-09-25': 1000, '2025-09-25': 600, '2026-09-25': 720}, end='2026-09-25')
    flows = dated({'2024-09-25': 1000, '2025-09-25': -600})
    assert money_weighted_return(values, flows, pd.Series(dtype=float)) == pytest.approx(0.2, abs=1e-3)


# --- Service ---------------------------------------------------------------------


def priced_snapshot(symbol, close, currency):
    snap = snapshot(symbol, daily_prices(close=close))
    snap.info = CompanyInfo(
        identity=Identity(long_name=symbol, currency=currency),
        market_data=MarketData(current_price=close, previous_close=close),
    )
    return snap


@pytest.fixture
def services():
    repository = FakeRepository(clock=lambda: NOW)
    for snap in [
        priced_snapshot('TEF.MC', 4, 'EUR'),
        priced_snapshot('AAPL', 300, 'USD'),  # as stored by the loader
        priced_snapshot('IBE.MC', 20, 'EUR'),
        priced_snapshot('USDEUR=X', 0.5, 'EUR'),
    ]:
        repository.save(snap)
    tickers = TickerService(repository, clock=lambda: NOW)
    customers = CustomerService(FakeCustomerRepository(), tickers)
    return customers, PortfolioService(customers, tickers, base_currency='EUR', clock=lambda: NOW)


def test_history_values_everything_in_the_base_currency(services):
    customers, portfolio = services
    ana = customers.sign_in(VerifiedIdentity('google', 'sub-ana', 'ana@example.com'))
    customers.record(ana, 'TEF.MC', BUY, 100, date(2026, 9, 1), 4)
    customers.record(ana, 'AAPL', BUY, 2, date(2026, 9, 1), 300)
    customers.watch(ana, 'IBE.MC')  # observation only: not part of the portfolio

    assert portfolio.fx_symbols(['TEF.MC', 'AAPL']) == ['USDEUR=X']  # what the loader needs besides the stocks

    history = portfolio.history(ana, '1mo')
    assert [h.symbol for h in history.holdings] == ['TEF.MC', 'AAPL']  # 400 EUR, then 2 x 300 x 0.5 = 300 EUR
    assert [h.base_cost for h in history.holdings] == [400, 300]  # AAPL paid 600 USD at 0.5
    assert history.current_value == 700
    assert history.total.iloc[-1] == 700
    assert history.net_invested == 700  # AAPL bought at 600 USD = 300 EUR
    assert history.total_gain == 0
    assert history.values.index[0] == pd.Timestamp('2026-09-01')  # starts at the first purchase
    assert history.growth.annualized == pytest.approx(0, abs=1e-9)  # prices unchanged: no growth
    assert history.growth.last_12_months is None  # less than a year of history


@pytest.mark.parametrize('period', ['1y', '10y', 'max'])
def test_period_gain_counts_a_midweek_first_purchase_once(services, period):
    customers, portfolio = services
    ana = customers.sign_in(VerifiedIdentity('google', 'sub-ana', 'ana@example.com'))
    customers.record(ana, 'TEF.MC', BUY, 100, date(2026, 9, 2), 4)  # a Wednesday; still worth 4
    assert portfolio.history(ana, period).period_gain() == (0, 0)


def test_history_does_not_read_full_prices(services, monkeypatch):
    """Reading every price column of every stock made the portfolio slow: closes and splits are enough."""
    customers, portfolio = services
    ana = customers.sign_in(VerifiedIdentity('google', 'sub-ana', 'ana@example.com'))
    customers.record(ana, 'TEF.MC', BUY, 100, date(2026, 9, 1), 4)
    customers.record(ana, 'AAPL', BUY, 2, date(2026, 9, 1), 300)

    def full_read(symbol):
        raise AssertionError(f'read the full prices of {symbol}')

    monkeypatch.setattr(customers.tickers.repository, 'prices', full_read)
    assert portfolio.history(ana, '1mo').current_value == 700


def test_no_transactions_no_history(services):
    customers, portfolio = services
    ana = customers.sign_in(VerifiedIdentity('google', 'sub-ana', 'ana@example.com'))
    customers.watch(ana, 'TEF.MC')
    assert portfolio.history(ana, '1y') is None


def test_fx_symbols(services):
    _, portfolio = services
    assert portfolio.fx_symbol('USD') == 'USDEUR=X'
    assert portfolio.fx_symbol('GBp') == 'GBPEUR=X'
    assert portfolio.fx_symbol('EUR') is None


# --- Cash and scrip dividends ------------------------------------------------------


def test_payments_take_the_customers_kind_and_default_to_cash():
    from stockanalyst.domain.portfolio import CASH, SCRIP, dividend_payments, payments_frame

    trades = [tx('A', '2026-01-10', BUY, 100, 10)]
    dividends = {'A': pd.Series([0.5, 0.4], index=pd.to_datetime(['2026-06-01', '2026-12-01']))}
    payments = dividend_payments(trades, dividends, {'A': None}, {('A', date(2026, 12, 1)): SCRIP})
    assert [(p.ex_date, p.shares, p.amount, p.kind) for p in payments] == [
        (date(2026, 6, 1), 100, 50, CASH),
        (date(2026, 12, 1), 100, 40, SCRIP),
    ]
    assert payments_frame(payments, SCRIP)['A'].tolist() == [40]
    assert payments_frame(payments)['A'].sum() == 90


def test_only_cash_dividends_are_collected(services):
    from stockanalyst.domain.portfolio import SCRIP

    customers, portfolio = services
    ana = customers.sign_in(VerifiedIdentity('google', 'sub-ana', 'ana@example.com'))
    customers.record(ana, 'TEF.MC', BUY, 100, date(2026, 9, 1), 4)
    portfolio.tickers.repository.dividends = lambda symbol: (
        pd.Series(  # two payments while holding
            [0.2, 0.3], index=pd.to_datetime(['2026-09-10', '2026-09-20'])
        )
        if symbol == 'TEF.MC'
        else pd.Series(dtype=float)
    )
    customers.set_dividend_kind(ana, 'tef.mc', date(2026, 9, 20), SCRIP)

    history = portfolio.history(ana, '1mo')
    assert history.total_dividends == pytest.approx(20)  # the cash one only
    assert history.scrip_dividends == pytest.approx(30)  # worth of the scrip one, not collected
    assert [p.kind for p in history.payments] == ['cash', 'scrip']
    assert history.holdings[0].dividends == pytest.approx(20)


def test_scrip_shares_are_free(services):
    customers, portfolio = services
    ana = customers.sign_in(VerifiedIdentity('google', 'sub-ana', 'ana@example.com'))
    customers.record(ana, 'TEF.MC', BUY, 100, date(2026, 9, 1), 4)
    portfolio.tickers.repository.dividends = lambda symbol: (
        pd.Series([0.2], index=pd.to_datetime(['2026-09-10'])) if symbol == 'TEF.MC' else pd.Series(dtype=float)
    )
    customers.record(ana, 'TEF.MC', BUY, 5, date(2026, 9, 20), 4)  # 20, the 20 dividend taken as shares

    history = portfolio.history(ana, '1mo')  # suggested as scrip
    [tef] = history.holdings
    assert tef.shares == 105 and tef.scrip_shares == 5
    assert history.net_invested == 400  # the scrip lot is not money invested
    assert tef.position.avg_cost == pytest.approx(400 / 105)  # free shares lower the average cost
    assert history.total_dividends == 0  # nothing collected in cash
    assert history.total_gain == pytest.approx(105 * 4 - 400)  # the 20 shows up as 5 more shares
    assert history.scrip_value == 20 and history.purchased_gain == 0 and history.realized_gain == 0
    assert portfolio.positions(ana)['TEF.MC'].avg_cost == pytest.approx(400 / 105)

    customers.set_dividend_kind(ana, 'TEF.MC', date(2026, 9, 10), 'cash')  # it was cash after all
    history = portfolio.history(ana, '1mo')
    assert history.net_invested == 420 and history.total_dividends == pytest.approx(20)
    assert history.holdings[0].scrip_shares == 0
    assert history.total_gain == pytest.approx(105 * 4 + 20 - 420)


def test_recorded_scrip_dividend_shares_are_free_and_mark_the_dividend(services):
    customers, portfolio = services
    ana = customers.sign_in(VerifiedIdentity('google', 'sub-ana', 'ana@example.com'))
    customers.record(ana, 'TEF.MC', BUY, 100, date(2026, 9, 1), 4)
    portfolio.tickers.repository.dividends = lambda symbol: (
        pd.Series([0.2], index=pd.to_datetime(['2026-09-10'])) if symbol == 'TEF.MC' else pd.Series(dtype=float)
    )
    t = customers.record(ana, 'TEF.MC', BUY, 3, date(2026, 9, 20), 4, scrip_dividend=True)  # far below the 20
    assert t.scrip_dividend and customers.transactions(ana)[1].scrip_dividend

    history = portfolio.history(ana, '1mo')
    [payment] = history.payments
    assert (payment.kind, payment.source) == ('scrip', 'recorded')
    assert history.total_dividends == 0 and history.net_invested == 400
    assert history.holdings[0].scrip_shares == 3
    assert portfolio.scrip_purchase_ids(ana) == {t.id}

    customers.set_dividend_kind(ana, 'TEF.MC', date(2026, 9, 10), 'cash')  # the recorded shares win
    assert portfolio.history(ana, '1mo').payments[0].kind == 'scrip'


def test_scrip_dividend_is_a_plain_receipt_of_shares(services):
    customers, _ = services
    ana = customers.sign_in(VerifiedIdentity('google', 'sub-ana', 'ana@example.com'))
    customers.record(ana, 'TEF.MC', BUY, 100, date(2026, 9, 1), 4)
    with pytest.raises(ValueError):
        customers.record(ana, 'TEF.MC', SELL, 1, date(2026, 9, 20), 4, scrip_dividend=True)
    with pytest.raises(ValueError):
        customers.record(ana, 'TEF.MC', BUY, 1, date(2026, 9, 20), 4, company_equity=True, scrip_dividend=True)


def test_recorded_scrip_marks_the_nearest_dividend_and_is_not_suggested():
    from stockanalyst.domain.portfolio import dividend_payments, recorded_scrip, suggest_scrip

    trades = [tx('A', '2025-01-02', BUY, 1000, 10), replace(tx('A', '2026-03-05', BUY, 20, 10), scrip_dividend=True)]
    dividends = {'A': pd.Series([0.2, 0.2], index=pd.to_datetime(['2026-02-01', '2026-03-01']))}
    assert recorded_scrip(trades, dividends) == {('A', date(2026, 3, 1))}
    assert suggest_scrip(trades, dividends) == set()
    assert [(p.kind, p.source) for p in dividend_payments(trades, dividends, {'A': None})] == [
        ('cash', 'default'),
        ('scrip', 'recorded'),
    ]
    late = [trades[0], replace(trades[1], trade_date=date(2026, 6, 1))]  # 92 days after: no dividend marked
    assert recorded_scrip(late, dividends) == set()


def test_dividend_kind_is_validated(services):
    customers, _ = services
    ana = customers.sign_in(VerifiedIdentity('google', 'sub-ana', 'ana@example.com'))
    customers.watch(ana, 'TEF.MC')
    with pytest.raises(ValueError):
        customers.set_dividend_kind(ana, 'TEF.MC', date(2026, 9, 20), 'shares')
    with pytest.raises(ValueError):
        customers.set_dividend_kind(ana, 'AAPL', date(2026, 9, 20), 'scrip')  # not one of her tickers


# --- Scrip suggestions -------------------------------------------------------------


def scrip_case():
    trades = [
        tx('A', '2025-01-02', BUY, 1000, 10),
        tx('A', '2026-02-20', BUY, 20, 9.5),  # ~ the 200 dividend of 2026-02-01, 19 days later: scrip
        tx('A', '2026-06-25', BUY, 5000, 10),
    ]  # large purchase after the June dividend: not scrip
    dividends = {'A': pd.Series([0.2, 0.2, 0.2], index=pd.to_datetime(['2026-02-01', '2026-06-01', '2026-11-01']))}
    return trades, dividends


def test_small_purchase_after_a_dividend_suggests_scrip():
    from stockanalyst.domain.portfolio import dividend_payments, suggest_scrip

    trades, dividends = scrip_case()
    assert suggest_scrip(trades, dividends) == {('A', date(2026, 2, 1))}
    payments = dividend_payments(trades, dividends, {'A': None})
    assert [(p.ex_date, p.kind, p.source) for p in payments] == [
        (date(2026, 2, 1), 'scrip', 'suggested'),
        (date(2026, 6, 1), 'cash', 'default'),
        (date(2026, 11, 1), 'cash', 'default'),
    ]


def test_company_equity_purchase_is_not_suggested_as_scrip():
    from stockanalyst.domain.portfolio import suggest_scrip

    trades, dividends = scrip_case()
    trades = [replace(t, company_equity=True) if t.trade_date > trades[0].trade_date else t for t in trades]
    assert suggest_scrip(trades, dividends) == set()


def test_customer_choice_overrides_the_suggestion():
    from stockanalyst.domain.portfolio import dividend_payments

    trades, dividends = scrip_case()
    payments = dividend_payments(trades, dividends, {'A': None}, {('A', date(2026, 2, 1)): 'cash'})
    assert (payments[0].kind, payments[0].source) == ('cash', 'customer')


def test_purchase_outside_the_window_is_not_scrip():
    from stockanalyst.domain.portfolio import suggest_scrip

    trades, dividends = scrip_case()
    late = [trades[0], tx('A', '2026-04-15', BUY, 20, 9.5)]  # 73 days after the February dividend
    assert suggest_scrip(late, dividends) == set()


def test_a_purchase_marks_only_the_nearest_dividend():
    from stockanalyst.domain.portfolio import suggest_scrip

    trades = [tx('A', '2025-01-02', BUY, 1000, 10), tx('A', '2026-03-05', BUY, 20, 10)]
    dividends = {'A': pd.Series([0.2, 0.2], index=pd.to_datetime(['2026-02-01', '2026-03-01']))}
    assert suggest_scrip(trades, dividends) == {('A', date(2026, 3, 1))}


def test_scrip_purchases_are_the_small_lots_of_scrip_dividends():
    from stockanalyst.domain.portfolio import dividend_payments, scrip_purchases

    trades, dividends = scrip_case()
    trades = [replace(t, id=i) for i, t in enumerate(trades, 1)]
    payments = dividend_payments(trades, dividends, {'A': None})
    assert scrip_purchases(trades, payments) == {2}  # the 20 shares after the February dividend
    # A dividend the customer marks as scrip claims its small lot even below the suggestion's ratio.
    partial = [*trades[:2], replace(trades[1], id=4, trade_date=date(2026, 6, 10), shares=5)]
    payments = dividend_payments(partial, dividends, {'A': None}, {('A', date(2026, 6, 1)): 'scrip'})
    assert scrip_purchases(partial, payments) == {2, 4}
    # Marked as cash: its lot is an ordinary purchase again.
    payments = dividend_payments(trades, dividends, {'A': None}, {('A', date(2026, 2, 1)): 'cash'})
    assert scrip_purchases(trades, payments) == set()


def scrip_ids(trades, dividends, kinds=None):
    from stockanalyst.domain.portfolio import dividend_payments, scrip_purchases

    trades = [replace(t, id=i) for i, t in enumerate(trades, 1)]
    return scrip_purchases(trades, dividend_payments(trades, dividends, {}, kinds))


def test_a_scrip_dividend_claims_only_the_purchase_closest_to_its_amount():
    trades, dividends = scrip_case()  # a 200 dividend on 2026-02-01
    others = [
        tx('A', '2026-02-03', BUY, 1, 9.5),  # tiny: nearer in time, but not worth the dividend
        tx('A', '2026-02-10', BUY, 28, 9.5),
    ]  # also within the ratio, but further from 200 than the 190
    assert scrip_ids([*trades, *others], dividends) == {2}
    assert scrip_ids([*trades, *others], dividends, {('A', date(2026, 2, 1)): 'scrip'}) == {2}


def test_company_equity_purchase_is_never_scrip_shares():
    trades, dividends = scrip_case()
    trades[1] = replace(trades[1], company_equity=True)
    assert scrip_ids(trades, dividends, {('A', date(2026, 2, 1)): 'scrip'}) == set()


def test_a_dividend_with_recorded_scrip_shares_claims_no_other_purchase():
    trades, dividends = scrip_case()
    recorded = tx('A', '2026-02-15', BUY, 20, 10)
    assert scrip_ids([*trades, replace(recorded, scrip_dividend=True)], dividends) == {4}


def test_a_missing_exchange_rate_is_an_error_not_a_rate_of_1(services):
    customers, portfolio = services
    ana = customers.sign_in(VerifiedIdentity('google', 'sub-ana', 'ana@example.com'))
    customers.record(ana, 'AAPL', BUY, 2, date(2026, 9, 1), 300)
    del portfolio.tickers.repository.saved['USDEUR=X']
    with pytest.raises(ExchangeRateNotLoaded, match='USDEUR=X'):
        portfolio.history(ana, '1mo')
    with pytest.raises(ExchangeRateNotLoaded):
        portfolio.dividend_projection(ana)
    assert portfolio.scrip_purchase_ids(ana) == set()  # the transaction list needs no rates
    with pytest.raises(ValueError):
        rate_on(pd.Series(dtype=float), date(2026, 9, 1))


def test_received_by_year_includes_cash_and_scrip():
    from stockanalyst.domain.portfolio import DividendPayment

    payments = [
        DividendPayment('A', date(2025, 6, 1), 10, 1, 10.0, 'cash'),
        DividendPayment('A', date(2025, 12, 1), 10, 1, 12.0, 'scrip'),
        DividendPayment('B', date(2026, 3, 1), 5, 1, 5.0, 'cash'),
    ]
    history = PortfolioHistory(
        'EUR',
        [],
        pd.DataFrame(),
        pd.DataFrame(),
        pd.DataFrame({'A': [10.0]}, index=pd.to_datetime(['2025-06-01'])),
        payments,
    )
    by_year = history.received_by_year
    assert by_year.sum(axis=1).to_dict() == {2025: 22.0, 2026: 5.0}  # cash and scrip
    assert by_year.loc[2025, ('A', 'scrip')] == 12
    assert history.dividends_by_year.to_dict() == {2025: 10.0}  # collected: cash only


# --- Future dividends --------------------------------------------------------------


def test_projection_repeats_last_years_dividends_on_current_shares():
    from stockanalyst.domain.portfolio import project_dividends

    dividends = {
        'A': pd.Series([0.1, 0.2, 0.3], index=pd.to_datetime(['2025-06-01', '2025-12-01', '2026-06-01'])),
        'US': pd.Series([1.0], index=pd.to_datetime(['2026-03-10'])),
    }
    projected = project_dividends({'A': 100, 'US': 10, 'SOLD': 0}, dividends, {'US': 0.9}, date(2026, 9, 27), years=1)
    assert [(p.symbol, p.ex_date, p.amount) for p in projected] == [  # to the end of 2027
        ('A', date(2026, 12, 1), 20.0),  # the 2025-06-01 one is older than 12 months
        ('US', date(2027, 3, 10), pytest.approx(9.0)),  # 10 x 1.0 USD at 0.9
        ('A', date(2027, 6, 1), pytest.approx(30.0)),
        ('A', date(2027, 12, 1), 20.0),  # December of the last projected year included
    ]
    two_years = project_dividends({'A': 100}, dividends, {}, date(2026, 9, 27), years=2)
    assert two_years[-1].ex_date == date(2028, 12, 1)


def test_projection_grouped_by_month_and_year():
    from stockanalyst.domain.portfolio import ProjectedDividend, group_projection

    projected = [
        ProjectedDividend('A', date(2026, 12, 1), 1, 1, 20.0),
        ProjectedDividend('B', date(2026, 12, 15), 1, 1, 5.0),
        ProjectedDividend('A', date(2027, 6, 1), 1, 1, 30.0),
    ]
    months = group_projection(projected, 'month', date(2026, 9, 27))
    assert len(months) == 16  # Sep 2026 .. Dec 2027, empty months included
    assert months.loc[pd.Period('2026-12'), 'A'] == 20 and months.loc[pd.Period('2026-12'), 'B'] == 5
    years = group_projection(projected, 'year', date(2026, 9, 27))
    assert years.sum(axis=1).to_dict() == {pd.Period('2026'): 25.0, pd.Period('2027'): 30.0}


def test_service_projects_dividends_of_current_holdings(services):
    customers, portfolio = services
    ana = customers.sign_in(VerifiedIdentity('google', 'sub-ana', 'ana@example.com'))
    customers.record(ana, 'TEF.MC', BUY, 100, date(2026, 1, 5), 4)
    customers.record(ana, 'AAPL', BUY, 2, date(2026, 1, 5), 300)
    portfolio.tickers.repository.dividends = lambda symbol: (
        pd.Series([0.3], index=pd.to_datetime(['2026-06-16']))
        if symbol in ('TEF.MC', 'AAPL')
        else pd.Series(dtype=float)
    )
    projected = portfolio.dividend_projection(ana, years=1)
    assert [(p.symbol, p.ex_date, p.amount) for p in projected] == [  # clock: 27 Sep 2026, so to Dec 2027
        ('AAPL', date(2027, 6, 16), pytest.approx(0.3)),  # 2 x 0.3 USD x 0.5
        ('TEF.MC', date(2027, 6, 16), pytest.approx(30.0)),
    ]


# --- Recording a purchase updates the daily value -----------------------------------


def test_new_purchase_updates_the_daily_value(services):
    customers, portfolio = services
    ana = customers.sign_in(VerifiedIdentity('google', 'sub-ana', 'ana@example.com'))
    customers.record(ana, 'TEF.MC', BUY, 100, date(2026, 6, 1), 4)
    before = portfolio.history(ana, '1y')

    customers.record(ana, 'TEF.MC', BUY, 50, date(2026, 8, 3), 4)  # more of a stock already held
    customers.record(ana, 'IBE.MC', BUY, 10, date(2026, 9, 1), 20)  # a new stock
    after = portfolio.history(ana, '1y')

    change = after.total - before.total.reindex(after.total.index).fillna(0)
    assert (change[change.index < '2026-08-03'] == 0).all()  # history before is unchanged
    assert (change[(change.index >= '2026-08-03') & (change.index < '2026-09-01')] == 200).all()  # 50 x 4
    assert (change[change.index >= '2026-09-01'] == 400).all()  # + 10 x 20
    assert after.total.iloc[-1] == after.current_value == before.current_value + 400  # latest day = current value
    assert after.net_invested == before.net_invested + 400
    assert sorted(after.values.columns) == ['IBE.MC', 'TEF.MC']


def test_purchase_after_the_valuation_date_counts_on_it(services):
    customers, portfolio = services
    ana = customers.sign_in(VerifiedIdentity('google', 'sub-ana', 'ana@example.com'))
    customers.record(ana, 'TEF.MC', BUY, 100, date(2026, 6, 1), 4)
    customers.record(ana, 'IBE.MC', BUY, 10, NOW.date(), 20)  # today (Sunday); latest prices are Friday's
    history = portfolio.history(ana, '1mo')
    assert history.as_of == date(2026, 9, 25)
    assert history.values.index[-1] == pd.Timestamp('2026-09-25')
    assert history.values['IBE.MC'].iloc[-1] == 200 and history.values['IBE.MC'].iloc[-2] == 0
    assert history.total.iloc[-1] == history.current_value == 600
    assert history.period_gain()[0] == 0  # the 200 bought is not counted as gain


def test_portfolio_is_valued_at_the_latest_date_all_holdings_have_a_price(services):
    customers, portfolio = services
    ana = customers.sign_in(VerifiedIdentity('google', 'sub-ana', 'ana@example.com'))
    customers.record(ana, 'TEF.MC', BUY, 10, date(2026, 9, 1), 4)
    customers.record(ana, 'IBE.MC', BUY, 10, date(2026, 9, 1), 20)
    repo = portfolio.tickers.repository
    lagging = repo.saved['IBE.MC'].prices
    repo.saved['IBE.MC'].prices = lagging[lagging.index <= '2026-09-23']  # IBE: no prices after Wednesday
    tef = repo.saved['TEF.MC'].prices
    tef.loc[tef.index > '2026-09-23', 'close'] = 5.0  # TEF: newer prices, different

    history = portfolio.history(ana, '1mo')
    assert history.as_of == date(2026, 9, 23)  # not Friday: IBE stops earlier
    assert history.values.index[-1] == pd.Timestamp('2026-09-23')
    assert {h.symbol: h.price for h in history.holdings} == {'IBE.MC': 20, 'TEF.MC': 4}  # closes on the 23rd
    assert history.current_value == history.total.iloc[-1] == 240
    assert history.waiting_for == {'IBE.MC': date(2026, 9, 23)}
    assert portfolio.tickers.last_price_date('TEF.MC') == date(2026, 9, 25)  # the download date plays no part


# --- Stock splits ------------------------------------------------------------------


def test_a_split_adds_the_shares_it_creates_at_no_cost():
    from stockanalyst.domain.portfolio import split_transactions

    trades = [tx('A', '2026-01-10', BUY, 800, 12), tx('A', '2026-10-09', BUY, 10, 10)]  # bought on the split day
    splits = {'A': pd.Series([1.2], index=pd.to_datetime(['2026-10-09']))}
    [split] = split_transactions(trades, splits)
    assert (split.trade_date, split.side, split.shares, split.price, split.split_ratio) == (
        date(2026, 10, 9),
        BUY,
        160,
        0,
        1.2,
    )  # 800 held the day before x 1.2
    pos = position('A', [*trades, split])
    assert pos.shares == 970 and pos.avg_cost == pytest.approx((9600 + 100) / 970)


def test_splits_round_down_to_whole_shares_and_apply_one_after_another():
    from stockanalyst.domain.portfolio import split_transactions

    trades = [tx('A', '2020-01-10', BUY, 6000, 3)]
    splits = {'A': pd.Series([1.043478, 2.0], index=pd.to_datetime(['2020-11-16', '2021-05-01']))}
    assert [(t.side, t.shares) for t in split_transactions(trades, splits)] == [(BUY, 260), (BUY, 6260)]
    fractional = [tx('A', '2020-01-10', BUY, 4.5, 3)]  # fractional holdings are kept exact
    assert split_transactions(fractional, splits)[0].shares == pytest.approx(4.5 * 0.043478)


def test_a_reverse_split_removes_shares_and_keeps_the_cost():
    from stockanalyst.domain.portfolio import split_transactions

    trades = [tx('A', '2026-01-10', BUY, 5, 10)]
    [split] = split_transactions(trades, {'A': pd.Series([0.5], index=pd.to_datetime(['2026-03-01']))})
    assert (split.side, split.shares) == (SELL, 3)  # 2.5 rounds down to 2
    pos = position('A', [*trades, split])
    assert pos.shares == 2 and pos.avg_cost == 25 and pos.realized_gain == 0


def test_splits_before_buying_or_after_selling_everything_add_nothing():
    from stockanalyst.domain.portfolio import split_transactions

    trades = [tx('A', '2026-01-10', BUY, 5, 10), tx('A', '2026-02-10', SELL, 5, 10)]
    splits = {'A': pd.Series([4.0, 2.0], index=pd.to_datetime(['2025-01-01', '2026-03-01']))}
    assert split_transactions(trades, splits) == []


def test_customer_transactions_include_split_shares(services):
    customers, portfolio = services
    repository = portfolio.tickers.repository
    prices = repository.saved['TEF.MC'].prices.copy()
    prices.loc[pd.Timestamp('2026-09-10'), 'stock_splits'] = 2.0
    repository.saved['TEF.MC'] = replace(repository.saved['TEF.MC'], prices=prices)
    ana = customers.sign_in(VerifiedIdentity('google', 'sub-ana', 'ana@example.com'))
    customers.record(ana, 'TEF.MC', BUY, 100, date(2026, 9, 1), 4)

    assert [(t.trade_date, t.side, t.shares, t.split) for t in customers.transactions(ana)] == [
        (date(2026, 9, 1), BUY, 100, False),
        (date(2026, 9, 10), BUY, 100, True),
    ]
    assert customers.portfolio(ana)[0].shares == 200
    customers.record(ana, 'TEF.MC', SELL, 150, date(2026, 9, 20), 2)  # needs the split shares
    with pytest.raises(OversoldError):  # the split shares can't cover it without
        customers.delete_transaction(ana, 1)  # the purchase that earned them
    history = portfolio.history(ana, '1mo')
    assert history.holdings[0].shares == 50
    assert history.net_invested == 400 - 300  # the split shares cost nothing


# --- Figures of the pages ------------------------------------------------------------


def frame(rows):
    """{day: {symbol: amount}} as dates x symbols."""
    return pd.DataFrame.from_dict({pd.Timestamp(day): amounts for day, amounts in rows.items()}, orient='index')


def held(symbol, shares, price, previous_close=None, **changes):
    return Holding(symbol, Position(symbol, shares, 1.0), price=price, previous_close=previous_close, **changes)


def payment(symbol, day, amount, kind='cash', source='default'):
    return DividendPayment(symbol, date.fromisoformat(day), 1.0, amount, amount, kind, source)


def test_rates_of_a_portfolio():
    history = PortfolioHistory(
        'EUR',
        [held('A', 10, 11, 10), held('B', 5, 18, 20)],
        frame({'2026-09-24': {'A': 200}}),
        flows=frame({'2026-01-01': {'A': 100, 'B': 60}}),
        dividends=frame({'2026-05-01': {'A': 10}}),
    )
    assert (history.current_value, history.day_change) == (200, 0)
    assert history.day_return == 0
    assert history.total_return == pytest.approx(50 / 160)  # 200 + 10 - 160
    assert history.dividend_yield == pytest.approx(10 / 200)
    assert [history.weight(h) for h in history.holdings] == [0.55, 0.45]


def test_rates_that_cannot_be_worked_out():
    empty = PortfolioHistory('EUR', [], pd.DataFrame(), flows=pd.DataFrame())
    assert (empty.day_return, empty.total_return, empty.dividend_yield) == (None, None, None)
    assert (empty.stocks_shown, empty.all_stocks, empty.dividend_payers) == ([], [], [])
    assert empty.received_by_form.empty and empty.received_per_year.empty
    cashed_out = PortfolioHistory('EUR', [held('A', 1, None)], pd.DataFrame(), flows=frame({'2026-01-01': {'A': -20}}))
    assert cashed_out.total_return is None  # more taken out than put in
    assert cashed_out.weight(cashed_out.holdings[0]) is None


def test_order_of_the_stocks():
    history = PortfolioHistory(
        'EUR',
        [held('B', 1, 30), held('C', 1, 20)],
        values=frame(
            {'2026-09-23': {'A': 5, 'B': 30, 'C': 20, 'OLD': 0}, '2026-09-24': {'A': 0, 'B': 30, 'C': 20, 'OLD': 0}}
        ),
        flows=frame({'2020-01-01': {'A': 1, 'B': 1, 'C': 1, 'OLD': 1}}),
    )
    assert history.stocks_shown == ['B', 'C', 'A']  # OLD was sold before the period
    assert history.all_stocks == ['B', 'C', 'A', 'OLD']


def test_yearly_dividends_by_payer_and_form():
    history = PortfolioHistory(
        'EUR',
        [],
        pd.DataFrame(),
        pd.DataFrame(),
        payments=[
            payment('A', '2025-05-01', 10),
            payment('B', '2025-06-01', 30, 'scrip'),
            payment('A', '2026-05-01', 15),
        ],
    )
    assert history.dividend_payers == ['B', 'A']
    assert history.received_by_form.to_dict('index') == {
        2025: {'cash': 10, 'scrip': 30},
        2026: {'cash': 15, 'scrip': 0},
    }
    assert history.received_per_year.to_dict() == {2025: 40, 2026: 15}


def test_totals_of_the_payments_shown():
    payments = [
        payment('A', '2025-05-01', 10),
        payment('B', '2025-06-01', 30, 'scrip', 'suggested'),
        payment('B', '2026-06-01', 5, 'scrip', 'recorded'),
    ]
    assert payment_totals(payments) == PaymentTotals(payments=3, cash=10, scrip=35, suggested=1)
    assert payment_totals([]) == PaymentTotals(0, 0, 0, 0)


def test_figures_of_the_projection():
    expected = [
        ProjectedDividend('A', date(2026, 12, 1), 1, 1, 20.0),
        ProjectedDividend('B', date(2027, 9, 27), 1, 1, 50.0),
        ProjectedDividend('A', date(2027, 12, 1), 1, 1, 20.0),
    ]
    projection = Projection(expected, date(2026, 9, 27), current_value=1000.0)
    assert (projection.total, projection.next_12_months, projection.forward_yield) == (
        90,
        70,
        0.07,
    )  # 365 days included
    assert (projection.next_payment, projection.end) == (expected[0], date(2027, 12, 31))
    assert list(projection.grouped('year').columns) == ['B', 'A']
    assert projection.per_period('year').to_list() == [20, 70]


def test_projection_without_dividends_or_value():
    nothing = Projection([], date(2026, 9, 27), current_value=0.0)
    assert (nothing.total, nothing.next_12_months, nothing.forward_yield, nothing.next_payment) == (0, 0, None, None)


def test_a_growth_rate_says_whether_it_is_of_less_than_a_year():
    recent = GrowthRates(None, 0.5, since=date(2026, 1, 1), as_of=date(2026, 9, 25))
    assert recent.under_a_year and recent.year_ago == date(2025, 9, 25)
    assert not replace(recent, since=date(2025, 9, 25)).under_a_year
