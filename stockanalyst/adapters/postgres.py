"""Connection handling shared by the Postgres adapters."""

from contextlib import ExitStack, contextmanager

import pandas as pd
import psycopg
from psycopg.conninfo import conninfo_to_dict

from stockanalyst.domain.errors import StorageUnavailable

DIAGNOSE_TIMEOUT = 2  # seconds to find out why the pool could not connect
INVALID_URL = 'DATABASE_URL is not valid. Special characters in the password must be percent-encoded, e.g. @ as %40.'


def password_may_be_misplaced(url):
    """Whether an unescaped @ or / in the password made part of it look like the host or the database name, which
    connection errors quote. Raises psycopg.ProgrammingError if the URL can't be parsed."""
    params = conninfo_to_dict(url)
    return any('@' in str(params.get(name, '')) for name in ('host', 'dbname'))


class PostgresAdapter:
    def __init__(self, pool):
        self.pool = pool  # psycopg_pool.ConnectionPool, shared by the adapters (see bootstrap.py)

    @contextmanager
    def _connect(self):
        """A connection from the pool, given back after committing on success or rolling back on error. Raises
        StorageUnavailable if it can't get one; errors in the queries themselves are raised as they are."""
        with ExitStack() as stack:
            try:
                conn = stack.enter_context(self.pool.connection())
            except psycopg.OperationalError as e:  # PoolTimeout is one
                raise StorageUnavailable(self._failure_reason() or str(e)) from e
            yield conn

    def _failure_reason(self):
        """Why connecting fails, e.g. 'database "x" does not exist': the pool only says that it timed out and logs the
        reason. None if connecting works, so the pool was just busy or the database has come back."""
        try:
            if password_may_be_misplaced(self.pool.conninfo):
                return INVALID_URL
            psycopg.connect(self.pool.conninfo, connect_timeout=DIAGNOSE_TIMEOUT).close()
        except psycopg.OperationalError as e:
            return str(e)
        except psycopg.Error:  # a malformed URL: the error quotes it, password included, and the page shows the reason
            return INVALID_URL
        return None

    def _query(self, sql, params=()):
        with self._connect() as conn:
            return conn.execute(sql, params).fetchall()

    def _query_df(self, sql, params=()):
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(sql, params)
            return pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
