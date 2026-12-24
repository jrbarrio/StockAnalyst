"""Series and tables of pandas as the lists of the responses."""


def dates(index):
    return [timestamp.date() for timestamp in index]


def columns(frame, names):
    """{name: values} of some columns, to build a response with them."""
    return {name: frame[name].tolist() for name in names}


def dated_values(series):
    return [{'date': day, 'value': value} for day, value in zip(dates(series.index), series.tolist())]
