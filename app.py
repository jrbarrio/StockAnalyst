"""Streamlit entry point: a single-ticker dashboard over the Postgres database (start it with `make db-up`).

    uv run streamlit run app.py

The code lives in stockanalyst/ (see stockanalyst/adapters/streamlit_app.py).
"""
from stockanalyst.adapters.streamlit_app import main

main()
