"""StockAnalyst, organised as a hexagonal (ports and adapters) application.

    domain/       models and pure logic, no I/O
    application/  ports (interfaces the core needs) and the use cases that drive them
    adapters/     yfinance and Postgres (driven), Streamlit UI and loader CLI (driving)
    bootstrap.py  wires adapters into the services: read-only for the app, with the provider for the loader
"""
