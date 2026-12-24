"""What the API needs to know to run: its own address, and the Google client in the secrets file."""
import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

PROJECT = Path(__file__).parents[3]
CLIENT_FOLDER = PROJECT / 'frontend' / 'dist'


@dataclass(frozen=True)
class Settings:
    app_url: str
    client_id: str = ''
    client_secret: str = ''
    cookie_secret: str = ''
    metadata_url: str = ''
    client_folder: Path = CLIENT_FOLDER

    @property
    def sign_in_configured(self):
        """False too with the placeholders of the example file: anybody could sign a cookie with its secret."""
        needed = (self.client_id, self.client_secret, self.cookie_secret, self.metadata_url)
        return all(value and not value.startswith('REPLACE') for value in needed)


def load_settings():
    """From the environment (APP_URL, SECRETS_FILE) and the secrets file. A missing file means that Google isn't
    configured."""
    secrets_file = Path(os.getenv('SECRETS_FILE', PROJECT / '.streamlit' / 'secrets.toml'))
    auth = tomllib.loads(secrets_file.read_text()).get('auth', {}) if secrets_file.exists() else {}
    google = auth.get('google', {})
    return Settings(
        app_url=os.getenv('APP_URL', 'http://localhost:8502').rstrip('/'),
        client_id=google.get('client_id', ''),
        client_secret=google.get('client_secret', ''),
        cookie_secret=auth.get('cookie_secret', ''),
        metadata_url=google.get('server_metadata_url', ''),
    )
