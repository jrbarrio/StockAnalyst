# Copilot

Answers questions about the customer's portfolio and tickers in plain words, looking things up with the same requests as
the pages.

## How it works

- **COP-01** The conversation runs in the browser. For each step, the client sends it to `POST /api/copilot`, which
  returns an answer or the tools to use; the client uses them and sends their results. The server keeps nothing.
- **COP-02** It acts as the signed-in customer, with the same operations and permissions as the pages (ACC-09, ARC-13).
  The operation of the Copilot itself reads and changes no data.
- **COP-03** The instructions and the list of tools are the server's: the client can't send others. The instructions
  include today's date, in UTC, the page being shown and its ticker.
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

## Limits and errors

- **COP-08** A question has up to 4,000 characters, the result of a tool 60,000 and a conversation 300,000. An answer is
  cut at 20,000 characters, and a step uses at most 10 tools.
- **COP-09** If there is no key, or OpenRouter rejects it, the Copilot says how to configure it. If a limit of the key is
  reached, it says so, and when to try again if OpenRouter does. If the models are busy, take more than 60 seconds or
  give an answer that is empty or makes no sense, it says so. These messages never quote OpenRouter or the key.

## Privacy and trust

- **COP-10** Questions, and the data that the tools return for them, go to OpenRouter and the provider it chooses, which
  may keep them or train on them. The customer's name, email and number are never sent, unless they write them in a
  question.

Code: `application/copilot.py`, `adapters/openrouter.py`, `adapters/api/copilot.py`, `adapters/api/copilot_tools.py`.
Tests: `tests/test_copilot.py`, `tests/test_copilot_api.py`.
