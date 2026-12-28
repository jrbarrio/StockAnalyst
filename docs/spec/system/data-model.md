# Data model

Postgres 17. The schema is in `db/init/*.sql`, applied in order when the database is created. The files can be applied
again with `make db-schema`, which is how an existing database is upgraded; there is no migration tool.

```
customers ──< customer_watchlist >── tickers ──< market data tables
                    │
                    ├──< customer_transactions
                    ├──< customer_dividends
                    └──< customer_splits
```

## Customer data

| Table | Key | Contents |
|---|---|---|
| `customers` | `id`; unique (`auth_provider`, `subject`) | Email, name, first and last sign-in, and `language`: `en`, `es` or null if not chosen (ACC-14) |
| `customer_watchlist` | `customer_id`, `ticker` | Followed tickers and when they were added |
| `customer_transactions` | `id` | Date, side, shares, price, `company_equity`, `scrip_dividend` |
| `customer_dividends` | `customer_id`, `ticker`, `ex_date` | Payments whose type the customer chose: `cash` or `scrip` |
| `customer_splits` | `customer_id`, `ticker`, `split_date` | Whether the split counts, where the customer chose |

- **DAT-01** Transactions and the choices about dividends and splits reference the watchlist entry, so unfollowing a ticker
  deletes them.
  Deleting a customer deletes all their data.
- **DAT-02** Constraints: side is `buy` or `sell`; shares > 0; price ≥ 0; company equity and scrip dividend only on
  purchases, and not both.
- **DAT-03** Split shares and suggested scrip dividends are derived and never stored.

## Market data

All tables reference `tickers`, which has the time of the last full load in `updated_at`. Exchange rates are stored as
tickers too (`USDEUR=X`).

| Table | Rows per ticker | On refresh |
|---|---|---|
| `stock_prices` | One per trading day | Upsert |
| `dividends` | One per ex-dividend date | Upsert |
| `ticker_identity`, `ticker_profile`, `ticker_market_data`, `ticker_valuation`, `ticker_profitability`, `ticker_balance_sheet`, `ticker_dividend_stats`, `analyst_consensus` | At most one | Upsert; deleted if every field is empty |
| `analyst_price_targets` | At most one | Upsert |
| `financial_statements` | One per statement, frequency, period and line | Replace |
| `analyst_recommendations` | One per month | Replace |
| `major_holders`, `institutional_holders` | One per holder or category | Replace |
| `news` | One per article | Upsert; old ones stay |

## Units

- Prices, dividends and transactions are in the ticker's quote currency, which may be a minor unit such as pence.
- Yahoo's prices and dividends are split-adjusted; customer transactions are as they happened.
- Dividend yields are percentages (4.35 = 4.35%). Payout ratio, margins, returns and growth are fractions (0.12 = 12%).
