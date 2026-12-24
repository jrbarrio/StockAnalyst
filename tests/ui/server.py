"""Runs a Streamlit script in a process of its own, with the project's theme but away from its secrets."""
import os
import socket
import subprocess
import sys
import time
import urllib.request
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


def with_project_theme(folder, script):
    """A script in `folder` that runs `script`: Streamlit looks for the theme and the font next to the main script."""
    (folder / '.streamlit').mkdir()
    (folder / '.streamlit' / 'config.toml').symlink_to(PROJECT / '.streamlit' / 'config.toml')
    (folder / 'static').symlink_to(PROJECT / 'static')
    entry_point = folder / 'main.py'
    entry_point.write_text(f'import runpy\n\nrunpy.run_path({str(script)!r}, run_name="__main__")\n')
    return entry_point


class AppServer:
    def __init__(self, script, folder, client_id, metadata_url, **environment):
        port = free_port()
        self.url = f'http://localhost:{port}'
        self.log = folder / 'server.log'
        entry_point = with_project_theme(folder, PROJECT / script)
        secrets = folder / 'secrets.toml'
        secrets.write_text(SECRETS.format(app_url=self.url, client_id=client_id, metadata_url=metadata_url))
        with self.log.open('w') as log:
            self.process = subprocess.Popen(
                [sys.executable, '-m', 'streamlit', 'run', str(entry_point), '--server.port', str(port),
                 '--server.address', 'localhost', '--server.headless', 'true', '--server.fileWatcherType', 'none',
                 '--browser.gatherUsageStats', 'false',
                 '--secrets.files', str(secrets)],  # else it also reads the project's, with the real Google client
                cwd=folder, stdout=log, stderr=subprocess.STDOUT,
                env={**os.environ, 'PYTHONPATH': str(PROJECT), 'HOME': str(folder), 'TZ': 'UTC', **environment})
        self._wait_until_ready()

    def _wait_until_ready(self):
        deadline = time.monotonic() + STARTUP_SECONDS
        while time.monotonic() < deadline and self.process.poll() is None:
            try:
                with urllib.request.urlopen(f'{self.url}/_stcore/health', timeout=1):
                    return
            except OSError:
                time.sleep(0.2)
        self.stop()
        raise RuntimeError(f'the app did not start:\n{self.log.read_text()}')

    def stop(self):
        self.process.terminate()
        self.process.wait(timeout=10)
