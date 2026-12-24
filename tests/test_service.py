from dataclasses import replace
from datetime import UTC, datetime

import pandas as pd
import pytest

from stockanalyst.application.loader import TickerLoader
from stockanalyst.application.service import TickerService
from stockanalyst.domain.errors import StorageUnavailable, TickerNotFound
from stockanalyst.domain.models import MarketData
from tests.fakes import FakeProvider, FakeRepository, daily_prices, snapshot

NOW = datetime(2026, 9, 27, 12, 0, tzinfo=UTC)


def make_service(repository=None):
    repository = repository or FakeRepository(clock=lambda: NOW)
    return TickerService(repository, clock=lambda: NOW), repository


def test_update_stores_snapshot():
    repo = FakeRepository(clock=lambda: NOW)
    TickerLoader(repo, FakeProvider({'TEF.MC': snapshot('TEF.MC')})).update('TEF.MC')
    assert repo.company_info('TEF.MC').display_name('TEF.MC') == 'TEF.MC Inc.'
    assert repo.last_updated('TEF.MC') == NOW


def test_update_unknown_symbol_raises_and_stores_nothing():
    repo = FakeRepository()
    with pytest.raises(TickerNotFound):
        TickerLoader(repo, FakeProvider()).update('NOPE')
    assert repo.saved == {}


def test_failed_download_keeps_stored_data():
    repo = FakeRepository(clock=lambda: NOW)
    repo.save(snapshot('TEF.MC'))
    with pytest.raises(ConnectionError):
        TickerLoader(repo, FakeProvider(error=ConnectionError('offline'))).update('TEF.MC')
    assert repo.last_updated('TEF.MC') == NOW


def usd_snapshot(symbol):
    snap = snapshot(symbol)
    snap.info = replace(snap.info, identity=replace(snap.info.identity, currency='USD'))
    return snap


def test_load_new_downloads_a_missing_ticker_and_its_exchange_rate():
    repo = FakeRepository(clock=lambda: NOW)
    provider = FakeProvider({'AAPL': usd_snapshot('AAPL'), 'USDEUR=X': snapshot('USDEUR=X')})
    TickerLoader(repo, provider, base_currency='EUR').load_new('AAPL')
    assert provider.fetched == ['AAPL', 'USDEUR=X']


def test_load_new_does_not_download_what_is_stored():
    repo = FakeRepository(clock=lambda: NOW)
    repo.save(usd_snapshot('AAPL'))
    repo.save(snapshot('USDEUR=X'))
    provider = FakeProvider()
    TickerLoader(repo, provider).load_new('AAPL')
    assert provider.fetched == []


def test_load_new_unknown_symbol_raises_and_a_missing_rate_is_not_fatal():
    repo = FakeRepository()
    with pytest.raises(TickerNotFound):
        TickerLoader(repo, FakeProvider()).load_new('NOPE')
    TickerLoader(repo, FakeProvider({'AAPL': usd_snapshot('AAPL')})).load_new('AAPL')  # no USDEUR=X: only logged
    assert 'AAPL' in repo.saved and 'USDEUR=X' not in repo.saved


def test_service_only_reads_what_is_stored():
    service, repo = make_service()
    assert service.last_updated('TEF.MC') is None  # not loaded: the service does not download it
    repo.save(snapshot('TEF.MC'))
    assert service.last_updated('TEF.MC') == NOW
    assert not hasattr(service, 'provider')


def test_storage_errors_propagate():
    class DownRepository(FakeRepository):
        def last_updated(self, symbol):
            raise StorageUnavailable('database is down')

    service, _ = make_service(DownRepository())
    with pytest.raises(StorageUnavailable):
        service.last_updated('TEF.MC')


def test_daily_closes_and_splits():
    service, repo = make_service()
    prices = daily_prices('2026-09-21', '2026-09-25')
    prices['close'] = [10.0, 11.0, 12.0, 6.0, 7.0]
    prices.loc['2026-09-24', 'stock_splits'] = 2.0
    repo.save(snapshot('TEF.MC', prices))
    closes, splits = service.daily_closes('TEF.MC'), service.splits('TEF.MC')
    assert closes.tolist() == [10, 11, 12, 6, 7]
    assert closes.index.equals(prices.index)
    assert splits.to_dict() == {pd.Timestamp('2026-09-24'): 2.0}  # only the days with a split


def test_daily_closes_and_splits_of_a_ticker_that_is_not_stored_are_empty():
    service, _ = make_service()
    for series in (service.daily_closes('NOPE'), service.splits('NOPE')):
        assert series.empty and series.dtype == float
        assert isinstance(series.index, pd.DatetimeIndex)
    assert service.close_on('NOPE', NOW.date()) is None


def test_price_history_uses_service_clock():
    service, repo = make_service()
    repo.save(snapshot('TEF.MC'))
    history = service.price_history('TEF.MC', '1mo')
    assert history.index[0] >= datetime(2026, 8, 27)
    assert 'dividends' not in history.columns


def test_moving_averages_start_on_the_date_asked_for():
    service, repo = make_service()
    repo.save(snapshot('TEF.MC'))
    averages = service.moving_averages('TEF.MC', [50, 200], '2026-09-01')
    assert averages.index[0] == pd.Timestamp('2026-09-01')
    assert averages.iloc[0].to_dict() == {50: 10, 200: 10}


def test_change_of_the_price_since_the_last_close():
    market = MarketData(current_price=20.5, previous_close=20.0)
    assert (market.change, market.change_rate) == (0.5, 0.025)
    for unknown in (
        MarketData(),
        MarketData(current_price=1.0),
        MarketData(previous_close=1.0),
        MarketData(current_price=1.0, previous_close=0.0),
    ):
        assert (unknown.change, unknown.change_rate) == (None, None)
