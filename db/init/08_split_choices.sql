-- Whether a split counts for a customer: Yahoo reports some scrip issues as splits, and the customer may have recorded
-- those shares or not have taken them. A split without a row here counts.

CREATE TABLE IF NOT EXISTS customer_splits (
    customer_id  BIGINT  NOT NULL,
    ticker       TEXT    NOT NULL,
    split_date   DATE    NOT NULL,
    counted      BOOLEAN NOT NULL,
    PRIMARY KEY (customer_id, ticker, split_date),
    -- Removing a ticker from the customer's list removes these choices too.
    FOREIGN KEY (customer_id, ticker) REFERENCES customer_watchlist (customer_id, ticker) ON DELETE CASCADE
);
