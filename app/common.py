"""Data loading and small helpers shared by all pages."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from src.algorithms.scc import strongly_connected_components
from src.graph.transaction_graph import TransactionGraph, load_transaction_graph

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
RESULTS = ROOT / "results"

# Real accounts that make good demonstrations.
EXAMPLES = {
    "Centre of a labelled fan-out": 277970,
    "On a labelled cycle": 227609,
    "Very large account": 515073,
}


def require_files(*paths: Path) -> None:
    """Stop the page with instructions if a needed result file is missing."""
    missing = [str(p.relative_to(ROOT)) for p in paths if not p.exists()]
    if missing:
        st.error("Missing files: " + ", ".join(missing))
        st.code("python -m src.preprocessing.preprocess\npython -m src.analysis.account_ranking\n"
                "python -m src.analysis.benchmark\npython -m src.analysis.evaluation")
        st.stop()


@st.cache_resource(show_spinner="Loading 5 million transactions (first time only)...")
def load_graph() -> TransactionGraph:
    require_files(PROCESSED / "transactions.parquet", PROCESSED / "accounts.parquet")
    return load_transaction_graph(PROCESSED, ("tx_id", "timestamp", "amount_usd", "payment_format", "is_laundering"))


@st.cache_resource(show_spinner="Finding connected groups...")
def load_components() -> np.ndarray:
    return strongly_connected_components(load_graph())


@st.cache_data(show_spinner=False)
def load_table(name: str) -> pd.DataFrame:
    """A table from data/processed (.parquet) or results (.csv)."""
    path = (PROCESSED if name.endswith(".parquet") else RESULTS) / name
    require_files(path)
    return pd.read_parquet(path) if name.endswith(".parquet") else pd.read_csv(path)


@st.cache_data(show_spinner=False)
def load_json(name: str) -> dict:
    require_files(RESULTS / name)
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))


def transactions(graph: TransactionGraph, edge_ids) -> pd.DataFrame:
    """Readable table of the given transactions, in time order."""
    frame = graph.edge_frame(edge_ids)
    frame["from"], frame["to"] = graph.vertex_ids[frame.src], graph.vertex_ids[frame.dst]
    frame["label"] = np.where(frame.is_laundering == 1, "laundering", "")
    return frame.sort_values("timestamp")[["timestamp", "from", "to", "amount_usd", "payment_format", "label", "tx_id"]]


def show_transactions(graph: TransactionGraph, edge_ids, limit: int = 500) -> None:
    edge_ids = np.asarray(edge_ids)
    if len(edge_ids) > limit:
        st.caption(f"Showing the first {limit:,} of {len(edge_ids):,} transactions.")
    st.dataframe(transactions(graph, edge_ids[:limit]), hide_index=True, width="stretch",
                 column_config={"amount_usd": st.column_config.NumberColumn("USD", format="dollar"),
                                "label": "dataset label"})


def pick_account(key: str, label: str = "Account ID") -> int:
    """Choose an example, or type an account ID or a bank account number."""
    left, right = st.columns(2)
    example = left.selectbox("Example", list(EXAMPLES), key=f"{key}_example")
    text = right.text_input(f"{label} or account number (optional)", key=f"{key}_text",
                            placeholder="e.g. 277970 or 800737690").strip()
    if not text:
        return EXAMPLES[example]
    accounts = load_table("accounts.parquet")
    # Account numbers always have 9 characters; our IDs have at most 6 digits.
    if len(text) <= 6 and text.isdigit():
        match = [int(text)] if int(text) < len(accounts) else []
    else:
        match = accounts.account_id[accounts.account == text.upper()].tolist()
    if not match:
        st.warning(f"No account found for “{text}”.")
        st.stop()
    if len(match) > 1:
        return st.selectbox("This number exists at more than one bank", match, key=f"{key}_match",
                            format_func=lambda i: f"{i} (bank {accounts.bank[i]}, {accounts.bank_name[i]})")
    return match[0]


def account_title(account: int) -> None:
    row = load_table("accounts.parquet").loc[account]
    st.markdown(f"**Account {account}** · number {row.account} · bank {row.bank} ({row.bank_name}) · {row.entity_name}")
