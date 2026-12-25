# Dividends received

The Dividends tab of My portfolio. Customers don't enter cash dividends: they are derived from the shares held and
Yahoo's dividend history.

## Dividends earned

- **DIV-01** A dividend is earned on the shares held at the close of the day before its ex-dividend date.
- **DIV-02** Amount = shares × dividend per share as actually paid (split adjustment undone), converted at the rate of the
  ex-dividend date.
- **DIV-03** Amounts are gross, before withholding tax, and dated on the ex-dividend date rather than the payment date.

## Cash or scrip

- **DIV-04** Each payment is either cash or scrip. The first rule that applies decides:

| Order | Source | Result |
|---|---|---|
| 1 | A Scrip dividend transaction matches it (DIV-05) | Scrip |
| 2 | The customer chose how it was received | Their choice |
| 3 | A purchase looks like its scrip shares (DIV-06) | Scrip, suggested |
| 4 | None of these | Cash |

- **DIV-05** A Scrip dividend transaction marks the nearest dividend earned on that stock whose ex-dividend date is from
  15 days after the transaction to 60 days before it.
- **DIV-06** A normal purchase in that same window, for 0.5 to 1.5 times the dividend's amount, suggests that the nearest
  such dividend was taken as shares. Company equity purchases never suggest it.
- **DIV-07** The customer can change "Received as" for any payment in the Dividend history, except those of rule 1: for
  these, the scrip transaction has to be deleted or [changed to another type](../portfolio/transactions.md).
- **DIV-08** Only cash dividends count as dividends collected. Scrip dividends count as the shares received, so nothing is
  counted twice.

- **DIV-17** When a Scrip dividend transaction is changed to Buy, the dividend that it marked (DIV-05) is recorded as cash if
  it would still count as scrip, whether the customer had chosen it, or that purchase or another one suggested it. It
  isn't if another Scrip dividend transaction marks it. No other change of type records how a dividend was received,
  and a dividend recorded as cash stays so if the transaction becomes a Scrip dividend again, without effect (rule 1).
- **DIV-16** "Received as" is a menu in each row, disabled for the payments of rule 1 with an explanation beside it.

## Shares received for scrip dividends

- **DIV-09** Shares recorded as a Scrip dividend are free: they aren't money invested and add no cost.
- **DIV-10** Any other scrip payment claims at most one purchase of the same stock as its free shares: the one worth
  closest to the dividend, within the DIV-05 window and for 0.5 to 1.5 times its amount. If the customer marked the
  payment as scrip, there is no lower limit, as they may have taken only part of it in shares.
- **DIV-15** Company equity purchases are never free shares.

## What the tab shows

- **DIV-11** Figures: dividends collected, last 12 months, yield on the current value, worth of the scrip dividends.
- **DIV-12** A chart of all dividends received per year, by stock (scrip hatched) or as totals split into cash and scrip.
- **DIV-13** Dividend history, oldest first, for all tickers or one: ex-dividend date, ticker, shares, dividend per
  share, amount and how it was received, with totals and the number of suggested scrip payments to check.
- **DIV-14** The [projection of future dividends](future-dividends.md).

Code: `domain/portfolio.py` (`dividend_payments`, `recorded_scrip`, `suggest_scrip`, `scrip_purchases`, `type_change`),
`application/portfolio.py`, `adapters/api/dividends.py`, `frontend/src/pages/portfolio/Dividends.tsx`.
Tests: `tests/test_portfolio.py`, `tests/test_api.py`.
