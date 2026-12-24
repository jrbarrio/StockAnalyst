"""Prints the description of the API (OpenAPI), from which the client's types are generated: see `make api-types`."""

import json

from stockanalyst.adapters.api.app import create_app
from stockanalyst.adapters.api.settings import Settings


def description():
    return create_app(services=None, settings=Settings(app_url='http://localhost')).openapi()


if __name__ == '__main__':
    print(json.dumps(description(), indent=2))
