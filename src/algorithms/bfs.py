"""Breadth-First Search (BFS).

Problem: which accounts can money reach from a chosen account, and in how few
transfers?

Idea: visit the start account, then everything one transfer away, then
everything two transfers away, and so on. A first-in-first-out queue gives
exactly this order, so the first time an account is found is also the
shortest way (fewest transfers) to reach it.

Time O(V + E), extra space O(V): each reachable account enters the queue once
and each of its outgoing transactions is looked at once.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from src.graph.transaction_graph import TransactionGraph


@dataclass
class BFSResult:
    order: list[int]        # accounts in the order they were visited
    level: dict[int, int]   # account -> number of transfers from the start
    parent: dict[int, int]  # account -> account it was reached from (start -> -1)


def bfs(graph: TransactionGraph, start: int, max_hops: int | None = None) -> BFSResult:
    """Explore from ``start``, optionally stopping after ``max_hops`` transfers."""
    level = {start: 0}
    parent = {start: -1}
    order = []
    queue = deque([start])

    while queue:
        u = queue.popleft()
        order.append(u)
        if max_hops is not None and level[u] == max_hops:
            continue  # do not look beyond the hop limit
        for v in graph.successors(u).tolist():
            if v not in level:  # also skips repeated transfers and self-loops
                level[v] = level[u] + 1
                parent[v] = u
                queue.append(v)

    return BFSResult(order, level, parent)


def path_from_parents(parent: dict[int, int], target: int) -> list[int]:
    """Walk the parent links back from ``target`` to the start. Empty if not reached."""
    if target not in parent:
        return []
    path = []
    v = target
    while v != -1:
        path.append(v)
        v = parent[v]
    path.reverse()
    return path


def shortest_path(graph: TransactionGraph, start: int, target: int) -> list[int]:
    """A path with the fewest transfers from start to target, or [] if none exists."""
    return path_from_parents(bfs(graph, start).parent, target)
