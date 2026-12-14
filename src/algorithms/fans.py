"""Fan-in and fan-out: many different partners in a short time.

Fan-out: one account pays many different accounts.   A -> B, A -> C, A -> D
Fan-in:  many different accounts pay one account.    A -> D, B -> D, C -> D

Problem: for each account, what is the largest number of DIFFERENT partners
it dealt with inside any time window of a given length?

Idea (sorting + two pointers):
  1. Sort the account's transactions by time.
  2. Move a right pointer over them one by one, adding each partner.
  3. While the window is longer than allowed, move the left pointer forward
     and remove the partners that fall out.
  4. Remember the largest number of different partners seen.

Each transaction enters and leaves the window once, so step 2-3 is linear.
Total time O(V + E log E), dominated by sorting. Extra space O(d) for an
account with d transactions, plus O(V) for the result.
"""
from __future__ import annotations

import numpy as np

from src.graph.transaction_graph import TransactionGraph


def max_partners_in_window(times: list[int], partners: list[int], window: int) -> tuple[int, int, int]:
    """Best window over transactions already sorted by time.

    Returns (number of different partners, index of first, index of last transaction).
    ``times`` and ``window`` are in seconds. A window includes both its ends.
    """
    count: dict[int, int] = {}  # partner -> transactions currently in the window
    best = (0, 0, -1)
    left = 0
    for right, partner in enumerate(partners):
        count[partner] = count.get(partner, 0) + 1
        while times[right] - times[left] > window:
            old = partners[left]
            count[old] -= 1
            if count[old] == 0:
                del count[old]
            left += 1
        if len(count) > best[0]:
            best = (len(count), left, right)
    return best


def _account_transactions(graph: TransactionGraph, v: int, direction: str):
    """(sorted times, partners, edge ids) of account v, ignoring self-transfers."""
    if direction == "out":
        ids, partners = graph.out_edge_ids(v), graph.successors(v)
    elif direction == "in":
        ids, partners = graph.in_edge_ids(v), graph.predecessors(v)
    else:
        raise ValueError("direction must be 'in' or 'out'")
    other = partners != v
    ids, partners = ids[other], partners[other]
    times = graph.edge_data["timestamp"][ids].astype("datetime64[s]").astype(np.int64)
    by_time = np.argsort(times, kind="stable")
    return times[by_time].tolist(), partners[by_time].tolist(), ids[by_time]


def fan_sizes(graph: TransactionGraph, direction: str, window_hours: float) -> np.ndarray:
    """For every account: the most different partners within any window ('in' or 'out')."""
    window = int(window_hours * 3600)
    degree = graph.out_degrees() if direction == "out" else graph.in_degrees()
    sizes = np.zeros(graph.num_vertices, dtype=np.int64)
    for v in np.flatnonzero(degree).tolist():
        times, partners, _ = _account_transactions(graph, v, direction)
        sizes[v] = max_partners_in_window(times, partners, window)[0]
    return sizes


def fan_transactions(graph: TransactionGraph, v: int, direction: str, window_hours: float) -> np.ndarray:
    """Edge ids in account v's best window, to show or draw the fan."""
    times, partners, ids = _account_transactions(graph, v, direction)
    _, first, last = max_partners_in_window(times, partners, int(window_hours * 3600))
    return ids[first : last + 1]
