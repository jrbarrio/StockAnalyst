/** The periods of the charts, as the pages show them and as the API calls them. */
export const PERIODS = {
  '1M': '1mo',
  '3M': '3mo',
  '6M': '6mo',
  YTD: 'ytd',
  '1Y': '1y',
  '2Y': '2y',
  '5Y': '5y',
  '10Y': '10y',
  Max: 'max',
} as const;

export type PeriodLabel = keyof typeof PERIODS;
export const PERIOD_LABELS = Object.keys(PERIODS) as PeriodLabel[];

export function periodLabel(period: (typeof PERIODS)[PeriodLabel]) {
  return PERIOD_LABELS.find(label => PERIODS[label] === period)!;
}
