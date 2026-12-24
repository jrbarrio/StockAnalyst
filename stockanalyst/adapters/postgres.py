"""Connection handling shared by the Postgres adapters."""
from contextlib import contextmanager

import pandas as pd
import psycopg

from stockanalyst.domain.errors import StorageUnavailable


class PostgresAdapter:
    def __init__(self, url):
        self.url = url

    @contextmanager
    def _connect(self, **kwargs):
        """A connection that commits on success and rolls back on error. Raises StorageUnavailable if it can't connect."""
        try:
            conn = psycopg.connect(self.url, **kwargs)
        except psycopg.OperationalError as e:
            raise StorageUnavailable(str(e)) from e
        with conn:
            yield conn

    def _query(self, sql, params=()):
        with self._connect() as conn:
            return conn.execute(sql, params).fetchall()

    def _query_df(self, sql, params=()):
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(sql, params)
            return pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
