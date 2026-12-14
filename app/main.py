"""Start the application from the project root:  streamlit run app/main.py"""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

st.set_page_config(page_title="Transaction Network Analysis", page_icon=":material/hub:", layout="wide")

st.navigation([
    st.Page("pages/overview.py", title="Dataset overview", icon=":material/database:", default=True),
    st.Page("pages/explorer.py", title="Network explorer", icon=":material/hub:"),
    st.Page("pages/algorithms.py", title="Algorithm explorer", icon=":material/account_tree:"),
    st.Page("pages/patterns.py", title="Suspicious patterns", icon=":material/search:"),
    st.Page("pages/performance.py", title="Performance", icon=":material/speed:"),
    st.Page("pages/accounts.py", title="Account ranking", icon=":material/format_list_numbered:"),
]).run()

st.sidebar.caption("Patterns shown here are reasons to look closer. They are not proof of financial crime.")
