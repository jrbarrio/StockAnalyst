"""Driven adapter: CustomerRepository backed by the customers tables in db/init/03_customers.sql."""

from decimal import Decimal

from stockanalyst.adapters.postgres import PostgresAdapter
from stockanalyst.domain.customers import Customer, WatchlistEntry
from stockanalyst.domain.errors import ImportChanged, PortfolioChanged
from stockanalyst.domain.portfolio import CASH, Recorded, Transaction

SIGN_IN_SQL = """
    INSERT INTO customers (auth_provider, subject, email, name, language)
    VALUES (%s, %s, %s, %s, %s)
    ON CONFLICT (auth_provider, subject) DO UPDATE SET
        email = EXCLUDED.email, name = EXCLUDED.name, last_login_at = now(),
        language = COALESCE(EXCLUDED.language, customers.language)
    RETURNING id, email, name, created_at, last_login_at, language
"""

LOCK_CUSTOMER = 'SELECT id FROM customers WHERE id = %s FOR UPDATE'  # until the end of the database transaction
INSERT_FOLLOWED = 'INSERT INTO customer_watchlist (customer_id, ticker) VALUES (%s, %s) ON CONFLICT DO NOTHING'
INSERT_TRANSACTION = """
    INSERT INTO customer_transactions (customer_id, ticker, trade_date, side, shares, price, company_equity,
                                       scrip_dividend)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
"""
SET_KIND = """
    INSERT INTO customer_dividends (customer_id, ticker, ex_date, kind) VALUES (%s, %s, %s, %s)
    ON CONFLICT (customer_id, ticker, ex_date) DO UPDATE SET kind = EXCLUDED.kind
"""
SELECT_TRANSACTIONS = """
    SELECT ticker, trade_date, side, shares::float8, price::float8, id, company_equity, scrip_dividend
    FROM customer_transactions
    WHERE customer_id = %s ORDER BY trade_date, id
"""
SELECT_KINDS = 'SELECT ticker, ex_date, kind FROM customer_dividends WHERE customer_id = %s'
SET_SPLIT = """
    INSERT INTO customer_splits (customer_id, ticker, split_date, counted) VALUES (%s, %s, %s, %s)
    ON CONFLICT (customer_id, ticker, split_date) DO UPDATE SET counted = EXCLUDED.counted
"""
SELECT_SPLITS = 'SELECT ticker, split_date, counted FROM customer_splits WHERE customer_id = %s'


class PostgresCustomerRepository(PostgresAdapter):
    def sign_in(self, identity, language=None):
        values = (identity.provider, identity.subject, identity.email, identity.name, language)
        rows = self._query(SIGN_IN_SQL, values)
        return Customer(*rows[0])

    def find(self, provider, subject):
        rows = self._query(
            """
            SELECT id, email, name, created_at, last_login_at, language
            FROM customers WHERE auth_provider = %s AND subject = %s
        """,
            (provider, subject),
        )
        return Customer(*rows[0]) if rows else None

    def set_language(self, customer_id, language):
        with self._connect() as conn:
            conn.execute('UPDATE customers SET language = %s WHERE id = %s', (language, customer_id))

    def watchlist(self, customer_id):
        rows = self._query(
            """
            SELECT w.ticker, w.added_at,
                   COALESCE((SELECT sum(CASE t.side WHEN 'buy' THEN t.shares ELSE -t.shares END)
                             FROM customer_transactions t
                             WHERE t.customer_id = w.customer_id AND t.ticker = w.ticker), 0)::float8
            FROM customer_watchlist w
            WHERE w.customer_id = %s ORDER BY w.added_at, w.ticker
        """,
            (customer_id,),
        )
        return [WatchlistEntry(*r) for r in rows]

    def add_to_watchlist(self, customer_id, symbol):
        with self._connect() as conn:
            conn.execute(INSERT_FOLLOWED, (customer_id, symbol))

    def remove_from_watchlist(self, customer_id, symbol, checked):
        with self._connect() as conn:
            check_unchanged(conn, customer_id, checked)
            conn.execute('DELETE FROM customer_watchlist WHERE customer_id = %s AND ticker = %s', (customer_id, symbol))

    def transactions(self, customer_id):
        return [Transaction(*r) for r in self._query(SELECT_TRANSACTIONS, (customer_id,))]

    def add_transaction(self, customer_id, transaction, checked):
        with self._connect() as conn:
            check_unchanged(conn, customer_id, checked)
            [row] = conn.execute(f'{INSERT_TRANSACTION} RETURNING id', stored(customer_id, transaction)).fetchall()
            return row[0]

    def add_import(self, customer_id, expected, symbols, transactions, kinds):
        with self._connect() as conn, conn.cursor() as cur:  # one connection is one database transaction
            if locked(cur, customer_id) != expected:
                raise ImportChanged
            cur.executemany(INSERT_FOLLOWED, [(customer_id, symbol) for symbol in symbols])
            cur.executemany(INSERT_TRANSACTION, [stored(customer_id, transaction) for transaction in transactions])
            cur.executemany(
                'INSERT INTO customer_dividends (customer_id, ticker, ex_date, kind) VALUES (%s, %s, %s, %s)',
                [(customer_id, symbol, ex_date, kind) for (symbol, ex_date), kind in kinds.items()],
            )

    def delete_transaction(self, customer_id, transaction_id, checked):
        with self._connect() as conn:
            check_unchanged(conn, customer_id, checked)
            conn.execute(
                'DELETE FROM customer_transactions WHERE customer_id = %s AND id = %s', (customer_id, transaction_id)
            )

    def change_type(self, customer_id, transaction, cash_dividend, checked):
        with self._connect() as conn:  # one connection is one database transaction
            check_unchanged(conn, customer_id, checked)
            conn.execute(
                """
                UPDATE customer_transactions SET side = %s, company_equity = %s, scrip_dividend = %s
                WHERE customer_id = %s AND id = %s
            """,
                (
                    transaction.side,
                    transaction.company_equity,
                    transaction.scrip_dividend,
                    customer_id,
                    transaction.id,
                ),
            )
            if cash_dividend is not None:
                conn.execute(SET_KIND, (customer_id, transaction.symbol, cash_dividend, CASH))

    def dividend_kinds(self, customer_id):
        return by_date(self._query(SELECT_KINDS, (customer_id,)))

    def set_dividend_kind(self, customer_id, symbol, ex_date, kind):
        with self._connect() as conn:
            conn.execute(LOCK_CUSTOMER, (customer_id,))  # an import could be adding the same one
            conn.execute(SET_KIND, (customer_id, symbol, ex_date, kind))

    def split_choices(self, customer_id):
        return by_date(self._query(SELECT_SPLITS, (customer_id,)))

    def set_split_counted(self, customer_id, symbol, split_date, counted, checked):
        with self._connect() as conn:
            check_unchanged(conn, customer_id, checked)
            conn.execute(SET_SPLIT, (customer_id, symbol, split_date, counted))

    def watched_symbols(self):
        return [r[0] for r in self._query('SELECT DISTINCT ticker FROM customer_watchlist')]


def locked(connection, customer_id) -> Recorded:
    """What the customer has recorded. It stays the same until the end of the database transaction."""
    connection.execute(LOCK_CUSTOMER, (customer_id,))
    transactions = connection.execute(SELECT_TRANSACTIONS, (customer_id,)).fetchall()
    kinds = connection.execute(SELECT_KINDS, (customer_id,)).fetchall()
    splits = connection.execute(SELECT_SPLITS, (customer_id,)).fetchall()
    return Recorded.of([Transaction(*row) for row in transactions], by_date(kinds), by_date(splits))


def check_unchanged(connection, customer_id, checked):
    if locked(connection, customer_id) != checked:
        raise PortfolioChanged


def stored(customer_id, transaction):
    """The values of INSERT_TRANSACTION."""
    return (
        customer_id,
        transaction.symbol,
        transaction.trade_date,
        transaction.side,
        exact(transaction.shares),
        exact(transaction.price),
        transaction.company_equity,
        transaction.scrip_dividend,
    )


def by_date(rows):
    return {(ticker, day): choice for ticker, day, choice in rows}


def exact(number):
    """Postgres keeps only 15 digits of a float, but every one of a Decimal."""
    return Decimal(str(number))
