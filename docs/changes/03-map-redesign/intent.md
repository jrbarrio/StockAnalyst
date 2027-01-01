# 03 Map redesign: intent

Status: implemented, 2026-12-24, except comparing the figures on real data, closed without doing it. How it was
done: [plan](plan.md).

Times in the browser, from the click until the page has finished, with the four tickers of the UI tests' data in memory
(not comparable with those of change 01, which are of the service calls on the real database):

| Action | Before | After |
|---|---|---|
| Open My tickers | 0.32 s | 0.35 s |
| Open My portfolio | 0.21 s | 0.23 s |
| Open Alerts | 0.13 s | 0.14 s |
| Change the map's colours | – | 0.12 s |
| Select an alert | – | 0.16 s; 0.23 s with 41 tickers |

Redesign My portfolio, My tickers and Alerts after mockup C, chosen from three. Open the HTML to try the controls:

| Page | Mockup | Screenshot |
|---|---|---|
| My portfolio | [portfolio.html](../../mockups/03-map-redesign/c-map/portfolio.html) | [portfolio.png](../../mockups/03-map-redesign/c-map/portfolio.png) |
| My tickers | [tickers.html](../../mockups/03-map-redesign/c-map/tickers.html) | [tickers.png](../../mockups/03-map-redesign/c-map/tickers.png) |
| Alerts | [alerts.html](../../mockups/03-map-redesign/c-map/alerts.html) | [alerts.png](../../mockups/03-map-redesign/c-map/alerts.png) |

The mockups define the look and layout. Where they differ from this document or from the [specs](../../spec/spec.md), the
documents win.

## Problem

The pages show the right figures, but the reader has to work out what matters:

1. **My portfolio** opens with twelve figures of the same size, before any chart. Weight is in a donut and returns are in
   a table, so seeing which large holding is falling means combining the two. In the table, symbols and percentages
   break over two lines and the Open buttons are cut to "O…".
2. **My tickers** needs the Technical and Dividends tabs to answer the usual questions: does it meet my criteria, what is
   the trend, when is the next dividend.
3. **Alerts** is a list of text. It doesn't show how close a ticker is to an entry signal, or which criterion is missing.

## What changes

### All pages

- A dark slate theme with one font, also on the pages and tabs without a mockup: Transactions, Dividends, the other
  ticker tabs, My profile, sign-in, and every message.
- The left sidebar keeps the navigation, the customer's name and Log out, and adds the main figures of the page.

### My portfolio, Value tab

- The figures move to the sidebar, with the value largest. The rest are grouped: selected period, since the first
  purchase, and growth. All of them stay, with their help texts.
- **A map of the holdings replaces the donut.** Each tile is a holding, sized by its share of the value and coloured by
  its return: red below 0, green above, grey near 0. Each shows symbol, name, return, value and weight, and opens the
  ticker.
- A control colours the map by **Day** (default), **Period** or **Gain**: the same figures as those three columns of the
  table. A scale shows what the colours mean.
- The value chart, with its three views, and the holdings table stay below the map.

### My tickers

- The price and key figures move to the sidebar, below the two ticker lists and the field to add one.
- An **At a glance** panel beside the tabs shows the verdict, timing signals and fundamentals met, trend, RSI, 12-month
  technical target, next dividend and the shares held. It says that it is not investment advice.
- The eight tabs keep their content.

### Alerts

- **A grid places each ticker by criteria met**: timing signals (0 to 4) across, fundamentals (0 to 4) up. The area where
  all criteria are met is highlighted, and tickers with an entry signal are framed.
- The ranking stays beside the grid, in the same order, with its frames, verdicts and Open buttons.
- Selecting a ticker in either one shows its eight criteria with their detail. The first of the ranking is selected at
  the start.

## Goals

- Every figure is the same as before. No calculation changes.
- Everything the pages show today can still be reached.
- No meaning depends on colour alone: returns have a sign, and verdicts and criteria have text or a mark.
- Nothing essential needs a mouse: tiles and grid tickers work with touch and keyboard, and values aren't only in
  tooltips.
- Text is readable on the dark theme: a contrast of at least 4.5:1, including on the map's colours.
- The pages stay as fast as [change 01](../01-db-speedup/intent.md) left them. Changing the map's colours or the selected
  alert doesn't noticeably wait.
- The layers stay as they are: the work is in the Streamlit adapter, and the UI still talks only to the services.

## Cases the mockups don't show

| Case | Expected |
|---|---|
| Many followed tickers (41 in the data used for change 01; the mockup has 11) | Grid cells grow to fit all their tickers, and none is hidden |
| Many holdings, or very small ones | Small tiles show only what fits, at least the symbol if possible. The table has the rest |
| One holding | A single tile |
| A holding without a return for the chosen colour | Grey tile with `–` |
| A holding without a value | Not on the map, as in the donut; it stays in the table |
| No shares held, an empty portfolio or a missing exchange rate | The current messages, without a map |
| No tickers to check in Alerts | The current message, without a grid |
| A ticker without technical data or next dividend | `–` in At a glance, and the rest of the page works |
| Narrow window | One column. The sidebar can be collapsed, so the portfolio's value must also be visible without it |

## Effect on the specs

| Rules | Change |
|---|---|
| VAL-07 | The map replaces the donut. Each stock still keeps its colour in the charts by stock |
| VAL-08 | The name goes under the symbol instead of in its own column |
| TKD-02, TKD-03 | The price and key figures are in the sidebar |
| ALR-08, ALR-10 | Also cover the grid |
| New VAL, TKD and ALR rules | Map colours and scale, At a glance, the grid and the selected ticker's criteria |
| Introduction of the alerts spec | "Both pages" that show the verdict must still say it isn't advice, now also in At a glance |

The order of alerts (ALR-07), the lists that start closed (WAT-12) and all definitions of figures stay the same. The
browser tests of these rules read the current layout, such as the donut and the metrics, so they change with it.

## Not included

- New figures, criteria or data, and any change to the domain, the database or the loader.
- A new layout for the pages and tabs without a mockup. They only get the theme.
- A light version of the theme.
- Replacing Streamlit.
- Fixing the [known gaps](../../spec/known-gaps.md).

## Risks

| Risk | Mitigation |
|---|---|
| Streamlit has no treemap or grid like these, and Plotly's treemap doesn't report clicks | Draw both with Streamlit custom components, which worked in a prototype (see the plan) |
| Styling that relies on Streamlit's internal HTML breaks when it is updated | Use the theme settings first, and keep any custom CSS small and in one place |
| Chart colours are fixed in the code for a light background, in about 20 places | Bring them together, and look at the screenshots of every page and tab |
| At a glance makes My tickers slower | Use the cached ticker queries, and don't value the portfolio there |
| A figure or a message is lost when moving things | Keep a test for every rule that has one, and compare the figures before and after on real data |

## Decisions

1. **Keep the names in the holdings table**, under the symbol. The mockup shows them only on hover, which doesn't exist on
   touch screens.
2. **At a glance shows the shares held and their value in the ticker's currency.** The mockup shows euros, which needs
   valuing the whole portfolio (about 0.7 s) on that page.
3. **The colour scale has fixed limits**, so a colour always means the same: ±2% for Day, ±30% for Period and ±60% for
   Gain. Period therefore looks pale for 1M and saturated for Max.
4. **The font is Red Hat Text, served by the app itself.** The mockup loads it from Google Fonts, which would add an
   outside request to every visit.
