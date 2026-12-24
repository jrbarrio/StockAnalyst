"""The tickers the customer follows."""

from collections import Counter

from fastapi import APIRouter

from stockanalyst.adapters.api.dependencies import Services, SignedInCustomer
from stockanalyst.adapters.api.schemas import AddedTicker, FollowedTicker, NewTicker, Symbol

router = APIRouter(prefix='/api/watchlist')


@router.get('')
def watchlist(customer: SignedInCustomer, services: Services) -> list[FollowedTicker]:
    """In alphabetical order."""
    recorded = Counter(t.symbol for t in services.customers.transactions(customer) if not t.split)
    items = sorted(services.customers.watchlist_items(customer), key=lambda item: item.symbol)
    return [
        FollowedTicker(
            symbol=item.symbol, name=item.name, owned=item.owned, change=item.change, transactions=recorded[item.symbol]
        )
        for item in items
    ]


@router.post('')
def follow(ticker: NewTicker, customer: SignedInCustomer, services: Services) -> AddedTicker:
    """Downloads the ticker if it isn't stored."""
    return AddedTicker(symbol=services.customers.watch(customer, ticker.symbol))


@router.delete('/{symbol}', status_code=204)
def unfollow(symbol: Symbol, transactions: int, customer: SignedInCustomer, services: Services) -> None:
    """Deletes its transactions too: `transactions` is how many the customer was told."""
    services.customers.unwatch(customer, symbol, agreed=transactions)
