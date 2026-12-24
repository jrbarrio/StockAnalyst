"""Streamlit entry point for the UI tests."""
from stockanalyst.adapters import streamlit_app
from tests.ui.services import in_memory_services

streamlit_app.build_services = in_memory_services
streamlit_app.main()
