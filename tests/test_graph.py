"""Correctness tests for TransactionGraph, including a NetworkX cross-check."""
from collections import Counter

import networkx as nx
import numpy as np
import pytest

from src.graph.stats import degree_distribution, graph_summary, top_degree_vertices
from src.graph.transaction_graph import TransactionGraph, counting_sort_by_key, load_transaction_graph
from tests.conftest import PROCESSED


@pytest.fixture
def small():
    """0->1 three times (parallel), 1->2, 2->0 (a cycle), 2->2 (self-loop), 3 isolated."""
    edges = [
        (0, 1, {"amount_usd": 100.0, "timestamp": np.datetime64("2022-09-01T00:00")}),
        (0, 1, {"amount_usd": 250.0, "timestamp": np.datetime64("2022-09-01T00:05")}),
        (0, 1, {"amount_usd": 250.0, "timestamp": np.datetime64("2022-09-01T00:10")}),
        (1, 2, {"amount_usd": 90.0, "timestamp": np.datetime64("2022-09-01T01:00")}),
        (2, 0, {"amount_usd": 80.0, "timestamp": np.datetime64("2022-09-01T02:00")}),
        (2, 2, {"amount_usd": 50.0, "timestamp": np.datetime64("2022-09-02T00:00")}),
    ]
    return TransactionGraph.from_edge_list(edges, num_vertices=4)


# ---------------------------------------------------------------- counting sort
def test_counting_sort_matches_stable_sort():
    rng = np.random.default_rng(0)
    keys = rng.integers(0, 50, size=2000)
    offsets, order = counting_sort_by_key(keys, 50)
    assert np.array_equal(order, np.argsort(keys, kind="stable"))
    assert np.array_equal(np.diff(offsets), np.bincount(keys, minlength=50))


def test_counting_sort_empty():
    offsets, order = counting_sort_by_key([], 3)
    assert offsets.tolist() == [0, 0, 0, 0] and order.tolist() == []


# ---------------------------------------------------------------- edge cases
def test_empty_graph():
    g = TransactionGraph(0, [], [])
    assert (g.num_vertices, g.num_edges) == (0, 0)
    assert graph_summary(g)["num_edges"] == 0


def test_single_account_no_edges():
    g = TransactionGraph(1, [], [])
    assert g.out_degree(0) == 0 and g.in_degree(0) == 0
    assert g.successors(0).tolist() == []


def test_single_account_self_loop():
    g = TransactionGraph.from_edge_list([(0, 0)])
    assert g.successors(0).tolist() == [0] and g.predecessors(0).tolist() == [0]
    assert graph_summary(g)["self_loops"] == 1


def test_invalid_input():
    with pytest.raises(ValueError):
        TransactionGraph(2, [0, 5], [1, 1])  # endpoint out of range
    with pytest.raises(ValueError):
        TransactionGraph(2, [0], [1, 0])  # length mismatch
    with pytest.raises(ValueError):
        TransactionGraph(2, [0], [1], {"amount_usd": [1.0, 2.0]})
    with pytest.raises(IndexError):
        TransactionGraph(2, [0], [1]).successors(7)


# ---------------------------------------------------------------- adjacency
def test_parallel_edges_kept(small):
    assert small.num_edges == 6
    assert small.successors(0).tolist() == [1, 1, 1]
    assert small.edges_between(0, 1).tolist() == [0, 1, 2]
    assert small.unique_successors(0).tolist() == [1]


def test_degrees(small):
    assert small.out_degrees().tolist() == [3, 1, 2, 0]
    assert small.in_degrees().tolist() == [1, 3, 2, 0]
    assert small.out_degrees().sum() == small.in_degrees().sum() == small.num_edges


def test_predecessors(small):
    assert small.predecessors(1).tolist() == [0, 0, 0]
    assert sorted(small.predecessors(2).tolist()) == [1, 2]
    assert small.predecessors(3).tolist() == []


def test_every_edge_once_in_each_list(small):
    assert sorted(small.out_edges.tolist()) == list(range(small.num_edges))
    assert sorted(small.in_edges.tolist()) == list(range(small.num_edges))
    for v in range(small.num_vertices):
        for e in small.out_edge_ids(v):
            assert small.src[e] == v
        for e in small.in_edge_ids(v):
            assert small.dst[e] == v


def test_edge_attributes(small):
    e = small.edge(4)
    assert (e["src"], e["dst"], e["amount_usd"]) == (2, 0, 80.0)
    assert small.edge_frame([0, 1])["amount_usd"].tolist() == [100.0, 250.0]
    assert not small.has_edge(1, 0)


# ---------------------------------------------------------------- derived graphs
def test_induced_subgraph(small):
    sub = small.subgraph([0, 1])
    assert sub.num_vertices == 2 and sub.num_edges == 3  # only the 0->1 edges
    assert sub.vertex_ids.tolist() == [0, 1]
    assert sub.edge_data["amount_usd"].tolist() == [100.0, 250.0, 250.0]


def test_subgraph_relabels(small):
    sub = small.subgraph([1, 2])
    assert sub.vertex_ids.tolist() == [1, 2]
    pairs = sorted(zip(sub.vertex_ids[sub.src], sub.vertex_ids[sub.dst]))
    assert pairs == [(1, 2), (2, 2)]


def test_time_window(small):
    w = small.time_window("2022-09-01T00:00", "2022-09-01T01:30")
    assert w.num_edges == 4  # three 0->1 and 1->2
    assert w.vertex_ids.tolist() == [0, 1, 2]


def test_aggregate_pairs_keeps_original(small):
    agg = small.aggregate_pairs()
    row = agg[(agg.src == 0) & (agg.dst == 1)].iloc[0]
    assert row.n_transactions == 3 and row.total_amount_usd == 600.0
    assert len(agg) == 4
    assert small.num_edges == 6  # multigraph untouched


def test_summary_and_degree_stats(small):
    s = graph_summary(small)
    assert s["distinct_directed_pairs"] == 4
    assert s["parallel_edges"] == 2
    assert s["isolated_vertices"] == 1
    assert degree_distribution(small, "out").to_dict() == {0: 1, 1: 1, 2: 1, 3: 1}
    assert top_degree_vertices(small, k=1)["vertex"].tolist() == [0]


# ---------------------------------------------------------------- NetworkX cross-check
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_matches_networkx_multidigraph(seed):
    rng = np.random.default_rng(seed)
    n, m = 60, 400
    src, dst = rng.integers(0, n, m), rng.integers(0, n, m)
    g = TransactionGraph(n, src, dst)
    ref = nx.MultiDiGraph()
    ref.add_nodes_from(range(n))
    ref.add_edges_from(zip(src.tolist(), dst.tolist()))
    for v in range(n):
        assert g.out_degree(v) == ref.out_degree(v)
        assert g.in_degree(v) == ref.in_degree(v)
        assert Counter(g.successors(v).tolist()) == Counter(t for _, t in ref.out_edges(v))
        assert Counter(g.predecessors(v).tolist()) == Counter(s for s, _ in ref.in_edges(v))


# ---------------------------------------------------------------- full dataset
@pytest.mark.skipif(not (PROCESSED / "transactions.parquet").exists(), reason="processed data not built")
def test_full_graph_matches_raw_counts():
    g = load_transaction_graph(PROCESSED, attributes=("tx_id",))
    assert g.num_vertices == 515_088
    assert g.num_edges == 5_078_345
    assert g.out_degrees().sum() == g.in_degrees().sum() == g.num_edges
    assert np.array_equal(g.edge_data["tx_id"], np.arange(g.num_edges))
