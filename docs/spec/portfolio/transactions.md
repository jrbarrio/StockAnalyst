# Transactions

Transactions are the only source of a customer's holdings. Shares, cost, gains and dividends are all derived from them.

## Types

| Type in the form | Effect | Price means |
|---|---|---|
| Buy | Adds shares at a cost | Price paid per share |
| Company equity | Same as Buy, labelled as bought through a company plan | Price paid per share |
| Scrip dividend | Adds shares at no cost and marks a dividend as taken in shares | What each share was worth, for reference |
| Sell | Removes shares and realizes a gain or loss | Price received per share |
| Split (derived) | Adds or removes shares at no cost | None |

## Recording

- **TX-01** Fields: ticker, type, date (today by default), shares, price per share in the ticker's currency.
- **TX-02** Shares must be more than 0; fractions are allowed. Shares and prices are stored with up to 8 decimals. In a
  number of more than 15 digits, the last ones can differ from those entered.
- **TX-03** The date must be from 1 January 2000 to today.
- **TX-04** The price can't be negative. If left empty, the close of that day is used, or the last one before it, as
  quoted then (not adjusted for later splits). If there is no earlier price, the customer has to enter one.
- **TX-14** A transaction with shares, a date or a price out of range is rejected with a message, never recorded with
  another value. So is one with text that isn't a number.
- **TX-05** A sale of more shares than held on its date is rejected. Adding a sale in the past is also rejected if it
  leaves a later sale without enough shares.
- **TX-06** A ticker that isn't followed yet is added first, and downloaded if needed.
- **TX-07** Fees and taxes aren't recorded.
- **TX-15** Record is disabled while a transaction is being sent, so a double click records it once, and a rejected
  one stays in the form to be corrected. So does one that couldn't be sent, or whose answer didn't arrive, once the page is
  back after an outage; the history says whether it was recorded.
- **TX-08** On the same day, splits apply first, then purchases, then sales.

## Correcting

- **TX-09** Transactions can't be edited: delete and record again.
- **TX-10** A deletion that would leave a later sale without enough shares is refused.
- **TX-11** Deletion is immediate, without confirmation.
- **TX-16** A change is checked again if the transactions have changed meanwhile, such as in another tab or by an import, so
  that a sale never lacks shares. It holds for recording, deleting, and removing a ticker with its transactions.

## Splits

Yahoo's prices are split-adjusted, but customers record the shares and prices they actually had.

- **SPL-01** Shares added by a split are derived from the stored split ratios each time they are needed. They aren't
  stored, so they stay right when earlier transactions change.
- **SPL-02** A split applies to the shares held at the end of the previous day, counting earlier splits.
- **SPL-03** If a whole number of shares was held, the result is rounded down to whole shares, as brokers pay fractions
  in cash. That cash isn't recorded.
- **SPL-04** A reverse split removes shares and keeps the total cost.
- **SPL-05** Split rows appear in the history on the split's date, with their ratio, and can't be deleted.
- **SPL-06** Historical prices and dividends are "unadjusted" (multiplied by the ratios of all later splits) before
  being combined with the shares held then.

Yahoo reports some scrip issues as splits; see [GAP-06](../known-gaps.md).

## Files

The history can be [exported](export-and-import.md) with the buttons above it, and transactions can also be recorded by
importing a file, which checks them with the same rules.

## History

- **TX-12** All transactions, oldest first: date, ticker, type, shares, price and amount in the ticker's currency.
- **TX-13** A purchase is labelled Scrip if it was recorded as such or was
  [recognized as scrip](../dividends/dividends-received.md#shares-received-for-scrip-dividends).

Code: `application/customers.py` (`record`, `delete_transaction`), `domain/portfolio.py` (`position`,
`split_transactions`), `adapters/api/transactions.py`, `frontend/src/pages/portfolio/Transactions.tsx`.
Tests: `tests/test_customers.py`, `tests/test_portfolio.py`, `tests/test_api.py`.
