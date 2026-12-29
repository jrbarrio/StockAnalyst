# 10 The app in several languages: plan

Implements the [intent](intent.md). There are six steps. Each one updates its specs first, ends with `npm run check`
passing, and stops there for the owner to look at it and commit it.

Status: agreed on 2026-12-28, with the [eight points](#agreed-by-the-owner) and the [glossary](#glossary). Started
the same day. The [results](#results) are below. The branch is `multi-language`, and the owner makes the commits.

## Before starting

Checked on 2026-12-28 by reading the code, and with throwaway scripts outside the repository.

| Fact | Consequence |
|---|---|
| In a Chromium set to English, typing `10,35` in the price of the form gives **1035**, without an error: the browser drops the comma. Set to Spanish it gives 10.35. The language of the page makes no difference. Firefox wasn't tried | It is a defect of today, and worse in a page in Spanish, which invites to type a comma. The app has to read the number itself, not the browser |
| The form of a transaction is forgotten when leaving the page: only an outage keeps it (`unsent`). The language is chosen on another page | To keep a half-filled form, as the intent asks, it has to be kept while changing pages |
| Every error reaches the client as an English sentence in `message`, some with another inside, such as `cannot_delete` | The client needs the reason and its values, not the sentence |
| The model of the Copilot gets the same sentences as the customer, when a tool or a change fails | Keep telling it everything in English, whatever the page shows |
| `Screen.tsx` chooses the colour by the text of the verdict. Tabs, periods, statements and views are remembered by their label (`useRemembered`) | They need names of their own |
| The summary, risk and catalyst of the technical analysis are sentences built in the domain with figures already formatted | The domain has to give facts, and the client the sentences, as ARC-02 and `schemas.py` already ask of figures |
| Plotly writes large numbers of an axis as `k`, `M` and `B`, and months in English. It accepts other separators and a language of our own in its settings | No other file of Plotly is needed, but `B` has to be avoided in Spanish |
| Excel stores numbers and dates as such (EXP-13) | Only its texts are translated: the spreadsheet writes the figures in its own language |
| The CSV is already written for spreadsheets in Spanish (EXP-08) | Only its names change |
| `find` and `sign_in` name the columns of `customers` | With the new code and without `make db-schema`, nobody can use the app: it has to be run first |

## Design

### Who writes the texts

- **The client writes everything that is on the page**, in both languages. The server sends reasons, facts and values, which
  is what it already does with figures. The language can then change at once, without asking for anything again.
- **The server writes only the files**, which it already makes.
- **The model is always told things in English**, as now, so its instructions and the messages it gets stay as they were tested.

### The texts of the client

No library. `frontend/src/texts/en.ts` has an object with every text, and `es.ts` has another with the same type:

```ts
export const en = {
  record: 'Record',
  noDividendsIn: (years: number) => `No dividends in the last ${years} ${years === 1 ? 'year' : 'years'}.`,
};
export const es: Texts = { /* a missing text, or one with other values, doesn't compile */ };
```

A sentence with figures is a function, so each language orders and counts in its own way. A library such as i18next or
FormatJS would add its own syntax for plurals, and files whose values TypeScript can't check without another tool. It would
be worth it with translators from outside or many languages.

- The language is kept in one place, which the root of the page listens to, so `format.ts` and the charts use it without
  passing it through every component. `<html lang>` follows it.
- What is kept while pages change, which are the import and the Copilot's conversation, keeps its texts as functions of the
  language. So their messages and cards change with it too. Questions and answers stay as they were written.
- Yahoo's summaries and headlines are marked as English for screen readers.

### Nothing left in English

| What could be missed | What finds it |
|---|---|
| A text in one language only, or with other values | `tsc` |
| A text written in a page instead of in `texts/` | An ESLint rule on the text and the labels of JSX, with what ESLint already has |
| One that gets to the page in another way, such as the headers of a table | A test that draws every page, tab and card with a made-up language, whose texts are all between `⟦` and `⟧`. Any other word that isn't in the test data's Yahoo texts fails |
| A reason of the server that the client can't write | The type of the API, and the cases below |
| A text of the files in one language only | A dataclass without defaults, and a test of both |

### Reasons in place of sentences

`Error` becomes `code`, `reason` and `values`. `code` stays as it is: it decides what the page does. `reason` says which
sentence, and `values` what goes in it. `message` goes away, as nobody else uses the API.

```json
{"code": "invalid_input", "reason": "price_missing", "values": {"symbol": "TEF.MC", "date": "2021-02-15"}}
```

- `InvalidInput`, `FileRejected` and `Unreadable` take a reason of a closed list, in `domain/errors.py`, and its values.
  `str()` gives both, for the log. The problems of an import's rows have the same two fields.
- The sentences stay the same in English, those for the owner included, such as "Start it with `make db-up`".
- `tests/test_reasons.py` has an example of each reason, fails if one lacks it, and writes them to
  `frontend/src/texts/reasons.cases.json`, as `test_format_cases.py` does. The client's test writes each one in both
  languages, and compares the English with the sentence of today.

| Domain | Now | After |
|---|---|---|
| `Criterion` | `name` and `detail`, in English | A `key`, such as `payout`, and its values |
| `Screen.verdict` | `'all criteria met'` | `'all_met'`, `'timing_pending'`, `'not_met'` |
| `TrendAnalysis` | Three texts | Which sentences apply, and their values. The rules that choose them stay in the domain |

The Copilot's tools give the model these facts instead of the sentences. A model reads figures only by their names, so
their schema says what each one is.

### Which language

- **ACC-14** (new): the language is that of the account. Without one, that of the browser, if it is English or Spanish in any
  of its variants, taking the first of its list that is one of them; otherwise English.
- `db/init/09_customer_language.sql` adds `customers.language`: null, `en` or `es`. Null is "not chosen".
- `GET /api/session` gives it, and `PUT /api/session/language` changes it. In My profile the page changes when the server has
  saved it, not before.
- On the sign-in page, choosing changes the page at once and is remembered in that tab. Sign in with Google then sends it as
  `/login?language=es`, and it is saved in the same query that registers the customer. If nothing was chosen on that page,
  signing in doesn't touch the language of the account.
- After logging out, the sign-in page is again in the language of the browser.
- Another tab that is open changes when it is reloaded, not in the middle of something.

### Figures and dates

| | English, as now | Spanish |
|---|---|---|
| Amount | `1,234.56 EUR` | `1.234,56 EUR` |
| Percentage | `+12.34%` | `+12,34 %`, with a space that doesn't break |
| Large | `4.56B`, `1.50T`, `1.50M` | `4.560 M`, `1.500.000 M`, `1,50 M` |
| Under a million | `950.00K` | `950.000` |
| Date in words | `24 Dec 2026` | `24 dic 2026` |
| Date in tables and messages | `2026-12-24` | `2026-12-24`: it can only be read in one way |

- In Spanish, from 1,000 million on there are no decimals, and thousands are always separated, also in four digits.
- The rounding is the same code for both. The cases that Python writes are repeated for Spanish.
- In Spanish, the axes of large amounts are in millions, and their title says so.
- The calendar of the date field is the browser's, and follows its language, not that of the page.

### Numbers typed in the form

Shares and price become text fields that the app reads, with the numeric keyboard on a phone:

| Typed | Page in English | Page in Spanish |
|---|---|---|
| `10.35` or `10,35` | 10.35 | 10.35 |
| `1.234` | 1.234 | Rejected: "write 1,2340 or 1234" |
| `1,234` | Rejected: "write 1.2340 or 1234" | 1.234 |
| `1,234.56` or `1.234,56` | 1234.56 | 1234.56 |

It is the rule of the import (IMP-07): the mark of the page's language is the decimal one, another that can only be read in
one way is accepted, and the rest is never guessed. This also corrects the `1035` above, in English.

### The Copilot

The client sends the language of the page with each step. The instructions add the names of the pages, tabs and buttons that
the model may mention, as the customer sees them, and still ask for the answer in the language of the question. The notice, the names
of the tools and the cards are the client's, so they are translated. OpenRouter is called as now: no new request, and no
new way to fail.

### The files

`GET /api/export/{extension}?language=es`, with English if it is missing. The names in each language are in
`adapters/files/`. The domain only knows the columns and types by their keys.

| English | Spanish | | English | Spanish |
|---|---|---|---|---|
| Date | Fecha | | Buy | Compra |
| Ticker | Ticker | | Company equity | Plan de acciones |
| Name | Nombre | | Scrip dividend | Scrip dividend |
| Type | Tipo | | Sell | Venta |
| Shares | Acciones | | Dividend in cash | Dividendo en efectivo |
| Price | Precio | | Dividend in shares | Dividendo en acciones |
| Currency | Divisa | | Sheet Transactions | Operaciones |
| Amount | Importe | | Sheet Dividends | Dividendos |
| Received as: Cash, Shares | Recibido en: Efectivo, Acciones | | Ex-dividend date | Fecha ex-dividendo |

- **"Scrip dividend" stays in English on purpose.** It records the shares received, and "Dividendo en acciones" only marks a
  dividend. With both translated they would be nearly the same words, and an import would record another thing.
- The import accepts the names of both languages, also mixed in a file, as somebody can add rows to an old one. `Date` and
  `Fecha` in the same table are a repeated column, and `Transactions` and `Operaciones` in the same file are rejected.
- A message about a column or a sheet quotes the name that the file has. The names that are missing are given in the language
  of the page.
- The name of the file, its layout and its figures' format in CSV don't change.

## Glossary

The customer is addressed as "tú". Agreed by the owner:

| English | Spanish | | English | Spanish |
|---|---|---|---|---|
| My portfolio | Mi cartera | | Dividend yield | Rentabilidad por dividendo |
| My tickers | Mis tickers | | Payout ratio | Payout |
| Observation | En observación | | Ex-dividend date | Fecha ex-dividendo |
| Alerts | Alertas | | P/E, trailing and forward | PER, últimos 12 meses y estimado |
| My profile | Mi perfil | | EPS | BPA |
| Holding | Posición | | Market cap | Capitalización |
| Transaction | Operación | | Price/book | Precio/valor contable |
| Shares | Acciones | | Income statement | Cuenta de resultados |
| Average cost | Coste medio | | Balance sheet | Balance |
| Net invested | Inversión neta | | Cash flow | Flujo de caja |
| Gain | Ganancia | | Bullish, bearish, mixed | Alcista, bajista, mixta |
| Weight | Peso | | Overbought, oversold | Sobrecompra, sobreventa |
| Money-weighted return | Rentabilidad ponderada por capital | | Golden cross, death cross | Cruce dorado, cruce de la muerte |
| Split | Split | | Maximum drawdown | Caída máxima |
| Reverse split | Contrasplit | | Timing signals | Señales de entrada |
| Cash dividend | Dividendo en efectivo | | Fundamentals | Fundamentales |
| Price target | Precio objetivo | | Strong buy to strong sell | Compra fuerte, comprar, mantener, vender, venta fuerte |

RSI, SMA, EMA, ADX, EBITDA, EV and PEG stay the same.

## What can go wrong

No outside service gets a new request.

| What happens | What the customer sees |
|---|---|
| Saving the language fails, as there is no database or the app doesn't answer | The page of today for those errors (ARC-04), in the language it had. Choosing again is safe: it only sets a value |
| The answer to saving it is lost | The page stays in the old language, and the new one appears when it is reloaded |
| The language is changed in two tabs | The last one stays |
| Another account has signed in | `customer_changed`, as in any change: nothing is saved |
| `/login?language=` has another value | It is ignored, and the sign-in goes on |
| Google fails after choosing on the sign-in page | The page comes back in the chosen language, and the next try sends it again |
| The browser doesn't let the page remember anything | The choice of the sign-in page still goes with the button, but is lost if the sign-in fails |
| The client gets a reason that it doesn't know, as the server was updated and the page is old | "Something went wrong. Reload the page." in its language |
| The app starts without `make db-schema` | Nobody can use it. The log says which column is missing. The README and the last step say to run it first |
| A language is chosen while the Copilot works, a card waits or a file is checked or recorded | They go on, and their texts change. Nothing is sent again or stopped |

## Steps

### Step 1: the client's texts in one place

- [x] `texts/en.ts`, the language kept in one place, and every text of the client taken from it.
- [x] Names of their own for what is remembered or compared by its label.
- [x] The ESLint rule, and the test with the made-up language.

Check: the browser tests pass without changing what they expect, and the screenshots are the same as before.

### Step 2: reasons and facts from the server

- [x] `reason` and `values` in the errors and in the problems of an import, with their cases.
- [x] The keys of the criteria, verdicts and technical analysis, and their sentences in the client.
- [x] What the Copilot's model gets: errors in English, and the facts explained in the schemas.
- [x] `make api-types`.

Check: the same as in step 1. A throwaway script compares the sentences of before and after, over the test tickers and the cases, one by one.

### Step 3: figures, dates and the form

- [x] `format.ts` in both languages, with its cases, and the settings of Plotly.
- [x] The two number fields of the form, which is also kept while changing pages.
- [x] Tests of every row of the table of typed numbers.

Check: in English only the form changes. The charts are looked at in both languages, with amounts over 1,000 million.

### Step 4: Spanish, and choosing it

- [x] `texts/es.ts`, with the approved glossary.
- [x] The column, the operation, the sign-in, and the choice in My profile and on the sign-in page.
- [x] The language in the instructions of the Copilot.
- [x] Browser tests in Spanish: each page and tab, an error, an import, a card, and changing the language with a form, a
      preview and a conversation open. The buttons that choose the language, in `PRESSES`.
- [x] Screenshots of every page in Spanish, at 1,280 and 390 px: nothing cut or out of view.
- [x] The saving of the language, with a temporary Postgres and never the owner's: a new customer, one who had chosen, one
      who signs in without choosing, and `make db-schema` twice over an old backup.

Check: success criteria 1 to 6.

### Step 5: the files

- [x] The three files in both languages, and the import of both.
- [x] Tests: each file in Spanish imported with the page in English and the other way round; one with mixed names; repeated
      columns and sheets; and files exported before this change, kept as test data.
- [x] Look at the PDF and the Excel file in Spanish, with the longest names.

Check: success criterion 7. The time to check a file of 5,000 rows is the same as before.

### Step 6: try it for real and finish

- [x] In Chrome and Firefox, set to English and to Spanish: the first language, and a comma and a point typed in the form.
- [x] A CSV and an Excel file in Spanish, saved again by LibreOffice, and imported.
- [x] The real questions of change 05 with the page in Spanish, some in each language. This uses requests of the owner's key, so
      ask first.
- [x] The owner reads every page in Spanish, with their own portfolio. Accepted on 2026-12-28, after `make db-schema`.
- [x] `README.md`, `STATUS.md`, `CLAUDE.md`, `docs/TECH_STACK.md` and the diagrams.
- [x] A security review, and a review against `docs/REVIEW.md`, by an agent that didn't write the change. Then `docs/IMPROVE.md`.

Check: the eight success criteria.

## Agreed by the owner

On 2026-12-28:

1. **No library for the translations.** TypeScript checks them. The alternative is i18next or FormatJS.
2. **`message` goes away from the API**, and `reason` and `values` replace it. The alternative is that the server writes
   the messages in both languages: fewer changes, but there would be two places with texts, and those on the page wouldn't change with the language.
3. **The form reads the numbers itself**, also in English, where `10,35` is now 1035. `1,234` is rejected instead of being 1234.
4. **A half-filled form stays when changing pages**, also in English. Now it is lost.
5. **"Scrip dividend" isn't translated**, so that it isn't confused with "Dividendo en acciones".
6. **Dates in tables stay as `2026-12-24`** in both languages.
7. **After logging out, the sign-in page follows the browser again**, not the language of who left. So one customer's language
   never passes to another on a shared computer.
8. **The CSV in English keeps the decimal comma and `;`** of EXP-08.

## Results

Built on 2026-12-28, all the steps in a row, as the owner asked, without commits in between.

| Tried | Result |
|---|---|
| Chrome 159 and Firefox 162, set to English and Spanish | Each starts in its language. `10,35` and `10.35` are both 10.35. `1,234` in English and `1.234` in Spanish are refused, with how to write them |
| `10,35` in Firefox before this change | Not tried |
| CSV and Excel in both languages, saved again by LibreOffice | They import the same as the originals |
| Files exported by the code of before | They import the same as those of now. The CSV in English is the same, byte by byte |
| Checking a CSV of 4,999 rows, one at a time, with the in-memory adapters | 0.47 s before and after |
| Temporary Postgres: old schema with a customer, then every script twice | The customer has no language, and the values chosen stay. Signing in without choosing doesn't change it; another value is refused |

With the real model, `openai/gpt-6-luna`, over the in-memory data and with the page in Spanish, asking in both languages:

| Run | Result |
|---|---|
| 9 questions, 3 times each: evolution, a purchase at `9,5`, a sale of too many shares, an export, the criteria, the technical analysis, deleting (in both languages) and changing the language | 27 of 27 in the language of the question, and every card right. In 47 requests; the median took 1.8 s and the slowest 5.1 s. But 3 of 6 answers about the criteria or the technical analysis quoted the code `all_met`, and none said how to delete or to change the language |
| With the instructions corrected: the last five of those questions, 5 times each | 25 of 25 right, without codes, in 37 requests |
| With the instructions corrected: the other four, 3 times each | 12 of 12 right, in 25 requests |

A first run of 33 requests doesn't count, as the script stopped reading before the answers.

What differs from the plan:

- "Entry signal" is "Señal de compra", as "Señales de entrada" are the timing signals.
- The names of the sheets are in `adapters/files/sheets.py`, apart from the others: the process that opens an Excel file has a
  limit of memory, and would otherwise load pandas.
- A stock with fewer than 26 days of prices said "Below" in the criterion of the EMA. Now it says that there isn't enough
  history, also in English.
- A file can have 1,000 columns at most (IMP-04), and `/login` takes the language only from the app's own page: both from the
  security review.
- In the PDF, thousands under a million are written out in Spanish, as on the page.

### Reviews

On 2026-12-28, by two agents that didn't write the change, who tried each finding for real. Security: nothing above Low.

| Finding | Now |
|---|---|
| With fractions of shares, a refused sale said "only 0.30000000000000004 held" | Fixed |
| The analysts' consensus was translated, against decision 6 of the intent | Fixed: it is in English |
| Another site could change the language of an account by starting a sign-in | Fixed |
| A 5 MB CSV with millions of columns took 1.40 s to check, 0.53 s before the change | Fixed: a limit of columns. It takes 0.18 s |
| Agreement of a notice of the import in Spanish; dates and decimals in the tooltips of charts; the second of two languages chosen in a row was ignored | Fixed |
| A language chosen on the sign-in page and left there goes to the next customer of that tab | Not fixed: GAP-23 |

That codes reach the customer happened twice, on the page and in the Copilot's answers: AGENTS.md has it now. Putting each error
back in a copy showed that the test of the two languages in a row didn't see it, and it was corrected.

### After the reviews

On 2026-12-29, when the branch was pushed and `docs/IMPROVE.md` was followed again:

| Found | Now |
|---|---|
| The first run on GitHub failed, although every check passed here: git had changed the line endings of the CSV kept as test data, as `core.autocrlf` asked | Fixed: git converts no file (`.gitattributes`). The next run passed |
| Putting each fixed finding back in a copy, no test failed for three: the consensus translated, against decision 6 of the intent; the agreement of the notice of the import; and the dates in the tooltips of charts | A test of each, seen to fail |
| The wait that 50 large files at once cause, given by the security review, hadn't been measured again after limiting the columns | Measured, below |

It is the second time that a test passes only because of a setting of this computer, after the time zone in change 07:
AGENTS.md has it now. The tests of the server and of the client also pass with the time zones of Tokyo and Los Angeles.

50 files checked at once, with the real server and a temporary Postgres. Each figure is the longest wait of another request, in
two tries with 50 customers and two with one:

| File | Before the change | Now |
|---|---|---|
| 4,999 ordinary rows | 0.4 to 0.5 s | 0.4 s |
| 5 MB, almost all separators in the row of titles | 2.7 to 4.4 s | 1.8 to 2.2 s |
| 5 MB, 1,000 columns and 4,999 rows | 1.0 to 1.6 s | 1.1 to 1.8 s |

## Undoing it

Going back to the previous code is enough: it ignores the new column. A file exported in Spanish couldn't be imported then.
