# AGENTS.md

Code follows `docs/STANDARDS.md`: read it before writing or changing code.

After a change, run `npm run check` from the project root and fix what it finds. It checks formatting, lint, types,
secrets, unit tests with their coverage and the end-to-end tests. `npm run check:quick` leaves out the end-to-end tests,
and `npm run format` fixes the formatting. Don't weaken a rule or add an exception to one without asking first.

When code calls an outside service, read its current documentation before writing it, the pages themselves and not only a
summary, and list in the change's plan every way that a request can go wrong: the errors, and also the answers that look
successful but aren't, such as one refused, empty or cut off halfway. Say what solves each one: waiting, paying, changing
the request or correcting a setting. The message says that, and Try again is offered only if repeating the same request
can work. What only the owner can solve says so in the log. Test every entry of the list. When a fix adds an entry, check
the others again.

For anything that takes time or can fail, test past the error: press the button that it offers, and check what is left on
the page. Test also an answer that arrives after Stop, and a change made elsewhere on the page meanwhile.

At Deploy, after the review fixes and before the merge, follow `docs/IMPROVE.md`.
