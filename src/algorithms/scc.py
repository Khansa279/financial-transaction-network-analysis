"""Strongly connected components with Kosaraju's algorithm.

Problem: which groups of accounts can all send money to each other, directly
or through others?

Why it matters: every account on a cycle can reach every other account on it,
so a cycle always lies inside ONE component. An account that is alone in its
component cannot be on any cycle and can be skipped in the cycle search.

Idea: two rounds of DFS.
  1. DFS on the graph; write down accounts in the order they finish.
  2. Take accounts in reverse finishing order and DFS along REVERSED edges.
     Everything reached in one go is one component.

Time O(V + E) (two DFS passes), extra space O(V). The reversed graph costs
nothing extra because the graph already stores incoming edges.
"""
from __future__ import annotations

import numpy as np

from src.graph.transaction_graph import TransactionGraph


def strongly_connected_components(graph: TransactionGraph) -> np.ndarray:
    """Return an array: component[v] = number of the component of account v."""
    n = graph.num_vertices

    # Round 1: finishing order. next_pos[v] = next position of v's outgoing list to read.
    offsets = graph.out_offsets.tolist()
    targets = graph.out_targets
    next_pos = offsets[:n]
    seen = bytearray(n)
    finish_order = []
    for root in range(n):
        if seen[root]:
            continue
        seen[root] = 1
        stack = [root]
        while stack:
            u = stack[-1]
            if next_pos[u] < offsets[u + 1]:
                v = int(targets[next_pos[u]])
                next_pos[u] += 1
                if not seen[v]:
                    seen[v] = 1
                    stack.append(v)
            else:
                finish_order.append(u)
                stack.pop()

    # Round 2: collect components on the reversed graph.
    component = [-1] * n
    current = 0
    for root in reversed(finish_order):
        if component[root] != -1:
            continue
        component[root] = current
        stack = [root]
        while stack:
            u = stack.pop()
            for v in graph.predecessors(u).tolist():
                if component[v] == -1:
                    component[v] = current
                    stack.append(v)
        current += 1
    return np.asarray(component, dtype=np.int64)


def component_sizes(component: np.ndarray) -> np.ndarray:
    """sizes[c] = number of accounts in component c."""
    return np.bincount(component) if len(component) else np.zeros(0, dtype=np.int64)
