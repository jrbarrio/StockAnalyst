-- Purchases and sales of the tickers a customer follows. The shares a customer owns are the sum of their
-- transactions: a ticker with shares > 0 is in their portfolio, otherwise in their observation list.

CREATE TABLE IF NOT EXISTS customer_transactions (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id  BIGINT        NOT NULL,
    ticker       TEXT          NOT NULL,
    trade_date   DATE          NOT NULL,
    side         TEXT          NOT NULL CHECK (side IN ('buy', 'sell')),
    shares       NUMERIC(24, 8) NOT NULL CHECK (shares > 0),
    price        NUMERIC(24, 8) NOT NULL CHECK (price >= 0),  -- per share, in the ticker's currency
    created_at   TIMESTAMPTZ   NOT NULL DEFAULT now(),
    -- Removing a ticker from the customer's list removes its transactions too.
    FOREIGN KEY (customer_id, ticker) REFERENCES customer_watchlist (customer_id, ticker) ON DELETE CASCADE
);

-- Transactions no longer carry notes (earlier versions had a note column).
ALTER TABLE customer_transactions DROP COLUMN IF EXISTS note;

-- Purchases of shares received through a company equity plan (e.g. an employee stock purchase plan).
ALTER TABLE customer_transactions ADD COLUMN IF NOT EXISTS company_equity BOOLEAN NOT NULL DEFAULT false;
ALTER TABLE customer_transactions DROP CONSTRAINT IF EXISTS customer_transactions_company_equity_check;
ALTER TABLE customer_transactions ADD CONSTRAINT customer_transactions_company_equity_check
    CHECK (NOT company_equity OR side = 'buy');

CREATE INDEX IF NOT EXISTS customer_transactions_customer_idx
    ON customer_transactions (customer_id, ticker, trade_date);

-- Earlier versions stored a plain share count per watchlist entry. Turn each non-zero count into an opening
-- purchase (dated when the ticker was added, at that day's close) and drop the column.
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.columns
               WHERE table_name = 'customer_watchlist' AND column_name = 'shares') THEN
        INSERT INTO customer_transactions (customer_id, ticker, trade_date, side, shares, price)
        SELECT w.customer_id, w.ticker, w.added_at::date, 'buy', w.shares,
               COALESCE(
                   (SELECT p.close FROM stock_prices p
                    WHERE p.ticker = w.ticker AND p.trade_date <= w.added_at::date
                    ORDER BY p.trade_date DESC LIMIT 1),
                   0)
        FROM customer_watchlist w
        WHERE w.shares > 0;
        ALTER TABLE customer_watchlist DROP COLUMN shares;
    END IF;
END $$;
