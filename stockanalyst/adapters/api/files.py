"""The portfolio as a file, to download, and the files that can be added to it."""

from contextlib import contextmanager
from threading import BoundedSemaphore
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request, Response

from stockanalyst.adapters.api import schemas
from stockanalyst.adapters.api.dependencies import Services, SignedInCustomer
from stockanalyst.adapters.api.errors import sentence
from stockanalyst.adapters.api.transactions import type_of
from stockanalyst.domain.errors import FileRejected, FilesBusy

MEDIA_TYPES = {
    'csv': 'text/csv',
    'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    'pdf': 'application/pdf',
}
LARGEST_FILE = 5 * 1024 * 1024  # bytes; the client also checks it, in importing.ts

FILES_AT_ONCE = BoundedSemaphore(4)  # each takes a thread of the server for seconds, and the pages need them too

router = APIRouter(prefix='/api')


@contextmanager
def turn():
    """For the work with a file, without sending or receiving it: a slow connection takes no turn."""
    if not FILES_AT_ONCE.acquire(blocking=False):
        raise FilesBusy
    try:
        yield
    finally:
        FILES_AT_ONCE.release()


@router.get(
    '/export/{extension}',
    response_class=Response,
    responses={200: {'content': {media_type: {} for media_type in MEDIA_TYPES.values()}}},
)
def export(extension: Literal['csv', 'xlsx', 'pdf'], customer: SignedInCustomer, services: Services):
    with turn():
        file = services.exporting.export(customer, extension)
    return Response(
        file.content,
        media_type=MEDIA_TYPES[extension],
        headers={'Content-Disposition': f'attachment; filename="{file.name}"'},
    )


async def uploaded_file(request: Request, customer: SignedInCustomer):
    """The body as it is, without a form. Reading stops at the limit."""
    content = bytearray()
    async for part in request.stream():
        content += part
        if len(content) > LARGEST_FILE:
            raise FileRejected(
                f'The file is larger than {LARGEST_FILE // 1024**2} MB. Divide it into several files, and import the '
                'oldest rows first.'
            )
    return bytes(content)


UploadedFile = Annotated[bytes, Depends(uploaded_file)]
FILE_AS_BODY = {
    'requestBody': {
        'required': True,
        'content': {'application/octet-stream': {'schema': {'type': 'string', 'format': 'binary'}}},
    }
}


@router.post('/imports/check', openapi_extra=FILE_AS_BODY)
def check_import(content: UploadedFile, customer: SignedInCustomer, services: Services) -> schemas.ImportPreview:
    """Records nothing."""
    with turn():
        return described(services.importing.check(customer, content))


@router.post('/imports/tickers')
def download_ticker(ticker: schemas.NewTicker, customer: SignedInCustomer, services: Services) -> schemas.AddedTicker:
    """Downloads a ticker that a file needs, unless it is stored. The customer doesn't follow it yet."""
    return schemas.AddedTicker(symbol=services.importing.download(ticker.symbol))


@router.post('/imports', status_code=201, openapi_extra=FILE_AS_BODY)
def import_file(agreed: str, content: UploadedFile, customer: SignedInCustomer, services: Services) -> schemas.Imported:
    """Records the file, if it still does what the customer agreed to: `agreed` comes from the check."""
    with turn():
        plan = services.importing.record(customer, content, agreed)
    return schemas.Imported(transactions=len(plan.added), dividends=len(plan.choices_added))


def described(preview):
    plan = preview.plan
    return schemas.ImportPreview(
        agreed=plan.fingerprint if plan.ready else None,
        problems=[
            schemas.FileProblem(
                sheet=problem.place and problem.place.sheet,
                row=problem.place and problem.place.row,
                message=sentence(problem.message),
            )
            for problem in plan.problems
        ],
        missing=[
            schemas.MissingTicker(symbol=symbol, rows=[written.place.row for written in rows])
            for symbol, rows in plan.missing.items()
        ],
        added=[transaction(new) for new in plan.added],
        skipped=[transaction(new) for new in plan.skipped],
        dividends_added=[dividend(new) for new in plan.choices_added],
        dividends_skipped=[dividend(new) for new in plan.choices_skipped],
        dividends_kept=[dividend(new) for new in plan.choices_kept],
        unused_columns=preview.unused_columns,
        missing_rates=preview.missing_rates,
    )


def transaction(new):
    return schemas.FileTransaction(
        row=new.written.place.row,
        symbol=new.transaction.symbol,
        type=type_of(new.transaction),
        date=new.transaction.trade_date,
        shares=new.transaction.shares,
        price=new.transaction.price,
        currency=new.written.currency,
        at_close=new.at_close,
        far_close=new.far_close,
        recorded_as=new.recorded_as and new.recorded_as.value,
        like_split=new.like_split,
    )


def dividend(new):
    return schemas.FileDividend(
        row=new.written.place.row,
        symbol=new.written.symbol,
        ex_date=new.written.ex_date,
        kind=new.written.kind,
        has_dividend=new.has_dividend,
    )
