# 11 Simpler and faster tests: plan

Implements the [intent](intent.md). There are three steps. Each one ends with `npm run check` passing and its times written
here, and stops there for the owner to look at it and commit it.

Status: agreed on 2026-12-29. Nothing is built yet: step 1 starts when the owner says so.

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
