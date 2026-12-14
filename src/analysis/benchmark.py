"""Measure time and memory of every algorithm on graphs of growing size.

Run from the project root:

    python -m src.analysis.benchmark

Writes CSV files to results/performance/. How we measure:
  * time.perf_counter, median of 5 rounds, garbage collector paused;
  * rounds are interleaved: every case is timed once, then all of them again,
    so a short slowdown of the computer cannot spoil all repeats of one case;
  * peak extra memory with tracemalloc, in a separate run because it slows code;
  * random graphs use fixed seeds, so every run uses the same graphs.
"""
from __future__ import annotations

import gc
import statistics
import time
import tracemalloc
from pathlib import Path

import numpy as np
import pandas as pd

from src.algorithms.bfs import bfs
from src.algorithms.cycles import find_cycles
from src.algorithms.dfs import dfs
from src.algorithms.fans import fan_sizes
from src.algorithms.heap import top_k
from src.algorithms.scc import strongly_connected_components
from src.graph.transaction_graph import TransactionGraph, load_transaction_graph

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "performance"
REPEATS = 5


def random_graph(num_vertices: int, num_edges: int, seed: int = 0) -> TransactionGraph:
    """Random transactions between random accounts over ten days."""
    rng = np.random.default_rng(seed)
    start = np.datetime64("2022-09-01T00:00:00")
    minutes = rng.integers(0, 10 * 24 * 60, num_edges).astype("timedelta64[m]")
    return TransactionGraph(num_vertices, rng.integers(0, num_vertices, num_edges),
                            rng.integers(0, num_vertices, num_edges), {"timestamp": start + minutes})


def median_seconds(functions: list, rounds: int = REPEATS) -> list[float]:
    """Median running time of each function, measured in interleaved rounds."""
    times = [[] for _ in functions]
    for _ in range(rounds):
        for i, function in enumerate(functions):
            gc.collect()
            gc.disable()
            t0 = time.perf_counter()
            function()
            times[i].append(time.perf_counter() - t0)
            gc.enable()
    return [statistics.median(t) for t in times]


def peak_megabytes(function) -> float:
    gc.collect()
    tracemalloc.start()
    function()
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return peak / 2**20


def graph_algorithms(g: TransactionGraph, start: int) -> dict:
    return {
        "Graph construction": lambda: TransactionGraph(g.num_vertices, g.src, g.dst),
        "BFS": lambda: bfs(g, start),
        "DFS": lambda: dfs(g, start),
        "Kosaraju": lambda: strongly_connected_components(g),
        "Fan-out window": lambda: fan_sizes(g, "out", 96),
    }


def measure(graphs: list[TransactionGraph], with_memory: bool = False) -> pd.DataFrame:
    """One row per graph and algorithm.

    ``work`` is the accounts plus transactions the algorithm has to read. BFS
    and DFS (started at the account with most transfers) only read the part
    of the network they reach; the others read everything.
    """
    rows, functions = [], []
    for g in graphs:
        start = int(np.argmax(g.out_degrees()))
        reached = bfs(g, start).order
        reached_work = len(reached) + int(g.out_degrees()[reached].sum())
        for name, run in graph_algorithms(g, start).items():
            rows.append({"algorithm": name, "V": g.num_vertices, "E": g.num_edges,
                         "work": reached_work if name in ("BFS", "DFS") else g.num_vertices + g.num_edges})
            functions.append(run)
    table = pd.DataFrame(rows)
    table["seconds"] = median_seconds(functions)
    if with_memory:
        table["peak_mb"] = [peak_megabytes(f) for f in functions]
    return table


def save(table: pd.DataFrame, name: str) -> None:
    table.to_csv(OUT / name, index=False)
    print(f"\n{name}\n{table.to_string()}", flush=True)


def measure_cycle_search(g: TransactionGraph, name: str, limits: range) -> pd.DataFrame:
    table = pd.DataFrame({"graph": name, "V": g.num_vertices, "E": g.num_edges, "k": limits,
                          "cycles": [len(find_cycles(g, k)) for k in limits]})
    table["seconds"] = median_seconds([lambda k=k: find_cycles(g, k) for k in limits])
    return table


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    # 1. V and E grow together (E = 5V).
    save(measure([random_graph(v, 5 * v) for v in (1_000, 2_000, 4_000, 8_000, 16_000, 32_000, 64_000, 128_000)],
                 with_memory=True), "scaling_random.csv")

    # 2. Only E grows, then only V grows.
    more_e = measure([random_graph(20_000, e) for e in (100_000, 200_000, 300_000, 400_000, 500_000)])
    more_v = measure([random_graph(v, 300_000) for v in (20_000, 40_000, 60_000, 80_000, 100_000)])
    save(pd.concat([more_e.assign(varied="E"), more_v.assign(varied="V")]), "vary_v_or_e.csv")

    # 3. Top-k: our heap against sorting everything.
    rng = np.random.default_rng(0)
    cases, functions = [], []
    for n in (10_000, 100_000, 1_000_000):
        values = rng.random(n).tolist()
        for k in (10, 100, 1_000, 10_000):
            cases.append({"n": n, "k": k})
            functions.append(lambda values=values, k=k: top_k(values, k))
            functions.append(lambda values=values, k=k: sorted(values, reverse=True)[:k])
    seconds = median_seconds(functions)
    save(pd.DataFrame(cases).assign(heap_seconds=seconds[0::2], sort_seconds=seconds[1::2]), "heap_vs_sort.csv")

    # 4. Cycle search against the length limit k: random graph, then the real network.
    full = load_transaction_graph(ROOT / "data" / "processed", ("timestamp",))
    save(pd.concat([measure_cycle_search(random_graph(1_000, 3_000), "random", range(2, 13)),
                    measure_cycle_search(full, "real", range(2, 13))]), "cycle_length.csv")

    # 5. Real data: the first n transactions in file order, then everything.
    position = np.arange(full.num_edges)
    save(measure([full.edge_subgraph(position < n) for n in (50_000, 100_000, 250_000, 500_000, 1_000_000, 2_500_000)]
                 + [full]), "scaling_real.csv")


if __name__ == "__main__":
    main()
