"""Driven adapter: PortfolioFileReader. The kind of file is known by its first bytes, not by its name."""

from stockanalyst.adapters.files.csv_file import read_csv
from stockanalyst.adapters.files.excel_reader import read_excel
from stockanalyst.domain.errors import FileReason, FileRejected

REJECTED_KINDS: dict[bytes, FileReason] = {
    b'%PDF': 'pdf_not_imported',
    b'\xd0\xcf\x11\xe0': 'excel_too_old',  # or one with a password
}


class FileReader:
    def read(self, content):
        if not content.strip():
            raise FileRejected('file_without_rows')
        for start, reason in REJECTED_KINDS.items():
            if content.startswith(start):
                raise FileRejected(reason)
        if content.startswith(b'PK'):  # a zip file, which is what an .xlsx is
            return read_excel(content)
        return read_csv(content)
