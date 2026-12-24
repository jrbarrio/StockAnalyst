"""The colours the pages draw with, by role. Those of the page itself are in .streamlit/config.toml."""

# Money over time.
VALUE = '#8fb4ff'
VALUE_AREA = 'rgba(143,180,255,0.14)'
VALUE_WITH_DIVIDENDS = '#d3a4f5'
NET_INVESTED = '#aeb2cc'
DIVIDENDS = '#6fd6b8'
SCRIP_DIVIDENDS = '#338ced'

# Prices and gains.
RISE, FALL = '#35b597', '#e56f5e'
GAIN_AREA, LOSS_AREA = 'rgba(53,181,151,0.35)', 'rgba(229,111,94,0.35)'
VOLUME = '#6a7096'
BAND, BAND_AREA = 'rgba(174,178,204,0.7)', 'rgba(174,178,204,0.10)'
AVERAGES = {'SMA 20': '#6fd6b8', 'SMA 50': '#d3a4f5', 'SMA 200': '#f0c46a', 'EMA 12': '#6fd6b8', 'EMA 26': '#ff9d8e'}
RSI, ADX = '#f0c46a', '#ff9d8e'

# Whatever needs no attention: thresholds, totals, incomplete years and stocks without a colour of their own.
NEUTRAL = '#8b90b3'

# Holdings, largest first: the order keeps neighbours apart for colour-blind readers too.
HOLDING_COLORS = ['#338ced', '#e76624', '#00a888', '#d28e05', '#e24d8b', '#0aac23', '#9887ef', '#eb6263']

# RecommendationTrend field -> colour.
RATINGS = {'strong_buy': '#14796a', 'buy': '#35b597', 'hold': '#d28e05', 'sell': '#e56f5e', 'strong_sell': '#b8432f'}

# The map of the holdings: the return at which each choice of colour is at its strongest (VAL-11).
MAP_FALL, MAP_ZERO, MAP_RISE = '#b8432f', '#4c5172', '#14796a'
MAP_TEXT = '#ffffff'
MAP_LIMITS = {'Day': 0.02, 'Period': 0.30, 'Gain': 0.60}

# The alerts grid: its cells, by the criteria their tickers meet, and the tickers in them.
GRID_CELL, GRID_ENTRY_SIGNAL, GRID_ALL_MET = '#1c1e30', '#333955', '#1d5a55'
GRID_TICKER, GRID_TICKER_HOVER = '#393e5c', '#4c5172'


def return_color(value, limit):
    """From grey at 0 to full red or green at `limit` and beyond; grey without a value."""
    if value is None:
        return MAP_ZERO
    strength = min(abs(value) / limit, 1)
    full = MAP_RISE if value > 0 else MAP_FALL
    return '#' + ''.join(f'{round(zero + (end - zero) * strength):02x}' for zero, end in zip(_rgb(MAP_ZERO), _rgb(full)))


def _rgb(color):
    return bytes.fromhex(color.removeprefix('#'))


# The little the theme settings can't do, all in one place because it relies on Streamlit's internal HTML.
# Streamlit writes in white on the primary colour, which can't be read on this one.
CSS = '''
[data-testid^="stBaseButton-primary"]:not(.st-key-owned_list *, .st-key-observation_list *),
[data-testid^="stBaseButton-primary"]:not(.st-key-owned_list *, .st-key-observation_list *) *,
[data-testid="stMultiSelect"] [data-tag] * {
    color: #23263b !important;
}
/* The selected ticker of the sidebar has a frame instead, as its day change is green or red. */
:is(.st-key-owned_list, .st-key-observation_list) [data-testid="stBaseButton-primary"] {
    background: transparent; border: 2px solid #f0c46a;
}
.stMainBlockContainer { padding-inline: 2rem; }
/* The page's main figure is large. The others are in pairs in the sidebar: smaller, so that most amounts fit in a line. */
.st-key-main_figure [data-testid="stMetricValue"] { font-size: 2rem; }
[data-testid="stSidebar"] [data-testid="stColumn"] [data-testid="stMetricValue"] { font-size: 1rem; }
/* Labels and figures break in lines instead of being cut. Streamlit's own rule is more specific. */
[data-testid="stMetricLabel"] *, [data-testid="stMetricValue"] * { white-space: normal !important; }
/* The frame of an entry signal, as in the alerts grid. */
[class*="st-key-alert_entry_"] { border-color: #f0c46a; }
/* The holdings table scrolls sideways when it doesn't fit, instead of breaking its figures or stacking its columns. */
.st-key-holdings_table { overflow-x: auto; }
.st-key-holdings_table > * { min-width: 960px; }
.st-key-holdings_table [data-testid="stHorizontalBlock"] { flex-wrap: nowrap; }
.st-key-holdings_table [data-testid="stColumn"] { min-width: 0; }
.st-key-holdings_table p { font-size: 0.875rem; }
'''
