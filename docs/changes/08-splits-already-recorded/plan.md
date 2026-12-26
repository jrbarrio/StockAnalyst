# 08 Splits already recorded: plan

Implements the [intent](intent.md). There are four steps. Each one updates its specs first, ends with `npm run check`
passing, and stops there for the owner to look at it and commit it.

Status: agreed on 2026-12-26, with the option proposed in each of the [decisions](#agreed-by-the-owner). The branch is
`choose-which-splits-count`, and the owner makes the commits.

## Before starting

Checked on 2026-12-26 by reading the code, and with a throwaway script outside the repository.

| Fact | Consequence |
|---|---|
| `split_transactions` is the only place that adds the shares of splits. `CustomerService.with_splits` and the check of an import (`check_sales`) call it | Leave out there the splits that don't count, and pass the choices to both |
| Holdings, value, dividends and sales add up every transaction of `CustomerService.transactions()` | A split that isn't counted can't be in that list. The history gets it separately |
| Prices and dividends are unadjusted with the splits of the ticker, without looking at the customer | Nothing to do for SPL-06. A test makes sure that it stays so |
| Each change compares what is recorded with what it was checked with, in `Recorded`, with the customer's row locked | Add the choices to `Recorded`, and every change notices them, the import too |
| Not counting a split can leave a later sale without shares: 1,000 shares, a split of 1.05 and a sale of 1,050 | Check the sales, as with a change of type |
| With two splits of 1.05 and 1,000 shares, they add 50 and 52. If the first doesn't count, the second adds 50; if its 50 shares are recorded by hand, 52 | Later splits come out right by themselves |
| The Copilot gets the same figures as the page, and a model adds up what is called `shares` | A split that doesn't count has 0 in `shares`, and what it would add in another field |
| The app rounds the total down, and a broker the shares added. For issues of 1 for 23 and 1 for 65, whose ratio Yahoo rounds, they differ by 1 share in 3% to 5% of the holdings up to 200,000 shares, and never by more | One share of difference is needed, and is enough |
| `make db-schema` applies a new file to a database that exists, and `make db-restore` runs it too | The new table needs nothing else |

### How often it would ask without reason

A purchase of a random size within the 60 days, compared with the shares that the split adds:

| Holdings and purchases | Ratios | One share at most | And also less than half of those added |
|---|---|---|---|
| 1 to 50 shares | 1.01 to 1.05 | 4.4% | 2.0% |
| 1 to 50 | 1.2 to 4 | 5.1% | 4.8% |
| 1 to 1,000 | 1.01 to 1.05 | 0.3% | 0.3% |
| Hundreds, up to 5,000 | 1.01 to 1.05 | 0.04% | 0.04% |
| Hundreds, up to 5,000 | 1.2 to 4 | 0.7% | 0.7% |

The intent uses the second: if a split added 1 share, the first would also ask about a purchase of 2. With few shares and
a large ratio it still asks without reason 1 time in 20, which only costs an answer.

## Design

### The rules

1. For each customer, a split that adds shares **counts**, **doesn't count**, or has no choice yet, and then it counts.
2. One that doesn't count adds nothing to what that customer holds. Later splits apply to the shares that are left.
3. The app asks about a split without a choice if a purchase looks like its shares:
   - recorded as Buy or Scrip dividend, and dated from the day of the split to 60 days after;
   - its shares differ from those added by one at most, and by less than half of them.
4. A purchase is compared only with the last split before it. If several look like the same split, the app asks about
   the one closest in shares, and the oldest of those.
5. A choice is refused if it leaves any sale without enough shares. This is checked for both answers, as rounding down
   means that more shares can become fewer (SPL-03).
6. Only a choice changes the figures. Asking changes nothing.
7. A choice belongs to the date of the split. If Yahoo moves it, the split counts again.
8. The choice isn't tied to the purchase. If the purchase is deleted later, the split still doesn't count, and its row says
   so.

### Where things go

| Path | Change |
|---|---|
| `db/init/08_split_choices.sql` | `customer_splits`: customer, ticker, date of the split and `counted`. Deleted with the followed ticker, as `customer_dividends` |
| `domain/portfolio.py` | `split_transactions` takes the choices. A function gives the splits that don't count, for the history, with the shares that they would add. Another finds the purchases that look like the shares of a split. `Recorded` has the choices |
| `application/ports.py`, `adapters/postgres_customers.py`, `tests/fakes.py` | Reading the choices, and `set_split_counted(customer_id, symbol, split_date, counted, checked)` |
| `application/customers.py` | `count_split`, through `_change`. `with_splits` takes the choices |
| `domain/importing.py`, `application/importing.py`, `adapters/api/files.py` | The choices in the check of sales, and the mark of the preview |
| `adapters/api/transactions.py`, `schemas.py`, `errors.py` | The operation, the new fields and the errors |
| `frontend/src/pages/portfolio/` | `SplitQuestions.tsx`, new; `Transactions.tsx` and `ImportPanel.tsx` |
| `adapters/api/copilot_tools.py`, `frontend/src/copilot/` | The description of `list_transactions`, and a line in the card |

### The operation

`PUT /api/transactions/splits/{symbol}/{split_date}`, with:

| Field | Meaning |
|---|---|
| `counted` | Whether the split counts |
| `purchase_id` | The purchase that the question was about, or null if the choice is made in the row of the split |

It returns the ticker, the date, `counted` and the shares of the split. With `purchase_id`, the server checks that the
purchase still looks like the shares of the split. Otherwise, answering "Same shares" after deleting the purchase in
another tab would take away the only record of them.

In `GET /api/transactions`, each split gets:

- `counted`: false for those that don't count, which are listed too. Null for a purchase or a sale.
- `shares`: 0 if it doesn't count, so that adding up the list gives the shares held.
- `shares_left_out`: what it would add if it counted, or null if it counts.
- `looks_recorded_by`: the id, date, shares, price and type shown of the purchase, if there is something to ask, or null.

### Saving

As every other change: one at a time for each customer (TX-25), checked again with the row locked, and saved whole or not at
all. Recording, deleting, changing a type, removing a ticker and importing notice a choice made meanwhile.

### The page

Between the form and the history, one question for each split that has one, so it appears beside the message of what was
just recorded, and is also there for what was recorded before:

```
Bought 260 SAN.MC on 2020-12-03 at 2.4000.

┌──────────────────────────────────────────────────────────────────────────┐
│ Are these the same shares?                                               │
│ The split of SAN.MC on 2020-11-16 already added 260 shares, and you      │
│ recorded a purchase of 260 on 2020-12-03. If they are the same, they     │
│ count twice.                                                             │
│ [Same shares: don't count the split]   [Different: count both]           │
└──────────────────────────────────────────────────────────────────────────┘

2020-11-16  SAN.MC  Split (?)               +260     –   –   [Don't count]
2020-11-16  SAN.MC  Split, not counted (?)     –     –   –   [Count]
```

- With more than three questions, the first three are shown, and how many are left.
- The row of a split that adds shares has one button, with the opposite of what it does now. It is sent at once, without a
  confirmation, as the other changes of the history (TX-11). Reverse splits have none.
- The row of one that doesn't count shows no shares. Its help says how many it would add.
- After a choice there is one message, in the place of those of the history: "The split of SAN.MC on 2020-11-16 no longer
  counts: 260 shares fewer." If the question was about a Buy with a price, it adds that those shares count at
  that cost, and that if they were free, their type can be changed to Scrip dividend.
- While it is sent, and until the history has been read again, the buttons of the questions and of every row are disabled.
  Then the focus goes to the message after a question, and stays on the button of the row otherwise. The first plan sent it
  always to the row, which in a long history hid the message; the review found it.
- On a phone the two buttons of a question are one above the other.

### The import

A new transaction that looks like the shares of a split is marked in the preview, with a warning that names the rows and
says that the page will ask after importing. The marks are part of `agreed`, as those of IMP-29. The choices themselves
aren't in the files.

### The Copilot

It gets no new tool. The description of `list_transactions` explains `counted` and `looks_recorded_by`, and its instructions
say that it can't make the choice. After recording, the card says, in words of the app, that the shares look like those of
a split and that the choice is in Transactions.

## What can go wrong

No outside service is called.

| What happens | What the customer sees |
|---|---|
| A sale would lack shares | `oversold` (409): "Can't change whether the split counts: there wouldn't be enough shares (…)". Nothing changes. No Try again: the same would fail |
| The purchase was deleted, or no longer looks the same, before answering | `question_changed` (409), new: "Your transactions have changed, so nothing was done". They are read again, and the question goes or changes |
| Yahoo no longer has that split, no shares were held before it, or the ticker isn't followed any more | `split_not_found` (404), new: "This split no longer applies to your shares, so nothing was changed". The history is read again |
| The split is a reverse one | `invalid_input` (422). The page never asks for it |
| Another choice for the same split was made in another tab | The last one stays, checked with what is recorded now |
| Something else changed while it was being checked | It is checked again, without saying anything |
| More than four changes of the customer at once | `changes_busy` (503): try again in a moment |
| The answer doesn't arrive, or the database fails | The page stops, as for any outage. Once it is back, the history shows whether the split counts |
| The history can't be read again after the choice | Its error, in place of the history and the questions |
| A question is waiting and the customer records, deletes or imports something | The questions are calculated again with the history |
| The purchase is deleted after answering "Same shares" | Neither the split nor the purchase count. The row of the split says "not counted" and has Count |
| The new table is missing, because `make db-schema` wasn't run | Every page with transactions fails with "Something went wrong", and the log names the table. `STATUS.md` and `TECH_STACK.md` say to run it first |

There is no Stop, as with the other changes of the history.

## Step 1: the choice

- [x] Specs: SPL-01, SPL-02, SPL-05 and TX-16, new rules from SPL-07 on, ARC-12 and the data model.
- [x] The table, the domain, the service, Postgres, the fake and the API. `make api-types`.
- [x] Tests: each rule above; the cases of SAN.MC and MCM.MC of the intent; two splits; a reverse split; a sale that lacks
      shares; the limits of 60 days and of one share; the value before the split, the same either way.
- [x] A test with random portfolios: not counting and counting again gives the same figures.
- [x] Tests that a choice made between the check and the saving is noticed by each of the changes.
- [x] With two connections to a temporary Postgres, never the owner's: a choice against a sale, a deletion and an import, all
      at once. Apply the schema twice, and to a database that has data.
- [x] Measure another request during 50 choices at once, with the real server and that Postgres: of 50 customers, and of one.

Check: success criteria 2 to 6, through the API.

Result with a real Postgres 17 on 2026-12-26, in a container deleted afterwards. The schema was applied to a database from
before this change, and again, and its data stayed. 40 times each, not counting the split of 6,000 shares at the same moment as
another change, from two sets of connections:

| Against | Result |
|---|---|
| A sale of the 6,260 shares | The choice was made and the sale refused, always |
| Deleting the purchase of 260 that a sale of 6,260 needs without the split | The deletion was made and the choice refused, always |
| An import with that sale | The choice was made and the import got `import_changed`, always |
| Counting it, in another tab | Both were made, and the last one stayed |

Another request during 50 choices at once, with the real server and that Postgres:

| | 100 purchases of one ticker | 1,000 |
|---|---|---|
| Of 50 customers | 0.20 s | 0.31 s |
| Of one customer: 4 are made and 46 get `changes_busy` | 0.01 s | 0.02 s |

They need no other limit.

## Step 2: the page

- [x] `SplitQuestions.tsx`, the button in the row, the messages and the focus.
- [x] Client tests for each row of "What can go wrong", checking what is left on the page.
- [x] UI tests: recording the 260 shares and both answers; undoing one; a choice without a purchase; one refused; the purchase
      deleted in another tab; only with the keyboard; 390 px wide. Look at the screenshots.

Check: success criteria 1 to 6 in the browser.

Result on 2026-12-26: criteria 2 to 6 pass in the browser, with a split that adds 260 shares to 6,000 and another that adds
160 to 800. The focus moves as soon as the choice is made, because with a quick answer the page can show that
before the new history.

## Step 3: the import and the Copilot

- [x] Specs: a new IMP-30, IMP-19 and COP-16.
- [x] The mark in `plan_import`, in `agreed` and in the preview. The description, the instructions and the line in the card.
- [x] Tests: a file with the purchase; one whose split already has a choice; a mark that appears after the preview; the card.

Result on 2026-12-26: marking takes 0.06 s at most for a file of 5,000 rows of 1 ticker, also with the same row repeated, or
of 200 tickers, and 0.13 s with 1,000 tickers, all of them with nine splits.

To know which purchase the card is about, `POST /api/transactions` also answers its `id`. The card reads the transactions
again after recording: it is done meanwhile, the conversation goes on without waiting, and if they can't be read it says
nothing of splits. The question is in Transactions in any case.

## Step 4: finish

- [x] GAP-06 goes from `known-gaps.md`, and what the intent leaves out is added. `STATUS.md`, `TECH_STACK.md` and the diagrams
      if something in them changed.
- [x] The owner runs `make db-backup` and `make db-schema`. The app of this branch doesn't work with their database before
      that.
- [x] The owner tries it with SAN.MC. Done on 2026-12-26: it works.
- [x] A security review, and a review against `docs/REVIEW.md`, by an agent that didn't write the change.
- [x] `docs/IMPROVE.md`.

Check: the six success criteria.

Result of the review on 2026-12-26, tried with the real server and a temporary Postgres: nothing about security, one important
finding and three nits, all fixed.

| Finding | Fix |
|---|---|
| After answering a question in a long history, the page went down to the row and the message was out of view, also the reason of a refusal | The focus goes to the message. A browser test has a history longer than the screen |
| No test noticed a purchase being compared with an earlier split when the last one doesn't count (SPL-10) | A test with 51 shares, which look like those of both |
| No test noticed the question calling a recognized scrip a purchase | A test |
| The `id` of a row's button had spaces | Hyphens |

The review also compared the preview of 1,407 random imports with what the page asks afterwards: they were always the same.
A backup from before this change is restored over the new table only after deleting `customer_splits`, as `TECH_STACK.md` says.

Left open: the message of Delete, Change type and the button of a split is also out of view in a long history (GAP-19), which
came with change 07 or before. On a phone the question is just
below what is in view after recording (GAP-20). No real model has been asked about splits that don't count: the Copilot was tried with its
stand-in.

## Agreed by the owner

On 2026-12-26:

1. **The question is between the form and the history**, one place for what was just recorded, what was imported and what was
   there before.
2. **If the split doesn't count, the shares cost what the customer recorded**, and the message says how to make them free with
   Scrip dividend. That can mark a dividend up to 60 days before, or 15 after, as taken in shares (DIV-05); SAN.MC has none
   near that split. Making them free always would ignore a price really paid.
3. **If the purchase is deleted after answering "Same shares", nothing else changes**, and the row of the split offers Count.
   Counting it again without asking would change figures that the customer didn't touch.

## Undoing it

Going back to the previous code is enough: it doesn't read the new table, so every split counts again. The table can stay.
