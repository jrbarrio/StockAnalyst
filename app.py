"""Web entry point: the API and the React client over the Postgres database (start it with `make db-up`).

    make app

The code lives in stockanalyst/adapters/api/ and frontend/.
"""

import logging
import sys
from urllib.parse import urlsplit

import uvicorn

from stockanalyst.adapters.api.app import create_app
from stockanalyst.adapters.api.settings import load_settings
from stockanalyst.bootstrap import build_services


def main():
    settings = load_settings()
    if not (settings.client_folder / 'index.html').exists():
        sys.exit('The client is not built yet. Start the app with `make app`.')
    logging.basicConfig(level=logging.WARNING)
    logging.getLogger('psycopg.pool').setLevel(logging.ERROR)  # the page says when it can't connect
    print(f'StockAnalyst: {settings.app_url}')
    # Only this machine can connect.
    uvicorn.run(
        create_app(build_services(), settings),
        host='localhost',
        port=urlsplit(settings.app_url).port or 80,
        log_level='warning',
    )


if __name__ == '__main__':
    main()
