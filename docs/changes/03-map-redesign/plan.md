# 03 Map redesign: plan

Implements the [intent](intent.md). There are five steps, each in its own commit. The theme goes first because every page
needs it; after it, the three pages are independent. Each step updates its specs and tests, and ends with `make test`
and `make test-ui` passing.

## Before starting

Tried on 2026-12-24 in a prototype outside the repository, with Streamlit 1.64.0 and Chromium:

| Fact | Consequence |
|---|---|
| Plotly's treemap reports nothing to Streamlit when a tile is clicked, and its tiles can't have keyboard focus | Draw the map with a custom component (`st.components.v2`) |
| A component whose tiles are buttons opens the ticker with mouse, touch and Enter, and keeps the session | Use real `<button>` elements and `setTriggerValue` |
| Inside `st.fragment`, recolouring the map took 0.1 s and didn't run the page again | Put the map and its colour control in a fragment; the same for the alerts grid |
| A grid of Streamlit columns gives cells of uneven height, and columns stack on a phone | Draw the alerts grid with a component too |
| Colours, font and sidebar can all be set in `.streamlit/config.toml`, and the menu then offers no light theme | No custom CSS for the theme |
| Streamlit looks for `config.toml` and `static/` next to the main script, so the UI tests would keep the light theme | Change the test server (step 1) |
| `52,833.27 EUR` in `st.metric` is cut off in the sidebar | A smaller `metricValueFontSize` |
| On a phone, the sidebar starts closed | Show the value in the main area as well |
| White on the map's three colours has a contrast of 5.3 or more; the theme's text colours, 5.0 or more | They meet the 4.5 of the intent |
| The eight colours for holdings in step 1 pass the check for colour blindness on both dark surfaces | Use them in that order |

Baseline: 181 unit tests pass, and 97 UI tests in 84 s, with one expected failure (GAP-11). Keep a copy of
`tests/ui/screenshots/`, which isn't in git, to compare each page before and after.

## Step 1: theme

- [x] `.streamlit/config.toml`: dark base; background `#23263b`, panels and sidebar `#2c3049`, text `#eeeef7`, primary
      `#f0c46a`, green text `#6fd6b8`, red text `#ff9d8e`, orange text `#f0c46a`; font, metric size and
      `enableStaticServing`. It holds no secrets, so it is committed.
- [x] `static/RedHatText.woff2` (30 KB, weights 400 to 700) and its licence, `static/RedHatText-OFL.txt`. Streamlit
      serves everything in `static/` without sign-in: nothing else goes there.
- [x] `adapters/theme.py`: every chart colour now fixed in `streamlit_app.py`, by role (value, value plus dividends, net
      invested, dividends, rise, fall, volume, neutral, ratings), and `HOLDING_COLORS`: `#338ced`, `#e76624`, `#00a888`,
      `#d28e05`, `#e24d8b`, `#0aac23`, `#9887ef`, `#eb6263`. No colour stays in `streamlit_app.py`.
- [x] `tests/ui/server.py`: run a small script in the server's temporary folder that runs the real one, with links there
      to the project's `config.toml` and `static/`. Tried: theme and font load. The secrets must still come only from
      `--secrets.files`, so link the one file and not the whole `.streamlit` folder.
- [x] A UI test that the background is the theme's and that the font has loaded.

Check: look at every screenshot, in particular candles, the ratings bars, hatched scrip bars, data tables, messages,
primary buttons and the sign-in page.

## Step 2: My portfolio

- [x] `adapters/components/holdings_map.py`, `.js` and `.css`. The Python function receives plain tiles (symbol, name,
      value, weight, return, text and colour) and returns the symbol opened, if any. The files are read as text, as the
      project isn't an installed package. The layout is `treemap()` of `docs/mockups/03-map-redesign/shared/lib.js`.
  - Text is set with `textContent`: names come from Yahoo.
  - The tiles are laid out again when the width changes.
  - A tile shows as many lines as fit, whole: symbol, then return, name, and value with weight. Its accessible name
    always has all of them.
- [x] `theme.py`: `return_color(value, limit)`, from grey at 0 to full colour at the limit and beyond; grey without a
      value. `MAP_LIMITS`: Day 2%, Period 30%, Gain 60%.
- [x] `render_holdings_map(history, period_label)`, in a fragment: the Day, Period or Gain control, the scale and the map.
      Its returns are `h.change`, `history.period_gain(symbol)[1]` and `h.unrealized_return`, as in the table. Holdings
      without a value are left out. Opening a tile does the same as the Open button.
- [x] `render_current_value` and `render_growth`: the twelve figures go to the sidebar with `st.metric`, keeping labels,
      changes and help texts. Value goes alone; the others in pairs, grouped by selected period, total and growth.
- [x] The line under the title starts with the value, before "Values as of …".
- [x] Remove the donut. The chart takes the full width.
- [x] Holdings table: the name goes under the symbol, and the widths are adjusted so that no value or button is cut.
- [x] Unit tests of `return_color`: zero, sign, limit, beyond the limit and no value.
- [x] UI tests: tiles in order of value with the right text, colour for each option, an opened ticker by click and by
      Enter, one holding, a name with HTML in it, everything sold, an empty portfolio and a missing exchange rate. The
      test of the donut's colours now covers only the chart by stock.

## Step 3: My tickers

- [x] `render_header`: name and description stay in the main area; the price and the other eleven figures go to the
      sidebar, below the lists.
- [x] `render_at_a_glance(symbol, info, item)`, in a column to the right of the tabs: verdict and criteria counts, trend,
      RSI, technical target, next dividend, and shares held with `item.value` in the ticker's currency.
  - It uses `load` with `dividend_screen`, `technical_analysis` and `next_dividend`, all cached, and never
    `PortfolioService`.
  - Each part without data shows `–`. As in `safe()`, `StorageUnavailable` isn't caught.
  - It says that it isn't investment advice.
- [x] The candles, technical and dividend charts still fit in the narrower column.
- [x] UI tests: the panel for an owned ticker, an observed one, one without technical data and one without dividends. The
      lists still start closed.

## Step 4: Alerts

- [x] `adapters/components/alerts_grid.py`, `.js` and `.css`: five by five cells, axis titles, the highlighted area and
      the framed tickers. It receives each ticker's symbol, name, counts and entry signal, and the selected symbol, and
      returns the symbol chosen. Rows grow with their fullest cell.
- [x] `render_alerts`, in a fragment: the grid, the criteria of the selected ticker, and the ranking. The selection is
      kept in the session; if that ticker is no longer checked, the first of the ranking is selected.
- [x] The criteria come from `render_screen`, already used in the Technical tab, so both show the same.
- [x] Ranking: same order, frames, verdicts, counts and Open buttons. A button on the symbol selects it. The names of the
      timing signals met move to the criteria.
- [x] Totals go to the sidebar. The page still says that it isn't investment advice.
- [x] UI tests: each ticker of the `screener` scenario in its cell, frames in both places, selection by click and by
      Enter, Open, no tickers, and 41 tickers in one cell, all visible. The last one needs a new scenario in
      `tests/ui/market.py`.

## Step 5: compare and finish

- [ ] Compare the figures before and after on [real data](#comparing-figures). Closed without doing it.
- [x] At 390 px wide: nothing scrolls sideways except the tables, and tiles and grid tickers can be tapped.
- [x] With the keyboard only: reach and open a tile, select an alert and open it.
- [x] Measure the times of each page as in change 01. They must be about the same.
- [x] Set the status in the intent to implemented, with the times.

## Documentation

With the step that changes it:

- [x] Step 1: `system/architecture.md`, a new **ARC-08**: one dark theme from `config.toml`, a font served by the app and
      no outside requests for it. `system/configuration-and-operations.md` and `docs/TECH_STACK.md`: `config.toml` and
      `static/`.
- [x] Step 2: `portfolio/valuation-and-gains.md`: **VAL-07** (colours in the charts by stock), **VAL-08** (name under
      the symbol), and new **VAL-10** (the map: size, content, opening a ticker), **VAL-11** (its colours, limits and
      scale) and **VAL-12** (the value is visible without the sidebar).
- [x] Step 3: `tickers/ticker-details.md`: **TKD-02**, **TKD-03** and a new **TKD-21** (At a glance).
- [x] Step 4: `alerts/dividend-value-criteria.md`: **ALR-08**, **ALR-10**, new **ALR-12** (the grid) and **ALR-13** (the
      selected ticker), and the introduction, which speaks of "both pages".
- [x] Step 4: `CLAUDE.md`: `adapters/theme.py` and `adapters/components/`.

The specs come first in each commit: the UI tests refuse to run if they name a rule that isn't there.

## Comparing figures

Closed on 2026-12-24 without doing it: change 04 replaced these pages. It
[compared the redesigned pages with React](../04-react-frontend/plan.md#step-8-compare-both-uis) on real data and found no
differences in figures, but the pages from before the redesign were never compared. The plan was:

The domain and services don't change, so the risk is a figure that is lost or put under the wrong label. Signing in
writes to the database, so use a copy:

1. Restore a backup into a separate database, `restore_check`, as in the
   [restore test of change 02](../02-db-backups/plan.md#restore-test).
2. With `DATABASE_URL` set to `restore_check`, run the version before step 1 (`git worktree`) and then the new one, on the
   same port, as Google only accepts the configured address. Save the pages of each. Do both on the same day (UTC).
3. With 1Y and Max, compare every figure, the holdings table, the ranking of alerts, and the header of an owned and an
   observed ticker.
4. Delete `restore_check` and the worktree.

Signing in needs the owner's Google account, so the owner does step 2 or is present for it.

## Differences from the mockup

Besides the [decisions of the intent](intent.md#decisions):

- The sidebar's navigation stays as Streamlit draws it, a list with icons, instead of four tiles. The customer's name and
  Log out stay below it instead of at the bottom.
- Streamlit writes in white on the primary colour, which can't be read on amber. `theme.CSS` makes that text dark. It also
  holds the other few styles the theme settings can't set.
- Figures in the sidebar are label over value, in pairs, instead of one per line: `st.metric` keeps the help texts and
  the changes.

## Undoing it

Revert the commits, the last one first. Nothing changes in the database or its data. Step 1 can stay without the others,
but not the others without step 1.
