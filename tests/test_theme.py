from itertools import pairwise

import pytest

from stockanalyst.adapters.theme import MAP_FALL, MAP_LIMITS, MAP_RISE, MAP_ZERO, return_color


@pytest.mark.parametrize('value, expected', [
    (0, MAP_ZERO), (None, MAP_ZERO), (0.02, MAP_RISE), (-0.02, MAP_FALL), (0.5, MAP_RISE), (-0.5, MAP_FALL),
])
def test_return_color(value, expected):
    assert return_color(value, 0.02) == expected


def test_colours_get_stronger_up_to_the_limit():
    greens = [int(return_color(value, 0.02)[3:5], 16) for value in (0, 0.005, 0.01, 0.015, 0.02)]
    assert all(weaker < stronger for weaker, stronger in pairwise(greens))


@pytest.mark.parametrize('limit', MAP_LIMITS.values())
def test_white_text_can_be_read_on_every_colour(limit):
    for step in range(-10, 11):
        assert 1.05 / (luminance(return_color(limit * step / 10, limit)) + 0.05) >= 4.5


def luminance(color):
    """Relative luminance, as WCAG defines it."""
    channels = [value / 255 for value in bytes.fromhex(color[1:])]
    red, green, blue = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue
