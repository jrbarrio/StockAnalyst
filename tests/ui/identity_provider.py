"""A local OpenID Connect provider standing in for Google, so that tests sign in through the app's real flow."""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlencode, urlparse
from uuid import uuid4

from joserfc import jwt
from joserfc.jwk import RSAKey

CLIENT_ID = 'ui-tests'


class IdentityProvider:
    """Signs in whoever `user` (the ID token's claims) says, without asking."""

    def __init__(self):
        self.user = {}
        self.key = RSAKey.generate_key(2048, {'kid': 'ui-tests', 'use': 'sig', 'alg': 'RS256'})
        self.pending = {}  # authorization code -> claims
        self.server = ThreadingHTTPServer(('localhost', 0), self._handler())
        self.url = f'http://localhost:{self.server.server_port}'
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    @property
    def metadata_url(self):
        return f'{self.url}/.well-known/openid-configuration'

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def metadata(self):
        return {
            'issuer': self.url,
            'authorization_endpoint': f'{self.url}/authorize',
            'token_endpoint': f'{self.url}/token',
            'jwks_uri': f'{self.url}/jwks',
            'response_types_supported': ['code'],
            'subject_types_supported': ['public'],
            'id_token_signing_alg_values_supported': ['RS256'],
        }

    def authorize(self, query):
        """The URL that sends the browser back to the app with an authorization code."""
        code = uuid4().hex
        self.pending[code] = {**self.user, 'nonce': query.get('nonce')}
        return f'{query["redirect_uri"]}?{urlencode({"code": code, "state": query["state"]})}'

    def token(self, form):
        now = int(time.time())
        claims = {'iss': self.url, 'aud': CLIENT_ID, 'iat': now, 'exp': now + 3600, **self.pending.pop(form['code'])}
        id_token = jwt.encode({'alg': 'RS256', 'kid': 'ui-tests'}, claims, self.key)
        return {'access_token': uuid4().hex, 'token_type': 'Bearer', 'expires_in': 3600, 'id_token': id_token}

    def _handler(provider):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                url = urlparse(self.path)
                if url.path == '/authorize':
                    self.send_response(302)
                    self.send_header('Location', provider.authorize(first_values(url.query)))
                    self.end_headers()
                elif url.path == '/jwks':
                    self.reply({'keys': [provider.key.as_dict(private=False)]})
                else:
                    self.reply(provider.metadata())

            def do_POST(self):
                body = self.rfile.read(int(self.headers['Content-Length'])).decode()
                self.reply(provider.token(first_values(body)))

            def reply(self, content):
                body = json.dumps(content).encode()
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format, *args):
                pass

        return Handler


def first_values(query):
    return {name: values[0] for name, values in parse_qs(query).items()}
