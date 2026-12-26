"""The customer's purchases and sales."""

from datetime import date

from fastapi import APIRouter

from stockanalyst.adapters.api import schemas
from stockanalyst.adapters.api.dependencies import Services, SignedInCustomer
from stockanalyst.adapters.api.errors import CannotChangeType, CannotChooseSplit, CannotDelete
from stockanalyst.domain.portfolio import (
    BUY,
    SELL,
    OversoldError,
    TransactionType,
    chronological,
    split_questions,
)

router = APIRouter(prefix='/api/transactions')


@router.get('')
def transactions(customer: SignedInCustomer, services: Services) -> list[schemas.Transaction]:
    """Oldest first, with the splits of the shares held, also those that don't count for the customer."""
    recorded, splits = services.customers.recorded_and_splits(customer)
    scrip = services.portfolio.scrip_purchase_ids(customer) if recorded else set()
    questions = split_questions(recorded, splits)
    split_of = {split.transaction: split for split in splits}
    return [
        listed_split(split_of[t], questions, scrip) if t.split else listed(t, scrip)
        for t in chronological([*recorded, *split_of])
    ]


def listed(transaction, scrip):
    return schemas.Transaction(
        id=transaction.id,
        symbol=transaction.symbol,
        type=type_shown(transaction, scrip),
        recorded_type=type_of(transaction),
        date=transaction.trade_date,
        shares=transaction.shares,
        price=transaction.price,
        amount=transaction.amount,
        split_ratio=None,
        counted=None,
        shares_left_out=None,
        looks_recorded_by=None,
    )


def listed_split(split, questions, scrip):
    shares, purchase = split.transaction, questions.get(split.key)
    return schemas.Transaction(
        id=None,
        symbol=shares.symbol,
        type='split',
        recorded_type=None,
        date=shares.trade_date,
        shares=shares.signed_shares if split.counts else 0,
        price=None,
        amount=None,
        split_ratio=shares.split_ratio,
        counted=split.counts,
        shares_left_out=None if split.counts else shares.shares,
        looks_recorded_by=purchase
        and schemas.SplitPurchase(
            id=purchase.id,
            type=type_shown(purchase, scrip),
            date=purchase.trade_date,
            shares=purchase.shares,
            price=purchase.price,
        ),
    )


def type_shown(transaction, scrip):
    return 'scrip' if transaction.id in scrip else type_of(transaction)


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
        id=recorded.id,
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


@router.put('/splits/{symbol}/{split_date}')
def count_split(
    symbol: schemas.Symbol,
    split_date: date,
    choice: schemas.SplitChoice,
    customer: SignedInCustomer,
    services: Services,
) -> schemas.ChosenSplit:
    """Chooses whether a split that adds shares counts for the customer."""
    try:
        split = services.customers.count_split(customer, symbol, split_date, choice.counted, choice.purchase_id)
    except OversoldError as error:
        raise CannotChooseSplit(str(error)) from error
    shares = split.transaction
    return schemas.ChosenSplit(symbol=shares.symbol, date=shares.trade_date, counted=split.counts, shares=shares.shares)


@router.delete('/{transaction_id}', status_code=204)
def delete(transaction_id: schemas.TransactionId, customer: SignedInCustomer, services: Services) -> None:
    """Does nothing if the customer has no such transaction."""
    try:
        services.customers.delete_transaction(customer, transaction_id)
    except OversoldError as error:
        raise CannotDelete(str(error)) from error
