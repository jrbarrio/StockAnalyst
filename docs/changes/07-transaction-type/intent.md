# 07 Change the type of a transaction: intent

Status: decided, 2026-12-25. The plan is still to be written.

## Problem

A transaction recorded with the wrong type can't be corrected. The customer has to delete it and record it again
([TX-09](../../spec/portfolio/transactions.md)), and this has problems:

1. **The rest has to be typed again**: ticker, date, shares and price, to change something that isn't any of them.
2. **It can be refused.** A purchase whose shares were sold later can't be deleted (TX-10), so the customer has to delete
   the sales first, or record the new transaction before deleting the old one.
3. **It can be left halfway.** Between the two steps the figures are wrong, and if the second is forgotten, they stay so.

The usual case is shares received as a scrip dividend that were recorded as a Buy. Their price then counts as money
invested, which raises the average cost and lowers the gain, and the dividend can count as collected in cash as well.

## Proposed outcome

In the Transaction history, the customer can change the type of a recorded transaction in its row. Its ticker, date,
shares and price stay the same, and holdings, cost, gains and dividends are calculated again.

## What each change does

| From | To | Shares held | Cost and dividends |
|---|---|---|---|
| Buy or Company equity | Scrip dividend | Same | The shares become free, and the nearest dividend counts as scrip (DIV-05) |
| Scrip dividend | Buy or Company equity | Same | The price recorded for reference becomes the price paid |
| Buy | Company equity, or the reverse | Same | Same cost, but only a Buy can be recognized as scrip (DIV-15) |
| Any purchase | Sell | Fewer | The price becomes the price received. It needs enough shares, on that date and later |
| Sell | Any purchase | More | The gain or loss of the sale goes away |

## Goals

- **Only the type changes.** The transaction is the same one, not a new one, and nothing else about it is altered.
- **It works as if it had been recorded with that type from the start**: every figure is the same as after deleting it and
  recording it again.
- **The same checks as recording.** A change that leaves any sale without enough shares is refused, says why and leaves
  everything as it was (TX-05, TX-10).
- **It can be undone** by changing the type back, which gives the previous figures again.
- **The type shown is never a surprise.** After a change, the customer sees the type they chose, or why the history shows
  another (see below).
- **Splits can't be changed**, as they are derived (SPL-05).

## Recorded type and type shown

The history labels as Scrip two different things (TX-13): transactions recorded as a Scrip dividend, and those recorded as
a Buy that the app recognizes as scrip. This matters in two cases:

- **A recognized purchase** already shows Scrip, but is recorded as a Buy. Changing it to Scrip dividend has to be
  possible, as it makes the guess permanent. Choosing Buy would change nothing.
- **A recorded scrip dividend changed to Buy** is usually worth about its dividend, so the app recognizes it as scrip at
  once (DIV-06). Checked with the current calculations: the label, the cost and the dividend stay exactly as they were,
  and the change seems to have failed. So the same change also marks that dividend as Cash, and the page says so.

## Not included

- Editing the ticker, date, shares or price: those are still corrected by deleting and recording again.
- Changing several transactions at once.
- Changing the type through the Copilot, which keeps its three changes (COP-16), or by importing a file, which only adds
  (IMP-01).
- A history of the changes made.

## Effect on the specs

| Document | Change |
|---|---|
| [Transactions](../../spec/portfolio/transactions.md) | TX-09: the type can be changed, the rest can't. New rules for the change. TX-16 covers it too |
| [Dividends received](../../spec/dividends/dividends-received.md) | DIV-07: changing the type of the scrip transaction is another way, besides deleting it. The change can mark a dividend as Cash |
| [Export and import](../../spec/portfolio/export-and-import.md) | The preview warns of a transaction that differs from a recorded one only in its type |
| [Architecture](../../spec/system/architecture.md) | The new operation and its errors |
| [Known gaps](../../spec/known-gaps.md) | "Editing transactions" becomes editing anything but the type |

The database schema shouldn't need to change: it already stores the three marks that make up the type.

## Risks

| Risk | Mitigation |
|---|---|
| Two changes at once leave a sale without shares. The check before saving (TX-16) only compares which transactions there are, and a change of type keeps the same ones, so another tab wouldn't notice it | Compare the types too, for every change that is checked: recording, deleting, removing a ticker and importing. Try it with two connections to a temporary Postgres |
| A scrip dividend changed to Buy still shows Scrip | Mark its dividend as Cash in the same change, and say so |
| A file exported before the change is imported again: the transaction no longer matches, because the type is part of the comparison (IMP-14), and is added again | Warn in the preview, before anything is recorded |
| A price that was only for reference, perhaps 0, becomes the cost of the shares | The row keeps showing the price. With another price, the customer deletes it and records it again |
| A type is changed by accident, and every figure moves | Changing it back restores the figures |

## Success criteria

1. `npm run check` passes, with browser tests of the change, of one that is refused, and of changing it back.
2. A Buy changed to Scrip dividend gives the same holdings, cost, gains and dividends as one recorded as such.
3. A purchase whose shares were sold later can be changed to Scrip dividend without touching the sale.
4. Changing to Sell a purchase that a later sale needs is refused with the reason, and nothing changes.
5. A recognized purchase can be made a recorded Scrip dividend, and a recorded one can be made a normal purchase.
6. A Scrip dividend changed to Buy shows Buy, with its dividend in cash, also when it is worth about that dividend.
7. Importing a file exported before a change of type warns of that transaction in the preview.
8. With the type changed in one tab, a deletion in another that would leave a sale without shares is refused.

## Decisions

Made by the owner on 2026-12-25:

1. **All four types can be changed into each other**, also a purchase into a sale and the reverse. Choosing the wrong one
   in the form is an easy mistake, and the check for enough shares already exists.
2. **A scrip dividend changed to Buy marks its dividend as Cash** if the app would recognize it as scrip again, and the
   page says so. The customer has just said that it isn't scrip.
3. **An import warns of a transaction that differs only in its type** from a recorded one, and still adds it if the
   customer confirms, as both can be real.
4. **There is no confirmation**, as with deleting (TX-11), since the type can be changed back.

## For the plan to settle

- The control in the row, also on a phone, and how it tells a recognized scrip purchase from a recorded one. The API sends
  only the type shown, so it has to send the recorded one too.
- What the page shows while a change is being sent, if it fails, and if its answer doesn't arrive.
- What happens if the transaction was deleted meanwhile in another tab.
- Which dividend is marked as Cash when the purchase could be recognized for more than one, and what happens to a choice
  that the customer had already made for it. The type and the mark have to be saved together or not at all.
