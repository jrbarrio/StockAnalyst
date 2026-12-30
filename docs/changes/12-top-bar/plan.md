# 12 Language and export in the top bar: plan

Implements the [intent](intent.md). There are three steps. Each one updates its specs first, ends with `npm run check`
passing, and stops there for the owner to look at it and commit it.

Status: agreed on 2026-12-29, with the [six points](#agreed-by-the-owner). Steps 1 and 2 are built. The branch is `top-bar-redesign`, and
the owner makes the commits.

## Before starting

Checked on 2026-12-29 by reading the code, and with throwaway pages outside the project.

| Fact | Consequence |
|---|---|
| My portfolio asks for the portfolio in its three tabs, and the answer is null exactly when there are no transactions | The page already knows whether there is something to export, without another request. The intent thought that only the Transactions tab knew |
| If that request fails after a null, the client still has the null. It happens when the first transactions need an exchange rate that isn't stored | "Nothing to export" is said only if the last answer was right. Otherwise Export is offered and the server answers |
| What an export is doing is kept in the Transactions tab, and is lost on going to another page. The frame of the pages (`Layout`) stays, also during an outage | It has to be kept in the frame |
| In Chrome, with a mouse and with touch, the second click of a double one presses the button, or opens the list, that was under the menu. Ignoring presses near the first one for half a second prevents it, and at 700 ms both work again | That is what a closing menu does. Firefox wasn't tried |
| In Spanish, the three buttons take 388 px while a file is prepared. The main area can have 419 px in all on a computer, with a window of 769 | The bar chooses short labels by its own width, not the window's |
| At 360 px the short bar takes 288 px in Spanish and English, with the button of the sidebar | It fits |
| `ChangeType` already has a list in a popover that opens, places itself, closes and gives back the focus | The menus take that code instead of having their own |
| `1.234` typed with the page in Spanish is refused, as it can be two numbers. If the page is then changed to English, it is recorded as 1.234 shares. The opposite happens with `1,234` | It is a defect of today, rare because the language is in another page. In the bar it is two presses away, so it is fixed here |

## Design

### The menus

`components/Menu.tsx` is the part of `ChangeType.tsx` that isn't about types: a button and a list in the browser's popover.
Export, the language and Change type use it.

- It opens with a press, Enter or Space, and the focus goes to the first option, or to the list if it has none.
- Tab and the up and down arrows go through the options. Moving never chooses: only a press, Enter or Space does.
- Escape, its button, or going elsewhere closes it. After Escape or choosing, the focus is on its button.
- A key held down does nothing more. Otherwise Enter would open the menu and choose its first option.
- Those of the bar open below it, aligned with the right edge of their button and always inside the window. Change type stays
  where it is now.

**The second click.** On choosing, the menu closes at once. For half a second, a press less than 24 px from the first one is
ignored, whatever is there. It is a function of its own, `ignoreSecondClick`, which the close button of a message also uses:
the page moves up when the message goes, and Delete could come under the pointer. A press anywhere else works at once.

### The bar

`components/TopBar.tsx` has, from left to right: on a phone, the button of the sidebar; then Export, the language and
Copilot. The page of the portfolio puts Export there, as it does with its figures in the sidebar, so that no other page has it.

| Width of the bar | Export | Language |
|---|---|---|
| 500 px or more | Icon and `Export` | Icon and `English` |
| Less: phones, and some computers with a narrow window | Icon | `EN` |

**Export**

| Moment | What it shows |
|---|---|
| Closed | `Export` |
| Open | CSV, Excel and PDF, each with what it has, and the notice that the files aren't protected |
| Open, without transactions | "There is nothing to export yet." |
| Preparing a file | `Preparing…`, and it can't be pressed. With the short label, the icon pulses. Screen readers hear which file |
| The file arrives | As at the start. The browser shows the download |
| It fails | As at the start, with the message below the bar |

**Language**

- Each language by its own name, with a mark on the current one. Choosing that one only closes the menu.
- While it is being saved, the button and the mark show the chosen one, as My profile does now, and another can be chosen. If
  it can't be saved, they go back to the one of the page.
- On the sign-in page it is the same menu in the same corner, without the rest of the bar. It goes on working as now: the page
  changes at once, and the choice goes with the sign-in.

### Messages

A strip between the bar and the page, which doesn't scroll, so it is in view wherever the page is.

- It says what failed and why: "The Excel file was not downloaded. …" or "The language was not changed. …". It names the
  file because it can appear on another page.
- It stays when changing pages, until it is closed or the same thing is tried again. One for each of the two at most.
- It has no Try again: the menu is just above, and with some errors trying again would fail the same.
- An error that stops the page isn't repeated in it, as the page already says it.

**Leaving My portfolio while a file is being prepared** doesn't stop it. The file is downloaded on whatever page, or the strip
says why not. On coming back meanwhile, Export still says that it is preparing one.

### When the page has stopped

| | Bar |
|---|---|
| No database, or the app doesn't answer | Language and Copilot. Export goes with the page, and comes back with Try again |
| The account has changed (ACC-13) | The same. Choosing a language is refused by the server and changes nothing |
| It isn't known who has signed in, as the session couldn't be read | No bar, as now |
| The session has ended | That of the sign-in page |

### A number typed before changing the language

The form remembers in which language each number was typed. If the page is now in another one and the number can be read in two
ways, it is refused with both ways to write it, as in TX-26. `10,35` can be read in only one way, and goes on being recorded.

### Where things go

| Path | Change |
|---|---|
| `components/Menu.tsx`, `components/doubleClick.ts` | New. The menu, and ignoring the second click |
| `components/TopBar.tsx` | New. The bar and its messages. `Layout.tsx` keeps what the export and the language are doing |
| `components/LanguageMenu.tsx` | In place of `LanguageChoice.tsx`, which goes |
| `pages/portfolio/ExportMenu.tsx` | In place of `ExportButtons.tsx`, which goes |
| `pages/portfolio/Portfolio.tsx`, `Transactions.tsx` | The first puts Export in the bar, and the second loses the buttons |
| `pages/portfolio/ChangeType.tsx` | Uses `Menu` |
| `pages/portfolio/TransactionForm.tsx`, `typedNumber.ts`, `unrecorded.ts` | The language of each number |
| `pages/Profile.tsx`, `pages/SignIn.tsx` | Without the two options, and with the menu |
| `components/placing.ts`, `Icon.tsx`, `styles.css`, `texts/` | Aligning to the right, icons, the bar and the new texts |
| `application/copilot.py` | Where the language is chosen |

No new dependency, request, setting or change to the API or the database.

## What can go wrong

No outside service gets a new request. The Copilot's instructions change, but not how it is called.

| What happens | Code | What the customer sees |
|---|---|---|
| Four files are being prepared | `files_busy` | The strip. Waiting solves it, and Export can be pressed again |
| Excel or PDF without an exchange rate | `exchange_rate_not_loaded` | The strip, with how to load it. CSV works |
| The transactions were deleted in another tab | `invalid_input` | The strip. The page is read again, and the menu says that there is nothing to export |
| The file can't be written, or the language can't be saved, by a defect | `internal` | The strip: the details are in the log |
| The app doesn't answer, or the file is cut off halfway | `unreachable` | The page stops, with Try again. No file is saved |
| The database is out | `storage_unavailable` | The same |
| Another account has signed in | `customer_changed` | The page stops, with Reload. No file or language is saved |
| The session has ended | `not_signed_in` | The sign-in page |
| The browser blocks the download | None: the app can't know | Nothing, as now |

| Meanwhile | What the customer does | Result |
|---|---|---|
| A file is being prepared | Changes the language | The file is in the language of when it was asked for |
| | Asks the Copilot for another | Two files, as now |
| | Records or deletes | The file has what there was when the server read it |
| | Goes to another page, or comes back | Described above |
| A language is being saved | Chooses another | They are saved in order, and the last one stays |
| | Goes to another page | It is changed there |
| A menu is open | A change made elsewhere leaves nothing to export | The menu says so, and Escape still closes it |
| | Scrolls, or turns the phone | It stays by its button |

There is no Stop for an export of the page, as now.

## Step 1: the menu and the language

- [x] Specs: ARC-09, ACC-11, ACC-15, COP-24 and TX-26, and the table of pages in `spec.md`.
- [x] `Menu` and `ignoreSecondClick`, with `ChangeType` using them. Its tests don't change.
- [x] The bar, its strip, and the language in it and on the sign-in page. My profile without it.
- [x] The number typed in another language.
- [x] The Copilot's instructions, in both languages: the menu of languages at the top of any page.
- [x] Client tests: keyboard, a key held down, the focus; the tests of `language.test.tsx`, now with the menu; a language that
      fails and is then saved, also after changing page; and numbers typed in each language and recorded in the other.
- [x] Browser tests: the language from every page and from the sign-in page; a form, an import and a card half done, now without
      leaving the page; a failure in view at the end of a long history, on a computer and on a phone.
- [x] `test_languages.py` also looks for English and for cut texts in the bar, which it leaves out today.

Check: success criteria 2 and 5 to 7 for the language.

**Found while building it**, as the language had never changed with a page open:

- The charts kept their texts, as each figure is kept until its data changes. Now also until the language does.
- An error of the transaction form stayed in the previous language. It is now kept as a function of the texts.
- Escape in a list, also that of Change type, closed the Copilot too. Now it closes only the list.

The double clicks of the language and of the close button of the strip are already tested here. In a copy without
`ignoreSecondClick` their eight cases fail. In jsdom every press is at the same place, so the client tests run without it, except its own.

## Step 2: Export

- [x] Specs: the introduction, EXP-01, EXP-06, ARC-09 and COP-22.
- [x] The menu in the bar, and nothing left in the Transactions tab.
- [x] Client tests: every code of the table, for what is shown and where; the file that arrives, or fails, on another page; coming
      back while it is prepared; no transactions, before and after recording the first; a portfolio that can't be valued after
      having none; and the language changed while a file is prepared.
- [x] Browser tests: the three formats from the three tabs, with the same content as before; no Export on the other pages; the
      notice in view before choosing; CSV without the exchange rate; and a failure in view at the end of a long history, on a
      computer and on a phone.
- [x] The bar at 360 px, 390 px, 769 px and 1,280 px with the Copilot open, in both languages, also while preparing: nothing cut,
      covered or out of the window. The panel covers part of the bar below 1,280 px, as it does today, and that isn't checked.

**Double clicks.** In `PRESSES`, on a computer and on a phone, in a history longer than the screen:

- the three formats, two languages and the close button of the strip;
- the second press comes 150 ms after the first, without waiting for the answer as the other cases do, and again once the file
  has arrived;
- they check that only one thing was sent, and also that nothing beneath was pressed: the same page, and no list open;
- the menu is opened over a tile of the map and over a Delete, or the test would prove nothing;
- each one has to fail with `ignoreSecondClick` taken out, in a copy.

The mark of GAP-22 goes from the export. The gap stays for the Copilot's Stop, which this change doesn't touch.

Check: success criteria 3 to 7.

**Found while building it:**

- The double clicks went into `CLOSING`, beside `PRESSES`, as those of the language in step 1. There are 48 cases, and all of them
  fail in a copy without `ignoreSecondClick`. Their files come from a stand-in, as a real one can take longer than a double click.
- On a computer, Change type is under the menu by only 3 px in the browser of the tests, which hides the scrollbar. A real one moves the
  page 15 px to the left, so the test does it too. Delete is under it only on a phone.
- With the Copilot open at 1,280 px, and at 769 px, the bar has the short labels.

## Step 3: try it for real and finish

- [ ] Chrome and Firefox on the computer, over the in-memory data: the menus, the double click and the three files.
- [ ] A phone, by the owner.
- [ ] With the real model: how to change the language, 5 times in each language, and how to export, 3 times in each. About 16
      requests of the owner's key, so ask first. The results go here.
- [ ] Look at the screenshots of every page in both languages, beside those of the mockup.
- [ ] `STATUS.md`, and the diagrams if something in them has changed.
- [ ] A security review, and a review against `docs/REVIEW.md`, by an agent that didn't write the change. Then `docs/IMPROVE.md`.

Check: the eight success criteria. The eighth depends on the model, so only the real one can show it.

## Where it differs from the mockup

- Short labels depend on the width of the bar and not on 768 px, so a wide phone or a tablet has the whole names.
- While a file is prepared the button says only `Preparing…`: with the format, it doesn't fit in Spanish with the Copilot open.
- The strip says which file failed.
- Nothing is said when a file arrives, which the mockup only did because it downloads nothing.

## Agreed by the owner

On 2026-12-29:

1. **The page puts Export in the bar**, and the frame keeps what it is doing. The alternative is that the bar looks at the
   address, but then it would need to find out by itself if there are transactions.
2. **A press at the same place is ignored for half a second after choosing.** The alternative is to leave the menu open that long,
   which looks slow. It could later solve [GAP-21](../../spec/known-gaps.md) too, which is not in this change.
3. **An export goes on after leaving My portfolio**, and if it fails, the strip says so on whatever page.
4. **The strip has a close button and no Try again.**
5. **Change type uses the same menu.** It gains the arrows and the protection from the second click. The alternative is not to touch it, and have the
   same code twice.
6. **A number that can be read in two ways is refused if the language has changed since it was typed.** It isn't in the intent, but this
   change makes it easier to record a wrong one.

## Undoing it

Going back to the previous code is enough: nothing new is stored.
