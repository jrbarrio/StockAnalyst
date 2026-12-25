"""The customer's purchases and sales."""

from fastapi import APIRouter

from stockanalyst.adapters.api import schemas
from stockanalyst.adapters.api.dependencies import Services, SignedInCustomer
from stockanalyst.adapters.api.errors import CannotDelete
from stockanalyst.domain.portfolio import BUY, SELL, OversoldError

router = APIRouter(prefix='/api/transactions')


@router.get('')
def transactions(customer: SignedInCustomer, services: Services) -> list[schemas.Transaction]:
    """Oldest first, with the splits of the shares held."""
    recorded = services.customers.transactions(customer)
    scrip = services.portfolio.scrip_purchase_ids(customer) if recorded else set()
    return [listed(t, scrip) for t in recorded]


def listed(transaction, scrip):
    split = transaction.split
    return schemas.Transaction(
        id=transaction.id,
        symbol=transaction.symbol,
        type='split' if split else type_of(transaction, scrip),
        date=transaction.trade_date,
        shares=transaction.signed_shares if split else transaction.shares,
        price=None if split else transaction.price,
        amount=None if split else transaction.amount,
        split_ratio=transaction.split_ratio,
    )


def type_of(transaction, scrip=()) -> schemas.RecordedType:
    if transaction.scrip_dividend or transaction.id in scrip:
        return 'scrip'
    if transaction.company_equity:
        return 'company_equity'
    return 'buy' if transaction.side == BUY else 'sell'


@router.post('', status_code=201)
def record(new: schemas.NewTransaction, customer: SignedInCustomer, services: Services) -> schemas.RecordedTransaction:
    recorded = services.customers.record(
        customer,
        new.symbol,
        SELL if new.type == 'sell' else BUY,
        new.shares,
        new.date,
        new.price,
        company_equity=new.type == 'company_equity',
        scrip_dividend=new.type == 'scrip',
    )
    return schemas.RecordedTransaction(
        symbol=recorded.symbol,
        type=type_of(recorded),
        date=recorded.trade_date,
        shares=recorded.shares,
        price=recorded.price,
    )


@router.delete('/{transaction_id}', status_code=204)
def delete(transaction_id: schemas.TransactionId, customer: SignedInCustomer, services: Services) -> None:
    """Does nothing if the customer has no such transaction."""
    try:
        services.customers.delete_transaction(customer, transaction_id)
    except OversoldError as error:
        raise CannotDelete(str(error)) from error
