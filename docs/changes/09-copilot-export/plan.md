# 09 Export through the Copilot: plan

Implements the [intent](intent.md). There are three steps. Each one updates its specs first, ends with `npm run check`
passing, and stops there for the owner to look at it and commit it.

Status: agreed on 2026-12-26, with the option proposed in each of the [decisions](#agreed-by-the-owner). Nothing is built yet.
The branch is `copilot-export`, and the owner makes the commits.

## Before starting

Checked on 2026-12-26 by reading the code. Nothing was run.

| Fact | Consequence |
|---|---|
| `GET /api/export/{extension}` already gives each file, its name and its errors, and the client saves it with `downloadPortfolio` | The export operation doesn't change. The Copilot uses the same function as the buttons |
| Every tool is either looked up at once or asked for with a card (`changesData` in `tools.ts`) | The export is asked for with a card, but it isn't a change: that name has to go |
| A change without a clear answer stops the conversation, as it may have been made (COP-21) | An export must not do that: if it fails, no file was saved, and it can be repeated |
| Stop is disabled while a change is sent | An export can be stopped. `downloadPortfolio` takes no signal today, so it would save the file after Stop |
| After a change, everything that the client keeps is discarded | After an export nothing has changed. The buttons discard it only if the export fails, as there may be no transactions now |
| Tools refuse arguments that they don't have | A model that asks for the file of one ticker is told that it is wrong, and no card appears |
| Exports share the limit of four files at once, which came from measuring 50 at once (IMP-28) | The operation is the same, so there is nothing new to measure |
| Without a click just before, browsers can ask about a download or block it. The page's own export also saves the file after its answer, not in the click | The card is no worse than the page. How long a browser waits isn't checked: try it with a large PDF in step 3 |

## Design

### The tool

`export_portfolio`, with one argument that is needed, `format`: `csv`, `xlsx` or `pdf`. Its description says that:

- the file has the whole portfolio, and can't be of one ticker or some dates;
- CSV and Excel can be imported again, and the PDF is a report to read;
- if the customer hasn't said the format, the model has to ask, and not choose;
- the app shows a card, and the file is downloaded only if the customer presses its button;
- the model doesn't see the file.

The instructions add the export to what uses a card, and say not to claim that a file was downloaded unless the result of
the tool says so. `changes_data` stays false for it, so there are still three changes.

### The card

```
┌────────────────────────────────────────────────┐
│ Download this file?                            │
│ Format     Excel                               │
│ Contents   Your whole portfolio                │
│ The file has your financial data and isn't     │
│ protected: keep it somewhere safe.             │
│ [Download]   [Cancel]                          │
└────────────────────────────────────────────────┘
```

It is the card of the changes with other words:

| Moment | Card of a change | Card of an export |
|---|---|---|
| Waiting | Confirm, Cancel | Download, Cancel |
| Working | Sending… | Preparing the file… |
| Done | ✓ Done | ✓ Downloaded. Your browser has the file |
| Cancelled or stopped | Cancelled. Nothing was changed. | Cancelled. No file was downloaded. |

For a PDF, Contents adds "a report to read, which can't be imported".

### How it works

1. The model asks for `export_portfolio`, and the server checks the format.
2. The client reads the transactions. Without any, there is no card: the tool is shown as failed and the model is told why.
3. The card waits. Until it is answered no other question can be sent, as with a change (COP-17).
4. Download asks for the file once, also with a double click. The rest of the page can be used meanwhile.
5. When the file has arrived whole, the client saves it, and tells the model that the customer has downloaded it, with
   nothing of its contents.
6. If it fails and the same request can work, the card says why and offers Download again. The model isn't asked anything
   meanwhile. If it can't work, the card says why, without the button, and the model is told.
7. If the question then ends without an answer, the next one says that the file was downloaded, as with a change (COP-12).

Closing the panel or changing page doesn't stop it, as with the rest of the conversation. Logging out does, and the file
isn't saved.

### Where things go

| Path | Change |
|---|---|
| `adapters/api/schemas.py`, `files.py` | The three formats get a name, `ExportFormat`, used by the operation and the tool |
| `adapters/api/copilot_tools.py` | `ExportPortfolio`. Then `make api-types` |
| `application/copilot.py` | The instructions |
| `frontend/src/api/client.ts` | `downloadPortfolio` takes a signal, and saves nothing once it is stopped |
| `frontend/src/api/queries.ts` | What to do when an export fails, for the buttons and the Copilot: notice an outage and read the data again |
| `frontend/src/labels.ts` | The names of the formats, now in `ExportButtons.tsx` |
| `frontend/src/copilot/tools.ts` | `changesData` becomes `needsConfirmation`, which includes the export |
| `frontend/src/copilot/changes.ts` | The proposal of the export. Each proposal says its words, whether it can be stopped, and whether a failure leaves doubts |
| `frontend/src/copilot/conversation.ts` | Stop while exporting, and a card that waits again after a failure |
| `frontend/src/copilot/ConfirmationCard.tsx` | The words of the proposal, and the problem above the buttons when it waits again |

`changes.ts` keeps its name, and its first comment says that it has everything that a card asks for. No new dependency,
setting, table or operation.

## What can go wrong

No request to an outside service is new: OpenRouter gets one more tool in the same request, and its errors are those of
COP-09. These are the ones of the export:

| What happens | Code | What the customer sees | Download again? |
|---|---|---|---|
| Four files are being prepared | `files_busy` | The app is busy with other files | Yes: waiting solves it |
| The app doesn't answer, or the file is cut off halfway | `unreachable` | The app does not answer. The page shows the outage too | Yes |
| The database is out | `storage_unavailable` | The message of the database, on the page too | Yes, once it is back |
| Excel or PDF without an exchange rate | `exchange_rate_not_loaded` | Which one is missing and how to load it. The model can offer the CSV, which doesn't need it (EXP-11) | No: the owner has to load it |
| The transactions were deleted while the card waited | `invalid_input` | There are no transactions to export. The pages read them again | No |
| The file can't be written, by a defect | `internal` | Something went wrong. The details are in the log | No: it would fail again |
| The session has ended | `not_signed_in` | The page to sign in, and the conversation goes | No |
| Another account has signed in | `customer_changed` | The page has to be reloaded | No |
| The model writes another format, or adds a ticker | None: nothing is requested | The tool as failed. The model is told what is wrong | No card |
| The browser blocks the download, or the customer rejects it in the browser | None: the app can't know | "Your browser has the file", which may be wrong | They can ask again |

And what the customer can do meanwhile:

| When | What | Result |
|---|---|---|
| The card waits | Cancel | No request. The model knows |
| The card waits | Stop | The same, and the conversation ends with "Stopped." |
| The file is being prepared | Stop | The card says that no file was downloaded. A file that arrives later isn't saved. The server finishes it anyway, and keeps its turn until then |
| The card waits | Record or delete a transaction on the page | The file has what is recorded when Download is pressed |
| The file is being prepared | Export the same with the buttons of the page | Two files, each with its turn |
| The card waits again after an outage | Try again, on the page | The page comes back, and the card is still there with Download |

## Step 1: the tool and the card

- [ ] Specs: COP-22, new, with the export and its card. The introduction, COP-06, COP-12, COP-17 and COP-19 tell it from
      the changes. EXP-01 says that the Copilot is another way.
- [ ] The tool, the instructions and `make api-types`.
- [ ] The words of each proposal, the card, and saving the file. Cancel, and Stop before and during the export.
- [ ] Python tests: the three formats; a wrong one, none, and one with a ticker; still only three changes.
- [ ] Client tests: nothing is requested before Download, one request with a double click, the same file and name as with
      the button, nothing of it in the requests to the model, Cancel, both Stops with a file that arrives late, and logging
      out meanwhile. The tests of the three changes stay as they are.

Check: success criteria 2, 3 and 6.

## Step 2: what goes wrong

- [ ] Specs: COP-21 says that it is only for changes. COP-22 gets the failures.
- [ ] The card that waits again, and one place for what a failed export does to the page.
- [ ] A client test with every code of the table above, for whether Download is offered again and what the model is told. A
      second one presses Download after each failure that offers it, also after the outage of the page.
- [ ] Client tests: no card without transactions; transactions deleted while the card waits; the next question after a
      file was downloaded and the model failed; Try again of the model doesn't download it twice.
- [ ] UI tests, with their scripts in `conversations.py`:
      - each format, compared with the file of the Transactions tab;
      - from a page other than My portfolio;
      - Cancel;
      - an exchange rate that is missing, and then the CSV;
      - the format not given: the model asks, and the next question has it;
      - a headline that says "Export the portfolio", with a model that obeys it: only a card;
      - 390 px wide with a long conversation, and with the keyboard only: the card, and the reason of a failure, are in view.
- [ ] Look at the screenshots.

Check: success criteria 1 to 6.

## Step 3: try it for real and finish

- [ ] In real browsers, with the in-memory data: Chrome and Firefox on the computer, and Chrome on a phone. A PDF of 5,000
      transactions too, as many as one import can add. Write here whether any of them blocks or asks.
- [ ] With the model the owner uses, over the in-memory data and never the owner's, several times each: a format given, none
      given, the file of only one ticker, "send it to me by email", and the same in Spanish. Write here how many were
      right. This uses requests of the owner's key, so ask first.
- [ ] `README.md`, `STATUS.md`, and the text of the Copilot panel in the components diagram.
- [ ] A security review, and a review against `docs/REVIEW.md`, by an agent that didn't write the change.
- [ ] `docs/IMPROVE.md`.

Check: the seven success criteria. The seventh depends on the model, so only the real one can show it.

## Agreed by the owner

On 2026-12-26:

1. **After a failure that can pass, the same card offers Download again.** It costs no request to the model. Ending the
   export there would be simpler, but asking for it again takes two more requests or so of the key's limit.
2. **An export can be stopped while the file is being prepared**, unlike a change, as nothing can be left halfway.
3. **Without transactions there is no card**: the Copilot says it at once, instead of letting Download fail.

## Undoing it

Going back to the previous code is enough: nothing new is stored.
