"""Write-side use cases: download tickers from the market data provider into the repository."""

import logging

from stockanalyst.application.ports import MarketDataProvider, TickerRepository
from stockanalyst.domain.errors import MarketDataUnavailable, TickerNotFound
from stockanalyst.domain.models import TickerSnapshot
from stockanalyst.domain.portfolio import fx_symbol

log = logging.getLogger(__name__)


class TickerLoader:
    """The only component that talks to the market data provider. The loader CLI refreshes everything with it; the
    app uses it only to load a ticker the first time a customer adds it."""

    def __init__(self, repository: TickerRepository, provider: MarketDataProvider, base_currency='EUR'):
        self.repository = repository
        self.provider = provider
        self.base_currency = base_currency

    def update(self, symbol, needs_currency=False) -> TickerSnapshot:
        """Download everything for `symbol` and store it. Raises TickerNotFound if the provider has no prices, and
        MarketDataUnavailable if it doesn't answer or, with `needs_currency`, if it doesn't say the currency."""
        snapshot = self.provider.fetch(symbol)
        if snapshot.prices.empty:
            raise TickerNotFound(symbol)
        if needs_currency and not (snapshot.info and snapshot.info.identity.currency):
            raise MarketDataUnavailable(symbol, 'incomplete')
        self.repository.save(snapshot)
        return snapshot

    def load_new(self, symbol, needs_currency=False) -> None:
        """Download `symbol`, and the exchange rate to the base currency it needs, unless they are already stored.
        Raises as update() for `symbol`. A failed exchange rate is only logged."""
        if self.repository.last_updated(symbol) is None:
            self.update(symbol, needs_currency)
        currency = info.identity.currency if (info := self.repository.company_info(symbol)) else None
        fx = fx_symbol(currency, self.base_currency)
        if fx and self.repository.last_updated(fx) is None:
            try:
                self.update(fx)
            except Exception as e:
                log.warning('%s: could not load the exchange rate %s (%s)', symbol, fx, e, exc_info=True)
