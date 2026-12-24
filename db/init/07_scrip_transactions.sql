-- Shares received as a scrip dividend, recorded by the customer as a transaction. They cost nothing (the price is the
-- value of each share received, for reference) and mark the dividend they were paid for as taken in shares.
ALTER TABLE customer_transactions ADD COLUMN IF NOT EXISTS scrip_dividend BOOLEAN NOT NULL DEFAULT false;
ALTER TABLE customer_transactions DROP CONSTRAINT IF EXISTS customer_transactions_scrip_dividend_check;
ALTER TABLE customer_transactions ADD CONSTRAINT customer_transactions_scrip_dividend_check
    CHECK (NOT scrip_dividend OR (side = 'buy' AND NOT company_equity));
