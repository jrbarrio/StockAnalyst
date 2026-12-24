# Future dividends

Two separate features: a projection for the whole portfolio, and the next dividend of one stock.

## Portfolio projection

- **FUT-01** Covers from today to 31 December of next year.
- **FUT-02** Assumes each company repeats every year the dividends of its last 12 months: same amount per share, same
  dates.
- **FUT-03** Uses the shares held today and today's exchange rates.
- **FUT-04** Amounts are gross and include dividends that may end up being received as scrip.
- **FUT-05** It doesn't foresee dividend changes, new purchases or announced dividends. A special dividend paid in the
  last 12 months is repeated like any other.
- **FUT-06** Figures: total expected, next 12 months, forward yield (next 12 months / current value) and next payment.
- **FUT-07** A chart per month (default) or year, stacked by stock, and a table of the expected payments.
- **FUT-08** If no holding paid dividends in the last 12 months, a message says so.

## Next dividend of a stock

Shown in the ticker's Dividends tab.

- **FUT-09** If the ex-dividend date or the payment date Yahoo reports is today or later, that dividend is the next one,
  marked as announced.
- **FUT-10** Its amount is the one stored for that ex-dividend date, else Yahoo's last dividend if its date matches, else
  unknown.
- **FUT-11** Otherwise it is estimated: the earliest dividend of the last 12 months, moved one year ahead, without a
  payment date.
- **FUT-12** With neither, no dividend is expected.

Code: `domain/portfolio.py` (`project_dividends`, `group_projection`), `domain/dividends.py`.
Tests: `tests/test_portfolio.py`, `tests/test_dividends.py`.
