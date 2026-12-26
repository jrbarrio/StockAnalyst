"""How each error reaches the client: a status, a code that tells it apart and a message that is safe to show."""

from collections.abc import Callable, Coroutine
from datetime import timedelta
from typing import Any

from fastapi import Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from stockanalyst.adapters.api.schemas import Error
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
)
from stockanalyst.domain.portfolio import OversoldError


class NotSignedIn(Exception):
    """There is no session, or its customer no longer exists."""


class CustomerChanged(Exception):
    """The page that asks belongs to a customer other than the one signed in now."""


class CannotDelete(Exception):
    """A transaction that a later sale needs."""


class CannotChangeType(Exception):
    """With that type of a transaction, a sale would lack shares."""


class CannotChooseSplit(Exception):
    """With that choice about a split, a sale would lack shares."""


def error_response(status, code, message):
    return JSONResponse(Error(code=code, message=message).model_dump(), status)


def sentence(error):
    text = str(error)
    return f'{text[:1].upper()}{text[1:]}.'


async def not_signed_in(request, error):
    return error_response(401, 'not_signed_in', 'Sign in to continue.')


async def customer_changed(request, error):
    return error_response(
        409,
        'customer_changed',
        'Another account has signed in to StockAnalyst in this browser. '
        'Nothing was done; reload the page to continue with that account.',
    )


async def ticker_not_found(request, error):
    return error_response(
        404, 'ticker_not_found', f'No data found for "{error.symbol}". Check the symbol on finance.yahoo.com.'
    )


async def ticker_not_loaded(request, error):
    return error_response(404, 'ticker_not_found', sentence(error))


async def oversold(request, error):
    return error_response(409, 'oversold', sentence(error))


async def cannot_delete(request, error):
    return error_response(409, 'oversold', f"Can't delete it: a later sale needs these shares ({error}).")


async def cannot_change_type(request, error):
    return error_response(409, 'oversold', f"Can't change the type: there wouldn't be enough shares ({error}).")


async def cannot_choose_split(request, error):
    return error_response(
        409, 'oversold', f"Can't change whether the split counts: there wouldn't be enough shares ({error})."
    )


async def split_not_found(request, error):
    return error_response(
        404, 'split_not_found', 'This split no longer applies to your shares, so nothing was changed.'
    )


async def question_changed(request, error):
    return error_response(409, 'question_changed', 'Your transactions have changed, so nothing was done.')


async def transaction_not_found(request, error):
    return error_response(
        404, 'transaction_not_found', 'This transaction is no longer recorded, so nothing was changed.'
    )


async def transactions_changed(request, error):
    return error_response(409, 'transactions_changed', f'Nothing was deleted: {error}. Check them and try again.')


UNAVAILABLE = {
    'limit': 'Yahoo Finance accepts no more requests for now, so {symbol} could not be downloaded. Wait some minutes and '
    'try again.',
    'refused': 'Yahoo Finance refused to give the data of {symbol}. Try again; if it goes on, the app has to be updated: '
    'the details are in its log.',
    'no_answer': 'Yahoo Finance gave no useful answer about {symbol}. Try again in a moment.',
    'incomplete': 'Yahoo Finance did not say in which currency {symbol} is quoted, so nothing was stored. Try again in a '
    'moment.',
}


async def market_data_unavailable(request, error):
    return error_response(502, 'market_data_unavailable', UNAVAILABLE[error.reason].format(symbol=error.symbol))


async def import_changed(request, error):
    return error_response(
        409, 'import_changed', 'Your portfolio has changed since the file was checked, so nothing was imported.'
    )


async def changes_busy(request, error):
    return error_response(
        503, 'changes_busy', 'Other changes of yours are still being made, so this one was not. Try again in a moment.'
    )


async def files_busy(request, error):
    return error_response(
        503, 'files_busy', 'The app is busy with other files, so nothing was done with yours. Try again in a moment.'
    )


async def exchange_rate_not_loaded(request, error):
    return error_response(
        409,
        'exchange_rate_not_loaded',
        f"Your portfolio can't be valued because the exchange rate {error.symbol} is missing. "
        f'Load it with `make load TICKERS="{error.symbol}"` and reload the page.',
    )


async def file_rejected(request, error):
    return error_response(422, 'file_rejected', str(error))


async def invalid_input(request, error):
    return error_response(422, 'invalid_input', sentence(error))


async def invalid_request(request, error):
    fields = sorted({str(problem['loc'][-1]) for problem in error.errors()})
    return error_response(422, 'invalid_input', f'Check these values: {", ".join(fields)}.')


async def storage_unavailable(request, error):
    return error_response(
        503, 'storage_unavailable', f'Could not connect to the database. Start it with `make db-up`.\n\n{error}'
    )


async def copilot_not_configured(request, error):
    return error_response(
        503,
        'copilot_not_configured',
        "The Copilot isn't configured: it needs a valid key of OpenRouter. Put it in `.env` as `OPENROUTER_API_KEY` and "
        'restart the app.',
    )


async def copilot_limit(request, error):
    message = (
        'The Copilot has no credit left, or has reached the spending limit of its OpenRouter key.'
        if error.spent
        else 'The Copilot has reached the limit of requests of its OpenRouter key.'
    )
    if error.until:
        after = error.until + timedelta(minutes=1)  # only the minutes are shown
        return error_response(429, 'copilot_limit', f'{message} Try again after {after:%H:%M} UTC on {after:%d %b %Y}.')
    if error.spent:  # waiting doesn't solve it
        return error_response(503, 'copilot_spent', f'{message} Add credit or raise the limit in OpenRouter.')
    return error_response(429, 'copilot_limit', f'{message} Try again later.')


REJECTIONS = {
    'too_long': 'This is too long for the AI model or for the limits of its key. Ask for something simpler, or in parts.',
    'too_expensive': 'This costs more than the credit in OpenRouter allows for one request. Ask for something simpler, or '
    'in parts, or add credit in OpenRouter.',
    'model': "The AI model can't be used. Check `OPENROUTER_MODEL` in `.env`: the model has to exist and support tools. "
    'Then restart the app.',
    'not_allowed': "The OpenRouter key isn't allowed to do this: it lacks a permission, or one of its guardrails blocked "
    'the question. Check the key in OpenRouter, or ask in another way.',
    'refused': 'The AI model, or OpenRouter, refused this question. Ask it in another way.',
}


async def copilot_rejected(request, error):
    return error_response(422, 'copilot_rejected', REJECTIONS[error.reason])


async def copilot_unavailable(request, error):
    message = (
        'No provider can answer with the AI model now. Try again in a moment. If it goes on, check `OPENROUTER_MODEL` in '
        '`.env`: the model has to support tools.'
        if error.no_provider
        else 'The AI models are busy or gave no useful answer. Try again in a moment.'
    )
    return error_response(502, 'copilot_unavailable', message)


async def http_error(request, error):
    code = 'not_found' if error.status_code == 404 else 'invalid_input'
    return error_response(error.status_code, code, f'{error.detail}.')


def internal_error():
    return error_response(500, 'internal', 'Something went wrong. The details are in the log of the app.')


HANDLERS: dict[int | type[Exception], Callable[[Request, Any], Coroutine[Any, Any, Response]]] = {
    NotSignedIn: not_signed_in,
    CustomerChanged: customer_changed,
    TickerNotFound: ticker_not_found,
    TickerNotLoaded: ticker_not_loaded,
    OversoldError: oversold,
    CannotDelete: cannot_delete,
    CannotChangeType: cannot_change_type,
    CannotChooseSplit: cannot_choose_split,
    SplitNotFound: split_not_found,
    QuestionChanged: question_changed,
    TransactionNotFound: transaction_not_found,
    TransactionsChanged: transactions_changed,
    MarketDataUnavailable: market_data_unavailable,
    ImportChanged: import_changed,
    FilesBusy: files_busy,
    ChangesBusy: changes_busy,
    ExchangeRateNotLoaded: exchange_rate_not_loaded,
    FileRejected: file_rejected,
    InvalidInput: invalid_input,
    RequestValidationError: invalid_request,
    StorageUnavailable: storage_unavailable,
    CopilotNotConfigured: copilot_not_configured,
    CopilotLimitReached: copilot_limit,
    CopilotRejected: copilot_rejected,
    CopilotUnavailable: copilot_unavailable,
    HTTPException: http_error,
}
