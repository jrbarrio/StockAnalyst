# 10 The app in several languages: intent

Status: decided, 2026-12-28. See the [plan](plan.md).

## Problem

Every text of the app is in English, and written in the code where it is used. A customer who doesn't read English well has
to understand gains, scrip dividends, technical signals and error messages in it, although the Copilot already answers in
the language of the question. Adding a language today would mean changing almost every page.

## Proposed outcome

The customer chooses the language, English or Spanish, and the whole app is in it: pages, help, messages, charts and the
Copilot's panel. What comes from Yahoo Finance stays as Yahoo gives it. Another language can be added later by translating
the texts, without changing the pages.

## Where things stand

The texts are in four places, not only in the pages:

| Where | Texts |
|---|---|
| React client | Titles, labels, buttons, help, messages, charts, names of months, and texts for screen readers |
| API | The message of each error, which the client shows as it arrives (ARC-12) |
| Domain | The names and details of the alert criteria, the verdicts, the summary, risk and catalyst of the technical analysis, and why a transaction or a row of a file is wrong |
| Files | The columns, types and titles of the CSV, Excel and PDF |

Some of them are also used as values: the client picks the colour of a verdict by its English text, and the import finds
the columns, sheets and types of a file by their English names.

## What is translated

| Text | Translated |
|---|---|
| Everything the app itself writes, in the four places above, also on the sign-in page | Yes |
| Company names and descriptions, sectors, industries, countries, headlines, holders, lines of the financial statements, and the analysts' consensus | No, they are Yahoo's |
| The titles and labels around Yahoo's data, such as "Sector" or "Income statement" | Yes |
| Ticker symbols, currency codes, and names such as RSI, SMA, EBITDA or P/E | No, unless Spanish investors use another, such as PER |
| The Copilot's answers | They stay in the language of the question |
| Logs, the loader's output, commands, code and documentation | No, they are for the owner |

## Goals

- **Nothing is left in English by mistake.** A text without its translation is found by `npm run check`, not by a customer.
- **Spanish that an investor would write**, with one term for each concept on every page, from a glossary that the owner
  approves. Plurals and sentences with figures are written for each language, not put together from pieces.
- **The figures are the same in both languages.** Only how they are written can change, never their value or rounding.
- **The choice is easy to find and lasts**, also for somebody who can't read the current language: each language is
  listed by its own name, "English" and "Español".
- **Changing the language loses nothing**: neither the page and ticker shown, nor a half-filled form, a file being imported or
  the Copilot's conversation. It doesn't send anything again.
- **English stays as it is**, except where a text has to change to be translatable.
- **Files already exported can still be imported**, whatever the language of the page.
- **Screen readers use the right voice**: the page declares its language, and Yahoo's long texts declare theirs.

## Not included

- Translating Yahoo's data, by hand, with a service or with the Copilot's model.
- Other languages, or variants such as Mexican Spanish.
- Changing the base currency, the time zone or the market data with the language.
- A version of the documentation or of the owner's tools in Spanish.

## Effect on the specs

| Document | Change |
|---|---|
| `system/` | A new document with the rules of the languages: which there are, how one is chosen, what isn't translated, and how figures and dates are written |
| [Sign-in and profile](../../spec/accounts/sign-in-and-profile.md) | Choosing the language. ACC-11 says that My profile is read-only |
| [Architecture](../../spec/system/architecture.md) | ARC-12: the language of the messages |
| [Data model](../../spec/system/data-model.md) | The customer's language, if it is kept in the account |
| [Export and import](../../spec/portfolio/export-and-import.md) | EXP-07, EXP-12, IMP-05, IMP-11 and IMP-25: the names in the files |
| [Copilot](../../spec/copilot/copilot.md) | The panel, its cards, and what the model is told about the language of the page |
| [Ticker details](../../spec/tickers/ticker-details.md), [Technical analysis](../../spec/tickers/technical-analysis.md), [Alerts](../../spec/alerts/dividend-value-criteria.md) | Which texts are Yahoo's and which are the app's |

The rules of the other documents don't change: they keep quoting the English texts.

## Risks

| Risk | Mitigation |
|---|---|
| A figure is misread. In Spanish, 1,234 is a little more than one, and a "billón" is a million millions, so `4.56B` and `1.50T` would be read as other amounts | Write them as in decision 4, and test the large amounts, in the pages, the charts and the files |
| A price typed with a decimal comma is taken as another number | Check how the form reads it in each language. Never guess, as in the import (IMP-07) |
| Translating a text that is also a value breaks something without an error, such as the colour of a verdict or an import | Separate the values from the texts first, without changing what is shown |
| A financial term is translated wrongly, and the customer understands something else | The glossary, approved by the owner before translating the pages |
| Spanish texts are longer, and are cut or push others out of view, most of all on a phone | Browser tests and screenshots of every page in Spanish, on a computer and on a phone |
| The model names a button or a page in English when the customer sees it in Spanish, or answers in the language of the page instead of that of the question | Tell it the names that the customer sees, and repeat the real questions of change 05 in both languages |
| Pages mix languages, as Yahoo's texts stay in English | Accepted for now. The rule is simple: if Yahoo wrote it, it stays |
| The browser tests find elements by their English texts | They go on in English, and others check Spanish, instead of running everything twice |

## Success criteria

1. `npm run check` passes, and fails if a text lacks its translation in either language.
2. In Spanish, every page, tab, help, chart, card and error has no English but Yahoo's and the terms of the glossary that
   aren't translated.
3. In English, the pages show the same as before.
4. A new visitor whose browser is in Spanish sees the sign-in page in Spanish.
5. The language chosen is still there after reloading, and after logging out and signing in again.
6. Changing the language with a form half filled, an import in preview and a Copilot conversation keeps the three.
7. A CSV and an Excel file exported before this change import the same with the page in Spanish.
8. The owner reviews every page in Spanish, with their own portfolio.

## Decisions

Made by the owner on 2026-12-28:

1. **The choice is kept in the customer's account**, so that it is the same on the computer and on the phone. It needs a new
   column in the database.
2. **Until one is chosen, the language is that of the browser** if it is English or Spanish, and otherwise English, also on the
   sign-in page. Current customers with a browser in Spanish will see the app change by itself.
3. **It is chosen in My profile and on the sign-in page.** The sidebar already has the navigation, the session and the
   figures of each page.
4. **Figures and dates are written as in each language**: `1.234,56` and `24 dic 2026` in Spanish, with large amounts in
   millions (`4.560 M`) instead of `B` and `T`.
5. **The exported files are in the language of the page**, and the import accepts both languages, whatever that of the page.
6. **The analysts' consensus stays in English**, with the rest of Yahoo's data, although the ratings in the chart below it,
   whose names are the app's, are translated.

## For the plan to settle

- Whether the server or the client writes the texts that now come from the API and the domain, keeping the domain
  independent of the languages.
- A library for the translations or none, and how a missing one is detected.
- The glossary.
- What happens with the messages and the Copilot's cards already on the page when the language changes.
- The language of the messages of the sign-in, before the customer is known, and what is shown if the choice can't be saved.
- The order of the steps, so that the app works after each one.
