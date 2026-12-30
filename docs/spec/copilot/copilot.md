# Copilot

Answers questions about the customer's portfolio and tickers in plain words, makes three kinds of change if they confirm
it, and gives them their portfolio as a file, with the same requests as the pages.

## How it works

- **COP-01** The conversation runs in the browser. For each step, the client sends it to `POST /api/copilot`, which
  returns an answer or the tools to use; the client uses them and sends their results. The server keeps nothing.
- **COP-02** It acts as the signed-in customer, with the same operations and permissions as the pages (ACC-09, ARC-13).
  The operation of the Copilot itself reads and changes no data.
- **COP-03** The instructions and the list of tools are the server's: the client can't send others. The instructions
  include today's date, in UTC, the page being shown and its ticker.
- **COP-24** The client also sends the language of the page. In Spanish, the instructions add the names of the pages, tabs and
  buttons as the customer sees them. The answer is in the language of the question, whatever that of the page. The model
  always gets errors and results in English, and facts, such as which criterion isn't met, instead of the page's sentences.
  It is told what the codes of the verdicts mean, so that it doesn't repeat them, and where on the pages the customer can do
  what it can't: delete a transaction, see their name and email or log out (ACC-08), and choose the language in the menu at the top of any page. Asked where or how
  to export, it also tells them of the Export menu (EXP-01).
- **COP-04** The language model comes from OpenRouter: see `OPENROUTER_MODEL` in
  [Configuration](../system/configuration-and-operations.md). By default, each step can be answered by a different model.

## Tools

- **COP-05** It can look up what the pages show:

| Tool | Looks up |
|---|---|
| `get_portfolio` | Value, gains, returns, holdings and evolution, for a period |
| `list_transactions` | Transactions, of all tickers or one |
| `get_dividends`, `get_expected_dividends` | Dividends received, of all tickers or one, and those expected |
| `get_alerts` | The dividend value criteria, of all tickers or one |
| `list_followed_tickers` | Followed tickers |
| `get_ticker` | A ticker at a glance, with its company and statistics |
| `get_prices`, `get_technical_analysis`, `get_indicators`, `get_statement`, `get_ticker_dividends`, `get_analysts`, `get_holders`, `get_news` | One tab each of a ticker |

- **COP-06** There is no tool to delete anything, to see or change the account, or to reach anything but the app's API.
  Asked for something it has no tool for, it says that it can't do it. Asked for the name or email, it points to My
  profile.
- **COP-07** The server checks the arguments the model writes before the client uses them. With wrong ones, or a tool
  that doesn't exist, nothing is requested: the model is told what is wrong. A symbol has up to 30 letters, digits and
  `.` `-` `=` `^` `&`, with at least one letter or digit.

- **COP-16** It can make three changes: `record_transaction`, `follow_ticker` and `set_dividend_kind` (cash or scrip). The
  rules of the pages apply to them: see [Transactions](../portfolio/transactions.md),
  [Followed tickers](../tickers/followed-tickers.md) and [Dividends received](../dividends/dividends-received.md).
  It can't choose whether a split counts. If what it records looks like the shares of a split (SPL-09), the card says so
  once it is done, and that the choice is in Transactions. If that can't be known, the card says nothing.
- **COP-22** It can [export](../portfolio/export-and-import.md#export) the whole portfolio as a CSV, Excel or PDF file, with
  `export_portfolio`: the same file as the Export menu of My portfolio. It isn't a change, but a card asks for it too, with the
  format and that the file isn't protected, and only its Download button gets the file, once. If the customer doesn't say
  the format, the Copilot is told to ask. It can't export a part of the portfolio, nor send the
  file: asked for that, it is told to say so first and offer the whole file. Without transactions there is no card, and the
  model is told why. The model never gets the file, only whether it was handed to the browser. The app can't know what the
  browser does with it. Stop also works while the file is being prepared: the card says that no file was downloaded, and
  one that arrives later isn't saved.
- **COP-23** If an export fails, no file is saved and the card says why. If the app is busy with other files, doesn't answer
  or has no database, or the file is cut off halfway, the same card offers Download again, without asking the model
  anything. With any other error the same export would fail again, so the button goes and the model is told why: an exchange
  rate that is missing (EXP-15), no transactions any more (EXP-06) or a defect of the app. The pages read their data again.
  If the session has ended or another account has signed in, the conversation ends instead. A file that arrives once the
  page has noticed the other account isn't saved. If the app doesn't answer or has no database before there is a card, when
  the transactions are looked up, the conversation ends with the reason, as with any other tool.
- **COP-15** Of what the pages get, the model isn't sent the value of each stock in the portfolio's chart, the moving
  averages of the prices or the addresses of the news. Series of more than 60 dates are cut to 60, evenly spaced, with the
  first and the last, and the model is told.

## Changes

- **COP-17** Before a change, a card shows what will be done, and only its Confirm button sends it, once. Until it is
  answered, no other question can be sent; the same goes for the card of an export (COP-22). Cancel and Stop change
  nothing. Several are asked for one by one. After pressing a card, the buttons of the next one, or of the same if it
  waits again, can't be pressed for half a second: with a double click, the customer would confirm what they haven't read.
  After a change, the pages show it at once. A change made on a page doesn't interrupt the Copilot: what it was looking up
  is asked for again.
- **COP-18** The app makes the card from the checked arguments, never from the text of the model. A transaction shows its
  type, ticker, shares with every decimal, price or "That day's close", and date. The card says if a ticker will also be
  followed, and that it may be downloaded. The Confirm button doesn't have the focus at first.
- **COP-20** There is no card for a dividend that wasn't received or is recorded as a transaction (DIV-07), nor to follow
  a ticker already followed: the panel shows the change as failed, and the model is told why. A dividend is
  checked again on Confirm, as the transactions may have changed meanwhile.
- **COP-21** This is only for changes: for an export, see COP-23. If a change is rejected, the card and the model say why. If it isn't clear whether it was made, because there
  was no answer or the app failed, the conversation stops and the card says to check the page before trying again. While a
  change is being sent, Stop is disabled.

## The panel

- **COP-11** The Copilot button is in the bar at the top of every page. It opens a panel, with the focus on the question.
  Enter sends it, and Shift+Enter starts a new line. Each tool appears as it is used, with whether it worked, and the
  answer at the end. While it works there is a Stop button, and no other question can be sent.
- **COP-12** The conversation stays when the panel is closed or the page changed. Reloading the page or logging out
  deletes it, but trying again after an outage doesn't. A question is sent with the earlier questions and their
  answers, but not with what the tools gave: it is looked up again. If a question got no
  answer, it is sent only if a change was made for it, or may have been, or a file was downloaded, with that in place of the
  answer. Each tab of the browser has its own. The oldest are left out from 60,000 characters on.
- **COP-13** From 1,280 pixels wide, the panel is beside the page, which adapts to the width that is left. On narrower
  windows it covers the right side of the page, and on a phone all of it. Escape and its close button close it, and the
  focus goes back to the Copilot button.
- **COP-14** Answers are shown as plain text: links, images, HTML and Markdown in them have no effect.

## Limits and errors

- **COP-08** A question has up to 4,000 characters, the result of a tool 60,000 and a conversation 300,000. An answer is
  cut at 20,000 characters, and a step uses at most 10 tools. A question makes at most 8 requests to the model. If
  that, or the length of the conversation, isn't enough, the Copilot asks for something simpler. When there is no room for more data the
  model is told, but it always gets the result of a change.
- **COP-09** If there is no key, it has characters that can't be sent, or OpenRouter rejects it, the Copilot says how to configure it. If a limit of the key
  is reached, it says whether it is of requests or of spending, and when to try again if OpenRouter does; without a
  date, a spending limit asks for more credit or a higher limit. If the request is too long for the model or the key, or
  the model's answer was cut off, it asks for something simpler; if the request alone costs more than the credit allows, it asks
  for something simpler or more credit; if OpenRouter rejects the model, or the request for a
  reason not listed here, it says to check `OPENROUTER_MODEL`; if the key lacks a permission or a guardrail of it blocks the question, it says to check the key
  or ask in another way; and if the question is refused or not valid, by an error or by the model's own answer, it asks to put it in
  another way. These five have no Try again, as the same request would fail again, and neither do a problem with the key
  or a spending limit without a date, which only the owner can solve. The log says what the owner has to solve: the key,
  its permissions, its credit or limits, or the model; without a key, when the app starts. If the models are busy, take
  more than 60 seconds or give an answer that is empty, failed halfway or makes no sense, it says so; if no provider can
  answer with the model, it also says to check `OPENROUTER_MODEL` if it goes on, as does the log. These messages
  never quote OpenRouter or the key, and the page goes on working. Try again repeats only the last request to the model,
  not the tools already used or the changes made. If another account has signed in, the page has to be reloaded, and there is
  no Try again.

## Privacy and trust

- **COP-10** Questions, and the data that the tools return for them, go to OpenRouter and the provider it chooses, which
  may keep them or train on them. The customer's name, email and number are never sent, unless they write them in a
  question. A notice that is always in the panel says so.
- **COP-19** Names, descriptions and headlines come from Yahoo Finance and aren't trusted. The model is told that what the
  tools return is data, but the protection doesn't depend on it: a text that deceives the model can at most make a card
  appear, of a change or of an export, or the answer wrong.

Code: `application/copilot.py`, `adapters/openrouter.py`, `adapters/api/copilot.py`, `adapters/api/copilot_tools.py`,
`frontend/src/copilot/`. Tests: `tests/test_copilot.py`, `tests/test_copilot_api.py`,
`frontend/src/copilot/copilot.test.tsx`, `frontend/src/copilot/export.test.tsx`, `tests/ui/test_copilot.py`.
