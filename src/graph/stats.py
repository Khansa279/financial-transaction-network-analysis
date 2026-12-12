"""Descriptive statistics of a TransactionGraph, all computed in O(V + E)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .transaction_graph import TransactionGraph


def graph_summary(graph: TransactionGraph) -> dict:
    """Key structural numbers of the graph."""
    out_deg = graph.out_degrees()
    in_deg = graph.in_degrees()
    self_loop = graph.src == graph.dst
    # Distinct (src, dst) pairs, via a 64-bit key for each pair.
    pair_key = graph.src.astype(np.int64) * max(graph.num_vertices, 1) + graph.dst
    distinct_pairs = int(len(np.unique(pair_key))) if graph.num_edges else 0
    V = graph.num_vertices
    return {
        "num_vertices": V,
        "num_edges": graph.num_edges,
        "self_loops": int(self_loop.sum()),
        "distinct_directed_pairs": distinct_pairs,
        "parallel_edges": graph.num_edges - distinct_pairs,  # edges beyond the first per pair
        "isolated_vertices": int(((out_deg == 0) & (in_deg == 0)).sum()),
        "send_only_vertices": int(((out_deg > 0) & (in_deg == 0)).sum()),
        "receive_only_vertices": int(((out_deg == 0) & (in_deg > 0)).sum()),
        "max_out_degree": int(out_deg.max()) if V else 0,
        "max_in_degree": int(in_deg.max()) if V else 0,
        "mean_degree": float(graph.num_edges / V) if V else 0.0,
        "density": float(distinct_pairs / (V * (V - 1))) if V > 1 else 0.0,
        "memory_mb": round(graph.memory_bytes() / 2**20, 1),
    }


def degree_distribution(graph: TransactionGraph, direction: str = "out") -> pd.Series:
    """Number of vertices with each degree value (index = degree)."""
    if direction not in ("out", "in"):
        raise ValueError("direction must be 'out' or 'in'")
    deg = graph.out_degrees() if direction == "out" else graph.in_degrees()
    values, counts = np.unique(deg, return_counts=True)
    return pd.Series(counts, index=pd.Index(values, name=f"{direction}_degree"), name="num_vertices")


def top_degree_vertices(graph: TransactionGraph, k: int = 10, direction: str = "out") -> pd.DataFrame:
    """The k vertices with the highest out- or in-degree."""
    deg = graph.out_degrees() if direction == "out" else graph.in_degrees()
    k = min(k, graph.num_vertices)
    idx = np.argsort(-deg, kind="stable")[:k]
    return pd.DataFrame({"vertex": idx, "account_id": graph.vertex_ids[idx], f"{direction}_degree": deg[idx]})
