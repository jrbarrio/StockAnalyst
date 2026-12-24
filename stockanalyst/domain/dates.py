"""Dates as pandas works with them."""

import pandas as pd


def timestamp(value) -> pd.Timestamp:
    """The pandas Timestamp of a date that has to be there: a missing one is an error, not a NaT that compares false."""
    moment = pd.Timestamp(value)
    if not isinstance(moment, pd.Timestamp):
        raise TypeError(f'expected a date, got {value!r}')
    return moment


def calendar_years(dated) -> pd.Index:
    """The calendar year of each entry of a series or frame indexed by date."""
    return pd.Index([day.year for day in dated.index], dtype='int64')
