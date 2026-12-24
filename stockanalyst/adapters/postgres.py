"""Connection handling shared by the Postgres adapters."""
from contextlib import ExitStack, contextmanager

import pandas as pd
import psycopg

from stockanalyst.domain.errors import StorageUnavailable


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
                raise StorageUnavailable(str(e)) from e
            yield conn

    def _query(self, sql, params=()):
        with self._connect() as conn:
            return conn.execute(sql, params).fetchall()

    def _query_df(self, sql, params=()):
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(sql, params)
            return pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
