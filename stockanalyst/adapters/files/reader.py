"""Driven adapter: PortfolioFileReader. The kind of file is known by its first bytes, not by its name."""

from stockanalyst.adapters.files.csv_file import read_csv
from stockanalyst.adapters.files.excel_reader import read_excel
from stockanalyst.adapters.files.tables import WITHOUT_ROWS
from stockanalyst.domain.errors import FileRejected

REJECTED_KINDS = {
    b'%PDF': "A PDF can't be imported. Export the portfolio as CSV or Excel, and choose that file.",
    b'\xd0\xcf\x11\xe0': 'This is an old Excel file (.xls), or has a password. Save it as .xlsx without a password, and '
    'choose the new one.',
}


class FileReader:
    def read(self, content):
        if not content.strip():
            raise FileRejected(WITHOUT_ROWS)
        for start, reason in REJECTED_KINDS.items():
            if content.startswith(start):
                raise FileRejected(reason)
        if content.startswith(b'PK'):  # a zip file, which is what an .xlsx is
            return read_excel(content)
        return read_csv(content)
