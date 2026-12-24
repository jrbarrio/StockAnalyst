"""Settings shared by the entry points."""

import os

DB_URL = os.getenv(
    'DATABASE_URL',
    'postgresql://stockanalyst:stockanalyst@localhost:5432/stockanalyst',
)

# Currency the portfolio is valued in; holdings in other currencies are converted with daily exchange rates.
BASE_CURRENCY = 'EUR'

# The language model of the Copilot. Without a key, the Copilot says that it isn't configured.
OPENROUTER_API_KEY = os.getenv('OPENROUTER_API_KEY', '').strip()
OPENROUTER_MODEL = os.getenv('OPENROUTER_MODEL', '').strip() or 'openrouter/free'
