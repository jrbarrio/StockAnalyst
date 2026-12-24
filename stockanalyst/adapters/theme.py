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

# The little the theme settings can't do, all in one place because it relies on Streamlit's internal HTML.
# Streamlit writes in white on the primary colour, which can't be read on this one.
CSS = '''
[data-testid^="stBaseButton-primary"], [data-testid^="stBaseButton-primary"] *, [data-testid="stMultiSelect"] [data-tag] * {
    color: #23263b !important;
}
'''
