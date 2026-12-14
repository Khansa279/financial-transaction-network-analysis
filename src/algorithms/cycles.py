"""Finding circular transfers: A -> B -> C -> A.

Two separate questions are answered, in this order:

1. ``find_cycles``: which loops of at most k accounts exist?
   (backtracking search, run only inside strongly connected components)
2. ``time_ordered_transactions``: could money really have gone round the loop,
   i.e. can one transaction per step be chosen so that each happens after the
   previous one, all within a time limit? (greedy choice)

A loop in the graph is a pattern worth reviewing, not proof of laundering.
"""
from __future__ import annotations

from bisect import bisect_right
from collections import deque

import numpy as np

from src.graph.transaction_graph import TransactionGraph

from .scc import component_sizes, strongly_connected_components


def _neighbours_inside_components(graph: TransactionGraph) -> dict[int, list[int]]:
    """Distinct receivers of each account, keeping only transfers inside one component."""
    component = strongly_connected_components(graph)
    sizes = component_sizes(component)
    adjacency = {}
    for v in np.flatnonzero(sizes[component] > 1).tolist() if len(component) else []:
        adjacency[v] = [w for w in graph.unique_successors(v).tolist()
                        if w != v and component[w] == component[v]]
    return adjacency


def _distance_to(start: int, reverse: dict[int, list[int]], limit: int) -> dict[int, int]:
    """BFS on reversed edges: fewest transfers from each account back to ``start``.

    Only accounts numbered >= start are used (see ``find_cycles``).
    """
    distance = {start: 0}
    queue = deque([start])
    while queue:
        u = queue.popleft()
        if distance[u] == limit:
            continue
        for w in reverse.get(u, []):
            if w > start and w not in distance:
                distance[w] = distance[u] + 1
                queue.append(w)
    return distance


def find_cycles(graph: TransactionGraph, max_length: int) -> list[list[int]]:
    """All simple cycles with 2 .. max_length accounts, each reported once.

    * Each cycle is reported from its smallest account number, so the same
      loop is never listed again from another starting point.
    * The path is extended one account at a time and undone when it cannot
      work (backtracking). It is abandoned as soon as the account reached is
      too far from the start to close the loop within ``max_length``.

    Worst-case time grows exponentially with max_length, O(V * d^max_length)
    for d distinct receivers per account: there can be that many cycles.
    Extra space O(V + E) plus the output.
    """
    adjacency = _neighbours_inside_components(graph)
    reverse: dict[int, list[int]] = {}
    for u, receivers in adjacency.items():
        for v in receivers:
            reverse.setdefault(v, []).append(u)

    cycles = []
    for start in adjacency:
        distance = _distance_to(start, reverse, max_length - 1)
        path = [start]
        on_path = {start}

        def extend(u: int) -> None:
            for v in adjacency[u]:
                if v == start:
                    cycles.append(path.copy())
                elif v not in on_path and v in distance and len(path) + distance[v] <= max_length:
                    path.append(v)
                    on_path.add(v)
                    extend(v)
                    path.pop()          # backtrack
                    on_path.remove(v)

        extend(start)  # recursion depth is at most max_length
    return cycles


def time_ordered_transactions(
    graph: TransactionGraph, cycle: list[int], max_hours: float | None = None
) -> list[int] | None:
    """Edge ids of one time-ordered trip round the cycle, or None if there is none.

    For every possible starting point and first transaction, always take the
    EARLIEST later transaction for the next step. This greedy choice is safe:
    arriving earlier never removes a later option. The trip with the shortest
    total duration is returned.

    Time O(k^2 * m * log m) for a cycle of k accounts with at most m
    transactions per step: k * m possible first transactions, and k binary
    searches for each. Finding the transactions also reads each sender's list.
    """
    times = graph.edge_data["timestamp"]
    k = len(cycle)
    steps = []  # for each step: (sorted times, matching edge ids)
    for i in range(k):
        ids = graph.edges_between(cycle[i], cycle[(i + 1) % k])
        if len(ids) == 0:
            raise ValueError("the given accounts do not form a cycle")
        t = times[ids].astype("datetime64[s]").astype(np.int64)  # seconds
        by_time = np.argsort(t, kind="stable")
        steps.append((t[by_time].tolist(), ids[by_time].tolist()))

    limit = None if max_hours is None else max_hours * 3600
    best, best_duration = None, None
    for first in range(k):
        for j, t0 in enumerate(steps[first][0]):
            trip, now = [steps[first][1][j]], t0
            for s in range(1, k):
                step_times, step_ids = steps[(first + s) % k]
                pos = bisect_right(step_times, now)  # first transaction strictly later
                if pos == len(step_times):
                    break
                now = step_times[pos]
                trip.append(step_ids[pos])
            if len(trip) < k or (limit is not None and now - t0 > limit):
                continue
            if best is None or now - t0 < best_duration:
                best, best_duration = trip, now - t0
    return best
