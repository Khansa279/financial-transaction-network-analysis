"""Run the pattern analysis on the whole network and rank accounts for review.

Run from the project root:

    python -m src.analysis.account_ranking

Score of an account: one point for each structure it takes part in.

    cycle    on a time-ordered cycle of at least 3 accounts
    fan-in   received from >= FAN_THRESHOLD different accounts within the window
    fan-out  paid >= FAN_THRESHOLD different accounts within the window

Accounts with equal scores are ordered by the total USD they moved. The score
says "look here first". It is NOT a probability of fraud, and the laundering
labels are never used to compute it.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from src.algorithms.cycles import find_cycles, time_ordered_transactions
from src.algorithms.fans import fan_sizes
from src.algorithms.heap import top_k
from src.algorithms.scc import component_sizes, strongly_connected_components
from src.graph.transaction_graph import TransactionGraph, load_transaction_graph

ROOT = Path(__file__).resolve().parents[2]

MAX_CYCLE_LENGTH = 12   # accounts in a cycle
WINDOW_HOURS = 96       # 4 days, for both cycles and fans
FAN_THRESHOLD = 10      # reached by only about 0.5% of accounts in each direction
MIN_CYCLE_LENGTH = 3    # A <-> B alone is ordinary two-way business


def time_ordered_cycles(graph: TransactionGraph, cycles: list[list[int]], max_hours: float) -> list[tuple]:
    """(accounts, edge ids) of every cycle that has a time-ordered trip."""
    found = []
    for cycle in cycles:
        trip = time_ordered_transactions(graph, cycle, max_hours)
        if trip is not None:
            found.append((cycle, trip))
    return found


def account_indicators(graph: TransactionGraph, ordered: list[tuple], fan_in: np.ndarray,
                       fan_out: np.ndarray) -> pd.DataFrame:
    """One row per account with its indicators and score. Self-transfers are not counted."""
    n = graph.num_vertices
    moved = graph.src != graph.dst
    src, dst, usd = graph.src[moved], graph.dst[moved], graph.edge_data["amount_usd"][moved]
    cycles = np.zeros(n, dtype=np.int64)
    for accounts, _ in ordered:
        if len(accounts) >= MIN_CYCLE_LENGTH:
            cycles[accounts] += 1
    table = pd.DataFrame({
        "account_id": graph.vertex_ids,
        "n_in": np.bincount(dst, minlength=n),
        "n_out": np.bincount(src, minlength=n),
        "usd_in": np.bincount(dst, weights=usd, minlength=n),
        "usd_out": np.bincount(src, weights=usd, minlength=n),
        "cycles": cycles,
        "fan_in": fan_in,
        "fan_out": fan_out,
    })
    table["score"] = ((table.cycles > 0).astype(int) + (table.fan_in >= FAN_THRESHOLD).astype(int)
                      + (table.fan_out >= FAN_THRESHOLD).astype(int))
    return table


def rank_accounts(table: pd.DataFrame, k: int) -> pd.DataFrame:
    """The k accounts to review first: highest score, then most USD moved."""
    total = (table.usd_in + table.usd_out).tolist()
    items = zip(table.score.tolist(), total, range(len(table)))
    ranked = table.iloc[[row for _, _, row in top_k(items, k)]].reset_index(drop=True)
    ranked.insert(0, "rank", range(1, len(ranked) + 1))
    ranked["reason"] = [explain(r) for r in ranked.itertuples()]
    return ranked


def explain(row) -> str:
    """Plain-language reasons behind an account's score."""
    reasons = []
    if row.cycles:
        reasons.append(f"on {row.cycles} time-ordered cycle(s)")
    if row.fan_in >= FAN_THRESHOLD:
        reasons.append(f"received from {row.fan_in} accounts within {WINDOW_HOURS} h")
    if row.fan_out >= FAN_THRESHOLD:
        reasons.append(f"paid {row.fan_out} accounts within {WINDOW_HOURS} h")
    return "; ".join(reasons) or "no structure found"


def main() -> None:
    seconds = {}

    def timed(name, function, *args):
        t0 = time.perf_counter()
        result = function(*args)
        seconds[name] = round(time.perf_counter() - t0, 2)
        print(f"{name}: {seconds[name]} s")
        return result

    graph = timed("load graph", load_transaction_graph, ROOT / "data" / "processed",
                  ("tx_id", "timestamp", "amount_usd"))
    component = timed("strongly connected components", strongly_connected_components, graph)
    cycles = timed("cycle search", find_cycles, graph, MAX_CYCLE_LENGTH)
    ordered = timed("time-order check", time_ordered_cycles, graph, cycles, WINDOW_HOURS)
    fan_in = timed("fan-in", fan_sizes, graph, "in", WINDOW_HOURS)
    fan_out = timed("fan-out", fan_sizes, graph, "out", WINDOW_HOURS)
    table = account_indicators(graph, ordered, fan_in, fan_out)
    ranked = timed("top-k ranking", rank_accounts, table, 100)

    sizes = component_sizes(component)
    tx_id = graph.edge_data["tx_id"]
    pd.DataFrame([{"length": len(c), "accounts": " ".join(map(str, c)),
                   "tx_ids": " ".join(str(tx_id[e]) for e in trip)}
                  for c, trip in ordered if len(c) >= MIN_CYCLE_LENGTH]
                 ).to_csv(ROOT / "results" / "time_ordered_cycles.csv", index=False)
    ranked.round(2).to_csv(ROOT / "results" / "top_accounts.csv", index=False)
    table.to_parquet(ROOT / "data" / "processed" / "account_indicators.parquet", index=False)

    def by_length(lists):
        return {str(k): int(v) for k, v in pd.Series([len(c) for c in lists]).value_counts().sort_index().items()}

    summary = {
        "settings": {"max_cycle_length": MAX_CYCLE_LENGTH, "window_hours": WINDOW_HOURS,
                     "fan_threshold": FAN_THRESHOLD},
        "components": {"total": len(sizes), "with_2_or_more_accounts": int((sizes > 1).sum()),
                       "largest": sorted(sizes.tolist(), reverse=True)[:5]},
        "cycles": {"total": len(cycles), "time_ordered": len(ordered), "by_length": by_length(cycles),
                   "time_ordered_by_length": by_length([c for c, _ in ordered])},
        "fans": {"fan_in_accounts": int((fan_in >= FAN_THRESHOLD).sum()),
                 "fan_out_accounts": int((fan_out >= FAN_THRESHOLD).sum())},
        "accounts_by_score": {str(k): int(v) for k, v in table.score.value_counts().sort_index().items()},
        "seconds": seconds,
    }
    (ROOT / "results" / "pattern_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
