"""What the files that are read have in common: columns found by their names, and a limit of rows."""

from collections import Counter

from stockanalyst.domain.errors import FileRejected

MOST_ROWS = 5_000  # transactions and marked dividends together

UNREADABLE = 'The file is damaged or of another kind. Save it again as CSV or as Excel (.xlsx), and choose the new one.'
WITHOUT_ROWS = 'The file has no transactions. Choose another one.'


class Header:
    """The titles of a table, in any order and without regard to upper case."""

    def __init__(self, titles, needed, optional=(), table='The file'):
        names = {name.casefold(): name for name in (*needed, *optional)}
        written = [str(title or '').strip() for title in titles]
        self.columns = [names.get(title.casefold()) for title in written]
        self.unused = [title for title, column in zip(written, self.columns, strict=True) if title and not column]
        found = Counter(column for column in self.columns if column)
        if missing := [name for name in needed if name not in found]:
            raise FileRejected(
                f'{table} lacks these columns: {", ".join(missing)}. Only files with the columns of the export can be '
                'imported.'
            )
        if repeated := sorted(name for name, times in found.items() if times > 1):
            raise FileRejected(f'{table} has more than one column called {", ".join(repeated)}. Leave only one.')

    def cells(self, values):
        """{column: value} of a row, which can have fewer cells than titles, or more."""
        return {column: value for column, value in zip(self.columns, values, strict=False) if column}


def check_number_of_rows(count):
    if count > MOST_ROWS:
        raise FileRejected(
            f'The file has more than {MOST_ROWS:,} transactions. Divide it into several files, and import the oldest '
            'rows first.'
        )
