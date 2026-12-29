# 12 Language and export in the top bar: intent

Status: proposed, 2026-12-29. The [decisions](#decisions) are the owner's; the rest is still to be agreed. There is no plan yet.

## Problem

Two options that concern the whole app or the whole portfolio are inside one page, where they have to be found:

1. **The language** is chosen in My profile, a page with nothing else to do in it (ACC-15). A customer who sees the app in a
   language that they don't read has to find that page first.
2. **The export** is in the Transactions tab, above the history (EXP-01), although the file has the whole portfolio. From
   the Value or Dividends tab nothing shows that it exists.

The bar at the top of every page has room, and today holds only the Copilot button and, on a phone, the one that opens the
sidebar (ARC-09).

## Proposed outcome

The bar has a language menu on every page and an Export menu in My portfolio, beside the Copilot button. The rest of the app
stays where it is.

The design is [mockup A](../../redesign/mockups/a-toolbar/index.html), chosen from [three](../../redesign/mockups/README.md):

| Computer | Phone |
|---|---|
| ![Computer](../../redesign/mockups/a-toolbar/portfolio.png) | ![Phone](../../redesign/mockups/a-toolbar/phone.png) |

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
- **It works with the keyboard, touch and a screen reader**: the menus open, move, choose and close with the keyboard, and the
  focus goes back to their button.

## Not included

- The other parts of mockups B and C: the pages or the account in the bar, and the title and tabs of the page in it.
- Changes to the files, the formats, the import, the languages, the API or the database.
- Export of anything but the whole portfolio, or from other pages.
- Changes to the sidebar, or to the Copilot's panel.

## Effect on the specs

| Document | Change |
|---|---|
| [Architecture](../../spec/system/architecture.md) | ARC-09: what the bar has, on which pages, and on a phone |
| [Sign-in and profile](../../spec/accounts/sign-in-and-profile.md) | ACC-11: My profile has no language. ACC-15: where it is chosen |
| [Export and import](../../spec/portfolio/export-and-import.md) | The introduction, EXP-01 and EXP-06: where Export is, its notice, and what it shows without transactions |
| [Copilot](../../spec/copilot/copilot.md) | COP-22 speaks of the buttons of the page |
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
| The menus are the first of their kind in the app, and cover the page | One component for both, tested once |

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

## Decisions

Made by the owner on 2026-12-29:

1. **Design A**: today's bar with two more menus.
2. **Export is only in My portfolio.** It always exports the whole portfolio, so on another page it could be taken for an export
   of that page.
3. **The language is no longer in My profile.**

## For the plan to settle

- How the bar gets the Export of the page: the page puts it there, as it does with its figures in the sidebar, or the bar
  looks at the address.
- What a closing menu does with the second click, and whether that also closes GAP-22.
- What is shown of an export that ends after leaving My portfolio.
- How the bar knows that there are no transactions.
- Whether the menus use the browser's popover, as the list of types of a transaction does.
- What the bar shows when the page has stopped, without a database or because the account has changed (ARC-04, ACC-13).
