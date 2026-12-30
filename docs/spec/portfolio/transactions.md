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
- **TX-26** Shares and prices are read as they are written, also in a browser of another language. A point or a comma can be
  the decimal mark if the number can be read in only one way: `10.35` and `10,35` are the same, and so are `1,234.56` and
  `1.234,56`. When both ways are possible, the decimal mark of the page's language is taken as such (`1.234` in English,
  `1,234` in Spanish), and the other is rejected with the two ways to write it: `1.2340` or `1234`. So is any of the two if
  the language of the page has changed since they began to write it, even if they have corrected it later.
- **TX-27** What is entered and not recorded yet stays in the form while the customer visits other pages. It is forgotten
  when it is recorded, or when the page is loaded again.
- **TX-08** On the same day, splits apply first, then purchases, then sales.

## Correcting

- **TX-09** The type of a transaction can be changed, into any of the other three. Its ticker, date, shares and price
  can't: delete it and record it again.
- **TX-10** A deletion that would leave a later sale without enough shares is refused.
- **TX-11** Deletion is immediate, without confirmation.
- **TX-16** A change is checked again if the transactions have changed meanwhile, such as in another tab or by an import, so
  that a sale never lacks shares. It holds for recording, deleting, changing a type, and removing a ticker with its
  transactions. A type that has changed counts as a change, and so do how a dividend was received and whether a split
  counts.
- **TX-25** The changes of one customer are made one after another: these, how a dividend was received and whether a split
  counts. With four being
  made or waiting, another one isn't made, and the message says to try again in a moment. So does one that has been checked
  five times because an import, or another process, kept changing what is recorded.

### Changing the type

- **TX-17** Everything is calculated as if the transaction had been recorded with its new type, with the price it has: that
  of a scrip dividend, only for reference until then, becomes the price paid. Changing it back gives the previous
  figures, except in TX-20.
- **TX-18** A change that leaves a sale without enough shares, the transaction itself or another, is refused and changes
  nothing. It is checked for every type: as a split rounds down to whole shares (SPL-03), more shares can become fewer.
- **TX-19** A Scrip dividend changed to Buy leaves its dividend in cash ([DIV-17](../dividends/dividends-received.md)).
- **TX-20** A Buy that was recognized as scrip, changed to Scrip dividend and back to Buy, is no longer recognized, because
  of TX-19.
- **TX-21** Any other transaction changed to Buy can be recognized as scrip at once (TX-13), and the answer says for which
  dividend. So can a Scrip dividend, for a dividend other than its own.
- **TX-22** A transaction that is no longer recorded can't be changed, and the message says so. Changing it to the type that
  it already has does nothing.
- **TX-23** Change type, in each row but those of splits, opens a list with the type recorded and the other three. Pressing
  one makes the change at once, without confirmation. Escape, or pressing elsewhere, closes the list.
- **TX-24** Meanwhile, and until the history has been read again, no other row can be changed or deleted, and nothing can be
  chosen about a split. Then one message above the history says what the last change, deletion or choice did, or why it
  wasn't made: the new type, the dividend marked as cash (TX-19) and the dividend for which a Buy is shown as Scrip
  (TX-21). If the answer doesn't arrive, the page stops (ARC-04), and once it is back the history shows the type that it
  has, and whether the split counts.

## Splits

Yahoo's prices are split-adjusted, but customers record the shares and prices they actually had.

- **SPL-01** Shares added by a split are derived from the stored split ratios each time they are needed. They aren't
  stored, so they stay right when earlier transactions change. A split that doesn't count for the customer (SPL-07) adds
  none.
- **SPL-02** A split applies to the shares held at the end of the previous day, counting earlier splits that count.
- **SPL-03** If a whole number of shares was held, the result is rounded down to whole shares, as brokers pay fractions
  in cash. That cash isn't recorded.
- **SPL-04** A reverse split removes shares and keeps the total cost.
- **SPL-05** Split rows appear in the history on the split's date, with their ratio, and can't be deleted. So do those that
  don't count, with 0 shares and how many they leave out.
- **SPL-06** Historical prices and dividends are "unadjusted" (multiplied by the ratios of all later splits) before
  being combined with the shares held then.

### Splits that don't count

Yahoo reports some scrip issues as splits. The customer may have recorded those shares, or not have taken them.

- **SPL-07** The customer can choose whether each split that adds shares counts for them. Until they choose, it counts. A
  reverse split always does.
- **SPL-08** Prices and dividends are unadjusted (SPL-06) also with the splits that don't count: Yahoo adjusted them for
  everybody.
- **SPL-09** The app asks about a split without a choice if a purchase looks like its shares: recorded as Buy or Scrip
  dividend, from the day of the split to 60 days after, and with a difference of one share at most that is also less
  than half of those that the split added. Asking changes nothing.
- **SPL-10** A purchase is compared only with the last split before it that adds shares. If several look like the same
  split, the app asks about the closest in shares, and the oldest of those.
- **SPL-11** A choice that leaves a sale without enough shares is refused and changes nothing, whichever it is (SPL-03).
- **SPL-12** An answer about a purchase that has changed meanwhile, so that it no longer looks like the shares of the split,
  changes nothing, and the message says so.
- **SPL-13** A choice is of the date of the split, not of the purchase. If Yahoo moves the split, it counts again. If the
  purchase is deleted, the split still doesn't count.
- **SPL-14** The questions are between the form and the history, three at most and how many more there are. Each has two
  answers: the shares are the same, and the split stops counting, or they are different, and both count. Then the focus
  goes to the message that says what was done, or why not, so it is in view however long the history is.
- **SPL-15** The row of a split that adds shares has a button that makes it stop counting, or count again. The choice is made
  at once, without confirmation, and the focus stays on it. The row of one that doesn't count shows no shares, and
  its help says how many it would add.
- **SPL-16** When a split stops counting, the shares of the purchase in the question keep the price recorded as their cost,
  and the message says how to make them free: with Change type, into Scrip dividend.

## Files

The history can be [exported](export-and-import.md) from the bar at the top, and transactions can also be recorded by
importing a file, which checks them with the same rules.

## History

- **TX-12** All transactions, oldest first: date, ticker, type, shares, price and amount in the ticker's currency.
- **TX-13** A purchase is labelled Scrip if it was recorded as such or was
  [recognized as scrip](../dividends/dividends-received.md#shares-received-for-scrip-dividends). In that case its help says
  that it was recorded as Buy, and how to make it a normal purchase.

Code: `application/customers.py` (`record`, `delete_transaction`, `change_type`, `count_split`), `domain/portfolio.py`
(`position`, `customer_splits`, `split_questions`, `type_change`), `adapters/api/transactions.py`, `frontend/src/pages/portfolio/Transactions.tsx`,
`ChangeType.tsx`, `SplitQuestions.tsx`.
Tests: `tests/test_customers.py`, `tests/test_transaction_type.py`, `tests/test_split_choices.py`, `tests/test_portfolio.py`, `tests/test_api.py`, `frontend/src/pages/portfolio/ChangeType.test.tsx`, `SplitQuestions.test.tsx`,
`tests/ui/test_transactions.py`.
