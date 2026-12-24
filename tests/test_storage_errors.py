"""What the adapters do when the database can't be reached (ARC-04), without needing one."""
from contextlib import contextmanager
from types import SimpleNamespace

import psycopg
import pytest
from psycopg_pool import PoolTimeout

from stockanalyst.adapters import streamlit_app
from stockanalyst.adapters.postgres import PostgresAdapter
from stockanalyst.domain.errors import StorageUnavailable


class TimedOutPool:
    def __init__(self, conninfo='postgresql://localhost/nope'):
        self.conninfo = conninfo

    @contextmanager
    def connection(self):
        raise PoolTimeout("couldn't get a connection after 5.00 sec")
        yield


def test_storage_unavailable_gives_the_reason_and_not_just_the_pool_timeout(monkeypatch):
    def connect(conninfo, **kwargs):
        raise psycopg.OperationalError('database "nope" does not exist')

    monkeypatch.setattr(psycopg, 'connect', connect)
    with pytest.raises(StorageUnavailable) as raised:
        PostgresAdapter(TimedOutPool())._query('SELECT 1')
    assert str(raised.value) == 'database "nope" does not exist'


@pytest.mark.parametrize('url', [
    'postgres//ana:SEC-RET@localhost/db',      # typo in the scheme
    'postgresql://ana:SEC%RET@localhost/db',   # the rest have an unescaped character in the password
    'postgresql://ana:SEC RET@localhost/db',
    'postgresql://ana:SEC@RET@localhost/db',
    'postgresql://ana:SEC/RET@localhost/db',
    'postgresql://ana:S@EC/RET@localhost/db',
])
def test_an_invalid_url_is_reported_without_quoting_it(url):
    with pytest.raises(StorageUnavailable) as raised:
        PostgresAdapter(TimedOutPool(url))._query('SELECT 1')
    assert 'DATABASE_URL is not valid' in str(raised.value)
    assert not any(part in str(raised.value) for part in ('SEC', 'RET', 'ana'))


def test_storage_unavailable_keeps_the_timeout_if_connecting_works(monkeypatch):
    monkeypatch.setattr(psycopg, 'connect', lambda conninfo, **kwargs: SimpleNamespace(close=lambda: None))
    with pytest.raises(StorageUnavailable, match='after 5.00 sec'):
        PostgresAdapter(TimedOutPool())._query('SELECT 1')


def test_a_section_fails_alone_unless_the_database_is_down(monkeypatch):
    def load_raising(error):
        def load(*args):
            raise error
        monkeypatch.setattr(streamlit_app, 'load', load)

    load_raising(KeyError('missing'))
    assert streamlit_app.safe('news', 'TEF.MC') is None
    load_raising(StorageUnavailable('down'))
    with pytest.raises(StorageUnavailable):  # the page stops, instead of waiting 5 s per section
        streamlit_app.safe('news', 'TEF.MC')
