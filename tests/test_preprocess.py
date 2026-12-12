"""End-to-end pipeline test on the small fixture dataset."""
import json

import pandas as pd
import pytest

from src.graph.transaction_graph import load_transaction_graph
from src.preprocessing.preprocess import run


@pytest.fixture
def processed(tmp_path, mini_raw_dir):
    out = tmp_path / "processed"
    summary_path = tmp_path / "summary.json"
    raw_before = {p.name: p.read_bytes() for p in mini_raw_dir.iterdir()}
    summary = run(mini_raw_dir, out, summary_path)
    return out, summary, summary_path, mini_raw_dir, raw_before


def test_raw_files_unchanged(processed):
    _, _, _, raw_dir, raw_before = processed
    assert {p.name: p.read_bytes() for p in raw_dir.iterdir()} == raw_before


def test_accounts_keyed_by_bank_and_account(processed):
    out, *_ = processed
    acc = pd.read_parquet(out / "accounts.parquet")
    # "001|A1" and "01|A1" are different vertices.
    assert list(zip(acc.bank, acc.account)) == [("001", "A1"), ("002", "B1"), ("003", "C1"), ("004", "D1"), ("01", "A1")]
    assert acc["account_id"].tolist() == [0, 1, 2, 3, 4]
    assert acc["entity_id"].tolist() == ["E1", "E2", "E3", "E4", "E1"]


def test_transactions_all_kept_with_ids(processed):
    out, *_ = processed
    tx = pd.read_parquet(out / "transactions.parquet")
    assert len(tx) == 8  # parallel edges are not dropped
    assert tx["src_id"].tolist() == [0, 0, 0, 1, 2, 2, 4, 3]
    assert tx["dst_id"].tolist() == [1, 1, 1, 2, 0, 2, 1, 1]
    assert tx["is_self_loop"].tolist() == [False] * 5 + [True] + [False] * 2
    assert tx["amount_usd"].iloc[4] == pytest.approx(200 / 0.9)
    assert tx["pattern_attempt_id"].tolist() == [1, -1, -1, 0, 0, -1, -1, -1]


def test_summary(processed):
    _, summary, summary_path, *_ = processed
    assert json.loads(summary_path.read_text())["graph"]["num_edges"] == 8
    assert summary["patterns"]["matched"] == 3
    assert summary["patterns"]["labelled_transactions_not_in_patterns"] == 0
    assert summary["graph"]["self_loops"] == 1
    # 6 distinct pairs; 0->1 occurs 3 times, so 2 edges are parallel copies.
    assert summary["graph"]["distinct_directed_pairs"] == 6
    assert summary["graph"]["parallel_edges"] == 2


def test_graph_loads_from_processed(processed):
    out, *_ = processed
    g = load_transaction_graph(out)
    assert (g.num_vertices, g.num_edges) == (5, 8)
    assert g.successors(0).tolist() == [1, 1, 1]
    assert g.edge(3)["payment_format"] == "ACH"
