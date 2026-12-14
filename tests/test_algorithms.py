"""Phase 2 algorithms: hand-worked cases plus checks against NetworkX or brute force."""
from itertools import combinations, product

import networkx as nx
import numpy as np
import pytest

from src.algorithms.bfs import bfs, shortest_path
from src.algorithms.cycles import find_cycles, time_ordered_transactions
from src.algorithms.dfs import cycle_from_back_edge, dfs
from src.algorithms.fans import fan_sizes, fan_transactions, max_partners_in_window
from src.algorithms.heap import top_k
from src.algorithms.scc import component_sizes, strongly_connected_components
from src.graph.transaction_graph import TransactionGraph


def G(edges, n=None):
    return TransactionGraph.from_edge_list(edges, n)


def timed(edges):
    """Edges given as (from, to, hour)."""
    t0 = np.datetime64("2022-09-01T00:00:00")
    return G([(u, v, {"timestamp": t0 + np.timedelta64(h, "h")}) for u, v, h in edges])


def random_pair(seed, n=25, m=45):
    rng = np.random.default_rng(seed)
    edges = list(zip(rng.integers(0, n, m).tolist(), rng.integers(0, n, m).tolist()))
    ref = nx.DiGraph()
    ref.add_nodes_from(range(n))
    ref.add_edges_from(edges)
    return G(edges, n), ref


SEEDS = range(8)


# ------------------------------------------------------------------ BFS
def test_bfs_levels_and_path():
    g = G([(0, 1), (0, 1), (0, 2), (1, 3), (2, 3), (3, 4), (5, 0)])
    r = bfs(g, 0)
    assert r.order == [0, 1, 2, 3, 4]
    assert r.level == {0: 0, 1: 1, 2: 1, 3: 2, 4: 3}
    assert shortest_path(g, 0, 4) == [0, 1, 3, 4]
    assert shortest_path(g, 0, 5) == []      # direction matters
    assert shortest_path(g, 0, 0) == [0]


def test_bfs_hop_limit():
    g = G([(0, 1), (1, 2), (2, 3)])
    assert bfs(g, 0, max_hops=2).order == [0, 1, 2]
    assert bfs(g, 0, max_hops=0).order == [0]


def test_bfs_single_account_and_invalid_start():
    assert bfs(G([], 1), 0).order == [0]
    with pytest.raises(IndexError):
        bfs(G([], 0), 0)


@pytest.mark.parametrize("seed", SEEDS)
def test_bfs_matches_networkx(seed):
    g, ref = random_pair(seed)
    for s in range(g.num_vertices):
        assert bfs(g, s).level == dict(nx.single_source_shortest_path_length(ref, s))


# ------------------------------------------------------------------ DFS
def test_dfs_order_and_back_edge():
    g = G([(0, 1), (1, 2), (2, 0), (2, 0), (0, 3), (3, 3)])
    r = dfs(g, 0)
    assert r.order == [0, 1, 2, 3]
    assert r.finish_order == [2, 1, 3, 0]
    assert r.back_edges == [(2, 0)]          # repeated transfer once, self-transfer ignored
    assert cycle_from_back_edge(r, (2, 0)) == [0, 1, 2]


def test_dfs_no_false_cycle_on_diamond():
    assert dfs(G([(0, 1), (0, 2), (1, 3), (2, 3)]), 0).back_edges == []


def test_dfs_chain_longer_than_recursion_limit():
    n = 5000
    assert len(dfs(G([(i, i + 1) for i in range(n)]), 0).order) == n + 1


@pytest.mark.parametrize("seed", SEEDS)
def test_dfs_reachability_and_cycles_match_networkx(seed):
    g, ref = random_pair(seed)
    ref.remove_edges_from(list(nx.selfloop_edges(ref)))
    for s in range(g.num_vertices):
        r = dfs(g, s)
        reachable = nx.descendants(ref, s) | {s}
        assert set(r.order) == set(r.finish_order) == reachable
        assert bool(r.back_edges) == (not nx.is_directed_acyclic_graph(ref.subgraph(reachable)))
        for e in r.back_edges:
            c = cycle_from_back_edge(r, e)
            assert all(ref.has_edge(a, b) for a, b in zip(c, c[1:] + c[:1]))


# ------------------------------------------------------------------ Kosaraju
def test_scc_known():
    c = strongly_connected_components(G([(0, 1), (1, 2), (2, 0), (2, 3), (3, 4), (4, 3), (5, 5)], 7))
    assert c[0] == c[1] == c[2] and c[3] == c[4] and c[2] != c[3]
    assert sorted(component_sizes(c).tolist()) == [1, 1, 2, 3]
    assert len(strongly_connected_components(G([], 0))) == 0


@pytest.mark.parametrize("seed", SEEDS)
def test_scc_matches_networkx(seed):
    g, ref = random_pair(seed)
    c = strongly_connected_components(g)
    ours = {frozenset(np.flatnonzero(c == k).tolist()) for k in set(c.tolist())}
    assert ours == {frozenset(s) for s in nx.strongly_connected_components(ref)}


# ------------------------------------------------------------------ cycles
def test_cycles_known():
    g = G([(0, 1), (1, 2), (2, 0), (0, 1), (1, 0), (3, 3), (2, 3)])
    assert sorted(find_cycles(g, 3)) == [[0, 1], [0, 1, 2]]
    assert find_cycles(g, 2) == [[0, 1]]
    assert find_cycles(G([(0, 1), (1, 2)]), 5) == []
    assert find_cycles(G([], 0), 5) == []


def test_cycle_of_exactly_the_limit_is_found():
    g = G([(i, (i + 1) % 6) for i in range(6)])
    assert find_cycles(g, 5) == []
    assert find_cycles(g, 6) == [[0, 1, 2, 3, 4, 5]]


@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("k", [2, 3, 5, 8])
def test_cycles_match_networkx(seed, k):
    g, ref = random_pair(seed, n=12, m=32)

    def normal(c):
        i = c.index(min(c))
        return tuple(c[i:] + c[:i])

    ours = [tuple(c) for c in find_cycles(g, k)]
    expected = {normal(c) for c in nx.simple_cycles(ref, length_bound=k) if len(c) > 1}
    assert len(ours) == len(set(ours)) and set(ours) == expected


def test_time_order():
    assert time_ordered_transactions(timed([(0, 1, 1), (1, 2, 2), (2, 0, 3)]), [0, 1, 2]) == [0, 1, 2]
    # Works from any starting point: 1 -> 2 -> 0 -> 1.
    assert time_ordered_transactions(timed([(0, 1, 9), (1, 2, 2), (2, 0, 3)]), [0, 1, 2]) == [1, 2, 0]
    # Reversed times, and equal times, are not a valid order.
    assert time_ordered_transactions(timed([(0, 1, 3), (1, 2, 2), (2, 0, 1)]), [0, 1, 2]) is None
    assert time_ordered_transactions(timed([(0, 1, 1), (1, 0, 1)]), [0, 1]) is None


def test_time_limit_includes_boundary():
    g = timed([(0, 1, 0), (1, 0, 96)])
    assert time_ordered_transactions(g, [0, 1], 96) == [0, 1]
    assert time_ordered_transactions(g, [0, 1], 95) is None


@pytest.mark.parametrize("seed", range(30))
def test_time_order_matches_brute_force(seed):
    rng = np.random.default_rng(seed)
    edges = [(i, (i + 1) % 3, int(h)) for i in range(3) for h in rng.integers(0, 12, 3)]
    g = timed(edges)
    durations = []
    for r in range(3):
        steps = [[h for u, _, h in edges if u == (r + i) % 3] for i in range(3)]
        durations += [c - a for a, b, c in product(*steps) if a < b < c]
    trip = time_ordered_transactions(g, [0, 1, 2])
    if not durations:
        assert trip is None
    else:
        hours = [edges[e][2] for e in trip]
        assert hours == sorted(set(hours)) and hours[-1] - hours[0] == min(durations)


# ------------------------------------------------------------------ fans
def test_fan_in_and_out():
    g = timed([(0, 1, 0), (0, 2, 1), (0, 2, 2), (0, 3, 3), (0, 0, 3), (0, 4, 50), (2, 1, 5)])
    assert fan_sizes(g, "out", 24).tolist() == [3, 0, 1, 0, 0]   # repeats and self-transfer not counted
    assert fan_sizes(g, "out", 50).tolist()[0] == 4               # boundary included
    assert fan_sizes(g, "in", 24).tolist() == [0, 2, 1, 1, 1]
    assert fan_transactions(g, 0, "out", 24).tolist() == [0, 1, 2, 3]
    with pytest.raises(ValueError):
        fan_sizes(g, "sideways", 24)


@pytest.mark.parametrize("seed", range(20))
def test_window_matches_brute_force(seed):
    rng = np.random.default_rng(seed)
    times = sorted(rng.integers(0, 60, 30).tolist())
    partners = rng.integers(0, 8, 30).tolist()
    brute = max(len(set(partners[i:j + 1])) for i, j in combinations(range(30), 2) if times[j] - times[i] <= 10)
    size, a, b = max_partners_in_window(times, partners, 10)
    assert size == max(brute, 1) == len(set(partners[a:b + 1])) and times[b] - times[a] <= 10


# ------------------------------------------------------------------ heap
@pytest.mark.parametrize("k", [0, 1, 5, 100, 500])
def test_top_k_matches_sorting(k):
    values = np.random.default_rng(1).integers(0, 50, 200).tolist()  # many ties
    assert top_k(values, k) == sorted(values, reverse=True)[:k]


# ------------------------------------------------------------------ ranking
def test_account_score_and_reason():
    from src.analysis.account_ranking import account_indicators, rank_accounts, time_ordered_cycles
    edges = [(0, 1, 1), (1, 2, 2), (2, 0, 3)] + [(3, 4 + i, i) for i in range(10)] + [(1, 0, 30)]
    g = timed(edges)
    g.edge_data["amount_usd"] = np.full(g.num_edges, 10.0)
    ordered = time_ordered_cycles(g, find_cycles(g, 12), 96)
    table = account_indicators(g, ordered, fan_sizes(g, "in", 96), fan_sizes(g, "out", 96))
    assert table.cycles.tolist()[:4] == [1, 1, 1, 0]    # the 0 <-> 1 pair is not counted
    assert table.score.tolist() == [1, 1, 1, 1] + [0] * 10
    top = rank_accounts(table, 2)
    assert top.account_id.tolist()[0] == 3              # ties: most USD moved first
    assert top.reason[0] == "paid 10 accounts within 96 h"
