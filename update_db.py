"""Loader entry point: download tickers from Yahoo Finance into the Postgres database.

    uv run python update_db.py                 # every ticker a customer follows
    uv run python update_db.py TEF.MC SAN.MC   # just these

The code lives in stockanalyst/ (see stockanalyst/adapters/cli.py).
"""

import sys

from stockanalyst.adapters.cli import main

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
