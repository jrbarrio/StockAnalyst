# 12 Language, export and account in the top bar: intent

Status: the language and the export, agreed on 2026-12-29 and built. The account and the sign-in were added on 2026-12-30 at the
owner's request, and agreed that day, as was their part of the [plan](plan.md#step-4-the-account-and-the-sign-in).

## Problem

Some options that concern the whole app or the whole portfolio are where they have to be found:

1. **The language** is chosen in My profile, a page with nothing else to do in it (ACC-15). A customer who sees the app in a
   language that they don't read has to find that page first.
2. **The export** is in the Transactions tab, above the history (EXP-01), although the file has the whole portfolio. From
   the Value or Dividends tab nothing shows that it exists.
3. **The account** is in two places of the sidebar: who is signed in, with Log out (ACC-08), and My profile, a page among those of
   the stocks that has only its data. They take the space above the figures. On a phone, they are hidden with the sidebar.
4. **The sign-in** is a button in the middle of its page, and nothing at the top, where the account will be, says that one is missing.

The bar at the top of every page has room, and today holds only the Copilot button and, on a phone, the one that opens the
sidebar (ARC-09).

## Proposed outcome

The bar has a language menu on every page, an Export menu in My portfolio, the Copilot button and, at its right end, an account menu. On the
sign-in page, the button to sign in with Google is in that place. The rest of the app stays where it is.

The design is [mockup A](../../mockups/12-top-bar/a-toolbar/index.html), chosen from [three](../../mockups/12-top-bar/README.md):

| Computer | Phone |
|---|---|
| ![Computer](../../mockups/12-top-bar/a-toolbar/portfolio.png) | ![Phone](../../mockups/12-top-bar/a-toolbar/phone.png) |

The mockup doesn't have the account, which comes from [mockup B](../../mockups/12-top-bar/b-header/index.html), in the bar of A.

The mockup defines the look and the place of things. Where it differs from this document or from the
[specs](../../spec/spec.md), the documents win.

## What changes

| | Today | After |
|---|---|---|
| Language, signed in | Two options in My profile | A menu in the bar of every page, with each language by its own name |
| Language, signed out | Two options below the title of the sign-in page | The same menu, in the same corner |
| Export | Three buttons in the Transactions tab | One menu in the bar, in the three tabs of My portfolio and on no other page |
| Notice that the files aren't protected | Beside the buttons | In the menu, with the formats |
| Without transactions | No buttons | The menu says that there is nothing to export |
| My profile | Account data and language | Only the account data |
| Who is signed in, and Log out | In the sidebar, below the pages | In the account menu, on every page |
| The link to My profile | In the sidebar, with the other pages | In the account menu. The page and its address don't change |
| Signing in with Google | A button in the middle of the page | The same button in the bar, beside the language. The page keeps its explanation and its messages |
| Import | Above the history | The same, as its panel opens there |

On a phone, Export is an icon and the language its code, `EN` or `ES`; both keep their full names for screen readers.

## Goals

- **Each option is in one place.** The controls move, they aren't repeated. The Copilot goes on exporting too (COP-22).
- **The same files and the same choice.** What is exported, its name, its language and its errors don't change (EXP-02 to
  EXP-20), nor how a language is saved and which one each customer sees (ACC-14, ACC-15).
- **What happens is seen from anywhere.** A file being prepared, an export that fails and a language that can't be saved are
  shown by the bar, whatever the tab and however far down the page is.
- **Changing the language still loses nothing** (LAN-02). It can now be done in the middle of anything: a half-filled form, an
  import in preview, a card of the Copilot.
- **Exporting doesn't depend on the portfolio being valued.** If an exchange rate is missing, CSV still works (EXP-11).
- **Signing in and out works as today.** The session, who can sign in, the messages of a rejected sign-in and what logging out
  deletes don't change (ACC-01 to ACC-07, ACC-12, ACC-13).
- **A visitor finds how to sign in** although the button isn't in the middle: the text of the page says where it is.
- **It works with the keyboard, touch and a screen reader**: the menus open, move, choose and close with the keyboard, and the
  focus goes back to their button.

## Not included

- The other parts of mockups B and C: the pages in the bar, and the title and tabs of the page in it.
- Other ways to sign in, a picture of the customer, or changing their data.
- Changes to the files, the formats, the import, the languages, the API or the database.
- Export of anything but the whole portfolio, or from other pages.
- Other changes to the sidebar, or any to the Copilot's panel.

## Effect on the specs

| Document | Change |
|---|---|
| [Architecture](../../spec/system/architecture.md) | ARC-09: what the bar has, on which pages, and on a phone |
| [Sign-in and profile](../../spec/accounts/sign-in-and-profile.md) | ACC-08: the account menu. ACC-03 and ACC-06: where the button to sign in is. ACC-11: My profile has no language, and is opened from the menu. ACC-15: where the language is chosen |
| [Export and import](../../spec/portfolio/export-and-import.md) | The introduction, EXP-01 and EXP-06: where Export is, its notice, and what it shows without transactions |
| [Copilot](../../spec/copilot/copilot.md) | COP-22 speaks of the buttons of the page. COP-24: where My profile and Log out are |
| [Specifications](../../spec/spec.md) | The table of pages |
| [Known gaps](../../spec/known-gaps.md) | GAP-22, about pressing Export twice, has to be looked at again |

**The Copilot has to be told.** Its instructions send customers to My profile to choose the language
(`application/copilot.py`), which would be wrong. They need changing in the same step, and a real question to the model to
check it, as the stand-in of the tests can't show it.

## Risks

| Risk | Mitigation |
|---|---|
| **A double click on a format or a language presses what is under the menu when it closes**, such as Record, Delete or a tile of the map | Test it with a list longer than the screen, on a computer and on a phone, as `tests/ui/test_double_click.py` does. The plan says how it is prevented |
| The customer goes to another page while the file is being prepared, where there is no Export, and doesn't learn that it failed | Decide it in the plan, and test it |
| The bar doesn't know if there are transactions: only the Transactions tab reads them | Decide it in the plan without making the Value tab slower. If it can't be known, Export is offered and the server answers (EXP-06) |
| The language changes with a price half typed, and `10,35` is read in another way | A test for each language. A number is never guessed (TX-26) |
| The language changes while a file is being prepared | The file is in the language of the page when it was asked for |
| The bar is too narrow, with the Copilot open or in Spanish, whose words are longer | Browser tests and screenshots at both widths, in both languages |
| Customers who know where the options were don't find them | The bar is in view on every page. Nothing is left in the old places |
| The menus are the first of their kind in the app, and cover the page | One component for all, tested once |
| **A visitor doesn't see how to sign in**, with the button in a corner of an almost empty page | It keeps its colour and its whole name, also on a phone, and the text says where it is. The owner looks at it before the merge |
| Log out is pressed by mistake, as it is now beside other options | It is the last of the menu, apart from the others, and a double click on the menu can't reach it |
| With the Copilot open below 1,280 px, its panel covers the account, which in the sidebar was in view | Accepted, as with the rest of the bar: closing the panel shows it |
| A fifth button doesn't fit on a small phone | Measured: at 360 px, 17 px are left with a button of 40 |

## Success criteria

1. `npm run check` passes.
2. The language can be changed from every page and from the sign-in page, and isn't in My profile.
3. The three formats can be exported from the three tabs of My portfolio, with the same files as before, and there is no Export
   on the other pages.
4. The notice that the files aren't protected can be read before choosing a format.
5. An error of either option is in view when it happens, with the page scrolled to the end of a long history, on a computer and
   on a phone.
6. A double click on any option of the menus does one thing.
7. On a phone 360 pixels wide, in both languages, nothing in the bar is cut or pushed out.
8. Asked how to change the language, the Copilot names the menu of the bar, in both languages.
9. From any page, the account menu says who is signed in, opens My profile and logs out, with a mouse, touch or the keyboard. None of
   it is left in the sidebar.
10. A visitor signs in with the button of the bar, on a computer and on a phone 360 pixels wide, in both languages, also after a
    rejected sign-in. Without Google configured there is no button, and the page explains it.
11. A log-out that fails says so, and the customer goes on signed in.
12. Asked where to see their email or how to log out, the Copilot names the account menu, in both languages.

## Decisions

Made by the owner on 2026-12-29:

1. **Design A**: today's bar with two more menus.
2. **Export is only in My portfolio.** It always exports the whole portfolio, so on another page it could be taken for an export
   of that page.
3. **The language is no longer in My profile.**

On 2026-12-30:

4. **The account and the sign-in go to the bar too**: who is signed in and Log out, and the button of the sign-in page.
5. **My profile is opened from the account menu**, and not from the sidebar.

## For the plan to settle

- How the bar gets the Export of the page: the page puts it there, as it does with its figures in the sidebar, or the bar
  looks at the address.
- What a closing menu does with the second click, and whether that also closes GAP-22.
- What is shown of an export that ends after leaving My portfolio.
- How the bar knows that there are no transactions.
- Whether the menus use the browser's popover, as the list of types of a transaction does.
- What the bar shows when the page has stopped, without a database or because the account has changed (ARC-04, ACC-13).
