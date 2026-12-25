"""The core (domain + application) must not depend on adapters or on I/O libraries."""

import ast
from pathlib import Path

import pytest

PACKAGE = Path(__file__).parent.parent / 'stockanalyst'
FORBIDDEN = {
    'stockanalyst.adapters',
    'stockanalyst.bootstrap',
    'fastapi',
    'starlette',
    'uvicorn',
    'httpx2',
    'psycopg',
    'yfinance',
    'python_calamine',
    'xlsxwriter',
    'fpdf',
}


def imports(path):
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            yield node.module


@pytest.mark.parametrize(
    'path',
    sorted([*PACKAGE.glob('domain/*.py'), *PACKAGE.glob('application/*.py')]),
    ids=lambda p: f'{p.parent.name}/{p.name}',
)
def test_core_has_no_outward_dependencies(path):
    bad = [name for name in imports(path) if any(name == f or name.startswith(f + '.') for f in FORBIDDEN)]
    assert not bad, f'{path.name} imports {bad}'


@pytest.mark.parametrize('path', sorted(PACKAGE.glob('adapters/api/*.py')), ids=lambda p: p.name)
def test_the_api_uses_no_other_adapter(path):
    own = 'stockanalyst.adapters.api'
    bad = [
        name
        for name in imports(path)
        if name.startswith(('stockanalyst.adapters', 'stockanalyst.bootstrap'))
        and name != own
        and not name.startswith(own + '.')
    ]
    assert not bad, f'{path.name} imports {bad}'
