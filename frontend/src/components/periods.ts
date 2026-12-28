/** The periods of the charts, as the API calls them. The pages show `periods` of the texts. */
export const PERIODS = ['1mo', '3mo', '6mo', 'ytd', '1y', '2y', '5y', '10y', 'max'] as const;

export type Period = (typeof PERIODS)[number];
