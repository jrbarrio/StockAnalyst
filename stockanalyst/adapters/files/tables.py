"""What the files that are read have in common: columns found by their names, and a limit of rows."""

from stockanalyst.adapters.files.names import COLUMN_KEYS, VALUE_KEYS
from stockanalyst.domain.errors import FileRejected
from stockanalyst.domain.written_values import trimmed

MOST_ROWS = 5_000  # transactions and marked dividends together
MOST_COLUMNS = 1_000  # without those at the end that have no title: 5 MB of separators would take seconds to look at


class Header:
    """The titles of a table, in any order, in any language and without regard to upper case."""

    def __init__(self, titles, needed, optional=(), sheet=None):
        width = next((number for number in range(len(titles), 0, -1) if titles[number - 1]), 0)
        if width > MOST_COLUMNS:
            raise FileRejected('file_with_too_many_columns', most=MOST_COLUMNS, sheet=sheet)
        written = [str(title or '').strip() for title in titles[:width]]
        keys = [COLUMN_KEYS.get(title.casefold()) for title in written]
        self.columns = [key if key in (*needed, *optional) else None for key in keys]
        self.unused = [title for title, column in zip(written, self.columns, strict=True) if title and not column]
        found = {}
        for title, column in zip(written, self.columns, strict=True):
            if column:
                found.setdefault(column, []).append(title)
        self.titles = {column: same[0] for column, same in found.items()}
        if missing := [column for column in needed if column not in found]:
            raise FileRejected('columns_missing', columns=missing, sheet=sheet)
        if repeated := [
            ' / '.join({title.casefold(): title for title in reversed(same)}.values())
            for same in found.values()
            if len(same) > 1
        ]:
            raise FileRejected('columns_repeated', columns=sorted(repeated), sheet=sheet)

    def cells(self, values):
        """{column: value} of a row, which can have fewer cells than titles, or more."""
        return {column: with_key(column, value) for column, value in zip(self.columns, values, strict=False) if column}


def with_key(column, value):
    """The key of a value that has a name in each language, such as a type; any other, as it is."""
    keys = VALUE_KEYS.get(column)
    return keys.get(trimmed(value).casefold(), value) if keys and isinstance(value, str) else value


def check_number_of_rows(count):
    if count > MOST_ROWS:
        raise FileRejected('file_with_too_many_rows', most=MOST_ROWS)
