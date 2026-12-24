"""Streamlit components for what Streamlit and Plotly can't draw. Each is a Python function with a .js and a .css file
of the same name, read as text because the project isn't an installed package."""
from pathlib import Path

import streamlit as st


def register(name, **colors):
    """The .css file uses each of `colors`, which come from the theme, as a variable: `all_met` is var(--all-met)."""
    folder = Path(__file__).parent
    variables = ' '.join(f'--{color.replace("_", "-")}: {value};' for color, value in colors.items())
    return st.components.v2.component(name, js=(folder / f'{name}.js').read_text(),
                                      css=f':host {{ {variables} }}\n' + (folder / f'{name}.css').read_text())
