"""Driving adapter: the loader. Downloads tickers from the provider into the repository.

Usage:  uv run python update_db.py [TICKER ...]
        (defaults to every ticker a customer follows, plus the exchange rates needed to value them)

This refreshes the stored data; the app only downloads a ticker the first time a customer adds it.
"""

import logging
import sys

from stockanalyst.bootstrap import build_services

log = logging.getLogger(__name__)


def main(symbols=None):
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    logging.getLogger('psycopg.pool').setLevel(logging.WARNING)  # at INFO it logs every connection used
    services = build_services()
    loader = services.loader
    failed = []

    explicit = bool(symbols)
    symbols = symbols or services.customers.symbols_to_load()
    if not symbols:
        print('No customer follows any ticker yet; pass tickers on the command line to load them.')

    def load(symbol):
        try:
            snapshot = loader.update(symbol)
        except Exception as e:
            print(f'{symbol}: update failed ({e})')
            log.debug('%s: update failed', symbol, exc_info=True)
            failed.append(symbol)
            return
        print(
            f'{symbol}: upserted {len(snapshot.prices)} prices, {len(snapshot.dividends)} dividends, '
            f'{len(snapshot.news)} news, last {snapshot.prices.index[-1].date()}'
        )

    for symbol in symbols:
        load(symbol)
    if not explicit:  # the portfolio needs daily exchange rates for the currencies of the stocks it holds
        stored = [s for s in symbols if s not in failed]
        for symbol in services.portfolio.fx_symbols(stored):
            load(symbol)

    if failed:
        print(f'Failed tickers: {", ".join(failed)}')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
