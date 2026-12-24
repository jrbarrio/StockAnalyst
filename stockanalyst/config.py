"""Settings shared by the entry points."""

import os

DB_URL = os.getenv(
    'DATABASE_URL',
    'postgresql://stockanalyst:stockanalyst@localhost:5432/stockanalyst',
)

# Currency the portfolio is valued in; holdings in other currencies are converted with daily exchange rates.
BASE_CURRENCY = 'EUR'
