# Sign-in and profile

## Sign-in

- **ACC-01** Every page requires sign-in. A visitor who isn't signed in sees only the sign-in page.
- **ACC-02** Google (OpenID Connect) is the only identity provider. The app stores no passwords.
- **ACC-03** If the Google client isn't configured (missing, or still the `REPLACE…` placeholder), the sign-in page
  explains how to configure it, and there is no button. The same goes for the cookie secret.
- **ACC-04** A customer is identified by provider plus Google's stable subject id (`sub`), not by email.
- **ACC-05** The first sign-in registers the customer; there is no separate registration step. Later sign-ins update the
  email, name and last sign-in time.
- **ACC-16** The button to sign in is at the right end of the bar of the sign-in page (ARC-09), and the text of the page says so.
- **ACC-06** A sign-in without a subject or an email is rejected. The page says so and offers to sign in with another
  account; it also says when the sign-in didn't finish, whatever the reason.
- **ACC-07** The customer is registered, or their data updated, when signing in. Each request looks the customer up;
  if they no longer exist, they have to sign in again.
- **ACC-08** At the right end of the bar of every page (ARC-09), the account menu shows "Signed in as" the customer's name (or email, if there is no
  name), and has My profile and Log out. Logging out loads the page again. If it fails, the bar says that they are still signed in and why, unless the error stops the page. Without a network it fails at once too, and is never sent later by itself.
- **ACC-12** The session is a cookie that holds only the provider and the subject. It is signed, scripts can't read
  it, other sites can't send it with changes, and it lasts 30 days from the sign-in. Logging out deletes it from
  the browser; there is no list of sessions, so a copy of the cookie would still work. A page that the browser had kept, and shows again with
  Back, is loaded again. Changing the cookie secret ends all.
- **ACC-13** The tabs of a browser share the session. If another account signs in from another tab, a page of the previous
  customer shows and changes nothing more: its next request is refused, and a message says that the account has changed,
  with a button to reload the page, which no later error replaces. The same happens if the page reads the session again and it is of another customer,
  so nothing that the page keeps passes to them. The client says whose page it is in the header `X-Customer`.

The app itself has no list of allowed users: see [GAP-07](../known-gaps.md).

## Data isolation

- **ACC-09** Followed tickers, transactions and dividend choices belong to one customer, and every query on them is
  limited to that customer's id.
- **ACC-10** Market data is shared: a ticker is stored once, whoever follows it.

## My profile

- **ACC-11** It is opened from the account menu, which marks it while it is shown. Shows name, email, the date of the first sign-in ("Member since") and the time of the last one
  ("Signed in"). They are read-only: name and email come from Google.

## Language

- **ACC-14** The app is in the language of the account. Without one, it is in the first language of the browser's list that is
  English or Spanish, in any of its variants, or else in English. A visitor sees it like that too, or as they have chosen on
  the sign-in page. After logging out it follows the browser again, so the language of a customer never passes to another: one
  that is still being saved when the session ends doesn't change the page.
- **ACC-15** The language is chosen in a menu of the bar at the top of every page (ARC-09), which has each language by its own name
  and a mark on the current one. The page changes once it is saved in the account; meanwhile the menu shows the chosen one. If it can't be
  saved, a message below the bar says so and the page stays as it was. If another is chosen meanwhile, the last one stays. The sign-in page has the
  same menu, beside the button to sign in: there the page changes at once, and the
  choice is saved in the account on signing in, also if the first attempt fails. A sign-in started from another site
  doesn't change it. Without a choice there, signing in leaves the
  language of the account as it is. Other tabs that are open change when they are loaded again.

Code: `domain/customers.py`, `application/customers.py`, `adapters/postgres_customers.py`,
`adapters/api/session.py`, `adapters/api/dependencies.py`, `frontend/src/App.tsx`,
`frontend/src/pages/`. Tests: `tests/test_customers.py`, `tests/test_api.py`,
`frontend/src/language.test.tsx`.
