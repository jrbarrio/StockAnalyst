"""The map of the PDF has the layout of the page's (frontend/src/charts/treemap.ts). Its tests compare it with these
cases; to write them again: uv run python -m tests.test_treemap"""

import json
import random
from dataclasses import astuple

import pytest

from stockanalyst.adapters.api.settings import PROJECT
from stockanalyst.domain.treemap import treemap

CASES = PROJECT / 'frontend' / 'src' / 'charts' / 'treemap.cases.json'


def cases():
    values = random.Random(6)
    portfolios = [[3], [500, 300, 120, 50, 20, 9, 1], [1] * 7, [1e9, 1, 1e-3]]
    portfolios += [
        sorted((round(values.lognormvariate(8, 1.5), 4) for _ in range(n)), reverse=True) for n in (2, 5, 12, 40)
    ]
    return [
        {
            'width': width,
            'height': height,
            'sizes': sizes,
            'places': [[round(value, 4) for value in astuple(place)] for place in treemap(sizes, width, height)],
        }
        for sizes in portfolios
        for width, height in ((800, 400), (127, 122))
    ]


def test_the_cases_of_the_client_are_what_python_places():
    for kept, case in zip(json.loads(CASES.read_text()), cases(), strict=True):
        assert kept['sizes'] == case['sizes']
        for place, expected in zip(kept['places'], case['places'], strict=True):
            assert place == pytest.approx(expected, abs=1e-3)


if __name__ == '__main__':
    CASES.write_text('[\n' + ',\n'.join(f'  {json.dumps(case)}' for case in cases()) + '\n]\n')
