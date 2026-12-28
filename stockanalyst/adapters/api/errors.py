"""How each error reaches the client: a status, a code that tells it apart and the reason to tell the customer, with
its values. The client writes the sentence (frontend/src/texts)."""

from collections.abc import Callable, Coroutine
from datetime import timedelta
from typing import Any, Unpack

from fastapi import Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from stockanalyst.adapters.api.schemas import Error, ErrorCode, Reason
from stockanalyst.domain.errors import (
    ChangesBusy,
    CopilotLimitReached,
    CopilotNotConfigured,
    CopilotRejected,
    CopilotUnavailable,
    ExchangeRateNotLoaded,
    FileRejected,
    FilesBusy,
    ImportChanged,
    InvalidInput,
    MarketDataUnavailable,
    QuestionChanged,
    SplitNotFound,
    StorageUnavailable,
    TickerNotFound,
    TickerNotLoaded,
    TransactionNotFound,
    TransactionsChanged,
    Values,
)
from stockanalyst.domain.portfolio import OversoldError


class NotSignedIn(Exception):
    """There is no session, or its customer no longer exists."""


class CustomerChanged(Exception):
    """The page that asks belongs to a customer other than the one signed in now."""


class LacksShares(Exception):
    """A change after which a sale would lack shares."""

    def __init__(self, oversold: OversoldError):
        super().__init__(str(oversold))
        self.values = oversold.values


class CannotDelete(LacksShares):
    """A transaction that a later sale needs."""


class CannotChangeType(LacksShares):
    """With that type of a transaction, a sale would lack shares."""


class CannotChooseSplit(LacksShares):
    """With that choice about a split, a sale would lack shares."""


def error_response(status, code: ErrorCode, reason: Reason, **values: Unpack[Values]):
    return JSONResponse(Error(code=code, reason=reason, values=values).model_dump(mode='json'), status)


def always(status, code: ErrorCode, reason: Reason):
    """For an error that is always told in the same way."""

    async def respond(request, error):
        return error_response(status, code, reason)

    return respond


def with_values(status, code: ErrorCode, reason: Reason):
    async def respond(request, error):
        return error_response(status, code, reason, **error.values)

    return respond


async def ticker_not_found(request, error):
    return error_response(404, 'ticker_not_found', 'ticker_not_found', symbol=error.symbol)


async def ticker_not_loaded(request, error):
    return error_response(404, 'ticker_not_found', 'ticker_not_loaded', symbol=error.symbol)


async def transactions_changed(request, error):
    return error_response(409, 'transactions_changed', 'transactions_changed', symbol=error.symbol, count=error.count)


UNAVAILABLE: dict[str, Reason] = {
    'limit': 'yahoo_limit',
    'refused': 'yahoo_refused',
    'no_answer': 'yahoo_no_answer',
    'incomplete': 'yahoo_incomplete',
}


async def market_data_unavailable(request, error):
    return error_response(502, 'market_data_unavailable', UNAVAILABLE[error.reason], symbol=error.symbol)


async def exchange_rate_not_loaded(request, error):
    return error_response(409, 'exchange_rate_not_loaded', 'exchange_rate_not_loaded', symbol=error.symbol)


async def file_rejected(request, error):
    return error_response(422, 'file_rejected', error.reason, **error.values)


async def invalid_input(request, error):
    return error_response(422, 'invalid_input', error.reason, **error.values)


async def invalid_request(request, error):
    fields = sorted({str(problem['loc'][-1]) for problem in error.errors()})
    return error_response(422, 'invalid_input', 'wrong_fields', fields=fields)


async def storage_unavailable(request, error):
    return error_response(503, 'storage_unavailable', 'storage_unavailable', detail=str(error))


async def copilot_limit(request, error):
    if error.until:
        after = error.until + timedelta(minutes=1)  # only the minutes are shown
        reason: Reason = 'copilot_spent_until' if error.spent else 'copilot_limit_until'
        return error_response(429, 'copilot_limit', reason, until=after)
    if error.spent:  # waiting doesn't solve it
        return error_response(503, 'copilot_spent', 'copilot_spent')
    return error_response(429, 'copilot_limit', 'copilot_limit')


REJECTIONS: dict[str, Reason] = {
    'too_long': 'copilot_too_long',
    'too_expensive': 'copilot_too_expensive',
    'model': 'copilot_model',
    'not_allowed': 'copilot_not_allowed',
    'refused': 'copilot_refused',
}


async def copilot_rejected(request, error):
    return error_response(422, 'copilot_rejected', REJECTIONS[error.reason])


async def copilot_unavailable(request, error):
    return error_response(
        502, 'copilot_unavailable', 'copilot_no_provider' if error.no_provider else 'copilot_unavailable'
    )


async def http_error(request, error):
    if error.status_code == 404:
        return error_response(404, 'not_found', 'not_found')
    return error_response(error.status_code, 'invalid_input', 'not_accepted', detail=str(error.detail))


def internal_error():
    return error_response(500, 'internal', 'internal')


HANDLERS: dict[int | type[Exception], Callable[[Request, Any], Coroutine[Any, Any, Response]]] = {
    NotSignedIn: always(401, 'not_signed_in', 'not_signed_in'),
    CustomerChanged: always(409, 'customer_changed', 'customer_changed'),
    TickerNotFound: ticker_not_found,
    TickerNotLoaded: ticker_not_loaded,
    OversoldError: with_values(409, 'oversold', 'oversold'),
    CannotDelete: with_values(409, 'oversold', 'cannot_delete'),
    CannotChangeType: with_values(409, 'oversold', 'cannot_change_type'),
    CannotChooseSplit: with_values(409, 'oversold', 'cannot_choose_split'),
    SplitNotFound: always(404, 'split_not_found', 'split_not_found'),
    QuestionChanged: always(409, 'question_changed', 'question_changed'),
    TransactionNotFound: always(404, 'transaction_not_found', 'transaction_not_found'),
    TransactionsChanged: transactions_changed,
    MarketDataUnavailable: market_data_unavailable,
    ImportChanged: always(409, 'import_changed', 'import_changed'),
    FilesBusy: always(503, 'files_busy', 'files_busy'),
    ChangesBusy: always(503, 'changes_busy', 'changes_busy'),
    ExchangeRateNotLoaded: exchange_rate_not_loaded,
    FileRejected: file_rejected,
    InvalidInput: invalid_input,
    RequestValidationError: invalid_request,
    StorageUnavailable: storage_unavailable,
    CopilotNotConfigured: always(503, 'copilot_not_configured', 'copilot_not_configured'),
    CopilotLimitReached: copilot_limit,
    CopilotRejected: copilot_rejected,
    CopilotUnavailable: copilot_unavailable,
    HTTPException: http_error,
}
