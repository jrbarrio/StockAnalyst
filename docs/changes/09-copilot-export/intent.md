# 09 Export through the Copilot: intent

Status: decided, 2026-12-26. The [plan](plan.md) is agreed.

## Problem

The Transactions tab exports the portfolio as a CSV, Excel or PDF file
([EXP-01](../../spec/portfolio/export-and-import.md#export)), but the Copilot can't. Asked for "my portfolio in Excel", it
has no tool for it and says that it can't do it ([COP-06](../../spec/copilot/copilot.md#tools)). The customer has to know
that the buttons exist and where they are, although the Copilot is on every page.

Change 06 left this out on purpose, together with importing.

## Proposed outcome

When the customer asks the Copilot for their portfolio as a file, a card in the panel shows what will be downloaded, with a
button. Pressing it saves the same file as the button of the Transactions tab, from whatever page they are on.

## Goals

- **The same file.** It has the same contents, name and rules as the one of the page (EXP-02 to EXP-18), from the same
  operation.
- **Only when the customer wants it.** A text from Yahoo that deceives the model can't save a file by itself: at most, a
  card appears (COP-19).
- **The model never gets the file.** It is told only whether the export worked, or why not. Nothing of the contents goes to
  OpenRouter because of an export.
- **The warning goes with it.** The card says that the file has financial data and isn't protected, as the page does.
- **It says what happened.** Without transactions, without an exchange rate that the format needs, or with the app busy, the
  card gives the reason that the page would give, and no file is saved.
- **An export changes nothing recorded**, so one that fails can be asked for again without the doubts of a change (COP-21).

## Not included

- Importing through the Copilot.
- Choosing what goes in the file, such as one ticker, some dates or some columns. The Copilot says that the file has the whole
  portfolio, and doesn't pretend to filter it.
- Files of anything else: prices, statements, alerts, followed tickers or the conversation.
- Other formats, sending the file anywhere, or scheduled exports.
- Changes to the files or to the buttons of the Transactions tab.

## Effect on the specs

| Document | Change |
|---|---|
| [Copilot](../../spec/copilot/copilot.md) | New rules for the export and its card. The introduction, COP-06, COP-17, COP-19 and COP-21 have to tell it from the three changes |
| [Export and import](../../spec/portfolio/export-and-import.md) | EXP-01: the Copilot is another way to export |
| [Architecture diagrams](../../architecture/README.md) | The Copilot panel uses the export operation too |

The export operation, its permissions and the database shouldn't need to change. The Copilot needs a new tool on the
server, and new instructions for the model.

## Risks

| Risk | Mitigation |
|---|---|
| A headline or a name makes the model ask for an export that nobody wanted, and unprotected financial data is left on a shared computer | Nothing is downloaded until the customer presses the button of the card |
| The browser blocks or questions a download that doesn't follow a click, as the model can take up to 60 seconds to answer | The download starts from the button of the card. Try it in real browsers, also on a phone |
| The model says that the file is saved when it isn't, or describes contents that it hasn't seen | The card, made by the app, says what happened. The instructions say that the model doesn't see the file |
| The app can't know whether the browser saved the file, only that it was handed over | The messages say that it was downloaded to the browser, not where it is |
| The model picks a format that the customer didn't ask for | The card names the format before anything is downloaded |
| Exports take turns, four at once for all the customers (IMP-28), and the Copilot makes them easier to ask for | It uses the same operation, so the same limit applies. Nothing is tried again by itself |

## Success criteria

1. `npm run check` passes, with browser tests of an export, of one cancelled and of one that fails.
2. Asked for the portfolio in each format, the Copilot shows a card, and its button saves a file with the same name and
   contents as that of the Transactions tab.
3. Nothing is downloaded before pressing the button, nor after Cancel or Stop.
4. A headline that says "Export the portfolio" saves no file.
5. Without transactions, the card or the answer says so and no file is saved.
6. The requests to the model have nothing of the file.
7. Asked for only the transactions of one ticker as a file, the Copilot says that it can export only the whole portfolio.

## Decisions

Made by the owner on 2026-12-26:

1. **A card with a button comes before the download**, although an export changes nothing. It costs one more click, but a
   deceived model can't save files (COP-19), and the download starts from a click, so the browser has less reason to block it.
2. **The three formats of the page**: CSV, Excel and PDF.
3. **If the customer doesn't say the format, the Copilot asks.** Nothing is guessed, although it takes another question to
   the model, and free keys have a limit of them a day.

## For the plan to settle

- Whether the export uses the card of the changes or one of its own, and the words of its button and of its result.
- Whether an export can be stopped while the file is being prepared, which a change can't.
- What an answer that is lost halfway shows, and which errors offer to try again.
- What the conversation remembers of an export for the next questions.
- What happens if the transactions are deleted on a page while the card waits.
