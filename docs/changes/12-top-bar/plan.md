# 12 Language, export and account in the top bar: plan

Implements the [intent](intent.md). There are five steps. Each one updates its specs first, ends with `npm run check`
passing, and stops there for the owner to look at it and commit it.

Status: agreed on 2026-12-29, with the [six points](#agreed-by-the-owner). Steps 1 to 3 are built.
Steps 4 and 5, of the account and the sign-in, were added and agreed on 2026-12-30, with their [five points](#agreed-for-steps-4-and-5). Both are done. The branch is `top-bar-redesign`, and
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

| Width for the buttons | Export | Language |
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

- [x] Chrome and Firefox on the computer, over the in-memory data: the menus, the double click and the three files.
- [x] A phone, by the owner, who also tried it in the browser of the computer. Both on 2026-12-30, without anything to correct.
- [x] With the real model: how to change the language, 5 times in each language, and how to export, 3 times in each. Done. The export was asked
      again in step 5, as its instructions changed after the first answers.
- [x] Look at the screenshots of every page in both languages, beside those of the mockup.
- [x] `STATUS.md`, and the diagrams if something in them has changed. Nothing in them has: none says where these options are.
- [x] A security review, and a review against `docs/REVIEW.md`, by an agent that didn't write the change. Then `docs/IMPROVE.md`.

Check: the eight success criteria. The eighth depends on the model, so only the real one can show it.

**Firefox** (162, that of Playwright): the browser tests of the double click, the languages and the export pass, 111 in all. The one of
the computer's Chrome was by the owner; the tests use the same engine.

**The real model**, `openai/gpt-6-luna`, on 2026-12-30, with the instructions, the tools and one question, and no data:

| Question | Result |
|---|---|
| How to change the language, page and question in English | 5 of 5 name the menu at the top of any page |
| The same in Spanish | 5 of 5 |
| Where the button to export is, in English | 0 of 3: it didn't know, and offered the file itself. The instructions now say where it is (COP-24) |
| The same in Spanish | 3 of 3: Mi cartera, Exportar |

**Reviews**, on 2026-12-30: one Important finding and nine nits. Each fix has a test that fails without it, tried in a copy.

| Found | Done |
|---|---|
| **Important.** Once a file arrived, Export took the focus from who had gone on to scroll with the keyboard, and Space then opened the menu and downloaded another. Change type, the choices about splits and the import did it too | `hasMovedOn`, in the four, with a browser test for each |
| Another error could replace that of the account that changed, and then a file was saved | It is never replaced (ACC-13) |
| A file that arrived after the session ended was saved on the sign-in page | It isn't (EXP-06) |
| A language that was saved after the session ended changed the sign-in page | It doesn't (ACC-14) |
| A number begun in one language and corrected in another counted as typed in the second | It is of the first until the field is emptied (TX-26) |
| A test passed without the language of the price, and another without the focus after exporting | Both tests are new |
| ARC-09 gave the width of the bar with its margins, and said nothing of the two pages without the whole bar | Corrected |
| The open Copilot covers the message of the bar below 1,280 px | Not fixed: [GAP-24](../../spec/known-gaps.md) |
| The mockups wrote the language of the address as HTML | Only the two languages are accepted |

Also found, and older than this change: in Firefox the date of the form is cut, [GAP-25](../../spec/known-gaps.md).

## Step 4: the account and the sign-in

Checked on 2026-12-30, by reading the code and by measuring in Chromium over the in-memory data:

| Fact | Consequence |
|---|---|
| With a button of 40 px more, the bar takes 319 of the 336 px that there are at 360, in both languages and also while a file is prepared. With the whole names, 436 px of 500 at most | It fits if the account is only an icon, at any width. At 320 px nothing is left between the buttons, but that width isn't promised |
| On the sign-in page, at 360 px, the language takes 66 px, and the longest button, "Sign in with another account" in Spanish, 207 | The button keeps its whole name on a phone |
| Any error of Log out stops the page today, also one that has nothing to do with the data | Only those that stop the page anyway go on doing it. The others use the message of the bar, as the rest of what is chosen there (ARC-09) |
| Logging out loads the page again, so what `ignoreSecondClick` knows is lost, and the second click of a double one can fall on the sign-in page | Log out can't be at the height of the bar, where the button to sign in is then. In the menu it is well below |
| `/logout` doesn't check whose page it is. On a page stopped because another account signed in, Log out ends the session of that one | As today. The page still offers Reload |
| The UI tests know that somebody is signed in by the Log out of the sidebar, in six files | They look for the account button, through `AppPage` |

**The account menu** is a `Menu` at the right end of the bar, after Copilot: `components/AccountMenu.tsx`.

| Part | What it has |
|---|---|
| Button | The icon of a person, at any width. For screen readers, "Account: Ada Example" |
| Top of the list | "Signed in as Ada Example", or the email without a name. A long one is wrapped, and never read as HTML |
| My profile | Opens the page, and is marked when it is the current one |
| Log out | The last one, after a line. While it is being done, the button can't be pressed |

`Menu` gains a text above the options, as it has one below them. My profile is an option like the others, so it can't be opened
in another tab with the middle button: whoever wants that has its address.

**The sign-in page** has in its bar the menu of languages and, at the right end, the button to sign in with Google, or with another account
after one without an email. It keeps its colour. The page keeps the name of the app, its introduction, which now ends by saying that the
button is at the top, and the messages. Without Google configured there is no button, nor that sentence.

**The sidebar** has three pages, and the figures of each page right below. In My profile it has only the pages.

| What can go wrong | Code | What the customer sees |
|---|---|---|
| Log out: the app doesn't answer | `unreachable` | The page stops, with Try again, as now. They are still signed in |
| Log out is refused, as the page isn't the app's own | `forbidden_origin` | The message of the bar: "You are still signed in. …" |
| Log out fails by a defect | `internal` | The same |
| The session had already ended, or was ended in another tab | None: it is a success | The sign-in page |
| The sign-in is rejected, or doesn't finish | `no_email`, `no_database`, `failed` in the address | The messages of now, in the page, with the button in the bar |

| Meanwhile | Result |
|---|---|
| Log out while a file or a language is on its way | The page is loaded again, and neither arrives, as now |
| Log out with a form or an import half done, or a conversation | They are lost, as now |
| Another page is opened while Log out is waiting | It goes on, and its message appears there if it fails |
| The page has stopped | The account menu stays, as the sidebar does now. When it isn't known who has signed in there is no bar, as now |

Where things go: `AccountMenu.tsx`, new; `Layout.tsx`, which loses `LogOutButton`, that text and one page of the navigation, and keeps what Log out is doing;
`TopBar.tsx`, `Menu.tsx`, `SignIn.tsx`, `styles.css`, `texts/` and `application/copilot.py`. Nothing changes in the API or the database.

- [x] Specs: ACC-03, ACC-06, ACC-08, ACC-11, ACC-15, ARC-09, COP-24 and the table of pages.
- [x] The account menu, and nothing left in the sidebar.
- [x] The sign-in button in the bar.
- [x] The Copilot's instructions, in both languages: My profile and Log out are in the account menu.
- [x] Client tests: who is signed in, with and without a name, and with one that has HTML; My profile from every page, with its mark; every
      code of the table; Log out pressed once although it takes long, and failing after changing page; the focus; the three rejected sign-ins and
      without configuring; the made-up language of `everything.test.tsx`, with the menu open.
- [x] Browser tests: Log out and My profile from every page, with a mouse, on a phone and with the keyboard only; a very long name; the bar at 360 px,
      390 px, 769 px and 1,280 px with the Copilot open, as in step 2 and now with five buttons; the sign-in page at 360 px in both languages.
- [x] Double clicks: Log out in `CLOSING`, over a tile and over Change type. Not My profile: its page, which is there by the second click,
      has nothing to press. For Log out also that the second click, on the page loaded
      again, doesn't start a sign-in. And Log out in `WAITS`, if its failure gives the focus back.
- [x] Each of them fails in a copy with the defect put in.

Check: success criteria 7 and 9 to 11.

Found by the two reviews, and fixed:

| Found | Now |
|---|---|
| Without a network, a request waited without a word, and was sent when the network came back: a log-out minutes later, for example. It was so in the whole app, and before this change | `networkMode: 'always'` for every request: it fails at once, with its message |
| After logging out, Back could show the page as the browser had kept it, with the customer's data. Before this change too | A page that comes back like that is loaded again, whoever is signed in. A form half filled is lost then |
| Log out could be pressed again between its answer and the new page | It stays disabled |
| A test of ACC-13 looked for a text that is now only in the open menu, and the double click on My profile proved nothing | It looks for the button, and the other one is gone |
| Four of the double clicks on Log out proved nothing either: the message moved the page, or the point was between two tiles | The test brings the button under the pointer before the second click. The 56 cases fail without the protection |
| With all the checks at once, the client's slowest tests ran out of time on four processors | `scripts/check.js` runs them after the others |

## Step 5: try the account for real and finish

- [x] Firefox (that of Playwright): the tests of the account, of late answers and of the double clicks on Log out pass.
- [x] By the owner, on 2026-12-30: the changes of step 4 in the app on their computer, without anything to correct. They didn't say
      whether that included a phone, or Back after logging out, which an automated browser can't show.
- [x] With the real model (`openai/gpt-6-luna`), 3 times in each language, run by the owner on 2026-12-30: how to export, which was left from
      step 3; where to see one's email; and how to log out. The 18 answers are right. In English, the export was wrong in the 3 of step 3.
- [x] Look at the screenshots of every page in both languages, and of the sign-in page.
- [x] `STATUS.md`, and the diagrams if something in them has changed.
- [x] A security review, and one against `docs/REVIEW.md`, of what is new since the last ones, by agents that didn't write it.
- [x] `docs/IMPROVE.md` again: a rule about tests that prove nothing, and that a check that is running has to end before the turn does.

Check: the twelve success criteria.

## Where it differs from the mockup

- Short labels depend on the width of the bar and not on 768 px, so a wide phone or a tablet has the whole names.
- While a file is prepared the button says only `Preparing…`: with the format, it doesn't fit in Spanish with the Copilot open.
- The strip says which file failed.
- Nothing is said when a file arrives, which the mockup only did because it downloads nothing.
- The account comes from mockup B, with an icon instead of the initials.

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

## Agreed for steps 4 and 5

By the owner, on 2026-12-30, as they are here:

1. **The account button is an icon**, and the name is in its menu. The alternative is the initials, as in mockup B: they say who it is at a glance,
   but need rules for emails, one-word names and other alphabets.
2. **It goes at the right end, after Copilot**, where most apps have it, and the button to sign in takes the same place.
3. **The sign-in page has no button in the middle**, only the text that says where it is. The alternative is to have it in both
   places, which is easier to find but repeats it.
4. **A log-out that fails uses the message of the bar**, unless the error stops the page anyway. Today it always stops it.
5. **My profile stays as a page.** The alternative is to show its four data in the menu and remove the page.

## Undoing it

Going back to the previous code is enough: nothing new is stored.
