-- Customers of the app and the tickers each one follows.
-- A customer is registered on first sign-in and identified by the identity provider's stable subject id
-- (for Google, the "sub" claim); the email is kept for display and may change.

CREATE TABLE IF NOT EXISTS customers (
    id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    auth_provider  TEXT        NOT NULL,   -- e.g. 'google'
    subject        TEXT        NOT NULL,   -- provider's user id
    email          TEXT        NOT NULL,
    name           TEXT,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_login_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (auth_provider, subject)
);

CREATE TABLE IF NOT EXISTS customer_watchlist (
    customer_id  BIGINT      NOT NULL REFERENCES customers (id) ON DELETE CASCADE,
    ticker       TEXT        NOT NULL REFERENCES tickers (ticker) ON DELETE CASCADE,
    added_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (customer_id, ticker)
);
