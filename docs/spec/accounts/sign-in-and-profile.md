# Sign-in and profile

## Sign-in

- **ACC-01** Every page requires sign-in. A visitor who isn't signed in sees only the sign-in page.
- **ACC-02** Google (OpenID Connect) is the only identity provider. The app stores no passwords.
- **ACC-03** If the Google client isn't configured (missing, or still the `REPLACE…` placeholder), the sign-in page
  explains how to configure it instead of showing the button. React also asks for a cookie secret that isn't the
  placeholder.
- **ACC-04** A customer is identified by provider plus Google's stable subject id (`sub`), not by email.
- **ACC-05** The first sign-in registers the customer; there is no separate registration step. Later sign-ins update the
  email, name and last sign-in time.
- **ACC-06** A sign-in without a subject or an email is rejected. React says so and offers to sign in with another account;
  it also says when the sign-in didn't finish, whatever the reason. Streamlit doesn't: see [GAP-12](../known-gaps.md).
- **ACC-07** The customer is registered, or their data updated, when signing in. Streamlit does it once per browser session.
  React looks the customer up in each request; if they no longer exist, they have to sign in again.
- **ACC-08** The sidebar shows "Signed in as" the customer's name (or email, if there is no name) and a Log out button.
- **ACC-12** In React, the session is a cookie that holds only the provider and the subject. It is signed, scripts can't read
  it, other sites can't send it with changes, and it lasts 30 days from the sign-in. Logging out deletes it from
  the browser; there is no list of sessions, so a copy of the cookie would still work. Changing the cookie secret ends all.

The app itself has no list of allowed users: see [GAP-07](../known-gaps.md).

## Data isolation

- **ACC-09** Followed tickers, transactions and dividend choices belong to one customer, and every query on them is
  limited to that customer's id.
- **ACC-10** Market data is shared: a ticker is stored once, whoever follows it.

## My profile

- **ACC-11** Shows name, email, the date of the first sign-in ("Member since") and the time of the last one
  ("Signed in"). It is read-only: name and email come from Google.

Code: `domain/customers.py`, `application/customers.py`, `adapters/postgres_customers.py`, `adapters/streamlit_app.py`
(`render_sign_in`, `page_profile`), `adapters/api/session.py`, `frontend/src/pages/`. Tests: `tests/test_customers.py`,
`tests/test_api.py`.
