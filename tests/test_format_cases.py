"""The client formats figures in JavaScript as Python does (frontend/src/format.ts). Its tests compare them with these
cases; to write them again: uv run python -m tests.test_format_cases"""

import json
import random

from stockanalyst.adapters.api.settings import PROJECT

CASES = PROJECT / 'frontend' / 'src' / 'format.cases.json'

FORMATS = {
    'number': lambda v: f'{v:,.2f}',
    'whole': lambda v: f'{v:,.0f}',
    'price': lambda v: f'{v:,.4f}',
    'signed': lambda v: f'{v:+,.2f}',
    'percent': lambda v: f'{v:.2%}',
    'signedPercent': lambda v: f'{v:+.2%}',
    'general': lambda v: f'{v:,.8g}',
}
MARKS = str.maketrans(',.', '.,')
AWKWARD = [
    0.0,
    -0.0,
    0.125,
    0.375,
    -0.125,
    0.5,
    1.5,
    2.5,
    1.005,
    2.675,
    1.115,
    -0.001,
    0.004999,
    0.00005,
    0.0000125,
    999.995,
    999999.995,
    1234567.25,
    1234567.75,
    12345678.5,
    123456789.0,
    1e15 + 0.5,
    1e-9,
    0.33333333333,
    100.0,
    1200.0,
    1e20,
    1e21,
    1e22,
    -2.5e24,
]


def in_spanish(name, value):
    """Rounded in the same way, with the other marks. A percentage has its thousands separated, and a space that doesn't
    break a line."""
    if name.lower().endswith('percent'):
        sign = '+' if name.startswith('signed') else ''
        return f'{100 * value:{sign},.2f}'.translate(MARKS) + '\u00a0%'
    return FORMATS[name](value).translate(MARKS)


def cases():
    values = random.Random(4)
    thirds = [round(values.uniform(-5000, 5000), 3) for _ in range(60)]  # where Intl.NumberFormat goes wrong
    shares = [round(values.uniform(0, 300), 8) for _ in range(30)]
    return [
        {'format': name, 'value': repr(value), 'text': write(value), 'spanish': in_spanish(name, value)}
        for name, write in FORMATS.items()
        for value in [*AWKWARD, *thirds, *shares]
    ]


def test_the_cases_of_the_client_are_what_python_writes():
    assert json.loads(CASES.read_text()) == cases()


if __name__ == '__main__':
    CASES.write_text('[\n' + ',\n'.join(f'  {json.dumps(case)}' for case in cases()) + '\n]\n')
