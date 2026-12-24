"""Google sign-in (OpenID Connect) and the session, which is a signed cookie."""

import logging

from authlib.integrations.starlette_client import OAuth
from fastapi import APIRouter, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import RedirectResponse

from stockanalyst.adapters.api.dependencies import Services, VisitingCustomer
from stockanalyst.adapters.api.schemas import Account, SessionState
from stockanalyst.domain.customers import VerifiedIdentity
from stockanalyst.domain.errors import InvalidInput, StorageUnavailable

log = logging.getLogger(__name__)

PROVIDER = 'google'  # stored with each customer: with another name, they would be registered again

router = APIRouter()


def google_client(settings):
    return OAuth().register(
        PROVIDER,
        client_id=settings.client_id,
        client_secret=settings.client_secret,
        server_metadata_url=settings.metadata_url,
        client_kwargs={'scope': 'openid email profile'},
    )


@router.get('/api/session')
def session(request: Request, customer: VisitingCustomer, services: Services) -> SessionState:
    return SessionState(
        sign_in_configured=request.app.state.settings.sign_in_configured,
        copilot_configured=services.copilot.configured,
        customer=Account.model_validate(customer) if customer else None,
    )


@router.get('/login', include_in_schema=False)
async def login(request: Request, choose_account: bool = False):
    settings = request.app.state.settings
    if not settings.sign_in_configured:
        return RedirectResponse('/', 303)
    prompt = {'prompt': 'select_account'} if choose_account else {}
    try:
        return await request.app.state.google.authorize_redirect(
            request, f'{settings.app_url}/oauth2callback', **prompt
        )
    except Exception:  # Google can't be reached, or its answer makes no sense
        log.warning('sign-in failed', exc_info=True)
        return sign_in_failed()


@router.get('/oauth2callback', include_in_schema=False)
async def callback(request: Request, services: Services):
    try:
        token = await request.app.state.google.authorize_access_token(request)
        claims = token['userinfo']
        identity = VerifiedIdentity(PROVIDER, claims.get('sub'), claims.get('email'), claims.get('name'))
    except Exception:  # cancelled, forged, expired or already used, or Google can't be reached
        log.warning('sign-in failed', exc_info=True)
        return sign_in_failed()
    request.session.clear()
    try:
        await run_in_threadpool(services.customers.sign_in, identity)
    except InvalidInput:
        return RedirectResponse('/?sign_in=no_email', 303)
    except StorageUnavailable as error:
        log.warning('sign-in without a database: %s', error)
        return RedirectResponse('/?sign_in=no_database', 303)
    except Exception:
        log.warning('sign-in failed', exc_info=True)
        return sign_in_failed()
    request.session.update(provider=identity.provider, subject=identity.subject)
    return RedirectResponse('/', 303)


def sign_in_failed():
    return RedirectResponse('/?sign_in=failed', 303)


@router.post('/logout', include_in_schema=False)
def logout(request: Request) -> Response:
    request.session.clear()
    return Response(status_code=204)
