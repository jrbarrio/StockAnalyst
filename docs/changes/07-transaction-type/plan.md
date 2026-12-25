# 07 Change the type of a transaction: plan

Implements the [intent](intent.md). There are four steps, each in its own commit. Each one updates its specs first, and
ends with `npm run check` passing.

Status: agreed on 2026-12-25. All the steps are done.

## Before starting

Checked on 2026-12-25 against the code, and with a throwaway script outside the repository.

| Fact | Consequence |
|---|---|
| The check before saving compares only the ids of the transactions (`check_unchanged`, `add_import`) | Compare the types too, for every change |
| Which dividend becomes Cash depends also on the customer's choices, which another tab can change | A change of type compares the choices too |
| `useChange` discards what the page keeps only if the change succeeds. The Copilot's `makeChange` does it also after an error | Do it always: after an error the list may be out of date |
| A menu (`<select>`) in each row, as in the Dividend history, would send a change with each arrow key: from Buy to Sell it passes through the other two types. This is how browsers usually behave; it wasn't tried here | A button that opens the list of types |
| Matching dividends uses amounts in the ticker's currency (`_scrip_ids`) | Changing a type works without exchange rates |
| Calculating the labels of one ticker takes 0.07 s with 100 purchases, 1.3 s with 1,000 and 4.2 s with 2,000, half of them scrip. `recorded_scrip` calculates the shares held again for each one | Calculate them once per ticker, and measure again |
| With splits, more shares bought can leave fewer: 2.5 shares in a 1-for-4 give 0.625, but 3 give 0, as whole shares are rounded down (SPL-03) | Check the sales after every change of type, not only those that remove shares |

### Which dividend becomes Cash

Two rules were tried on 4,500 random portfolios, changing each of their Scrip dividends to Buy: 1,106 changes with
dividends every 6 months, the same with one every 3, and the same with one a month.

| Rule | Changing it back gives the previous figures | Shows Buy |
|---|---|---|
| **Only its own dividend**, the one that it marked as scrip | Always | Always with dividends every 3 or 6 months. With monthly ones, 198 of 1,106 were recognized for another dividend |
| Every dividend for which it would be recognized | Not in 100 of the monthly ones | Always |

The first one is used, as it never touches a dividend that the transaction had nothing to do with. The random purchases
were chosen to be worth about a dividend, so in real portfolios the 198 will be far fewer.

## Design

### The rules

1. A change gives the transaction one of the other three types, and keeps its id, ticker, date, shares and price.
2. The sales of the ticker are checked with the new type, splits included. If one lacks shares, nothing changes.
3. **Scrip dividend to Buy**: if this same purchase would be recognized for its own dividend, that dividend is marked as
   Cash, also over an earlier choice of the customer, as this one is later. If another purchase would be recognized, or
   another Scrip dividend transaction has the same dividend, it isn't marked. This rule was narrowed after the review: see
   step 4.
4. **No other change marks anything**, and changing back doesn't remove the mark. It has no effect while the transaction is
   a Scrip dividend, and is there if it is changed to Buy again.
5. **If a Buy is shown as Scrip after the change**, the page says for which dividend, and that choosing Cash for it in the
   Dividend history makes it a normal purchase. This can happen after changing a Sell or Company equity to Buy, or for
   another dividend in rule 3.
6. Asking for the type that it already has does nothing and isn't an error, so a repeated request is harmless.

A purchase that was recognized as scrip, made a Scrip dividend and then a Buy again, ends as a normal purchase, not
recognized. That is what the customer has said, and what criterion 5 asks for.

### Where things go

| Path | Change |
|---|---|
| `domain/portfolio.py` | `TransactionType` (`buy`, `company_equity`, `scrip`, `sell`), `Transaction.type` and `Transaction.with_type()`, instead of working it out in several places. `Recorded` keeps the id and type of each transaction. `scrip_purchases` also says which dividend each purchase is for. The dividend of rule 3 |
| `domain/portfolio_file.py` | The names in the files come from `TransactionType` |
| `application/customers.py` | `change_type`. `_change` compares types and choices, and lets the check decide what is saved |
| `application/ports.py` | `change_type(customer_id, transaction, cash_dividend, checked)`. `checked` is a `Recorded` in every change |
| `adapters/postgres_customers.py`, `tests/fakes.py` | The same. No change to the schema |
| `adapters/api/transactions.py`, `schemas.py`, `errors.py` | The operation, `recorded_type` and the errors |
| `domain/importing.py`, `adapters/api/files.py` | The warning of the preview |
| `frontend/src/pages/portfolio/` | `ChangeType.tsx`, new; `Transactions.tsx`, `ImportPanel.tsx`, and the help in `DividendHistory.tsx` |
| `frontend/src/api/queries.ts` | `useChange` also discards after an error |

### The operation

`PUT /api/transactions/{transaction_id}/type`, with `{"type": "scrip"}`. It returns:

| Field | Meaning |
|---|---|
| `symbol`, `date`, `shares`, `type` | The transaction, with its recorded type |
| `marked_as_cash` | Ex-dividend date of the dividend marked as Cash, or null |
| `recognized_for` | Ex-dividend date of the dividend for which it is shown as Scrip although it is a Buy, or null |

Each transaction of `GET /api/transactions` gets `recorded_type`, null for a split. `type` is still the one shown.

### Saving

One database transaction: lock the customer's row, compare the ids and types of the transactions and the choices with
those checked, update the type, and store the mark. If something is different, it is all checked again with the new data,
as today. Recording, deleting, removing a ticker and importing compare the same things. For an import, any difference is
still `import_changed`.

### The page

```
2024-06-12  TEF.MC  Scrip (?)       25  3.9000  97.50   [Change type] [Delete]
                                                         ┌──────────────────┐
                                                         │ Recorded as Buy  │
                                                         │ Company equity   │
                                                         │ Scrip dividend   │
                                                         │ Sell             │
                                                         └──────────────────┘
```

- The Type column stays as it is. **Change type**, beside Delete, opens a list with the type recorded, as text, and a button
  for each of the other three. Splits have neither button.
- Pressing a type sends it at once, without a confirmation. Escape, or pressing elsewhere, closes the list.
- **A recognized purchase** says "Recorded as Buy" in the list, so Scrip dividend is offered and Buy isn't. The help beside
  its label says that it was recognized, for which reason, and how to make it a normal purchase.
- The list is a `popover`, as the help is, so the table doesn't cut it on a phone. It opens above the button, or
  below if it doesn't fit.
- While a change is being sent, and until the history has been read again, the buttons of every row are disabled. Then the
  focus goes back to the button of the same row, also if the row has moved.
- Above the table there is one message, that of the last change or deletion:
  - "Changed 25 TEF.MC of 2024-06-12 to Buy."
  - With a mark: "Its dividend of 2024-06-10 is now marked as Cash."
  - If recognized: "It is shown as Scrip because it is worth about the dividend of 2024-06-10. If you received that one in
    cash, choose Cash for it in the Dividend history."
- The text below the table explains how to change the type, and that the rest is corrected by deleting and recording again.

### The import

A new transaction that equals a recorded one in all but its type is marked in the preview: "already recorded as Buy". A
warning above gives the rows: "They are already recorded with another type, perhaps because you changed it. If you
confirm, they are added as well."

- Those already skipped are left out first, and the rest are counted as in IMP-14: with one recorded and two in the file,
  one is marked.
- A row without a price is compared without it, as in IMP-14.
- The marks are part of `agreed`: if one appears or goes after the preview, the new preview is shown.

### The Copilot

It gets no new tool. Two texts change: its instructions say that it can't change the type of a transaction, and the
description of `list_transactions` explains `type` and `recorded_type`. The reason why a recorded dividend can't be
changed (COP-20) says that its transaction has to be deleted or given another type.

## What can go wrong

No outside service is called.

| What happens | What the customer sees |
|---|---|
| A sale would lack shares | `oversold` (409): "Can't change the type: there wouldn't be enough shares (selling 6 FLAT.MC on … but only 5 held)". Nothing changes. No Try again: the same would fail |
| It was deleted in another tab, or with its ticker | `transaction_not_found` (404), new: "This transaction is no longer recorded, so nothing was changed". The history is read again and the row goes, and the message stays, also if it was the last one |
| It is of another customer | The same, without saying that it exists |
| Its type was changed in another tab | It gets the type just chosen, checked with what is recorded now |
| Something else changed while it was being checked | It is checked again, without saying anything |
| The answer doesn't arrive, or the database fails | The page stops, as for any outage. Once it is back, the history shows which type it has. The type and the mark are both saved, or neither |
| An unexpected error | "Something went wrong", and the history is read again |
| The history can't be read again after the change | Its error, in place of the table |
| The list of types is open and the row changes or goes | The list shows the new type, or closes |
| Pressed twice | The buttons are disabled |
| More than four changes of the customer at once, such as from many tabs | `changes_busy` (503), new: nothing is changed, and it says to try again in a moment |
| Another tab of the page is opened meanwhile | The change is made, and the message isn't shown. The history and the Dividend history show the result |
| Another customer has signed in, or the session has ended | As everywhere |

There is no Stop, as with deleting: it can't be undone halfway.

## Step 1: change the type

- [x] Specs: TX-09, TX-13 and TX-16 of `transactions.md`, and new rules from TX-17 on; DIV-07 and a new DIV-17; ARC-12.
- [x] `TransactionType`, `Recorded` with types and choices, and the shares held calculated once in `recorded_scrip`.
- [x] `change_type` in the domain, the service, Postgres, the fake and the API. `make api-types`.
- [x] Tests: the 12 changes, each with the figures of one recorded with that type; changing back; every rule above; a sale
      that lacks shares, with splits too; a missing exchange rate; a transaction deleted, or of another customer.
- [x] A test with random portfolios: changing a Scrip dividend to Buy and back gives the same figures, and it is never
      recognized for its own dividend.
- [x] Tests that a type changed between the check and the saving is noticed by each of the five changes, and a choice by
      `change_type`.
- [x] With two connections to a temporary Postgres, in a container of its own and never the owner's: a change of type
      against a deletion, a sale, an import and a choice, all at once; and a failure between the type and the mark.
- [x] Measure another request during 50 changes at once, with 100 and with 1,000 purchases of one ticker. If it takes more
      than about 2 seconds, limit how many run.

Check: success criteria 2, 3, 4 and 8, through the API.

The descriptions for the Copilot were written in this step, as its model gets `recorded_type` from now on.

Result with a real Postgres 17 on 2026-12-25, in a container deleted afterwards. 40 times each, a change of a purchase into a
sale at the same moment as another change:

| Against | Result |
|---|---|
| Deleting another purchase that the sale needs | One was made and the other refused, always |
| A sale of all the shares | The same |
| An import with that sale | The change was made and the import got `import_changed`, always |

A scrip dividend changed to Buy while its dividend was marked as scrip: both were made, and the last one stayed. With a
failure between the type and the mark, neither was saved.

Calculating the labels of 1,000 purchases now takes 0.01 s. The first measurement of 50 changes at once was wrong: it was in
memory, and no change made another start again. The right one is in step 4.

## Step 2: the page

- [x] `ChangeType.tsx`, the single message, the focus, and `useChange`. Look at the others that use it: the form, deleting,
      following, removing a ticker and "Received as".
- [x] The texts of the table and of the Dividend history, and the Copilot's reason of COP-20.
- [x] Client tests for each row of "What can go wrong", checking what is left on the page, and that a new change or a
      deletion takes the place of the previous message.
- [x] UI tests: a change, one refused and changing it back; a recognized purchase made a Scrip dividend, and then a Buy with
      its dividend in cash; a deletion in another tab; only with the keyboard; 390 px wide. Look at the screenshots.

Check: success criteria 1, 5 and 6 in the browser.

The list closes itself, instead of the browser (`popover="manual"`), because one closed by the browser opens again when its
own button is pressed. After an error that stops the page, `useChange` discards nothing: Try again asks for everything.

## Step 3: the import

- [x] Specs: a new IMP-29, and IMP-14 and IMP-19.
- [x] The marks in `plan_import`, in `agreed` and in the preview.
- [x] Tests: each type; equal transactions counted; a row without a price; a mark that appears after the preview; a file
      exported, a type changed and the file imported, in the browser.

Check: success criterion 7.

## Step 4: finish

- [x] "Editing transactions" in `known-gaps.md` becomes editing anything but the type. `STATUS.md`, and the diagrams if
      something in them changed.
- [x] The owner tries it with a scrip dividend of their own that was recorded as a Buy, after `make db-backup`.
- [x] A security review, and a review against `docs/REVIEW.md`, by an agent that didn't write the change.
- [x] `docs/IMPROVE.md`.

Check: the eight success criteria.

There are no new components. The diagram of the web app says that the changes of each customer take turns.

Result of the two reviews on 2026-12-25, by agents that didn't write the change. Fixed, each with a test:

- A Buy changed to Scrip dividend by accident, and back, marked its dividend as Cash although another purchase was the one
  recognized for it. That one stopped being scrip, and a choice of the customer could be lost. Rule 3 marked every dividend
  that would still count as scrip; now only one for which the same purchase would be recognized, as decision 2 of the
  intent says.
- 50 changes at once of one customer made each other start again: with 1,000 purchases, another customer waited 13.5 s. While
  how the dividends were received kept changing, a change could never end. Now the changes of a customer take turns, four at
  most, and a change is checked five times at most (TX-25).
- After an error, the rows could be used before the history had been read again, and the list of types could stay open.
- On a very low screen, the list of types was cut.

They also confirmed that no customer reaches the transactions of another, that nothing was left without shares with changes
at once in a real Postgres, and that the calculation of scrip gives the same as before in 6,000 random portfolios.

Another request during 50 changes at once, with the real server and a temporary Postgres 17:

| | 100 purchases of one ticker | 1,000 |
|---|---|---|
| Of one customer: 4 are made and 46 get `changes_busy` | 0.02 s | 0.02 s |
| Of 50 customers | 0.9 s | 1.2 s |

With 5,000 it waits for about 5 s, and the same when only looking at the transactions: GAP-18 in
[known gaps](../../spec/known-gaps.md).

The owner tried it on 2026-12-25, and reports that all looks right.

Not tried: Safari and iOS.

## Agreed by the owner

On 2026-12-25:

1. **A button with a list, instead of a menu in the row** like "Received as": one more press, but the keyboard can't change
   a type by accident.
2. **Only the transaction's own dividend is marked as Cash.** With dividends close together, such as monthly ones, a Buy can
   still be shown as Scrip for another one. The page then says why, so criterion 6 holds only for its own dividend.
