"""Driven adapter: TickerRepository backed by the Postgres schema in db/init/."""

from dataclasses import astuple, fields

import pandas as pd
from psycopg.rows import dict_row

from stockanalyst.adapters.postgres import PostgresAdapter
from stockanalyst.domain.models import (
    PRICE_COLUMNS,
    CompanyInfo,
    InstitutionalHolder,
    NewsArticle,
    PriceTargets,
    RecommendationTrend,
    TickerSnapshot,
    section_types,
)

# CompanyInfo section -> table. Each table's columns are the section's field names.
SECTION_TABLES = {
    'identity': 'ticker_identity',
    'profile': 'ticker_profile',
    'market_data': 'ticker_market_data',
    'valuation': 'ticker_valuation',
    'profitability': 'ticker_profitability',
    'balance_sheet': 'ticker_balance_sheet',
    'dividend_stats': 'ticker_dividend_stats',
    'analyst_consensus': 'analyst_consensus',
}

# Tables whose rows for a ticker are replaced on every save (news and prices are upserted instead).
REPLACED_TABLES = ['financial_statements', 'analyst_recommendations', 'major_holders', 'institutional_holders']

PRICE_SQL = """
    INSERT INTO stock_prices
        (ticker, trade_date, open, high, low, close, adj_close, volume, dividends, stock_splits)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (ticker, trade_date) DO UPDATE SET
        open = EXCLUDED.open,
        high = EXCLUDED.high,
        low = EXCLUDED.low,
        close = EXCLUDED.close,
        adj_close = EXCLUDED.adj_close,
        volume = EXCLUDED.volume,
        dividends = EXCLUDED.dividends,
        stock_splits = EXCLUDED.stock_splits
"""

DIVIDEND_SQL = """
    INSERT INTO dividends (ticker, ex_date, amount)
    VALUES (%s, %s, %s)
    ON CONFLICT (ticker, ex_date) DO UPDATE SET amount = EXCLUDED.amount
"""

STATEMENT_SQL = """
    INSERT INTO financial_statements (ticker, statement, frequency, period_end, line_item, value)
    VALUES (%s, %s, %s, %s, %s, %s)
"""

RECOMMENDATION_SQL = """
    INSERT INTO analyst_recommendations (ticker, period, strong_buy, buy, hold, sell, strong_sell)
    VALUES (%s, %s, %s, %s, %s, %s, %s)
"""

PRICE_TARGET_SQL = """
    INSERT INTO analyst_price_targets (ticker, current, low, high, mean, median, fetched_at)
    VALUES (%s, %s, %s, %s, %s, %s, now())
    ON CONFLICT (ticker) DO UPDATE SET
        current = EXCLUDED.current, low = EXCLUDED.low, high = EXCLUDED.high,
        mean = EXCLUDED.mean, median = EXCLUDED.median, fetched_at = EXCLUDED.fetched_at
"""

MAJOR_HOLDER_SQL = 'INSERT INTO major_holders (ticker, breakdown, value) VALUES (%s, %s, %s)'

INSTITUTIONAL_HOLDER_SQL = """
    INSERT INTO institutional_holders (ticker, holder, date_reported, pct_held, shares, value, pct_change)
    VALUES (%s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (ticker, holder) DO NOTHING
"""

NEWS_SQL = """
    INSERT INTO news (ticker, news_id, title, url, provider, published_at, summary)
    VALUES (%s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (ticker, news_id) DO UPDATE SET
        title = EXCLUDED.title, url = EXCLUDED.url, provider = EXCLUDED.provider,
        published_at = EXCLUDED.published_at, summary = EXCLUDED.summary
"""


def section_upsert_sql(table, columns):
    return f"""
        INSERT INTO {table} (ticker, {', '.join(columns)}, fetched_at)
        VALUES (%s, {', '.join(['%s'] * len(columns))}, now())
        ON CONFLICT (ticker) DO UPDATE SET
            {', '.join(f'{c} = EXCLUDED.{c}' for c in columns)}, fetched_at = EXCLUDED.fetched_at
    """


class PostgresTickerRepository(PostgresAdapter):
    # --- Writing ---------------------------------------------------------------

    def save(self, snapshot: TickerSnapshot):
        symbol = snapshot.symbol
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute('INSERT INTO tickers (ticker) VALUES (%s) ON CONFLICT DO NOTHING', (symbol,))
            prices = snapshot.prices[PRICE_COLUMNS].astype({'volume': int})
            cur.executemany(
                PRICE_SQL,
                [(symbol, day.date(), *prices_of_day) for day, *prices_of_day in prices.itertuples(name=None)],
            )
            cur.executemany(DIVIDEND_SQL, [(symbol, idx.date(), amount) for idx, amount in snapshot.dividends.items()])

            for table in REPLACED_TABLES:
                cur.execute(f'DELETE FROM {table} WHERE ticker = %s', (symbol,))
            if snapshot.info is not None:
                self._save_info(cur, symbol, snapshot.info)
            for (statement, frequency), df in snapshot.statements.items():
                cur.executemany(
                    STATEMENT_SQL,
                    [
                        (symbol, statement.value, frequency.value, period, line_item, float(value))
                        for period in df.columns
                        for line_item, value in df[period].items()
                        if pd.notna(value)
                    ],
                )
            cur.executemany(RECOMMENDATION_SQL, [(symbol, *astuple(r)) for r in snapshot.recommendations])
            if snapshot.price_targets is not None:
                cur.execute(PRICE_TARGET_SQL, (symbol, *astuple(snapshot.price_targets)))
            cur.executemany(MAJOR_HOLDER_SQL, [(symbol, k, v) for k, v in snapshot.major_holders.items()])
            cur.executemany(INSTITUTIONAL_HOLDER_SQL, [(symbol, *astuple(h)) for h in snapshot.institutional_holders])
            cur.executemany(NEWS_SQL, [(symbol, *astuple(a)) for a in snapshot.news])

            cur.execute('UPDATE tickers SET updated_at = now() WHERE ticker = %s', (symbol,))

    @staticmethod
    def _save_info(cur, symbol, info):
        """Upsert each section's table; a section with no values has its row removed."""
        for name, table in SECTION_TABLES.items():
            section = getattr(info, name)
            if section.is_empty():
                cur.execute(f'DELETE FROM {table} WHERE ticker = %s', (symbol,))
            else:
                columns = [f.name for f in fields(section)]
                cur.execute(section_upsert_sql(table, columns), (symbol, *astuple(section)))

    # --- Reading ---------------------------------------------------------------

    def last_updated(self, symbol):
        rows = self._query('SELECT updated_at FROM tickers WHERE ticker = %s', (symbol,))
        return rows[0][0] if rows else None

    def last_price_date(self, symbol):
        return self._query('SELECT max(trade_date) FROM stock_prices WHERE ticker = %s', (symbol,))[0][0]

    def prices(self, symbol):
        df = self._query_df(
            """
            SELECT trade_date, open::float8, high::float8, low::float8, close::float8, adj_close::float8, volume,
                   dividends::float8, stock_splits::float8
            FROM stock_prices WHERE ticker = %s ORDER BY trade_date
        """,
            (symbol,),
        )
        df.columns = ['date', *PRICE_COLUMNS]
        df['date'] = pd.to_datetime(df['date'])
        return df.set_index('date')

    def closes(self, symbol):
        return self._price_series(
            'close',
            """
            SELECT trade_date, close::float8 FROM stock_prices WHERE ticker = %s ORDER BY trade_date
        """,
            symbol,
        )

    def splits(self, symbol):
        return self._price_series(
            'stock_splits',
            """
            SELECT trade_date, stock_splits::float8 FROM stock_prices
            WHERE ticker = %s AND stock_splits > 0 ORDER BY trade_date
        """,
            symbol,
        )

    def _price_series(self, name, sql, symbol):
        """The same series as prices()[name]. `sql` selects the date and the value."""
        df = self._query_df(sql, (symbol,))
        df.columns = ['date', name]
        df['date'] = pd.to_datetime(df['date'])
        return df.set_index('date')[name].astype(float)

    def dividends(self, symbol):
        rows = self._query(
            'SELECT ex_date, amount::float8 FROM dividends WHERE ticker = %s ORDER BY ex_date', (symbol,)
        )
        return pd.Series([r[1] for r in rows], index=pd.to_datetime([r[0] for r in rows]), dtype=float)

    def company_info(self, symbol):
        types = section_types()
        columns = [f.name for section_type in types.values() for f in fields(section_type)]
        joins = ' '.join(f'LEFT JOIN {table} USING (ticker)' for table in SECTION_TABLES.values())
        with self._connect() as conn, conn.cursor(row_factory=dict_row) as cur:
            row = cur.execute(
                f'SELECT {", ".join(columns)} FROM tickers {joins} WHERE ticker = %s', (symbol,)
            ).fetchone()
        if row is None:
            return None
        return CompanyInfo(
            **{
                name: section_type(**{f.name: row[f.name] for f in fields(section_type)})
                for name, section_type in types.items()
            }
        )

    def statement(self, symbol, statement, frequency):
        df = self._query_df(
            """
            SELECT line_item, period_end, value FROM financial_statements
            WHERE ticker = %s AND statement = %s AND frequency = %s
        """,
            (symbol, statement.value, frequency.value),
        )
        if df.empty:
            return df
        df = df.pivot(index='line_item', columns='period_end', values='value')
        df = df[sorted(df.columns, reverse=True)]
        df.index.name = df.columns.name = None
        return df

    def recommendations(self, symbol):
        rows = self._query(
            """
            SELECT period, strong_buy, buy, hold, sell, strong_sell FROM analyst_recommendations
            WHERE ticker = %s ORDER BY replace(period, 'm', '')::int DESC
        """,
            (symbol,),
        )
        return [RecommendationTrend(*r) for r in rows]

    def price_targets(self, symbol):
        rows = self._query(
            'SELECT current, low, high, mean, median FROM analyst_price_targets WHERE ticker = %s', (symbol,)
        )
        return PriceTargets(*rows[0]) if rows else None

    def major_holders(self, symbol):
        return dict(self._query('SELECT breakdown, value FROM major_holders WHERE ticker = %s', (symbol,)))

    def institutional_holders(self, symbol):
        rows = self._query(
            """
            SELECT holder, date_reported, pct_held, shares, value, pct_change FROM institutional_holders
            WHERE ticker = %s ORDER BY shares DESC NULLS LAST
        """,
            (symbol,),
        )
        return [InstitutionalHolder(*r) for r in rows]

    def news(self, symbol, limit):
        rows = self._query(
            """
            SELECT news_id, title, url, provider, published_at, summary FROM news
            WHERE ticker = %s ORDER BY published_at DESC NULLS LAST LIMIT %s
        """,
            (symbol, limit),
        )
        return [NewsArticle(*r) for r in rows]
