# 11 Simpler and faster tests: intent

Status: draft, 2026-12-29. Waiting for the owner's [decisions](#decisions-to-make). There is no plan yet.

## Problem

`npm run check` takes about 2 minutes on the owner's computer and almost 6 on GitHub. `npm run check:quick`, which also runs
each time Claude finishes a turn (OPS-09), takes more than one, almost all of it waiting for the backend tests. The tests
have also grown with each change, to about 14,700 lines, and some check the same thing several times.

## Where the time goes

Measured on 2026-12-29, with 16 processor threads here. GitHub's times are those of the last run of `main`.

| Suite | Tests | Here | GitHub |
|---|---|---|---|
| Backend, in one process | 1,275 | 67 s | 72 s |
| Client | 2,194 | 12 s | 28 s |
| End to end, in 6 processes | 271 | 57 s | 254 s |

The first two run at the same time as the other checks, and the end-to-end tests after them.

1. **The backend tests use one processor.** With 8 processes they take 19 s instead of 61 s, on their own.
2. **The same made-up prices are built again for each test.** An import test builds ten tables of about 1,800 days before
   it starts, and that is most of its time. In a trial that kept them and gave each test a copy, the suite took 30 s in one
   process and 11 s in 6, without measuring coverage. All the tests passed.
3. **A few tests do much more work than the rest.** Two cases, of 30 random portfolios each, take 9 s together, and a PDF of
   5,000 transactions 4 s.
4. **The end-to-end tests repeat a sign-in, a page load and fixed waits.** With 12 processes instead of 6 they take 45 s
   instead of 57 s, so more processes help little. The slowest are every page in Spanish on two screens (36 s, added over
   all the processes), the double clicks (23 s) and the two without a database (14 s).
5. **The client's tests are already quick.** Its 2,194 tests are mostly formats and texts that take under a second
   together; the time is in the forms and the Copilot's cards.

## Proposed outcome

The same confidence in less time and with less test code: what is slow for no reason is made quick, what is checked twice is
checked once, and what remains is easier to read.

## Goals

- **Quicker**, on the same computer:

  | | Now | Goal |
  |---|---|---|
  | `npm run check:quick` | 67 s | 20 s or less |
  | `npm run check` | 124 s | 65 s or less |
  | The checks on GitHub | 326 s | 240 s or less |

- **Remove the cause of the wait before removing tests.** The first two causes need no test to go.
- **A test is removed or merged only if another one fails for the same defect.** The plan lists each one, with the test that
  covers it.
- **Simpler.** Fewer lines of test code, with shared helpers instead of repeated preparation, and no new layer to learn.
- **As reliable as now.** The tests pass in any order and in any number of processes.

## Not included

- Changes to the app: `stockanalyst/`, `frontend/src/` outside its tests, the database and the API.
- Changes to the rules of `docs/spec/`, or to which rules the browser tests check. If a file of tests that a spec names had to
  move, the plan would ask first.
- Lowering the 80% of coverage, leaving out a check, or running fewer of them on GitHub or in the hook.
- Fixing known gaps. Their tests stay as `xfail`.
- Replacing pytest, Vitest or Playwright, or adding libraries: pytest-xdist is already installed.
- The checks that aren't tests, which take 7 s or less here.

## Risks

| Risk | Mitigation |
|---|---|
| A test that is removed was the only one that caught a defect, and nobody notices | Compare before and after: the coverage of each file, and the rules checked in the browser. For each test removed, break the code that it protects and see another one fail |
| Tests that share prices change them, and fail or pass depending on the order | Each test gets a copy. Run them in several orders and numbers of processes |
| Several processes at once make tests that wait or measure time fail now and then, most of all on GitHub, with fewer processors | Set the number of processes for each place, and repeat the whole run several times before finishing |
| Shorter waits in the browser make its tests fail at random, or pass without seeing the defect | Replace a fixed wait only with one for something that can be seen. The second click of the double ones keeps its wait |
| Fewer random portfolios find fewer errors | See the decisions |

## Success criteria

1. `npm run check` passes here and on GitHub, in the times above. Each time is the median of three runs.
2. The browser tests still check 223 of the 306 rules, the same ones.
3. The coverage of Python (92%) and of the client (91% of lines, 88% of branches) falls by less than one point, and no file of
   the domain or application loses any that isn't explained in the plan.
4. The change touches no file of the app and no rule of the specs.
5. The whole suite passes five times in a row, and also with `TZ=Asia/Tokyo` and in a fresh clone.
6. There are fewer lines of test code than now.

## Decisions to make

1. **How far to go in removing tests.** Suggested: only those that another test makes unnecessary. Going further, such as
   leaving to the client's tests what the browser also checks, would save more on GitHub, but some defects can only be seen in
   a browser, and some rules would no longer be checked in one.
2. **The random portfolios** (60 in the tests of scrip dividends, 40 in those of the import). Suggested: fewer in each run,
   always the same ones, chosen so that they still reach the same cases.
3. **The Spanish pages on two screens.** Suggested: keep every page on both, as long texts fail on a phone and not on a
   computer, and make them quicker by signing in once for several pages.

## For the plan to settle

- How many processes each suite uses here and on GitHub, where 6 browsers share fewer processors.
- Which tests are repeated, one by one.
- Whether the browser tests can start already signed in without weakening those of the accounts.
- What the hook and `make test` run, so that they are as quick as `check:quick`.
- The order of the steps, measuring after each one.
