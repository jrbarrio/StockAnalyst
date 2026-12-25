"""What the app does for each answer of Yahoo Finance: see the table of docs/changes/06-export-import/plan.md. yfinance is
the real one: only the network is replaced."""

import json
import time
from itertools import count
from typing import Any

import pytest
import yfinance as yf
from curl_cffi.requests import Response
from curl_cffi.requests.exceptions import ConnectionError as NoConnection
from curl_cffi.requests.exceptions import Timeout
from yfinance.data import YfData

from stockanalyst.adapters.yfinance_provider import YFinanceProvider
from stockanalyst.domain.errors import MarketDataUnavailable

symbols = (f'TEST{n}.MC' for n in count())
META = {'currency': 'EUR', 'instrumentType': 'EQUITY', 'exchangeTimezoneName': 'Europe/Madrid', 'validRanges': ['max']}
QUOTE = {name: [10.0, 11.0] for name in ('open', 'high', 'low', 'close')} | {'volume': [5, 6]}
PRICES = {'meta': META, 'timestamp': [1767600000, 1767686400], 'indicators': {'quote': [QUOTE]}}
WITHOUT_PRICES = {'meta': META, 'indicators': {'quote': [{}]}}


def chart(result=None, code=None):
    error = {'code': code, 'description': 'Some reason'} if code else None
    return json.dumps({'chart': {'result': result and [result], 'error': error}})


# What Yahoo or the network does -> what the provider says; None: that there is no such symbol.
DOCUMENTED = {
    '404': ((404, chart(code='Not Found')), None),
    'no prices': ((200, chart(WITHOUT_PRICES)), None),
    '429': ((429, 'Too Many Requests'), 'limit'),
    '401': ((401, json.dumps({'finance': {'result': None, 'error': {'code': 'Unauthorized'}}})), 'refused'),
    '403': ((403, 'Forbidden'), 'refused'),
    '500': ((500, 'Internal Server Error'), 'no_answer'),
    '500 in JSON': ((500, chart(code='Internal Server Error')), 'no_answer'),
    'an error with status 200': ((200, chart(code='Internal Server Error')), 'no_answer'),
    '404 of something else': ((404, '<html>Not here</html>'), 'no_answer'),
    'down': ((200, '<html>Will be right back</html>'), 'no_answer'),
    'empty': ((200, ''), 'no_answer'),
    'cut off': ((200, chart(PRICES)[:80]), 'no_answer'),
    'no network': (NoConnection('no network'), 'no_answer'),
    'timeout': (Timeout('timed out'), 'no_answer'),
}


@pytest.fixture
def yahoo(monkeypatch, tmp_path_factory):
    """Answers every request with `answer`, which a test can change."""

    class Yahoo:
        answer: Any = (200, chart(PRICES))
        ends: list[int]  # of the prices asked for

        def __init__(self):
            self.ends = []

        def get(self, url, **options):
            if 'period2' in (params := options.get('params') or {}):
                self.ends.append(params['period2'])
            if isinstance(self.answer, Exception):
                raise self.answer
            status, text = self.answer
            response = Response()
            response.url, response.status_code, response.content = url, status, text.encode()
            response.reason, response.ok = '', status < 400
            return response

    stand_in = Yahoo()
    yf.set_tz_cache_location(str(tmp_path_factory.mktemp('yfinance')))
    monkeypatch.setattr(YfData(), '_session', stand_in)
    monkeypatch.setattr(YfData, '_get_cookie_and_crumb', lambda self, timeout=30: ('crumb', 'basic'))
    monkeypatch.setattr(YfData, '_set_cookie_strategy', lambda self, strategy, have_lock=False: None)
    return stand_in


@pytest.mark.parametrize('answer, reason', DOCUMENTED.values(), ids=DOCUMENTED.keys())
def test_each_answer_of_yahoo(yahoo, answer, reason):
    symbol, provider = next(symbols), YFinanceProvider()
    yahoo.answer = answer
    if reason is None:
        assert provider.fetch(symbol).prices.empty
        return
    for _ in range(2):  # the second time, yfinance no longer looks for the time zone in the company info
        with pytest.raises(MarketDataUnavailable) as raised:
            provider.fetch(symbol)
        assert (raised.value.symbol, raised.value.reason) == (symbol, reason)
    yahoo.answer = (200, chart(PRICES))
    assert len(provider.fetch(symbol).prices) == 2  # trying again doesn't get the old answer


@pytest.fixture(params=['America/New_York', 'UTC', 'Europe/Madrid', 'Asia/Tokyo'])
def time_zone(request, monkeypatch):
    """That of the computer, which isn't always that of the exchange: on GitHub it is UTC."""
    with monkeypatch.context() as patch:
        patch.setenv('TZ', request.param)
        time.tzset()
        yield
    time.tzset()


@pytest.mark.usefixtures('time_zone')
def test_the_prices_are_asked_for_until_now(yahoo):
    before = int(time.time())
    YFinanceProvider().fetch(next(symbols))
    assert yahoo.ends and all(before <= end <= time.time() for end in yahoo.ends)


@pytest.mark.usefixtures('time_zone')
def test_a_failure_after_finding_the_time_zone(yahoo):
    symbol, provider = next(symbols), YFinanceProvider()
    provider.fetch(symbol)
    yahoo.answer = (503, 'Service Unavailable')
    with pytest.raises(MarketDataUnavailable):
        provider.fetch(symbol)


def test_the_owner_is_told_to_update_yfinance(yahoo, caplog):
    yahoo.answer = (401, 'Unauthorized')
    with pytest.raises(MarketDataUnavailable):
        YFinanceProvider().fetch(next(symbols))
    assert 'update yfinance' in caplog.text
