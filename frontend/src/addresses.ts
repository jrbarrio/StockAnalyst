export function tickerAddress(symbol: string) {
  return `/stock?symbol=${encodeURIComponent(symbol)}`;
}
