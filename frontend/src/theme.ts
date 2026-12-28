/** The colours the charts draw with, by role. Those of the page itself are in styles.css. */

// Money over time.
export const VALUE = '#8fb4ff';
export const VALUE_AREA = 'rgba(143,180,255,0.14)';
export const VALUE_WITH_DIVIDENDS = '#d3a4f5';
export const NET_INVESTED = '#aeb2cc';
export const DIVIDENDS = '#6fd6b8';
export const SCRIP_DIVIDENDS = '#338ced';

// Prices and gains.
export const RISE = '#35b597',
  FALL = '#e56f5e';
export const GAIN_AREA = 'rgba(53,181,151,0.35)',
  LOSS_AREA = 'rgba(229,111,94,0.35)';
export const VOLUME = '#6a7096';
export const BAND = 'rgba(174,178,204,0.7)',
  BAND_AREA = 'rgba(174,178,204,0.10)';
export const AVERAGES = {
  'SMA 20': '#6fd6b8',
  'SMA 50': '#d3a4f5',
  'SMA 200': '#f0c46a',
  'EMA 12': '#6fd6b8',
  'EMA 26': '#ff9d8e',
};
export const RSI = '#f0c46a',
  ADX = '#ff9d8e';

/** Whatever needs no attention: thresholds, totals, incomplete years and stocks without a colour of their own. */
export const NEUTRAL = '#8b90b3';

/** Holdings, largest first: the order keeps neighbours apart for colour-blind readers too. */
export const HOLDING_COLORS = ['#338ced', '#e76624', '#00a888', '#d28e05', '#e24d8b', '#0aac23', '#9887ef', '#eb6263'];

export const RATINGS = {
  strong_buy: '#14796a',
  buy: '#35b597',
  hold: '#d28e05',
  sell: '#e56f5e',
  strong_sell: '#b8432f',
};

export const TEXT = '#eeeef7',
  MUTED = '#aeb2cc',
  GRID = '#2f3350',
  BORDER = '#434866',
  TOOLTIP = '#1c1e30';

// The map of the holdings: the return at which each choice of colour is at its strongest (VAL-11).
export const MAP_FALL = '#b8432f',
  MAP_ZERO = '#4c5172',
  MAP_RISE = '#14796a';
export const MAP_LIMITS = {day: 0.02, period: 0.3, gain: 0.6};

/** From grey at 0 to full red or green at `limit` and beyond; grey without a value. */
export function returnColor(rate: number | null, limit: number) {
  const strength = Math.min(Math.abs(rate ?? 0) / limit, 1);
  const zero = channels(MAP_ZERO),
    full = channels((rate ?? 0) > 0 ? MAP_RISE : MAP_FALL);
  return `#${zero
    .map((from, i) =>
      Math.round(from + (full[i]! - from) * strength)
        .toString(16)
        .padStart(2, '0'),
    )
    .join('')}`;
}

function channels(color: string) {
  return [1, 3, 5].map(start => parseInt(color.slice(start, start + 2), 16));
}

export function stockColor(position: number) {
  return HOLDING_COLORS[position % HOLDING_COLORS.length]!;
}
