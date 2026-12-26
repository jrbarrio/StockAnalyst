# 08 Splits already recorded: intent

Status: decided, 2026-12-26. The [plan](plan.md) is agreed.

## Problem

Yahoo reports some scrip issues as splits (it was GAP-06 of the [known gaps](../../spec/known-gaps.md)). The app adds the shares of every split to
those held ([SPL-01](../../spec/portfolio/transactions.md#splits)), and this is wrong in two cases:

1. **The customer recorded the shares too.** They count twice, so the value and the later dividends are too high.
2. **The customer didn't take the shares**, for example because they sold the rights. The app adds shares that they never
   had.

Nothing warns of either. The first can be corrected by deleting the purchase, if the customer notices. The second can't be
corrected, as the row of a split can't be deleted (SPL-05).

## What the data shows

Read from the owner's database on 2026-12-26, without changing anything:

| Case | Held before | Ratio | Shares added | Purchase recorded | Same shares? |
|---|---|---|---|---|---|
| SAN.MC, 2020-11-16 | 6,000 | 1.043478 | 260 | 260 on 2020-12-03, no longer recorded | Yes |
| MCM.MC, 2026-10-09 | 800 | 1.2 | 160 | 400 on 2026-11-02 | No, a normal purchase |

- **Nobody's shares count twice now.** The SAN.MC purchase was there in November and has been deleted since. This change
  prevents the next case; it doesn't correct a figure of today.
- **Small ratios aren't rare**: SAN.MC, EBRO.MC, IBG.MC and VID.MC have splits of 1.01 to 1.05, and VID.MC has one every
  year from 2018 to 2026.

## Proposed outcome

When a purchase looks like the shares that a split already added, the app says so and asks. For each split that adds
shares, the customer can choose whether it counts for them. Until they choose, it counts, as now.

## Goals

- **Never guess.** A real purchase can look the same, so figures change only when the customer chooses.
- **Say it where the shares are recorded**, and in the history for those already there.
- **One choice covers both cases**, and it can be undone, which gives the previous figures again.
- **An answered question isn't asked again.**
- **The same checks as any other change.** A choice that leaves a sale without enough shares is refused and changes nothing
  (TX-05).

## When it asks

A purchase looks like the shares of a split if all of this is true:

- It is dated from the day of the split to 60 days after. That of SAN.MC was 17 days after.
- Its shares differ from those that the split added by one at most, as brokers round differently, and by less than half of
  them. Otherwise a split that added 1 share would ask about a purchase of 2.
- The customer hasn't chosen yet for that split.

The price isn't compared, as people record these shares at 0, at the price of the day or at that of the rights.

## What not counting a split does

- Its shares aren't added for that customer. The purchase they recorded stays as it is, with its price as its cost.
- **Prices and dividends are still unadjusted with it** (SPL-06). Yahoo adjusted them for everybody, whatever the customer
  did with the shares.
- Its row stays in the history, marked as not counted, so that the choice can be found and undone.

## Not included

- Reverse splits, which always apply.
- Deciding whether a split of Yahoo was really a scrip issue: the data doesn't say.
- Several purchases that together make the shares of one split.
- Money received for rights that were sold.
- Choosing through the Copilot, or in the files that are exported and imported.

## Effect on the specs

| Document | Change |
|---|---|
| [Transactions](../../spec/portfolio/transactions.md) | New rules for the warning and the choice. SPL-01, SPL-02 and SPL-05 have the exception. TX-16 covers the choice |
| [Export and import](../../spec/portfolio/export-and-import.md) | The preview warns of these purchases. The choices aren't exported |
| [Copilot](../../spec/copilot/copilot.md) | What it is told about a split that isn't counted |
| [Data model](../../spec/system/data-model.md) | The choices of each customer, in a new table |
| [Known gaps](../../spec/known-gaps.md) | GAP-06 is removed, and what is not included is added |

## Risks

| Risk | Mitigation |
|---|---|
| A real split is marked as not counted, and most of the shares disappear | The row says how many shares it leaves out, and the choice can be undone |
| Not counting a split also changes the shares that later splits add | Calculate it in `split_transactions`, the only place that adds them, and test it with two splits |
| A choice in one tab and a sale in another leave the sale without shares | Check the choice again with the customer's row locked, as TX-16 does. Try it with two connections to a temporary Postgres |
| Yahoo changes the date of a split, and the choice no longer applies | The split counts again, as if never chosen, and the app asks again if the purchase still matches |
| Someone exports, and imports into another account | The shares count twice there, but the preview warns |

## Success criteria

1. `npm run check` passes, with browser tests of the warning, of both answers and of undoing one.
2. With 6,000 SAN.MC and a purchase of 260 on 2020-12-03, the app asks. Not counting the split gives 6,260 shares, not
   6,520.
3. With 800 MCM.MC and a purchase of 400 on 2026-11-02, it doesn't ask.
4. Without a purchase recorded, the split of SAN.MC can be marked as not counted, which leaves 6,000 shares.
5. The value of the portfolio before the split is the same whether it counts or not.
6. A choice that leaves a sale without enough shares is refused with the reason.

## Decisions

Made by the owner on 2026-12-26:

1. **A choice for each split, not only a warning.** A warning is much smaller, but it can't be silenced when both are real,
   and leaves the second case unsolved.
2. **The form records first and then says it**, with the choice beside the message. Nothing is lost, and importing and the
   Copilot, which also record, can do the same.
3. **The limits are 60 days and one share, which also has to be less than half of those added.** The 60 days come from a
   single real case, so they may need to change.

## For the plan to settle

- Where the choice is in the row of a split, also on a phone.
- What the cost should be when the purchase was recorded at the price of the day although the shares were free. Changing
  its type to Scrip dividend makes them free, but can mark a nearby dividend as taken in shares (DIV-05).
- What the page shows while a choice is being sent, if it fails, and if its answer doesn't arrive.
