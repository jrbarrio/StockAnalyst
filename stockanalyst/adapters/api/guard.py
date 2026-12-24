"""What applies to every request and response, whatever answers it."""
import logging
from urllib.parse import urlsplit

from starlette.datastructures import Headers, MutableHeaders

from stockanalyst.adapters.api.errors import error_response, internal_error

log = logging.getLogger(__name__)

READING = {'GET', 'HEAD', 'OPTIONS'}
# Plotly and React set styles in the elements.
CONTENT_POLICY = ("default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; object-src 'none'; "
                  "base-uri 'none'; form-action 'self'; frame-ancestors 'none'")


class Guard:
    """Rejects requests that other sites or local apps may have caused, adds the security headers, and hides the details
    of unexpected errors. The cookie alone doesn't tell them apart: every port of localhost receives it."""

    def __init__(self, app, app_url):
        self.app = app
        self.app_url = app_url
        self.host = urlsplit(app_url).netloc

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            await self.app(scope, receive, send)
            return
        started = False

        async def send_with_headers(message):
            nonlocal started
            if message['type'] == 'http.response.start':
                started = True
                headers = MutableHeaders(scope=message)
                headers['Content-Security-Policy'] = CONTENT_POLICY
                headers['X-Content-Type-Options'] = 'nosniff'
                headers['Referrer-Policy'] = 'same-origin'
                headers.setdefault('Cache-Control', 'no-store')
            await send(message)

        app = self.rejection(scope) or self.app
        try:
            await app(scope, receive, send_with_headers)
        except Exception:
            log.exception('unexpected error in %s %s', scope['method'], scope['path'])
            if started:
                raise
            await internal_error()(scope, receive, send_with_headers)

    def rejection(self, scope):
        headers = Headers(scope=scope)
        if headers.get('host') != self.host:
            return error_response(403, 'forbidden_origin', f'Open the app at {self.app_url}.')
        if scope['method'] not in READING and headers.get('origin') != self.app_url:
            return error_response(403, 'forbidden_origin', 'Changes are only accepted from the app itself.')
        return None
