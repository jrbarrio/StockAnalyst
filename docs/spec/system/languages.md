# Languages

The app is in English and Spanish. [Sign-in and profile](../accounts/sign-in-and-profile.md) says which one each customer
sees (ACC-14) and how it is chosen (ACC-15).

- **LAN-01** Every text that the app writes is in the language of the page: pages, helps, charts, messages, errors, and the
  Copilot's panel and cards. What Yahoo gives stays as it is: names, business summaries, sectors, countries, headlines, the
  lines of the financial statements, the breakdown of the holders and the analysts' consensus. Summaries, headlines and the
  consensus are marked as English for screen readers.
- **LAN-02** Changing the language changes everything on the page at once, without reading any data again. A file being
  checked, a conversation, a card that waits for an answer and a transaction half entered go on, with their texts in the new
  language. What the customer and the Copilot wrote stays as it was written.
- **LAN-03** Figures in Spanish have a decimal comma and thousands separated by points, always, and are rounded as in English:
  `1.234,56 EUR`, `+12,34 %`. The space before `%` and `M` doesn't break the line.
- **LAN-04** Large figures are `4.56B`, `1.50M` and `950.00K` in English. In Spanish the largest unit is the million, as
  "billón" is another number: `4.560 M`, without decimals from 1,000 million on, `1,50 M`, and `950.000` under a million. In the
  charts, axes of large amounts are in millions, and their title says so.
- **LAN-05** Dates in words are `24 Dec 2026` and `24 dic 2026`. In tables and messages they are `2026-12-24` in both.
- **LAN-06** The names of the terms are those of the [glossary](../../changes/10-multi-language/plan.md#glossary). Customers
  are addressed as "tú". "Scrip dividend" and "Split" stay in English.

The numbers that customers type are in TX-26, the files in EXP-19 and IMP-31, and the Copilot in COP-24.

Code: `frontend/src/language.ts`, `frontend/src/texts/`, `frontend/src/format.ts`, `frontend/src/charts/spanish.ts`.
Tests: `frontend/src/texts/*.test.*`, `frontend/src/language.test.tsx`, `tests/test_format_cases.py`,
`tests/ui/test_languages.py`.
