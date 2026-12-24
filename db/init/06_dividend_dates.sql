-- Announced dividend details from Yahoo Finance, used to show a stock's next dividend payment.
ALTER TABLE ticker_dividend_stats ADD COLUMN IF NOT EXISTS dividend_date        DATE;              -- payment date
ALTER TABLE ticker_dividend_stats ADD COLUMN IF NOT EXISTS last_dividend_value  DOUBLE PRECISION;  -- per share
ALTER TABLE ticker_dividend_stats ADD COLUMN IF NOT EXISTS last_dividend_date   DATE;
