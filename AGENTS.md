# AGENTS.md

Code follows `docs/STANDARDS.md`: read it before writing or changing code.

After a change, run `npm run check` from the project root and fix what it finds. It checks formatting, lint, types,
secrets, unit tests with their coverage and the end-to-end tests. `npm run check:quick` leaves out the end-to-end tests,
and `npm run format` fixes the formatting. Don't weaken a rule or add an exception to one without asking first.
