"""Algorithm Lab: choose an implemented algorithm, give it an input, run it, and compare algorithms."""
import time

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app import theme
from app.charts import cycle_k_charts, heap_chart, scaling_chart
from app.common import (account_card, load_graph, load_json, load_table, local_id, pick_account,
                        show_transactions, window_graph)
from app.lab_catalog import ALGORITHMS
from src.algorithms.bfs import bfs, path_from_parents
from src.algorithms.cycles import find_cycles
from src.algorithms.dfs import cycle_from_back_edge, dfs
from src.algorithms.fans import fan_transactions
from src.algorithms.heap import top_k
from src.algorithms.scc import component_sizes, strongly_connected_components
from src.analysis.account_ranking import rank_accounts, time_ordered_cycles
from src.analysis.benchmark import median_seconds, peak_megabytes
from src.visualization.interactive import graph_of_edges, network_figure


def timed(function, *args):
    start = time.perf_counter()
    result = function(*args)
    return result, time.perf_counter() - start


def scope_input(key: str):
    """Full network or a window of days. Returns (graph, description)."""
    days = list(load_json("dataset_summary.json")["dataset"]["transactions_per_day"])
    choice = st.radio("Graph scope", ["Full network", "Time window"], horizontal=True, key=f"{key}_scope")
    if choice == "Full network":
        return load_graph(), "full network"
    first, last = st.select_slider("Days included", options=days, value=(days[0], days[2]), key=f"{key}_days",
                                   format_func=lambda d: pd.Timestamp(d).strftime("%d %b"))
    return window_graph(first, last), f"{pd.Timestamp(first):%d %b} – {pd.Timestamp(last):%d %b}"


def start_in(graph, account: int, scope: str) -> int:
    s = local_id(graph, account)
    if s is None:
        st.warning(f"Account {account} has no transactions in {scope}.")
        st.stop()
    return s


def compact(n: int) -> str:
    for size, unit in ((1e6, "M"), (1e3, "k")):
        if n >= size:
            return f"{n / size:.3g}{unit}"
    return str(n)


def size_text(graph) -> str:
    return f"{compact(graph.num_vertices)} V · {compact(graph.num_edges)} E"


def metrics(items: dict[str, str]) -> None:
    for col, (label, value) in zip(st.columns(len(items)), items.items()):
        col.metric(label, value)


# ======================================================================== single algorithms
def run_bfs(key):
    account = pick_account(key, "Start account")
    left, right = st.columns(2)
    hops = left.slider("Hop limit (0 = none)", 0, 10, 3, key=f"{key}_hops")
    target = right.text_input("Target account ID (optional)", key=f"{key}_target").strip()
    graph, scope = scope_input(key)
    params = (account, hops, target, scope)
    if not st.button("Run BFS", type="primary", key=f"{key}_run"):
        return params, None
    s = start_in(graph, account, scope)
    result, seconds = timed(bfs, graph, s, hops or None)
    path = []
    if target.isdigit() and (t := local_id(graph, int(target))) is not None:
        path = path_from_parents(result.parent, t)
    return params, {"graph": graph, "scope": scope, "result": result, "seconds": seconds, "account": account,
                    "target": target, "path": path}


def show_bfs(out, key):
    graph, result = out["graph"], out["result"]
    ids = graph.vertex_ids
    metrics({"Measured time": theme.duration(out["seconds"]), "Accounts reached": f"{len(result.order):,}",
             "Furthest level": f"{max(result.level.values())} transfers", "Input": size_text(graph)})
    left, right = st.columns([3, 2])
    with left:
        limit = st.slider("Accounts to draw (in visiting order)", 10, 120, 60, key=f"{key}_draw")
        shown = result.order[:limit]
        if len(shown) > 1:
            tree = np.concatenate([graph.edges_between(result.parent[v], v) for v in shown[1:]])
            theme.chart(network_figure(graph_of_edges(graph, tree), highlight=[out["account"]],
                                       level={int(ids[v]): result.level[v] for v in shown}, height=600),
                        key=f"{key}_fig")
            theme.graph_legend("selected", "account", "labelled", "level")
        else:
            st.info("This account has not paid any other account in this scope.")
    with right:
        levels = pd.Series(result.level).value_counts().sort_index()
        fig = go.Figure(go.Bar(x=levels.index, y=levels.values, marker_color=theme.SERIES[0],
                               hovertemplate="level %{x}: %{y:,} accounts<extra></extra>"))
        fig.update_layout(title="Accounts first reached at each level", height=260)
        fig.update_xaxes(title_text="transfers from the start", dtick=1)
        fig.update_yaxes(title_text="accounts (log scale)", type="log", dtick=1)
        theme.chart(fig, key=f"{key}_levels")
        st.dataframe(pd.DataFrame([{"order": i + 1, "account": int(ids[v]), "level": result.level[v],
                                    "reached from": "start" if result.parent[v] == -1 else int(ids[result.parent[v]])}
                                   for i, v in enumerate(result.order[:500])]),
                     hide_index=True, width="stretch", height=300)
    if out["target"]:
        theme.section("Shortest path to the target", "fewest transfers, following payment direction")
        if not out["path"]:
            st.warning(f"Account {out['target']} cannot be reached within the hop limit in {out['scope']}.")
        else:
            path = out["path"]
            st.markdown(" → ".join(f"`{ids[v]}`" for v in path) + f"  ·  **{len(path) - 1} transfers**")
            edges = np.concatenate([graph.edges_between(a, b) for a, b in zip(path, path[1:])])
            theme.chart(network_figure(graph_of_edges(graph, edges), highlight=[int(ids[path[0]]), int(ids[path[-1]])],
                                       line=[int(ids[v]) for v in path], height=260), key=f"{key}_path")
            show_transactions(graph, edges)


def run_dfs(key):
    account = pick_account(key, "Start account")
    graph, scope = scope_input(key)
    params = (account, scope)
    if not st.button("Run DFS", type="primary", key=f"{key}_run"):
        return params, None
    s = start_in(graph, account, scope)
    result, seconds = timed(dfs, graph, s)
    return params, {"graph": graph, "result": result, "seconds": seconds, "account": account}


def show_dfs(out, key):
    graph, result = out["graph"], out["result"]
    ids = graph.vertex_ids
    metrics({"Measured time": theme.duration(out["seconds"]), "Accounts visited": f"{len(result.order):,}",
             "Deepest chain": f"{max(result.depth.values()):,} transfers",
             "Back edges": f"{len(result.back_edges):,}", "Input": size_text(graph)})
    left, right = st.columns([3, 2])
    with left:
        limit = st.slider("Accounts to draw (in visiting order)", 10, 120, 40, key=f"{key}_draw")
        shown = result.order[:limit]
        if len(shown) > 1:
            tree = np.concatenate([graph.edges_between(result.parent[v], v) for v in shown[1:]])
            theme.chart(network_figure(graph_of_edges(graph, tree), highlight=[out["account"]], height=600),
                        key=f"{key}_fig")
            theme.graph_legend("selected", "account", "labelled")
            theme.note("DFS tree: the transfer through which each drawn account was first reached.")
        else:
            st.info("This account has not paid any other account in this scope.")
    with right:
        theme.section("Cycles closed by back edges", "first 200, shortest first")
        if result.back_edges:
            rows = sorted(((e, cycle_from_back_edge(result, e)) for e in result.back_edges[:200]), key=lambda r: len(r[1]))
            st.dataframe(pd.DataFrame([{"accounts": len(c), "back edge": f"{ids[u]} → {ids[v]}",
                                        "cycle": " → ".join(str(ids[a]) for a in c[:10]) + (" …" if len(c) > 10 else "")}
                                       for (u, v), c in rows]), hide_index=True, width="stretch", height=260)
        else:
            st.write("None: no cycle can be reached from this account.")
        theme.section("Visit order")
        st.dataframe(pd.DataFrame([{"order": i + 1, "account": int(ids[v]), "depth": result.depth[v]}
                                   for i, v in enumerate(result.order[:500])]),
                     hide_index=True, width="stretch", height=240)


def run_scc(key):
    graph, scope = scope_input(key)
    params = (scope,)
    if not st.button("Run Kosaraju", type="primary", key=f"{key}_run"):
        return params, None
    component, seconds = timed(strongly_connected_components, graph)
    return params, {"graph": graph, "component": component, "seconds": seconds}


def show_scc(out, key):
    graph, component = out["graph"], out["component"]
    sizes = component_sizes(component)
    metrics({"Measured time": theme.duration(out["seconds"]), "Components": f"{len(sizes):,}",
             "With 2+ accounts": f"{(sizes > 1).sum():,}", "Largest": f"{sizes.max():,} accounts",
             "Input": size_text(graph)})
    left, right = st.columns([2, 3])
    with left:
        values, counts = np.unique(sizes, return_counts=True)
        fig = go.Figure(go.Bar(x=[str(v) for v in values], y=counts, marker_color=theme.SERIES[1],
                               hovertemplate="%{y:,} groups of %{x} accounts<extra></extra>"))
        fig.update_layout(title="Number of components by size", height=380)
        fig.update_xaxes(title_text="accounts in the component", type="category")
        fig.update_yaxes(title_text="components (log scale)", type="log", dtick=1)
        theme.chart(fig, key=f"{key}_sizes")
        in_groups = int((sizes[component] > 1).sum())
        theme.note(f"{in_groups:,} of {graph.num_vertices:,} accounts ({100 * in_groups / graph.num_vertices:.1f}%) "
                   "are in a component with 2+ accounts. Only these can be on a cycle.")
    with right:
        options = [int(c) for c in np.argsort(-sizes, kind="stable") if 3 <= sizes[c] <= 80][:300]
        if not options:
            st.info("No component of 3 to 80 accounts to draw in this scope.")
            return
        group = st.selectbox("Component to draw", options, key=f"{key}_group",
                             format_func=lambda c: f"Component {c} · {sizes[c]} accounts")
        small = graph.subgraph(np.flatnonzero(component == group))
        theme.chart(network_figure(small, height=460), key=f"{key}_fig")
        theme.graph_legend("account", "labelled")


def run_cycles(key):
    left, right = st.columns(2)
    k = left.slider("Most accounts per cycle (k)", 2, 12, 6, key=f"{key}_k")
    hours = right.slider("Time limit for one trip round (hours)", 12, 240, 96, step=12, key=f"{key}_hours")
    graph, scope = scope_input(key)
    params = (k, hours, scope)
    if not st.button("Run cycle search", type="primary", key=f"{key}_run"):
        return params, None
    with st.spinner("Searching for cycles..."):
        cycles, search = timed(find_cycles, graph, k)
        ordered, check = timed(time_ordered_cycles, graph, cycles, hours)
    return params, {"graph": graph, "cycles": cycles, "ordered": ordered, "search": search, "check": check,
                    "hours": hours}


def show_cycles(out, key):
    graph, cycles, ordered = out["graph"], out["cycles"], out["ordered"]
    metrics({"Search time": theme.duration(out["search"]), "Time-check time": theme.duration(out["check"]),
             "Cycles found": f"{len(cycles):,}", f"Time-ordered ≤ {out['hours']} h": f"{len(ordered):,}",
             "Input": size_text(graph)})
    theme.note("Search time includes Kosaraju, which limits the backtracking to strongly connected components.")
    left, right = st.columns([2, 3])
    with left:
        table = pd.DataFrame({"all": pd.Series([len(c) for c in cycles], dtype=int).value_counts(),
                              "ordered": pd.Series([len(c) for c, _ in ordered], dtype=int).value_counts()})
        table = table.fillna(0).astype(int).sort_index()
        fig = go.Figure()
        fig.add_bar(x=table.index, y=table["all"], name="all cycles", marker_color=theme.NORMAL)
        fig.add_bar(x=table.index, y=table["ordered"], name="time-ordered", marker_color=theme.CONFIRMED)
        fig.update_layout(title="Cycles by number of accounts", barmode="group", height=400)
        fig.update_xaxes(title_text="accounts in the cycle", dtick=1)
        fig.update_yaxes(title_text="cycles (log scale)", type="log", dtick=1)
        theme.chart(fig, key=f"{key}_bars")
    with right:
        ids = graph.vertex_ids
        big = sorted([(c, trip) for c, trip in ordered if len(c) >= 3], key=lambda r: -len(r[0]))
        if not big:
            st.info("No time-ordered cycle of 3 or more accounts with these inputs.")
            return
        choice = st.selectbox("Time-ordered cycle (3+ accounts)", range(len(big)), key=f"{key}_pick",
                              format_func=lambda i: f"{i + 1}. {len(big[i][0])} accounts from {ids[big[i][0][0]]}")
        cycle, trip = big[choice]
        theme.chart(network_figure(graph_of_edges(graph, trip), circle=[int(ids[a]) for a in cycle], height=420),
                    key=f"{key}_fig")
        theme.graph_legend("account", "labelled", "normal")
    show_transactions(graph, trip)


def run_window(key):
    account = pick_account(key)
    left, right = st.columns(2)
    direction = left.radio("Direction", ["Fan-out (pays many)", "Fan-in (is paid by many)"], horizontal=True,
                           key=f"{key}_dir")
    hours = right.slider("Window (hours)", 12, 240, 96, step=12, key=f"{key}_hours")
    params = (account, direction, hours)
    if not st.button("Run sliding window", type="primary", key=f"{key}_run"):
        return params, None
    graph = load_graph()
    way = "out" if direction.startswith("Fan-out") else "in"
    ids, seconds = timed(fan_transactions, graph, account, way, hours)
    n = len(graph.out_edge_ids(account) if way == "out" else graph.in_edge_ids(account))
    return params, {"graph": graph, "ids": ids, "seconds": seconds, "way": way, "account": account, "n": n}


def show_window(out, key):
    graph, ids, way = out["graph"], out["ids"], out["way"]
    partners = np.unique((graph.dst if way == "out" else graph.src)[ids])
    times = graph.edge_data["timestamp"][ids]
    span = (times.max() - times.min()) / np.timedelta64(1, "h") if len(ids) else 0
    metrics({"Measured time": theme.duration(out["seconds"]), "Most distinct partners": f"{len(partners):,}",
             "Transactions in window": f"{len(ids):,}", "Window used": f"{span:.1f} h",
             "Input": f"n = {out['n']:,} transactions"})
    if not len(partners):
        st.info("No transactions with other accounts in this direction.")
        return
    if len(partners) <= 120:
        theme.chart(network_figure(graph_of_edges(graph, ids), highlight=[out["account"]],
                                   flow_centre=out["account"], height=560), key=f"{key}_fig")
        theme.graph_legend("selected", "account", "labelled", "sender" if way == "in" else "receiver")
    else:
        st.info(f"{len(partners):,} partners are too many to draw clearly; the transactions are listed below.")
    show_transactions(graph, ids)


def run_heap(key):
    left, right = st.columns(2)
    k = left.slider("k (accounts to keep)", 5, 200, 20, key=f"{key}_k")
    hide = right.toggle("Leave out very large accounts (> 5,000 transactions)", key=f"{key}_hide")
    params = (k, hide)
    if not st.button("Run top-k", type="primary", key=f"{key}_run"):
        return params, None
    table = load_table("account_indicators.parquet")
    if hide:
        table = table[table.n_in + table.n_out <= 5000]
    ranked, seconds = timed(rank_accounts, table, k)
    return params, {"ranked": ranked, "seconds": seconds, "n": len(table), "k": k}


def show_heap(out, key):
    ranked = out["ranked"]
    metrics({"Measured time": theme.duration(out["seconds"]), "Accounts scanned (V)": f"{out['n']:,}",
             "Kept (k)": f"{out['k']}", "Highest score": f"{ranked.score.max()} of 3"})
    ranked = ranked.assign(usd=ranked.usd_in + ranked.usd_out)
    st.dataframe(ranked[["rank", "account_id", "score", "cycles", "fan_in", "fan_out", "usd", "reason"]],
                 hide_index=True, width="stretch",
                 column_config={"account_id": "account", "fan_in": "fan-in partners", "fan_out": "fan-out partners",
                                "cycles": "time-ordered cycles",
                                "usd": st.column_config.NumberColumn("USD moved", format="compact")})
    theme.note("Score = one point each for: a time-ordered cycle (3+ accounts), fan-in ≥ 10, fan-out ≥ 10. "
               "Ties are broken by USD moved. A review order, not a probability.")


RUNNERS = {
    "BFS": (run_bfs, show_bfs), "DFS": (run_dfs, show_dfs), "Kosaraju SCC": (run_scc, show_scc),
    "Cycle search": (run_cycles, show_cycles), "Sliding window": (run_window, show_window),
    "Min-heap top-k": (run_heap, show_heap),
}


def single() -> None:
    names = list(ALGORITHMS)
    if st.session_state.get("lab_algorithm") not in names:
        st.session_state["lab_algorithm"] = names[0]
    name = st.selectbox("Algorithm", names, key="lab_algorithm")
    info = ALGORITHMS[name]
    theme.spec({"Problem": info["problem"], "Input": info["input"], "Output": info["output"],
                "Time": info["time"], "Extra space": info["space"]})
    run, show = RUNNERS[name]
    key = "lab_" + name.split()[0].lower().replace("-", "")
    theme.section("Input")
    params, out = run(key)
    if out is not None:
        st.session_state["lab_result"] = {"name": name, "params": params, "out": out}
    saved = st.session_state.get("lab_result")
    theme.section("Output", info["source"])
    if not saved or saved["name"] != name:
        theme.note("Choose the input and press Run. The measured time covers the algorithm only, not the drawing.")
        return
    if saved["params"] != params:
        st.caption(":orange[Inputs changed since this run. Press Run to update.]")
    show(saved["out"], key)


# ======================================================================== comparisons
def compare_traversals() -> None:
    theme.note("Same start account and same graph: both explore exactly the same reachable part, "
               "so time and memory are directly comparable.")
    account = pick_account("cmp_trav", "Start account")
    graph, scope = scope_input("cmp_trav")
    if st.button("Run BFS and DFS", type="primary", key="cmp_trav_run"):
        s = start_in(graph, account, scope)
        with st.spinner("Measuring: median of 3 rounds, then peak memory..."):
            seconds = median_seconds([lambda: bfs(graph, s), lambda: dfs(graph, s)], rounds=3)
            memory = [peak_megabytes(lambda: bfs(graph, s)), peak_megabytes(lambda: dfs(graph, s))]
            b, d = bfs(graph, s), dfs(graph, s)
        st.session_state["cmp_trav"] = {"seconds": seconds, "memory": memory, "bfs": b, "dfs": d,
                                        "edges": int(graph.out_degrees()[b.order].sum()), "scope": scope}
    out = st.session_state.get("cmp_trav")
    if out:
        b, d = out["bfs"], out["dfs"]
        same = set(b.order) == set(d.order)
        table = pd.DataFrame([
            {"algorithm": "BFS", "accounts visited": f"{len(b.order):,}", "edges examined": f"{out['edges']:,}",
             "median time": theme.duration(out["seconds"][0]), "peak extra memory (MB)": round(out["memory"][0], 2),
             "what it tells us": f"fewest transfers to each account (max {max(b.level.values())})"},
            {"algorithm": "DFS", "accounts visited": f"{len(d.order):,}", "edges examined": f"{out['edges']:,}",
             "median time": theme.duration(out["seconds"][1]), "peak extra memory (MB)": round(out["memory"][1], 2),
             "what it tells us": f"a chain {max(d.depth.values()):,} deep; {len(d.back_edges):,} back edges"},
        ])
        st.dataframe(table, hide_index=True, width="stretch")
        st.caption(("✓ Both visited the same set of accounts." if same else "Visited sets differ.")
                   + f" Scope: {out['scope']}.")
        left, right = st.columns(2)
        for col, values, title, unit in ((left, out["seconds"], "Median time", "seconds"),
                                         (right, out["memory"], "Peak extra memory", "MB")):
            fig = go.Figure(go.Bar(x=["BFS", "DFS"], y=values, marker_color=[theme.ALGORITHM_COLORS["BFS"],
                                                                              theme.ALGORITHM_COLORS["DFS"]],
                                   text=[f"{v:.3g}" for v in values], textposition="outside", cliponaxis=False))
            fig.update_layout(title=f"{title} on this input", height=300)
            fig.update_yaxes(title_text=unit, rangemode="tozero")
            with col:
                theme.chart(fig, key=f"cmp_trav_{unit}")
    theme.section("Saved benchmark", "random graphs with E = 5V, start at the busiest account, median of 5 rounds")
    data = load_table("performance/scaling_random.csv")
    data = data[data.algorithm.isin(["BFS", "DFS"])]
    left, right = st.columns(2)
    with left:
        theme.chart(scaling_chart(data, "seconds", "Time vs work", "seconds"), key="cmp_trav_saved_t")
    with right:
        theme.chart(scaling_chart(data, "peak_mb", "Peak extra memory vs work", "MB"), key="cmp_trav_saved_m")
    theme.note("DFS keeps the remaining receiver list of every account on the current chain on its stack, "
               "so on these random graphs it needs about 5× the memory of BFS.")


def compare_top_k() -> None:
    theme.note("Same input list, same k: our min-heap against Python's built-in sort followed by a slice. "
               "Both must return the same accounts.")
    k = st.select_slider("k", options=[10, 100, 1_000, 10_000], value=100, key="cmp_heap_k")
    if st.button("Run both", type="primary", key="cmp_heap_run"):
        table = load_table("account_indicators.parquet")
        items = list(zip(table.score.tolist(), (table.usd_in + table.usd_out).tolist(), range(len(table))))
        with st.spinner("Measuring: median of 3 rounds..."):
            seconds = median_seconds([lambda: top_k(items, k), lambda: sorted(items, reverse=True)[:k]], rounds=3)
        same = top_k(items, k) == sorted(items, reverse=True)[:k]
        st.session_state["cmp_heap"] = {"k": k, "n": len(items), "seconds": seconds, "same": same}
    out = st.session_state.get("cmp_heap")
    if out:
        st.dataframe(pd.DataFrame([
            {"method": "min-heap top-k (ours)", "n": out["n"], "k": out["k"], "time complexity": "O(n log k)",
             "median time": theme.duration(out["seconds"][0])},
            {"method": "sort everything, keep k", "n": out["n"], "k": out["k"], "time complexity": "O(n log n)",
             "median time": theme.duration(out["seconds"][1])},
        ]), hide_index=True, width="stretch")
        st.caption("✓ Identical results." if out["same"] else "Results differ.")
    theme.section("Saved benchmark", "random numbers, median of 5 rounds")
    data = load_table("performance/heap_vs_sort.csv")
    theme.chart(heap_chart(data), key="cmp_heap_saved")
    theme.note("The heap wins while k is small. Python's sort runs in C, so it overtakes the heap, which is "
               "written in Python, once k grows: a constant-factor effect, not a change in complexity.")


def compare_cycle_k() -> None:
    theme.note("One algorithm, growing input parameter k (most accounts per cycle). Saved measurements.")
    left, right = st.columns(2)
    count, seconds = cycle_k_charts(load_table("performance/cycle_length.csv"))
    with left:
        theme.chart(count, key="cmp_k_count")
    with right:
        theme.chart(seconds, key="cmp_k_time")
    theme.note("On the random graph the number of cycles, and the time, grow exponentially with k. "
               "On the IBM network the time stays flat: Kosaraju leaves few accounts, each with few receivers.")


COMPARISONS = {
    "BFS vs DFS · traversal from the same account": compare_traversals,
    "Min-heap vs full sort · top-k selection": compare_top_k,
    "Cycle search · effect of the length limit k": compare_cycle_k,
}

theme.header("Algorithm Lab", "Our own implementations, run live on the IBM network", "Design and analysis")
run_tab, compare_tab = st.tabs(["Run an algorithm", "Compare algorithms"])
with run_tab:
    single()
with compare_tab:
    chosen = st.selectbox("Comparison", list(COMPARISONS), key="lab_comparison")
    COMPARISONS[chosen]()
