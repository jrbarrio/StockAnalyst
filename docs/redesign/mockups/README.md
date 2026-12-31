# Top bar mockups

Three designs for [change 12](../../changes/12-top-bar/intent.md), which brings the language and the export of the portfolio
to the top of the screen. **Chosen on 2026-12-29: design A**, with Export only in My portfolio. Open each `index.html` in a browser: the pages, menus, languages and Copilot button work, and the width of the window can be
changed. The dashed box at the bottom isn't part of the design: it goes from one design to another, and shows the app
without transactions, with an export that fails, and signed out. The companies and prices are invented, and nothing is
downloaded.

Today the language is chosen in My profile and on the sign-in page (ACC-15), and the portfolio is exported from the
Transactions tab (EXP-01).

| | [A: toolbar](a-toolbar/index.html) | [B: app header](b-header/index.html) | [C: page bar](c-page-bar/index.html) |
|---|---|---|---|
| Idea | Today's bar, with two more buttons | A header across the window, with the pages and the account too | The bar becomes the head of each page, with its title and tabs |
| Export | A menu, only in My portfolio (first drawn on every page) | A menu, on every page | Three buttons in view, only in My portfolio |
| Language | A menu, with the name of the language | A menu, with its code | A switch, EN and ES |
| Presses to export or change language | 2 | 2 | 1 |
| Notice that the files aren't protected | In the menu, before choosing | In the menu, before choosing | Always in view |
| Sidebar | As today | Only the figures and lists of the page; none in My profile | As today |
| Good for | The smallest change; the pages stay as they are | The figures start at the top, and the account has its own place | Nothing is hidden, and title and tabs stay in view when scrolling |
| Bad for | The bar stays apart from the page, with empty space below | The largest change: navigation, account, sidebar and their tests | On a phone the bar takes more than a quarter of the screen, always. A third language wouldn't fit as well |

## Screenshots

| | A: toolbar | B: app header | C: page bar |
|---|---|---|---|
| Computer | ![A](a-toolbar/portfolio.png) | ![B](b-header/portfolio.png) | ![C](c-page-bar/portfolio.png) |
| Transactions, in Spanish | ![A](a-toolbar/transactions-spanish.png) | ![B](b-header/transactions-spanish.png) | ![C](c-page-bar/transactions-spanish.png) |
| Phone | ![A](a-toolbar/phone.png) | ![B](b-header/phone.png) | ![C](c-page-bar/phone.png) |

## The same in the three

- The controls move, they aren't repeated: they go from My profile and from the Transactions tab. The sign-in page has the
  language in the same corner.
- Import stays above the history, as its panel opens there.
- While a file is being prepared, Export is disabled and says so. An error is shown below the bar, on whatever page.
- Without transactions, the menu of A and B says that there is nothing to export, and C has no buttons (EXP-06).

## Decided

By the owner, on 2026-12-29:

1. Design A.
2. Export is only in My portfolio. It always exports the whole portfolio, so on My tickers or Alerts it could be taken for an
   export of that page.
3. The language can't be chosen in My profile any more.

On 2026-12-30: the account goes to the bar of design A too, with a menu like that of B, and so does the button to sign in.
