"""Runs the app in a process of its own, away from the project's secrets."""

import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

PROJECT = Path(__file__).parents[2]
STARTUP_SECONDS = 60

SECRETS = """
[auth]
cookie_secret = "only-for-the-ui-tests-0123456789"

[auth.google]
client_id = "{client_id}"
client_secret = "not-a-secret"
server_metadata_url = "{metadata_url}"
"""


def free_port():
    with socket.socket() as s:
        s.bind(('localhost', 0))
        return s.getsockname()[1]


class AppServer:
    """With the client already built: see `make test-ui`."""

    def __init__(self, folder, client_id, metadata_url, in_memory=True, **environment):
        self.port = free_port()
        self.url = f'http://localhost:{self.port}'
        self.log = folder / 'server.log'
        secrets = folder / 'secrets.toml'
        secrets.write_text(SECRETS.format(client_id=client_id, metadata_url=metadata_url))
        # The data of market.py, or the entry point the customers use.
        script = PROJECT / ('tests/ui/app_entry.py' if in_memory else 'app.py')
        with self.log.open('w') as log:
            self.process = subprocess.Popen(
                [sys.executable, str(script)],
                cwd=folder,
                stdout=log,
                stderr=subprocess.STDOUT,
                env={
                    **os.environ,
                    'PYTHONPATH': str(PROJECT),
                    'HOME': str(folder),
                    'TZ': 'UTC',
                    'APP_URL': self.url,
                    'SECRETS_FILE': str(secrets),
                    'OPENROUTER_API_KEY': '',
                    **environment,
                },
            )
        self._wait_until_ready()

    def _wait_until_ready(self):
        deadline = time.monotonic() + STARTUP_SECONDS
        while time.monotonic() < deadline and self.process.poll() is None:
            try:
                with urllib.request.urlopen(self.url, timeout=1):
                    return
            except OSError:
                time.sleep(0.2)
        self.stop()
        raise RuntimeError(f'the app did not start:\n{self.log.read_text()}')

    def stop(self):
        self.process.terminate()
        self.process.wait(timeout=10)
