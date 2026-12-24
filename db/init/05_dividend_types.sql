-- How the customer received each dividend payment: in cash or as shares (scrip dividend). Payments are identified by
-- ticker and ex-dividend date; a payment without a row here was received in cash.

CREATE TABLE IF NOT EXISTS customer_dividends (
    customer_id  BIGINT NOT NULL,
    ticker       TEXT   NOT NULL,
    ex_date      DATE   NOT NULL,
    kind         TEXT   NOT NULL,
    PRIMARY KEY (customer_id, ticker, ex_date),
    -- Removing a ticker from the customer's list removes these choices too.
    FOREIGN KEY (customer_id, ticker) REFERENCES customer_watchlist (customer_id, ticker) ON DELETE CASCADE
);

-- Allowed kinds; any other value stored by an earlier version is converted to cash.
ALTER TABLE customer_dividends DROP CONSTRAINT IF EXISTS customer_dividends_kind_check;
UPDATE customer_dividends SET kind = 'cash' WHERE kind NOT IN ('cash', 'scrip');
ALTER TABLE customer_dividends ADD CONSTRAINT customer_dividends_kind_check CHECK (kind IN ('cash', 'scrip'));
