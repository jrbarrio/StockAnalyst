-- Everything else the app shows for a ticker, refreshed from yfinance by update_db.update_ticker().
-- Company info tables and price targets hold the latest snapshot (one row per ticker); statements, recommendations and
-- holders are replaced on every refresh; news is kept as a growing history.

ALTER TABLE tickers ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ;  -- last full refresh from yfinance

-- Ticker.info, split by topic: one row per ticker in each table (camelCase yfinance keys -> snake_case columns).
-- A ticker has no row in a table when yfinance returns none of its fields (e.g. valuation for crypto).

CREATE TABLE IF NOT EXISTS ticker_identity (
    ticker              TEXT PRIMARY KEY REFERENCES tickers (ticker) ON DELETE CASCADE,
    long_name           TEXT,
    short_name          TEXT,
    quote_type          TEXT,      -- EQUITY, CRYPTOCURRENCY, ETF...
    currency            TEXT,
    exchange            TEXT,
    full_exchange_name  TEXT,
    fetched_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS ticker_profile (
    ticker                 TEXT PRIMARY KEY REFERENCES tickers (ticker) ON DELETE CASCADE,
    sector                 TEXT,
    industry               TEXT,
    country                TEXT,
    city                   TEXT,
    website                TEXT,
    full_time_employees    INTEGER,
    long_business_summary  TEXT,
    fetched_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS ticker_market_data (
    ticker                         TEXT PRIMARY KEY REFERENCES tickers (ticker) ON DELETE CASCADE,
    current_price                  DOUBLE PRECISION,
    regular_market_price           DOUBLE PRECISION,
    previous_close                 DOUBLE PRECISION,
    regular_market_previous_close  DOUBLE PRECISION,
    volume                         DOUBLE PRECISION,
    regular_market_volume          DOUBLE PRECISION,
    average_volume                 DOUBLE PRECISION,
    fifty_two_week_low             DOUBLE PRECISION,
    fifty_two_week_high            DOUBLE PRECISION,
    beta                           DOUBLE PRECISION,
    fetched_at                     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS ticker_valuation (
    ticker                       TEXT PRIMARY KEY REFERENCES tickers (ticker) ON DELETE CASCADE,
    market_cap                   DOUBLE PRECISION,
    enterprise_value             DOUBLE PRECISION,
    trailing_pe                  DOUBLE PRECISION,
    forward_pe                   DOUBLE PRECISION,
    trailing_eps                 DOUBLE PRECISION,
    price_to_book                DOUBLE PRECISION,
    price_to_sales_trailing_12m  DOUBLE PRECISION,
    enterprise_to_ebitda         DOUBLE PRECISION,
    enterprise_to_revenue        DOUBLE PRECISION,
    trailing_peg_ratio           DOUBLE PRECISION,
    fetched_at                   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Fractions, 0.12 = 12%.
CREATE TABLE IF NOT EXISTS ticker_profitability (
    ticker             TEXT PRIMARY KEY REFERENCES tickers (ticker) ON DELETE CASCADE,
    profit_margins     DOUBLE PRECISION,
    operating_margins  DOUBLE PRECISION,
    return_on_assets   DOUBLE PRECISION,
    return_on_equity   DOUBLE PRECISION,
    revenue_growth     DOUBLE PRECISION,
    fetched_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS ticker_balance_sheet (
    ticker          TEXT PRIMARY KEY REFERENCES tickers (ticker) ON DELETE CASCADE,
    total_cash      DOUBLE PRECISION,
    total_debt      DOUBLE PRECISION,
    debt_to_equity  DOUBLE PRECISION,
    current_ratio   DOUBLE PRECISION,
    free_cashflow   DOUBLE PRECISION,
    fetched_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Yields are already percentages (4.35 = 4.35%); payout ratio is a fraction.
CREATE TABLE IF NOT EXISTS ticker_dividend_stats (
    ticker                        TEXT PRIMARY KEY REFERENCES tickers (ticker) ON DELETE CASCADE,
    dividend_rate                 DOUBLE PRECISION,
    dividend_yield                DOUBLE PRECISION,
    five_year_avg_dividend_yield  DOUBLE PRECISION,
    payout_ratio                  DOUBLE PRECISION,
    ex_dividend_date              DATE,
    fetched_at                    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS analyst_consensus (
    ticker                      TEXT PRIMARY KEY REFERENCES tickers (ticker) ON DELETE CASCADE,
    recommendation_key          TEXT,      -- strong_buy, buy, hold, sell...
    number_of_analyst_opinions  INTEGER,
    fetched_at                  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Ticker.income_stmt / balance_sheet / cashflow and their quarterly_ variants, in long format.
CREATE TABLE IF NOT EXISTS financial_statements (
    ticker      TEXT             NOT NULL REFERENCES tickers (ticker) ON DELETE CASCADE,
    statement   TEXT             NOT NULL CHECK (statement IN ('income_stmt', 'balance_sheet', 'cashflow')),
    frequency   TEXT             NOT NULL CHECK (frequency IN ('annual', 'quarterly')),
    period_end  DATE             NOT NULL,
    line_item   TEXT             NOT NULL,   -- e.g. 'Total Revenue', 'Net Income'
    value       DOUBLE PRECISION NOT NULL,   -- in the ticker's financial currency; missing values are not stored
    PRIMARY KEY (ticker, statement, frequency, period_end, line_item)
);

-- Ticker.recommendations: analyst rating counts for this month and the previous three.
CREATE TABLE IF NOT EXISTS analyst_recommendations (
    ticker       TEXT    NOT NULL REFERENCES tickers (ticker) ON DELETE CASCADE,
    period       TEXT    NOT NULL,   -- '0m' = current month, '-1m' = one month earlier...
    strong_buy   INTEGER NOT NULL DEFAULT 0,
    buy          INTEGER NOT NULL DEFAULT 0,
    hold         INTEGER NOT NULL DEFAULT 0,
    sell         INTEGER NOT NULL DEFAULT 0,
    strong_sell  INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (ticker, period)
);

-- Ticker.analyst_price_targets.
CREATE TABLE IF NOT EXISTS analyst_price_targets (
    ticker      TEXT PRIMARY KEY REFERENCES tickers (ticker) ON DELETE CASCADE,
    current     DOUBLE PRECISION,   -- price when the targets were fetched
    low         DOUBLE PRECISION,
    high        DOUBLE PRECISION,
    mean        DOUBLE PRECISION,
    median      DOUBLE PRECISION,
    fetched_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Ticker.major_holders: insiders / institutions percentages and institution count.
CREATE TABLE IF NOT EXISTS major_holders (
    ticker     TEXT             NOT NULL REFERENCES tickers (ticker) ON DELETE CASCADE,
    breakdown  TEXT             NOT NULL,   -- e.g. 'insidersPercentHeld', 'institutionsCount'
    value      DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (ticker, breakdown)
);

-- Ticker.institutional_holders: top institutional holders.
CREATE TABLE IF NOT EXISTS institutional_holders (
    ticker         TEXT             NOT NULL REFERENCES tickers (ticker) ON DELETE CASCADE,
    holder         TEXT             NOT NULL,
    date_reported  DATE,
    pct_held       DOUBLE PRECISION,   -- fraction of shares outstanding
    shares         BIGINT,
    value          DOUBLE PRECISION,
    pct_change     DOUBLE PRECISION,
    PRIMARY KEY (ticker, holder)
);

-- Ticker.news: articles are upserted, so older ones stay after they drop out of Yahoo's feed.
CREATE TABLE IF NOT EXISTS news (
    ticker        TEXT        NOT NULL REFERENCES tickers (ticker) ON DELETE CASCADE,
    news_id       TEXT        NOT NULL,   -- Yahoo's article id
    title         TEXT        NOT NULL,
    url           TEXT,
    provider      TEXT,
    published_at  TIMESTAMPTZ,
    summary       TEXT,
    PRIMARY KEY (ticker, news_id)
);

CREATE INDEX IF NOT EXISTS news_published_at_idx ON news (ticker, published_at DESC);
