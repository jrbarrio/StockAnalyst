# StockAnalyst specifications

StockAnalyst is a web app for private investors who follow stocks and own some of them. Each customer
signs in with Google, keeps a list of tickers, records purchases and sales, and sees what the portfolio is worth, what
it has earned and which stocks match a set of dividend-value criteria.

These documents describe the behaviour implemented on 2026-12-24. Where the implementation looks wrong or surprising,
the spec states what it does and links to [known gaps](known-gaps.md).

## Functional areas

| Area | Document | Covers |
|---|---|---|
| Accounts | [Sign-in and profile](accounts/sign-in-and-profile.md) | Google sign-in, registration, profile page, language of the account, data isolation |
| Tickers | [Followed tickers](tickers/followed-tickers.md) | My tickers and Observation lists, adding and removing |
| | [Ticker details](tickers/ticker-details.md) | Header, At a glance, chart, profile, financials, dividends, analysts, holders, news |
| | [Technical analysis](tickers/technical-analysis.md) | Indicators, signals, 12-month target, risk metrics |
| Portfolio | [Transactions](portfolio/transactions.md) | Recording, changing the type of and deleting purchases, sales, company equity, scrip; splits |
| | [Export and import](portfolio/export-and-import.md) | The portfolio as a file, and adding the transactions of one |
| | [Valuation and gains](portfolio/valuation-and-gains.md) | Average cost, currency conversion, valuation date, gains, charts |
| | [Growth rates](portfolio/growth-rates.md) | Money-weighted return and gain on invested |
| Dividends | [Dividends received](dividends/dividends-received.md) | Dividends earned, cash or scrip, yearly totals |
| | [Future dividends](dividends/future-dividends.md) | Portfolio projection and a stock's next dividend |
| Alerts | [Dividend value criteria](alerts/dividend-value-criteria.md) | The screen, its verdicts, the grid and the ranking |
| Copilot | [Copilot](copilot/copilot.md) | Questions in plain words: its tools, limits and what is sent to the language model |

## System

| Document | Covers |
|---|---|
| [Languages](system/languages.md) | English and Spanish: texts, figures and dates |
| [Architecture](system/architecture.md) | Layers, components, dependency rule, caching, errors |
| [Data model](system/data-model.md) | Tables, relations, constraints |
| [Market data loading](system/market-data-loading.md) | What is downloaded from Yahoo Finance, when, and how it is stored |
| [Configuration and operations](system/configuration-and-operations.md) | Settings, commands, setup |
| [Known gaps](known-gaps.md) | Limitations and differences from the intended behaviour |

## Pages

| Page | URL path | Content |
|---|---|---|
| My portfolio (default) | `/` | Tabs: Value, Transactions, Dividends |
| My tickers | `/stock` | Followed tickers in the sidebar, details of the selected one |
| Alerts | `/alerts` | Followed tickers in a grid and ranked by the dividend value criteria, and the criteria of the selected one |
| My profile | `/profile` | Account data. Opened from the account menu, not from the sidebar |

## Conventions

- Rules have an id (`TX-03`) so that tests, issues and commits can refer to them. Don't reuse the id of a removed rule.
- When behaviour changes, update the rule in the same change.
- Numeric thresholds are repeated here for reading; the constants in the code are authoritative.

## Glossary

| Term | Meaning |
|---|---|
| Base currency | Currency the portfolio is valued in: EUR |
| Ex-dividend date | First day on which buying the stock no longer earns the dividend |
| Scrip dividend | Dividend received as new shares instead of cash |
| Company equity | Shares bought through a company equity plan, such as an employee stock purchase plan |
| Net invested | Purchases minus sales, in the base currency; scrip shares count as 0 |
| Valuation date | Latest date on which every stock held has a price |
| Observation | Followed tickers of which the customer holds no shares |
| Minor units | Quotes in hundredths of a currency, such as London prices in pence (`GBp`) |
