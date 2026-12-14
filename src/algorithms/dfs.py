"""Depth-First Search (DFS).

Problem: where does a chain of transfers lead, and does it ever come back to
an account already on the chain?

Idea: follow one transfer after another as deep as possible, and step back
only when there is nowhere new to go. Each account has a state:

    not seen     -> not visited yet
    ACTIVE       -> on the chain currently being followed
    FINISHED     -> everything reachable from it has been explored

A transfer that points to an ACTIVE account is a *back edge*: it closes a
directed cycle. DFS finds a back edge if and only if the explored part of the
graph contains a cycle.

An explicit stack replaces recursion, because chains here can be far longer
than Python's recursion limit (about 1,000 calls).

Time O(V + E), extra space O(V + E) in the worst case (the stack keeps the
neighbour list of every account on the current chain).
"""
from __future__ import annotations

from dataclasses import dataclass

from src.graph.transaction_graph import TransactionGraph

ACTIVE, FINISHED = 1, 2


@dataclass
class DFSResult:
    order: list[int]                   # accounts in the order they were first visited
    finish_order: list[int]            # accounts in the order they were finished
    parent: dict[int, int]             # account -> previous account on the chain (start -> -1)
    depth: dict[int, int]              # account -> depth in the DFS tree
    back_edges: list[tuple[int, int]]  # distinct (u, v) pairs that close a cycle


def dfs(graph: TransactionGraph, start: int) -> DFSResult:
    """Explore everything reachable from ``start`` depth-first.

    Self-transfers are ignored: they do not move money to another account.
    """
    state = {start: ACTIVE}
    parent = {start: -1}
    depth = {start: 0}
    order = [start]
    finish_order = []
    back_edges = {}  # used as an ordered set: repeated transfers give one entry
    # Each stack entry: (account, iterator over the accounts it paid).
    stack = [(start, iter(graph.successors(start).tolist()))]

    while stack:
        u, neighbours = stack[-1]
        for v in neighbours:
            if v == u:
                continue
            if v not in state:          # new account: go deeper
                state[v] = ACTIVE
                parent[v] = u
                depth[v] = depth[u] + 1
                order.append(v)
                stack.append((v, iter(graph.successors(v).tolist())))
                break
            if state[v] == ACTIVE:      # back to the current chain: a cycle
                back_edges[(u, v)] = None
        else:                           # no neighbours left: step back
            state[u] = FINISHED
            finish_order.append(u)
            stack.pop()

    return DFSResult(order, finish_order, parent, depth, list(back_edges))


def cycle_from_back_edge(result: DFSResult, back_edge: tuple[int, int]) -> list[int]:
    """Accounts of the cycle closed by back edge (u, v): v -> ... -> u (-> v)."""
    u, v = back_edge
    cycle = [u]
    while cycle[-1] != v:
        cycle.append(result.parent[cycle[-1]])
    cycle.reverse()
    return cycle
