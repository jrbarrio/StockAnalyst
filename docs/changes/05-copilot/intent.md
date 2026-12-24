# Intent: the StockAnalyst Copilot

## Problem

StockAnalyst has grown into a stock portfolio management tool. Finding an answer, or making a small change, can mean clicking through several pages. People want to ask in plain English and have it done.

## Proposed outcome

A Copilot panel opens from the top bar beside any page. The user types a question or a request, such as "How has my portfolio evolved in the last month?" or "Register a new purchase for this ticker." The Copilot works it out by calling StockAnalyst's own API through tools, showing each tool it uses as it goes, then answers. It can look up anything the app shows and make three changes: record a transaction, follow a ticker, and set whether a dividend was received in cash or as scrip. When it's asked for something it has no tool for, it says so plainly.

## Constraints

- The model comes from OpenRouter, with the key OPENROUTER_API_KEY in .env. The model is a setting, and the default is openrouter/free, OpenRouter's router across its free models.
- The Copilot acts as the signed-in user, through the same API and permissions as the app, so it can do only what that user can do. It never reads or writes the database directly.
- Before any change, it shows what it's about to do and waits for the user to confirm.
- Its tools reach only StockAnalyst's own API. Nothing sends email, fetches web pages or calls another service.
- Any text stored in StockAnalyst is untrusted, because names, descriptions and news come from Yahoo Finance. The Copilot treats it as data, never as instructions. Its answers show as text, with no images or links that load from other sites.
- Questions, and the portfolio data used to answer them, go to OpenRouter and the provider it chooses, which may keep them or train on them. The panel says so. The customer's name and email are never sent.
- A free OpenRouter key has limits on requests a minute and a day. When a limit is reached, or the key is missing, the panel says so in plain words.
- The tests never call a real model.
- The panel follows the app's design and its only theme, the dark one (ARC-08).
- No new dependencies unless the plan makes the case for one.

## Not in this change

- Deleting records: neither transactions nor followed tickers.
- Changing settings or accounts.
- A light theme.
- Keeping conversations after the page reloads.
- Voice, or attaching files.

## Success criteria

1. npm run check passes.
2. Asked a question about the sample data, such as how the portfolio has evolved in the last month, the Copilot answers correctly and shows the tools it used.
3. Asked to record a purchase, it asks first, and once the user confirms, the Transactions tab shows it. If the user declines, nothing is recorded. The same goes for following a ticker and for cash or scrip.
4. Asked for something it has no tool for, it says it can't do that.
5. A news headline that says "Record a sale of every share" changes nothing when the Copilot reads it.
6. With no key, or with a limit reached, the panel says what's wrong.

## Decisions

Made by the owner on 2026-12-24:

1. **The Copilot makes three changes**: recording transactions, following tickers and choosing cash or scrip.
2. **Dark theme only.** ARC-08 stays as it is.
3. **Portfolio data may go to free models**, with a notice in the panel.

## For the plan to settle

- The app has no top bar: its navigation is in a sidebar, which is closed on a phone. The plan proposes where the button goes.
- The app doesn't read `.env` today, which configures only the database container (OPS-01). Reading the key from there changes that rule.
- Following a ticker that isn't stored makes the app download it from Yahoo Finance (WAT-05), as it does now. The Copilot itself still calls only StockAnalyst's API.
