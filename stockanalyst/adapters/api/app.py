"""Creates the web application: the API, the sign-in and the files of the client."""

import logging
import secrets
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.sessions import SessionMiddleware

from stockanalyst.adapters.api import (
    alerts,
    copilot,
    dividends,
    files,
    portfolio,
    session,
    tickers,
    transactions,
    watchlist,
)
from stockanalyst.adapters.api.dependencies import SignedInCustomer
from stockanalyst.adapters.api.errors import HANDLERS
from stockanalyst.adapters.api.guard import Guard
from stockanalyst.adapters.api.schemas import Error
from stockanalyst.adapters.api.session import google_client

log = logging.getLogger(__name__)

SESSION_COOKIE = 'stockanalyst_session'  # every port of localhost shares its cookies, so the name must be our own
SESSION_SECONDS = 30 * 24 * 3600
PAGES = ('/', '/stock', '/alerts', '/profile')

pages = APIRouter(include_in_schema=False)


def create_app(services, settings):
    """`services` is a bootstrap.Services."""
    app = FastAPI(
        title='StockAnalyst',
        version='1',
        openapi_url=None,
        exception_handlers=HANDLERS,
        lifespan=starting,
        responses={'default': {'model': Error}},
        generate_unique_id_function=lambda route: route.name,
    )
    app.state.services = services
    app.state.settings = settings
    app.state.google = google_client(settings)

    app.include_router(session.router)
    for page in (portfolio, transactions, files, dividends, watchlist, tickers, alerts, copilot):
        app.include_router(page.router)
    app.include_router(pages)  # the last one: it answers whatever is left
    app.mount('/assets', ClientFiles(directory=settings.client_folder / 'assets', check_dir=False))

    # The last one added is the first to see a request.
    app.add_middleware(
        SessionMiddleware,
        session_cookie=SESSION_COOKIE,
        max_age=SESSION_SECONDS,
        same_site='lax',
        https_only=settings.app_url.startswith('https:'),
        # Without a secret nobody can sign in, so it doesn't matter that this one doesn't last.
        secret_key=settings.cookie_secret if settings.sign_in_configured else secrets.token_hex(32),
    )
    app.add_middleware(GZipMiddleware, minimum_size=1000, compresslevel=5)
    app.add_middleware(Guard, app_url=settings.app_url)
    return app


@asynccontextmanager
async def starting(app):
    if not app.state.services.copilot.configured:
        log.warning('The Copilot has no key: put OPENROUTER_API_KEY in .env and restart the app')
    yield


class ClientFiles(StaticFiles):
    """The files Vite builds, which have a name of their own for each version."""

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers['Cache-Control'] = 'public, max-age=31536000, immutable'
        return response


@pages.get('/api/openapi.json')
def description(request: Request, customer: SignedInCustomer):
    return request.app.openapi()


@pages.api_route('/api/{path:path}', methods=['GET', 'POST', 'PUT', 'PATCH', 'DELETE'])
def unknown_operation(path: str, customer: SignedInCustomer):
    raise HTTPException(404, 'There is nothing at this address')


async def client(request: Request):
    return FileResponse(request.app.state.settings.client_folder / 'index.html', headers={'Cache-Control': 'no-cache'})


for page in PAGES:
    pages.add_api_route(page, client)
