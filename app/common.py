"""Data loading and small helpers shared by all pages."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from app import theme
from src.algorithms.scc import strongly_connected_components
from src.graph.transaction_graph import TransactionGraph, load_transaction_graph

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
RESULTS = ROOT / "results"

# Real accounts that make good demonstrations.
EXAMPLES = {
    "277970 · centre of a labelled fan-out": 277970,
    "227609 · on a labelled cycle": 227609,
    "515073 · very large account": 515073,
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


@st.cache_resource(show_spinner="Building the time-window graph...", max_entries=3)
def window_graph(first_day: str, last_day: str) -> TransactionGraph:
    """Transactions from the start of first_day to the end of last_day (vertex ids stay global)."""
    end = np.datetime64(last_day) + np.timedelta64(1, "D")
    return load_graph().time_window(np.datetime64(first_day), end)


@st.cache_resource(show_spinner="Finding strongly connected groups...")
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


@st.cache_data(show_spinner=False)
def pattern_attempts() -> pd.DataFrame:
    """Transactions of the labelled attempts (patterns file) with sender and receiver ids."""
    attempts = load_table("pattern_transactions.parquet")[["attempt_id", "pattern_type", "tx_id"]]
    attempts = attempts.astype({"pattern_type": str, "tx_id": "int64"})
    ids = pd.read_parquet(PROCESSED / "transactions.parquet", columns=["tx_id", "src_id", "dst_id"])
    return attempts.merge(ids, on="tx_id")


def local_id(graph: TransactionGraph, account: int) -> int | None:
    """Position of a global account id inside a (sub)graph, or None if it is not there."""
    i = int(np.searchsorted(graph.vertex_ids, account))
    return i if i < graph.num_vertices and graph.vertex_ids[i] == account else None


def transactions(graph: TransactionGraph, edge_ids) -> pd.DataFrame:
    """Readable table of the given transactions, in time order."""
    frame = graph.edge_frame(edge_ids)
    frame["from"], frame["to"] = graph.vertex_ids[frame.src], graph.vertex_ids[frame.dst]
    frame["label"] = np.where(frame.is_laundering == 1, "laundering", "")
    return frame.sort_values("timestamp")[["timestamp", "from", "to", "amount_usd", "payment_format", "label", "tx_id"]]


def show_transactions(graph: TransactionGraph, edge_ids, limit: int = 500, height: int | None = None) -> None:
    edge_ids = np.asarray(edge_ids)
    if len(edge_ids) > limit:
        theme.note(f"First {limit:,} of {len(edge_ids):,} transactions.")
    table = transactions(graph, edge_ids[:limit])
    st.dataframe(table.style.apply(_label_style, axis=1), hide_index=True, width="stretch", height=height or "auto",
                 column_config={"amount_usd": st.column_config.NumberColumn("USD", format="dollar"),
                                "timestamp": st.column_config.DatetimeColumn("time", format="YYYY-MM-DD HH:mm"),
                                "payment_format": "format", "label": "dataset label", "tx_id": "tx id"})


def _label_style(row) -> list[str]:
    colour = f"color: {theme.LAUNDERING}" if row.label else ""
    return [colour] * len(row)


def pick_account(key: str, label: str = "Account") -> int:
    """Choose an example, or type an account ID or a bank account number.

    Another part of the page can jump to an account by setting
    ``st.session_state[f"{key}_goto"]`` before this runs.
    """
    goto = st.session_state.pop(f"{key}_goto", None)
    if goto is not None:
        st.session_state[f"{key}_text"] = str(goto)
    left, right = st.columns([1, 1])
    example = left.selectbox("Example", list(EXAMPLES), key=f"{key}_example")
    text = right.text_input(f"{label} ID or account number", key=f"{key}_text",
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


def account_card(account: int, **extra: str) -> None:
    row = load_table("accounts.parquet").loc[account]
    theme.id_card({"Account ID": f"{account}", "Account number": row.account, "Bank": f"{row.bank} · {row.bank_name}",
                   "Entity": row.entity_name, **extra}, selected="Account ID")


def clicked(event) -> list | None:
    """customdata of the point clicked in a network drawing, if any."""
    try:
        points = event.selection.points
    except AttributeError:
        return None
    for point in points:
        data = point.get("customdata")
        if data:
            return list(data)
    return None
