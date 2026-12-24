"""Streamlit components for what Streamlit and Plotly can't draw. Each is a Python function with a .js and a .css file
of the same name, read as text because the project isn't an installed package."""
from pathlib import Path

import streamlit as st


def register(name):
    folder = Path(__file__).parent
    return st.components.v2.component(name, js=(folder / f'{name}.js').read_text(),
                                      css=(folder / f'{name}.css').read_text())
