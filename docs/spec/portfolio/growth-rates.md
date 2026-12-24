# Growth rates

How fast the portfolio grew, measured in two ways. In both, purchases and sales are not growth and cash dividends are.
They always use the whole history, whatever period is selected.

## Money-weighted return

- **GRW-01** The annual rate at which the present value of all cash flows is zero (Excel's `XIRR`, 365-day years).
- **GRW-02** Purchases are money put in; sales, cash dividends and the final value are money taken out, each on its date.

| Figure | From | Initial flow |
|---|---|---|
| Growth (last 12 months) | One year before the valuation date | The portfolio's value that day, as money put in |
| Annualized growth | First purchase | None |

- **GRW-03** If no rate solves the equation, the figure is `–`.

## Gain on invested

Gain = value + cash dividends collected - net invested.

- **GRW-04** Last 12 months: the gain made in the last 12 months / net invested a year ago. Money added during the year
  isn't in the base.
- **GRW-05** Annualized: `(1 + total gain / net invested) ^ (1 / years since the first purchase) - 1`, as if all the money
  had been invested on the first day.
- **GRW-06** Not available if the net invested it divides by isn't positive, for example after selling at a large profit.

## Short histories

- **GRW-07** Both 12-month figures are `–` if the first purchase was less than a year before the valuation date.
- **GRW-08** Annualized growth is still shown, with a warning that it can look extreme.

Code: `domain/portfolio.py` (`xirr`, `money_weighted_return`, `growth_rates`). Tests: `tests/test_portfolio.py`.
