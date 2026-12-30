"""What the files that the app gives have inside."""

import re
from zipfile import ZipFile


def readable(file):
    """What a file has, without the moment when it was made."""
    if file.suffix == '.xlsx':
        with ZipFile(file) as parts:
            return {name: parts.read(name) for name in parts.namelist() if name != 'docProps/core.xml'}
    if file.suffix == '.pdf':
        return re.sub(rb'/(CreationDate|ModDate|ID) ?[(\[].*?[)\]]', b'', file.read_bytes(), flags=re.DOTALL)
    return file.read_bytes()
