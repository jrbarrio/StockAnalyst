"""Runs an app in a process of its own, away from the project's secrets."""
import os
import socket
import subprocess
import sys
import time
import urllib.request
from abc import ABC, abstractmethod
from pathlib import Path

PROJECT = Path(__file__).parents[2]
STARTUP_SECONDS = 60

SECRETS = '''
[auth]
redirect_uri = "{app_url}/oauth2callback"
cookie_secret = "only-for-the-ui-tests-0123456789"

[auth.google]
client_id = "{client_id}"
client_secret = "not-a-secret"
server_metadata_url = "{metadata_url}"
'''


def free_port():
    with socket.socket() as s:
        s.bind(('localhost', 0))
        return s.getsockname()[1]


class AppServer(ABC):
    in_memory_script: str  # over the data of market.py
    real_script: str       # the one the customers use
    health_path: str

    def __init__(self, folder, client_id, metadata_url, in_memory=True, **environment):
        self.port = free_port()
        self.url = f'http://localhost:{self.port}'
        self.log = folder / 'server.log'
        self.secrets = folder / 'secrets.toml'
        self.secrets.write_text(SECRETS.format(app_url=self.url, client_id=client_id, metadata_url=metadata_url))
        script = PROJECT / (self.in_memory_script if in_memory else self.real_script)
        with self.log.open('w') as log:
            self.process = subprocess.Popen(
                [sys.executable, *self.arguments(folder, script)], cwd=folder, stdout=log, stderr=subprocess.STDOUT,
                env={**os.environ, 'PYTHONPATH': str(PROJECT), 'HOME': str(folder), 'TZ': 'UTC', **self.environment(),
                     **environment})
        self._wait_until_ready()

    @abstractmethod
    def arguments(self, folder, script):
        """What Python has to run."""

    def environment(self):
        return {}

    def _wait_until_ready(self):
        deadline = time.monotonic() + STARTUP_SECONDS
        while time.monotonic() < deadline and self.process.poll() is None:
            try:
                with urllib.request.urlopen(self.url + self.health_path, timeout=1):
                    return
            except OSError:
                time.sleep(0.2)
        self.stop()
        raise RuntimeError(f'the app did not start:\n{self.log.read_text()}')

    def stop(self):
        self.process.terminate()
        self.process.wait(timeout=10)


class StreamlitServer(AppServer):
    in_memory_script = 'tests/ui/streamlit_entry.py'
    real_script = 'app.py'
    health_path = '/_stcore/health'

    def arguments(self, folder, script):
        return ['-m', 'streamlit', 'run', str(with_project_theme(folder, script)), '--server.port', str(self.port),
                '--server.address', 'localhost', '--server.headless', 'true', '--server.fileWatcherType', 'none',
                '--browser.gatherUsageStats', 'false',
                '--secrets.files', str(self.secrets)]  # else it also reads the project's, with the real Google client


def with_project_theme(folder, script):
    """A script in `folder` that runs `script`: Streamlit looks for the theme and the font next to the main script."""
    (folder / '.streamlit').mkdir()
    (folder / '.streamlit' / 'config.toml').symlink_to(PROJECT / '.streamlit' / 'config.toml')
    (folder / 'static').symlink_to(PROJECT / 'static')
    entry_point = folder / 'main.py'
    entry_point.write_text(f'import runpy\n\nrunpy.run_path({str(script)!r}, run_name="__main__")\n')
    return entry_point


class ApiServer(AppServer):
    """With the client already built: see `make test-ui`."""
    in_memory_script = 'tests/ui/api_entry.py'
    real_script = 'api.py'
    health_path = '/'

    def arguments(self, folder, script):
        return [str(script)]

    def environment(self):
        return {'APP_URL': self.url, 'SECRETS_FILE': str(self.secrets)}
