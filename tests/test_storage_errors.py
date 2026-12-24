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
    conninfo = 'postgresql://localhost/nope'

    @contextmanager
    def connection(self):
        raise PoolTimeout("couldn't get a connection after 5.00 sec")
        yield


@pytest.mark.parametrize('error', [
    psycopg.OperationalError('database "nope" does not exist'),
    psycopg.ProgrammingError('missing "=" in connection info string'),  # malformed DATABASE_URL
])
def test_storage_unavailable_gives_the_reason_and_not_just_the_pool_timeout(monkeypatch, error):
    def connect(conninfo, **kwargs):
        raise error

    monkeypatch.setattr(psycopg, 'connect', connect)
    with pytest.raises(StorageUnavailable) as raised:
        PostgresAdapter(TimedOutPool())._query('SELECT 1')
    assert str(raised.value) == str(error)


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
