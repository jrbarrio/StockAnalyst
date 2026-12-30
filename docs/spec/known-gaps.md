# Known gaps

Where the implementation is limited, or differs from what the app says. Found by reading the code, and by the UI tests, on 2026-12-24;
"Checked" means the behaviour was also reproduced or observed.

## Wrong figures

| Id | Gap | Effect | Checked |
|---|---|---|---|
| GAP-03 | Statements, ratings and holders are deleted on each load even if their download failed. | A temporary Yahoo failure empties those tabs until the next good load. | No |

## Unexpected behaviour

| Id | Gap | Effect |
|---|---|---|
| GAP-04 | The transaction form uses the local date, but the service compares it with today's date in UTC. | East of UTC, just after midnight, today's date is rejected as being in the future. |
| GAP-05 | A transaction's ticker is followed before the oversold and missing-price checks. | A rejected transaction can leave a new ticker in Observation. |
| GAP-14 | A two-digit year is always taken as the last part of a date in an imported file (IMP-08), so `21-02-15` is 2015-02-21 even if it was meant as 2021-02-15. | A file with the year first and two digits is recorded with wrong dates, without a warning. The preview shows them. |
| GAP-15 | The Copilot's card for a transaction says that the ticker will be followed only if it wasn't when the card appeared. | If the customer stops following it while the card waits, Confirm follows it again without saying so. |
| GAP-16 | When OpenRouter answers 503, the message and the log suggest checking `OPENROUTER_MODEL`. A model without tools gave a 404 in a real request, not a 503. | The owner can be sent to check a setting that is right. |
| GAP-19 | Delete, Change type and the button of a split leave the focus in the row, and their message is above the history (TX-24). | In a long history the message is out of view, also the one that says why a change was refused. |
| GAP-20 | On a phone, the question about the shares of a split (SPL-14) appears below what is in view when a purchase is recorded with the form. | It isn't seen until the customer scrolls down. It stays there until it is answered. |
| GAP-21 | After Delete (TX-11), an answer about a split (SPL-14), Don't count (SPL-15) or Stop following a ticker without transactions (WAT-10), what comes up under the pointer can be pressed at once: the next row, question or ticker, or the button that undoes it. | A double click deletes two transactions, answers a question that nobody has read, undoes the choice about a split, or stops following two tickers. |
| GAP-22 | The Copilot's Stop comes up where Try again was (COP-09). | A double click stops the new try. Nothing is lost. |
| GAP-23 | A language chosen on the sign-in page stays in that tab if the sign-in is left halfway (ACC-15). | On a shared computer, the next customer who signs in from that tab gets it saved in their account. The page is already in that language when they do. |
| GAP-24 | In a window narrower than 1,280 px, and on a phone, the open Copilot covers the message of the bar (ARC-09), in part or whole. | The customer doesn't see that an export, a language or logging out failed until they close the Copilot. The message stays there until then. |
| GAP-25 | In Firefox, the date of the transaction form (TX-01) doesn't fit in its box with a window of about 1,280 px. | The last digits of the year aren't seen. The date recorded is right. |
| GAP-11 | A ticker's Dividends tab shows the next dividend only if the stock has paid one before. | The announced first dividend of a company isn't shown. |

## Security

| Id | Gap | Effect |
|---|---|---|
| GAP-07 | Any Google account can sign in, unless the OAuth client itself restricts it. | If the app is reachable by others, they can register and trigger downloads. They can't see other customers' data. |
| GAP-13 | Every customer uses the same key of the Copilot, and nothing limits how much each one asks, nor how many answers are awaited at once. | Any of them can use up its requests for the day, and the others can't use the Copilot until the next. Each answer also holds one of the server's 40 threads for up to 60 seconds, even after Stop, so many at once delay every page. |
| GAP-17 | Nothing limits how many tickers are downloaded at once, when following them or importing. | Each download holds one of the server's 40 threads. With 90 at once of 5 seconds each, any other request waited for 9 seconds. |
| GAP-18 | Nothing limits how many customers read or change thousands of transactions of one ticker at once. | With 50 at once of 5,000 each, which is the most that a file can add, any other request waits for about 5 seconds. With 1,000, 1.4 seconds. |
| GAP-08 | The default database password is written in the code. | Any user or program on the same machine can read, change or delete all the data. Other machines can't connect. |

## Not covered

- Fees, withholding tax and cash paid for split fractions
- Editing anything of a transaction but its type
- Knowing whether a split of Yahoo was really a scrip issue: the app only asks when a purchase looks like its shares
  (SPL-09), and not when several purchases together make them
- Money received for scrip rights that were sold
- Choosing whether a split counts through the Copilot or in an imported file
- Deleting an account from the app
- Scheduled refresh and alert notifications
- A base currency per customer
