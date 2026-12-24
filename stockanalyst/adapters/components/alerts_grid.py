"""A grid that places each ticker by the criteria it meets: timing signals across, fundamentals up. Streamlit's columns
give cells of uneven height and stack on a phone."""
from dataclasses import asdict, dataclass

from stockanalyst.adapters import theme
from stockanalyst.adapters.components import register

_component = register('alerts_grid', cell=theme.GRID_CELL, entry_signal=theme.GRID_ENTRY_SIGNAL,
                      all_met=theme.GRID_ALL_MET, ticker=theme.GRID_TICKER, ticker_hover=theme.GRID_TICKER_HOVER)


@dataclass(frozen=True)
class Mark:
    symbol: str
    name: str
    timing: int
    fundamentals: int
    entry_signal: bool


def alerts_grid(marks, selected, criteria, min_timing, key):
    """Draw the tickers. Each axis goes from 0 to `criteria`; the area with all the fundamentals and at least
    `min_timing` timing signals is highlighted. Returns the symbol just pressed, or None."""
    data = {'marks': [asdict(mark) for mark in marks], 'selected': selected, 'criteria': criteria,
            'minTiming': min_timing}
    return _component(key=key, data=data, on_chosen_change=lambda: None).chosen
