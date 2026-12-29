# 11 Simpler and faster tests: plan

Implements the [intent](intent.md). There are three steps. Each one ends with `npm run check` passing and its times written
here, and stops there for the owner to look at it and commit it.

Status: agreed on 2026-12-29. Everything is built and [reviewed](#review), and the goals are met, the one of GitHub in a single run so far.

## Before starting

Tried on 2026-12-29 in a copy outside the project, with steps 1 and 2 done roughly. All the tests passed in each run.

| | Before | Tried |
|---|---|---|
| Quick check, with its slowest checks at once | 67 s | 21 s, without choosing fewer random portfolios |
| End to end, here | 57 s in 6 processes | 39 s in 8 |
| End to end, limited to four processor threads, as on GitHub | 120 s in 6 processes | 78 s in 6, and 107 s in 4 |

| Fact | Consequence |
|---|---|
| Building the made-up prices takes about 90% of the preparation of an import test | They are built once in each process, and each test gets a copy |
| The browser tests sign in 263 times, at 0.28 s each: a quarter of their time | Fewer sign-ins, and a shorter one |
| Asking for `/login` without drawing the page signs in through the same stand-in for Google, in 0.19 s | The app isn't changed, nor is a session made up. The tests of the accounts go on pressing the button |
| Waiting for two drawn frames instead of 50 ms after each action saved little: most of that wait is for data | It stays as it is |
| With four processors, 6 browsers are quicker than 4 | GitHub doesn't need fewer than now |
| `uv run pytest tests/...::test` starts slower with several processes | The number of processes goes in the commands of `package.json` and the `Makefile`, not in pytest's settings, so a single test runs as now |

## Step 1: the backend tests

1. `daily_prices` in `tests/fakes.py` keeps each table that it builds and returns a copy. A new test changes one and asks for
   it again, to see that the change isn't there.
2. `test:backend` in `package.json` runs in 8 processes, or as many as there are processors if they are fewer. So do
   `make test`, `check:quick` and the hook, which use it.
3. Fewer random portfolios:

   | Test | Now | Proposed |
   |---|---|---|
   | `test_any_scrip_dividend_can_become_a_purchase_and_go_back` | 2 × 30 | 2 × 10 |
   | `test_nothing_is_lost_in_any_portfolio` | 20, in CSV and Excel | 10, in both |
   | `test_not_counting_a_split_and_counting_it_again_gives_the_same_figures` | 30 | 10 |

   They are chosen, not the first ones. A script outside the project notes what each portfolio reaches: the lines and
   branches of `domain/` and `application/`, and the cases that matter to its rule, such as a purchase recognized for another
   dividend, a sale, or a split that leaves a fraction. The ones kept have to reach all that the present ones do. If 10
   can't, there are more. The list of cases goes in this plan.

### Result of step 1

Built on 2026-12-29. `npm run check:quick` takes 17 s instead of 67 s, the median of three runs, and the backend tests on their
own 10.5 s instead of 61 s. There are 1,254 cases instead of 1,275: 40 random ones fewer in the import and the splits, 18 more
because each scrip portfolio is now a case of its own, and one new test. The coverage of each file is the same.

| Random portfolios | Kept | What they have to reach, and do |
|---|---|---|
| Scrip dividends | 10 for each spacing, instead of 30 | A purchase recognized for another dividend, before or after it; a dividend marked as cash or not; choices of cash and of shares; no dividend collected in cash |
| Import | 10 in each format, instead of 20 | Purchases, sales, company equity and scrip dividends in three currencies; both choices in each; prices of 0 and over 100,000; shares below a millionth, over 1,000, whole and with 8 decimals |
| Splits | 10, instead of 30 | One split and several, with a reverse one or without; fractions of a share; purchases before and after the split |

They also reach every line and branch of `domain/` and `application/` that the previous ones did. The scrip portfolios came one
after another from a single seed, so they were built again with one seed each. The first 40 seeds never gave a portfolio that
collects nothing in cash, which the previous ones had once: seed 50 was looked for because of it.

- The kept tables tell 10 from 10.0, as each gives columns of another type.
- The number of processes is `-n logical --maxprocesses 8`. With `auto`, xdist can count only the physical processors, which
  could be 2 on GitHub.
- The suite also passes in 2, 3 and 4 processes, file by file, with `TZ=Asia/Tokyo` and in a fresh clone.

## Step 2: the browser tests

1. `sign_in` asks for `/login` and then opens the page of the test directly, instead of opening the first page, pressing the
   button and opening another. `test_accounts.py`, and the tests of the language before signing in, keep the button.
2. Cases that only read become one test that signs in once and goes through all of them. Each failure says which case it was,
   and one doesn't hide the others.

   | Test | Sign-ins now | Proposed |
   |---|---|---|
   | `test_every_page_is_in_spanish_and_fits` | 26 | 8: one for each address and size |
   | `test_chart_periods` | 5 | 1 |
   | `test_dividend_ranges` | 5 | 1 |
   | `test_financials` | 3 | 1 |
   | `test_periods_count_back_from_the_valuation_date` | 4 | 1 |
   | `test_the_pages_fit_beside_it` | 6 | 4: one for each customer and address |

   `test_every_page_asks_visitors_to_sign_in` doesn't sign in, but opens four browsers, and would open one.
3. The fixed waits after choosing a period or a statement become waits for what has to appear. The one before a screenshot
   stays only if the page has a chart or a map. Those of the double clicks and of "nothing was sent" stay, as there is nothing
   to wait for.
4. `make test-ui` runs in 8 processes here. On GitHub it keeps 6 unless a run there shows that another number is quicker.

### Result of step 2

Built on 2026-12-29. The browser tests take 38 s instead of 57 s, and `npm run check` 55 s instead of 124 s, the median of three
runs. Limited to four processor threads, as many as GitHub gives, they take 90 s instead of 116 s, measured at the same time.
What to expect on GitHub is [below](#after-the-three-steps).

There are 224 tests that pass instead of 260, and the 36 fewer are those joined in the table above, whose cases are now 53
subtests. They check the same 223 rules.

- The cases joined use the subtests that pytest already has. With two cases broken on purpose, each one was named, the rest
  still ran, and the rules were in the list of those that fail.
- A chart is drawn just after the page says that it has nothing left to load, so the tests wait until its data are others
  (`AppPage.redrawing`).
- With four processor threads, 4, 6 and 8 processes take about the same, 101 to 106 s with the three at once. GitHub keeps 6,
  with `UI_PROCESSES`.
- They pass also with `TZ=Asia/Tokyo`, and were run nine times without a failure.

## Step 3: repeated tests

| Test | What covers it |
|---|---|
| `test_excel.py::test_an_imported_file_has_the_same_figures` | Removed: `test_import.py::test_an_imported_portfolio_has_the_same_figures[xlsx]`, with the same portfolio and also a split |
| `test_file_languages.py::test_the_csv_in_english_is_the_one_of_before` and `test_export.py::test_the_sample_portfolio_gives_the_file_of_the_mockup` | Merged: they export the same portfolio, and their two files have the same rows. The comparison byte by byte stays, and the mockup is compared with that file |
| The fixture `meanwhile` of `test_customers.py`, `test_transaction_type.py` and `test_split_choices.py` | One in `tests/`, told what is being read when the other change arrives |
| The sale, the deletion and the change of type checked again after a type or a split changes: six tests in the last two files | One table of operations and changes, with the same six cases |

Before removing or merging each one, the code that it protects is broken on purpose, in a copy, and the test that remains has
to fail. The result goes in this table. If it doesn't fail, the test stays.

Looked at and kept, although they look repeated:

- `test_client.py::test_a_double_click_records_once` and `test_double_click.py`. The first presses twice at once and the second
  waits between presses, so each one sees a different defect.
- The two cases without a database, which take 7 s each. One has nobody listening, and the other an address that can't be
  read. Their wait is the app's own.
- `test_files_that_are_rejected` and `test_harmful_files_take_little_time_and_memory` of `test_excel.py`. They read the same
  files, but only the second limits the memory.
- The PDF of 5,000 transactions, at 4 s. It is the only one that shows how the time grows (AGENTS.md).
- The client's tests. They take 12 s next to the other checks, less than the backend ones, so the check wouldn't end sooner.

### Result of step 3

Built on 2026-12-29. The table was done as written: 1,252 backend cases, two fewer than after step 2. The six tests are now
`test_customers.py::test_shares_that_are_gone_meanwhile_cannot_be_sold`, and `meanwhile` is in `tests/conftest.py`, where it
makes the other change after the last thing that is read. The fixture `ana`, the same in four files, is there too: it wasn't in
the table, but without it the test code would have grown.

Broken on purpose, in copies, with the old tests and with the ones that remain:

| What was broken | Old | Remaining |
|---|---|---|
| Excel: prices with fewer decimals, types lost, or a choice left out | Fails | Fails |
| Excel: shares rounded | **Passes** | **Passes**, and fails since the correction below |
| CSV: the order, the mark at its start or the amounts; the mockup out of date | Fails | Fails |
| A change isn't prepared again when something else has changed | The 6 fail | The 6 fail |
| A sale, a deletion or a change of type ignores the choices about splits | 1 fails for each | 1 fails for each |
| A sale, a deletion or a change of type isn't checked | 2 fail for each | 2 fail for each |

**A test that didn't check what it said.** `test_nothing_is_lost_in_any_portfolio` ran for CSV and for Excel, but exported a CSV
in both, since before this change. Now it exports the format that it names. The app was right: the Excel cases pass, and they
fail if the shares are rounded. No other test has a parameter that it doesn't use.

### After the three steps

Two problems appeared when everything ran together, both of this change, and both are corrected:

- `tests/conftest.py` imported the whole app, which pytest does once more before it starts its processes: 1 s. The import is now
  inside the fixture.
- `schema.test.ts` of the client ran out of its 5 s once. Vitest starts about 15 processes, and next to the 8 of the backend they
  didn't fit. `scripts/check.js` gives Vitest 4, or half of the processors if they are fewer, and that test takes 0.5 to 0.7 s
  instead of 1.3 to 4.7. No limit was raised.

| | Before | Now | Goal |
|---|---|---|---|
| `npm run check:quick` | 67 s | 19 s | 20 s or less |
| `npm run check` | 124 s | 63 s | 65 s or less |
| GitHub | 326 s | 308 s in its first run, 230 s after the review, one run | 240 s or less |

The first run on GitHub missed its goal: see the [review](#review). There, the backend and the client tests already used every processor:
limited to four threads, the checks before the browser tests take 47 s instead of 49 s.

The times are the median of three runs. The test code has 4 lines fewer than before the change.

## Review

Done on 2026-12-29 against `docs/REVIEW.md`, without anything Important.

| Finding | What was done |
|---|---|
| The goal on GitHub is missed: 61 s and then 247 s for the browser tests, which were 254 s. The trials here left out the traces that GitHub recorded of every test. With four threads, the browser tests take 190 s before the change and 152 s after it with traces, and 108 s without them | GitHub runs them without traces, and repeats with traces only those that failed. The next run took 55 s and then 175 s, 230 s in all |
| `UI_PROCESSES` isn't in the spec | Added to its table of settings, with the owner's agreement. No rule changes |
| The client tests take 61 s on GitHub instead of 28 s, with 2 processes | Nothing: with 3, the checks before the browser tests take the same, 41 s against 42 s, and the slow test of the client has less room |
| `test_financials` waited once for two choices, so it could read the chart of the first one. Only from reading the code: it never failed, even with the browser 20 times slower | It waits for each one |
| `test_shares_that_are_gone_meanwhile_cannot_be_sold` was long, with three branches | One portfolio for the three operations. The seven breaks of its code were repeated, and the same tests fail |

The repetition on GitHub was tried here with a test that fails, one of its subtests, one that fails only the first time, and a
backend test that fails with every browser test passing. In that last case it repeated all of them, for 4 minutes: pytest keeps
one list of failures, and `none` only counts when it is empty. The browser tests have now a list of their own.

What stays open:

- A test that fails now and then can pass when it is repeated. Its first failure leaves a screenshot, and its trace is of the
  second time.
- GitHub's times vary: the browser tests took 254 to 290 s in the three runs before this change. The 230 s are of one run, 10 s under the goal, so a slower one can miss it.

## What can go wrong

| Problem | What is done |
|---|---|
| A test changes prices that others use | Each one has its copy, with a test that checks it |
| A test depends on another that ran before in the same process | Run each suite five times, with different numbers of processes |
| A signed-in browser that goes through several cases carries something from one to the next | Only cases that change nothing are joined. Those that record, delete or import keep a customer each |
| The quick sign-in hides a defect of the real one | The button is still pressed in the tests of accounts and languages |
| A time limit of a test isn't met with every processor busy: 60 s for the PDF, 20 s for the harmful files | They take 4 s and 2 s. Limits aren't raised without asking |
| GitHub is slower than the trial with four processors | Its time is measured after the owner pushes each step. The goal is 240 s |

## Documents

- `docs/TECH_STACK.md`: pytest-xdist runs both suites of Python in parallel.
- `CLAUDE.md`: signing in with or without the button, and the kept price tables, if a line is needed.
- `docs/STATUS.md`, after each step.
- No spec changes. No file of tests that a spec names is moved or renamed.

## Checks at the end

1. The six success criteria of the intent, with three runs for each time.
2. The coverage of each file, and the list of rules checked in the browser, compared with those of today.
3. `git diff --stat` shows no file of `stockanalyst/`, `frontend/src/` or `docs/spec/`.
4. Five whole runs in a row, one with `TZ=Asia/Tokyo` and one in a fresh clone.
5. Review against `docs/REVIEW.md`, and then `docs/IMPROVE.md`.

## Agreed by the owner

1. The three steps, in this order, with a stop after each one.
2. The numbers of random portfolios, which can only go up if they miss a case.
3. The table of repeated tests. It is short because the tests overlap less than their number suggests: most of the time is
   saved by steps 1 and 2, not by removing tests.
