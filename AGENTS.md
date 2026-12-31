# AGENTS.md

Code follows `docs/STANDARDS.md`: read it before writing or changing code.

Build a change only when the owner has agreed to its plan, in words about that plan. Agreeing to an intent, or to go on with
something else, isn't that: write the plan, stop and ask. Before writing one, say which change it is for if there could be a
doubt, and check with `git branch --show-current` that the branch is the one of that change.

After a change, run `npm run check` from the project root and fix what it finds. It checks formatting, lint, types,
secrets, unit tests with their coverage and the end-to-end tests. `npm run check:quick` leaves out the end-to-end tests,
and `npm run format` fixes the formatting. Don't weaken a rule or add an exception to one without asking first.

When code calls an outside service, read its current documentation before writing it, the pages themselves and not only a
summary, and list in the change's plan every way that a request can go wrong: the errors, and also the answers that look
successful but aren't, such as one refused, empty or cut off halfway. Say what solves each one: waiting, paying, changing
the request or correcting a setting. The message says that, and Try again is offered only if repeating the same request
can work: name the errors where it can, so that any other has no button. What only the owner can solve says so in the log.
Copy every name of the documentation into the cases of one test, with what the app does for each, as `DOCUMENTED` in
`tests/test_copilot.py`; the list in the plan explains them. When a fix adds an entry, check the others again. When a real
request settles what the documentation doesn't, write the result in the plan.

For anything that takes time or can fail, test past the error: press the button that it offers, and check what is left on
the page, also while it is still reading the data again. Test also what else the customer can do then, such as asking something new instead, and that nothing already done
is forgotten. For each thing that can be waiting, a request or a question to the customer, test Stop, an answer that
arrives late, and a change made elsewhere on the page that makes it out of date. What arrives late can also find another page, the
sign-in page or another account. If it gives the focus back, the customer can be reading or scrolling by then: use
`hasMovedOn` and add it to `WAITS` in `tests/ui/test_late_answers.py`. A fix that adds a request adds its
failures too. The stand-in has to change as the server would: if it still has transactions after the error that says there
are none, the test doesn't see the message go away. Try it also with a list much longer than the screen, on a computer and on a phone: what the customer
has to read next has to be in view, and `to_be_in_viewport` checks it, as a text that exists can be out of sight. A message says only what was tried, not that something could not be
downloaded when nobody asked for it.

A press can bring something else under the pointer, such as the next card or row, and the second click of a double one then
answers what nobody has read. Add each button that sends something to `PRESSES` in `tests/ui/test_double_click.py`, with a
list longer than the screen: it presses twice at the same place, and only one thing may be sent. jsdom has no layout, so it
can't show it.

When fixing a problem, look for its cause in the rest of the app before finishing: the opposite operation, such as export
for import, the others that use the same thing, and what else is kept in the same way. Prefer one place that covers them
all, and say which ones you looked at.

The server has 40 threads for all the customers. For an operation that works or waits for more than a second, or that
starts again when something changes, measure how long another request takes during 50 of them at once, and limit how many
run if it is more than about 2 seconds. Measure it with the real server and a temporary Postgres, once with 50 customers and
once with one, whose changes get in each other's way; the in-memory adapters give times that are too good. Anything that
tries again by itself has a limit. Time what
reads data from outside with the largest that is accepted, also with the same value repeated: the time has to grow with
the size, not with its square. Check that what was timed did its work, such as how many rows were added: one refused at once is
always quick.

What is checked before saving can change before it is saved. Check it again in the same database transaction, with the
customer's row locked, as `add_import` does. The in-memory adapters can't show this: try it with two connections to a
temporary Postgres, never the owner's.

A language model reads figures only by their names and the instructions. When one that it gets isn't what its name
suggests, such as a percentage without `_pct` or a rate that is an amount, say so in its schema and in the instructions.
Codes such as `all_met` never reach a customer: the client has a text for each one, and the instructions tell the model what it
means. A stand-in for the model can't show whether it repeats them: only the real one does.

A test that passes here can fail on GitHub because of something that only this computer has: its time zone, its git settings,
its language or what it keeps in the home folder. The time zone and git's line endings have both done it. Set in the test
what its result depends on, with several values if the app has to work with all of them. After adding a file that is
compared byte by byte, or a test of dates, run the tests also in a fresh clone or in another time zone (`TZ=Asia/Tokyo`).

Times differ too. Before saying what something will take on GitHub, run the command of `ci.yml` with all its options and
variables, limited to two cores of two threads (`taskset -c 0,1,8,9` on the owner's computer), next to the code of before in the same
conditions. Its own runs vary by tens of seconds: compare several.
A test that something isn't there, or isn't pressed, has to show also that it could be: check first that it is there in the
other case, or that something can be pressed at that place, and see the test fail in a copy without the protection, in each of its cases.

Don't run two suites at once, nor more than 8 browsers in all (4 of Firefox, 2 if other programs are open): the memory runs out, and tests fail that have nothing wrong. The hook that runs when you finish is a suite too: don't end a turn while a check is running.
If `kswapd0` is working, use `UI_PROCESSES=4 npm run check`, and look at why each test failed before blaming the computer. A step that runs only when something fails is tried in a copy with each kind of failure.

At Deploy, after the review fixes and before the merge, follow `docs/IMPROVE.md`.
