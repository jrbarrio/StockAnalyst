"""The customer's purchases and sales."""

from fastapi import APIRouter

from stockanalyst.adapters.api import schemas
from stockanalyst.adapters.api.dependencies import Services, SignedInCustomer
from stockanalyst.adapters.api.errors import CannotChangeType, CannotDelete
from stockanalyst.domain.portfolio import BUY, SELL, OversoldError, TransactionType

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
        type='split' if split else 'scrip' if transaction.id in scrip else type_of(transaction),
        recorded_type=None if split else type_of(transaction),
        date=transaction.trade_date,
        shares=transaction.signed_shares if split else transaction.shares,
        price=None if split else transaction.price,
        amount=None if split else transaction.amount,
        split_ratio=transaction.split_ratio,
    )


def type_of(transaction) -> schemas.RecordedType:
    return transaction.type.value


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


@router.put('/{transaction_id}/type')
def change_type(
    transaction_id: schemas.TransactionId, new: schemas.NewType, customer: SignedInCustomer, services: Services
) -> schemas.ChangedTransaction:
    """Changes nothing else of the transaction. With the type it already has, does nothing."""
    try:
        change = services.customers.change_type(customer, transaction_id, TransactionType(new.type))
    except OversoldError as error:
        raise CannotChangeType(str(error)) from error
    changed = change.transaction
    return schemas.ChangedTransaction(
        symbol=changed.symbol,
        type=type_of(changed),
        date=changed.trade_date,
        shares=changed.shares,
        marked_as_cash=change.marked_as_cash,
        recognized_for=change.recognized_for,
    )


@router.delete('/{transaction_id}', status_code=204)
def delete(transaction_id: schemas.TransactionId, customer: SignedInCustomer, services: Services) -> None:
    """Does nothing if the customer has no such transaction."""
    try:
        services.customers.delete_transaction(customer, transaction_id)
    except OversoldError as error:
        raise CannotDelete(str(error)) from error
