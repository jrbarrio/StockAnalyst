import type {Schemas} from './api/client';

export function tickerAddress(symbol: string) {
  return `/stock?symbol=${encodeURIComponent(symbol)}`;
}

/** The ticker that My tickers shows: the one in the address or, if it isn't followed, the first one owned, or the first. */
export function shownTicker(tickers: Schemas['FollowedTicker'][], asked: string | null) {
  return tickers.find(ticker => ticker.symbol === asked) ?? tickers.find(ticker => ticker.owned) ?? tickers[0];
}
