-- Schema for daily prices returned by yfinance Ticker.history(auto_adjust=False).
-- Source columns: Open, High, Low, Close, Adj Close, Volume, Dividends, Stock Splits
-- indexed by Date (tz-aware midnight in the exchange's timezone).

CREATE TABLE IF NOT EXISTS tickers (
    ticker      TEXT PRIMARY KEY,          -- e.g. 'TEF.MC'
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS stock_prices (
    ticker        TEXT           NOT NULL REFERENCES tickers (ticker) ON DELETE CASCADE,
    trade_date    DATE           NOT NULL,           -- "Date" index (time part is always midnight)
    open          NUMERIC(18, 6) NOT NULL,
    high          NUMERIC(18, 6) NOT NULL,
    low           NUMERIC(18, 6) NOT NULL,
    close         NUMERIC(18, 6) NOT NULL,           -- rows with null Close are filtered out in the notebook
    adj_close     NUMERIC(18, 6) NOT NULL,           -- "Adj Close"
    volume        BIGINT         NOT NULL DEFAULT 0,
    dividends     NUMERIC(18, 6) NOT NULL DEFAULT 0, -- per-share dividend on that date
    stock_splits  NUMERIC(18, 6) NOT NULL DEFAULT 0, -- split ratio, 0 = no split
    PRIMARY KEY (ticker, trade_date),
    CHECK (volume >= 0)
);

CREATE INDEX IF NOT EXISTS stock_prices_trade_date_idx ON stock_prices (trade_date);

-- Dividend history: one row per ticker per ex-dividend date (rows where yfinance "Dividends" > 0).
CREATE TABLE IF NOT EXISTS dividends (
    ticker    TEXT           NOT NULL REFERENCES tickers (ticker) ON DELETE CASCADE,
    ex_date   DATE           NOT NULL,
    amount    NUMERIC(18, 6) NOT NULL,   -- per-share dividend
    PRIMARY KEY (ticker, ex_date),
    CHECK (amount > 0)
);
