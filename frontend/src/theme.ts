/** The colours the charts draw with, by role. Those of the page itself are in styles.css. */

// Money over time.
export const VALUE = '#8fb4ff';
export const VALUE_AREA = 'rgba(143,180,255,0.14)';
export const VALUE_WITH_DIVIDENDS = '#d3a4f5';
export const NET_INVESTED = '#aeb2cc';
export const DIVIDENDS = '#6fd6b8';
export const SCRIP_DIVIDENDS = '#338ced';

// Prices and gains.
export const RISE = '#35b597', FALL = '#e56f5e';
export const GAIN_AREA = 'rgba(53,181,151,0.35)', LOSS_AREA = 'rgba(229,111,94,0.35)';
export const VOLUME = '#6a7096';
export const BAND = 'rgba(174,178,204,0.7)', BAND_AREA = 'rgba(174,178,204,0.10)';
export const AVERAGES = {
  'SMA 20': '#6fd6b8', 'SMA 50': '#d3a4f5', 'SMA 200': '#f0c46a', 'EMA 12': '#6fd6b8', 'EMA 26': '#ff9d8e',
};
export const RSI = '#f0c46a', ADX = '#ff9d8e';

/** Whatever needs no attention: thresholds, totals, incomplete years and stocks without a colour of their own. */
export const NEUTRAL = '#8b90b3';

/** Holdings, largest first: the order keeps neighbours apart for colour-blind readers too. */
export const HOLDING_COLORS = ['#338ced', '#e76624', '#00a888', '#d28e05', '#e24d8b', '#0aac23', '#9887ef', '#eb6263'];

export const RATINGS = {
  strong_buy: '#14796a', buy: '#35b597', hold: '#d28e05', sell: '#e56f5e', strong_sell: '#b8432f',
};

export const TEXT = '#eeeef7', MUTED = '#aeb2cc', GRID = '#2f3350', BORDER = '#434866', TOOLTIP = '#1c1e30';
