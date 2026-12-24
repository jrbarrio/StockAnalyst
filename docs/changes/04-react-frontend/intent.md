# 04 React frontend: intent

Status: draft, 2026-12-24. There is no plan yet.

Replace the Streamlit UI with a web client in React and TypeScript, built with Vite, over a new HTTP API in Python. The
domain, services, loader and database stay.

## Problem

Streamlit works, and its limits are not the reason for this change. There are two reasons:

1. **The app can only be used through Streamlit.** The services can be called only from Python, in the same process.
   Another client, such as a mobile app, has nothing to connect to.
2. **The owner wants to work with React and TypeScript**, on an application with real use and written specs.

So the API is a result in its own right, not only a means of feeding the React pages.

## Where things stand

- The calculations are mostly in the domain, and the UI already talks only to the services (ARC-02). The API can use the
  same services.
- Some calculations are in `streamlit_app.py`, among them moving averages, weights, dividend and forward yields, and the
  totals of expected dividends. If they stayed in the UI, every client would have to repeat them.
- Streamlit also provides the Google sign-in, the session and the 15-minute cache. The new app needs its own.
- The specs have 182 rules, and the browser tests name 144 of them. Those tests find elements through Streamlit's
  internal HTML, so their scenarios can be reused but the code that reads the page can't.

## What changes

### API

- A new adapter beside the others, wired in `bootstrap.py`, which calls only the services.
- It covers everything the pages show and do, with a published description of its operations and types.
- It returns figures as values with their currency or unit, not as formatted text. The client formats them.
- Financial calculations now in the UI move to the domain or the services.
- Expected errors, such as an unknown ticker, a sale of more shares than held, a missing exchange rate or an unavailable
  database, can be told apart without reading their text.

### React client

- The same four pages, tabs, figures, help texts and messages, with the look of [change 03](../03-map-redesign/intent.md).
- The same page addresses: `/`, `/stock`, `/alerts` and `/profile`.

### Small fixes

Only these:

- Choosing whether a dividend was received in cash or as scrip uses a visible control, not a double-click on a table cell.
- The selected ticker is part of the page's address, so reloading, going back and bookmarks keep it.
- A sign-in rejected for lack of an email shows a message and a way to try another account
  ([GAP-12](../../spec/known-gaps.md)).

### Transition

Streamlit and React run side by side, over the same services and database, until React is complete. Then Streamlit is
removed, in this same change.

## Goals

- Every figure is the same in both UIs, on the test data and on the owner's real data.
- Every rule in the specs still holds, except those listed below as changed.
- Existing customers keep their data: the same Google account opens the same customer.
- The client does no financial calculations. It only formats, sorts, filters and draws.
- Each request can reach only the data of the signed-in customer. The customer comes from the session, never from the
  request (ACC-09).
- The client never receives the Google client secret, `DATABASE_URL` or internal error details.
- Phones, keyboard, contrast and the absence of outside font requests stay as they are (ARC-08 to ARC-10).
- Pages are no slower than [change 03](../03-map-redesign/intent.md) left them, measured in the same way.
- Starting the app still takes one command, `make app`.

## When Streamlit can be removed

All of these are needed:

1. The browser tests pass on React, and check at least the rules they check today, apart from any removed.
2. The figures of every page match on the owner's real data. The owner has to sign in for this.
3. The owner has used React for their normal tasks and accepts it.

Then the Streamlit code, its components, settings and dependency are deleted, and no document describes them as current.

## Effect on the specs

| Rules | Change |
|---|---|
| ARC-01 | The API's web framework joins the forbidden imports |
| ARC-02 | The API talks only to the services, and the client only to the API |
| ARC-03 | Where ticker queries are cached, and what clears the cache |
| ARC-04 | How an unavailable database is shown when a page makes several requests |
| ARC-07, ARC-08 | How the UI is tested, and where the theme is set |
| ACC-03, ACC-06, ACC-07 | Sign-in settings, the message for a rejected sign-in, and the session |
| OPS-02 | Where the sign-in secrets are kept |
| New ARC and ACC rules | The API, its errors, the session, and protection against requests from other sites |
| New TKD and DIV rules | The ticker in the address, and the cash or scrip control |

The architecture diagrams, setup, commands and `CLAUDE.md` change too. Rules on figures don't.

## Not included

- Rewriting the domain, services or loader in another language, or changing the database schema.
- Another client, or access to the API for third parties. The API serves the app's own client for now.
- New pages, figures or criteria, a new layout or a light theme.
- Hosting the app on the internet. It keeps running on the local machine.
- The other [known gaps](../../spec/known-gaps.md), including who can sign in (GAP-07).

## Risks

| Risk | Mitigation |
|---|---|
| The change is large, and an unfinished one leaves two UIs to maintain | Deliver page by page, each usable and tested. Make no other UI changes meanwhile |
| A figure changes when a calculation moves, or through rounding, dates or missing values in JSON | Move calculations first, with Streamlit still using them, and compare both UIs on the same data |
| Sign-in, the session and protection against requests from other sites are now our responsibility | Use a maintained library, keep the session in a cookie that scripts can't read, and test access to another customer's data |
| A sign-in is stored differently and registers the customer again, with an empty portfolio | Keep the same provider name and Google subject (ACC-04), and test it with an existing customer |
| Names and news links from Yahoo reach the page as harmful content | Show names only as text, and accept only `http` and `https` links |
| Testing on the real database damages transactions that can't be downloaded again | Use in-memory data for tests, and make a backup before comparing real data |
| Node and its packages are a second set of tools to install and update | Few dependencies, with locked versions |

## Decisions

Made by the owner on 2026-12-24:

1. **Keep the Python backend** and add an API to it.
2. **Run both UIs side by side**, then remove Streamlit.
3. **Keep the pages as they are**, with only the small fixes above.

## To confirm

Proposed answers, to settle before writing the plan:

1. **Are those three small fixes the right ones?** They are suggestions from reading the code.
2. **Should React be served by the API in normal use?** Proposed: yes, so there is one address, one process to start and
   simpler session cookies. Vite's own server would be only for development.
3. **Should Plotly stay for the charts?** Proposed: yes, its JavaScript version, so that the charts look the same. The
   plan should check its effect on loading time.

The plan chooses the API framework, the sign-in library and how the client gets the API's types.
