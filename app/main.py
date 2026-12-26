"""Start the application from the project root:  streamlit run app/main.py"""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import theme  # noqa: E402  (needs the path above)

st.set_page_config(page_title="Transaction Network Analysis", page_icon=":material/hub:", layout="wide")
theme.apply()

page = st.navigation({
    "Network": [
        st.Page("views/overview.py", title="Overview", icon=":material/dashboard:", default=True),
        st.Page("views/explorer.py", title="Network Explorer", icon=":material/hub:"),
    ],
    "Algorithms": [
        st.Page("views/algorithms.py", title="Algorithm Lab", icon=":material/science:"),
        st.Page("views/performance.py", title="Performance & Evaluation", icon=":material/speed:"),
    ],
    "Investigation": [
        st.Page("views/patterns.py", title="Suspicious Patterns", icon=":material/policy:"),
        st.Page("views/accounts.py", title="Account Investigation", icon=":material/person_search:"),
    ],
})
st.sidebar.caption("IBM AML HI-Small · synthetic transactions")
st.sidebar.caption("Detected patterns are reasons to look closer, not proof of laundering.")
page.run()
