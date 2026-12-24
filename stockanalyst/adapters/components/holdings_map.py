"""A map of the holdings: one tile each, with an area in proportion to its value. Plotly's treemap reports no clicks
to Streamlit, and its tiles can't be reached with the keyboard."""
from dataclasses import asdict, dataclass

from stockanalyst.adapters import theme
from stockanalyst.adapters.components import register

_component = register('holdings_map', tile_text=theme.MAP_TEXT)


@dataclass(frozen=True)
class Tile:
    symbol: str
    name: str
    size: float
    change: str   # the return that gives the tile its colour
    value: str    # value and weight
    color: str


def holdings_map(tiles, key):
    """Draw the tiles, given largest first. Returns the symbol of the tile just pressed, or None."""
    return _component(key=key, data={'tiles': [asdict(tile) for tile in tiles]}, on_opened_change=lambda: None).opened
