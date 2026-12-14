import time

import numpy as np
import pandas as pd
import streamlit as st

from app.common import account_title, load_graph, load_table, pick_account, show_transactions
from src.algorithms.bfs import bfs
from src.algorithms.cycles import find_cycles, time_ordered_transactions
from src.algorithms.dfs import cycle_from_back_edge, dfs
from src.algorithms.fans import fan_transactions
from src.algorithms.scc import component_sizes, strongly_connected_components
from src.analysis.account_ranking import rank_accounts
from src.visualization.interactive import graph_of_edges, network_figure

# name: (question, time, extra space, idea)
INFO = {
    "BFS": ("Who can this account reach, and in how few transfers?", "O(V + E)", "O(V)",
            "Visits accounts level by level using a queue."),
    "DFS": ("Where does a chain of payments lead, and does it come back?", "O(V + E)", "O(V + E)",
            "Follows one payment after another as deep as possible using a stack."),
    "Kosaraju": ("Which accounts can all reach each other?", "O(V + E)", "O(V)",
                 "Two rounds of DFS: first along payments, then against them."),
    "Cycle search": ("Which loops of payments exist, and are they possible in time?", "O(V · dᵏ) in the worst case",
                     "O(V + E) plus the output", "Backtracking inside the connected groups, then a greedy time check."),
    "Sliding window": ("How many different partners does this account have in a short time?",
                       "O(n log n) for an account with n transactions", "O(n)",
                       "Sorts by time, then moves two pointers over the transactions."),
    "Min-heap (top-k)": ("Which accounts should be reviewed first?", "O(V log k)", "O(k)",
                         "Keeps only the best k accounts seen so far."),
}


def timed(function, *args):
    start = time.perf_counter()
    result = function(*args)
    seconds = time.perf_counter() - start
    st.metric("Running time", f"{seconds:.2f} s" if seconds >= 0.1 else f"{seconds * 1000:.2f} ms")
    return result


st.title("Algorithm explorer")
st.write("Every run uses our own implementation on the full network.")
graph = load_graph()
name = st.segmented_control("Algorithm", list(INFO), default="BFS") or "BFS"
question, time_cost, space_cost, idea = INFO[name]
st.info(f"**{question}**  \n{idea}  \nTime: {time_cost}. Extra space: {space_cost}.")

if name == "BFS":
    account = pick_account("bfs", "Starting account ID")
    account_title(account)
    hops = st.slider("Maximum number of transfers (0 = no limit)", 0, 10, 3)
    result = timed(bfs, graph, account, hops or None)
    st.write(f"Reached **{len(result.order):,}** accounts, at most **{max(result.level.values())}** transfers away.")
    shown = result.order[:60]
    if len(shown) > 1:
        tree = np.concatenate([graph.edges_between(result.parent[v], v) for v in shown[1:]])
        st.plotly_chart(network_figure(graph_of_edges(graph, tree), highlight=[account],
                                       level={v: result.level[v] for v in shown}))
        st.caption(f"Orange: start. Each ring is one more transfer away. The first {len(shown)} accounts visited are "
                   "drawn, with the payments through which BFS first reached them.")
    else:
        st.info("This account has not paid any other account.")
    levels = pd.Series(result.level).value_counts().sort_index()
    left, right = st.columns(2)
    left.subheader("Accounts per level")
    left.dataframe(pd.DataFrame({"level": levels.index, "accounts": levels.values}), hide_index=True, width="stretch")
    right.subheader("Visiting order")
    right.dataframe(pd.DataFrame([{"order": i + 1, "account": v, "level": result.level[v],
                                   "reached from": "start" if v == account else str(result.parent[v])}
                                  for i, v in enumerate(result.order[:500])]), hide_index=True, width="stretch")

elif name == "DFS":
    account = pick_account("dfs", "Starting account ID")
    account_title(account)
    result = timed(dfs, graph, account)
    st.write(f"Visited **{len(result.order):,}** accounts. Deepest chain: **{max(result.depth.values()):,}** transfers. "
             f"Back edges (each one closes a cycle): **{len(result.back_edges):,}**.")
    left, right = st.columns(2)
    left.subheader("Visiting order")
    left.dataframe(pd.DataFrame([{"order": i + 1, "account": v, "depth": result.depth[v]}
                                 for i, v in enumerate(result.order[:500])]), hide_index=True, width="stretch")
    right.subheader("Cycles closed by back edges")
    if result.back_edges:
        rows = [(edge, cycle_from_back_edge(result, edge)) for edge in result.back_edges[:200]]
        rows.sort(key=lambda row: len(row[1]))
        right.dataframe(pd.DataFrame([{"accounts": len(c), "back edge": f"{u} → {v}",
                                       "cycle": " → ".join(map(str, c[:12])) + (" …" if len(c) > 12 else "")}
                                      for (u, v), c in rows]), hide_index=True, width="stretch")
        right.caption("From the first 200 back edges, shortest cycles first.")
    else:
        right.write("None: no cycle can be reached from this account.")

elif name == "Kosaraju":
    if st.button("Run on the full network", type="primary"):
        sizes = component_sizes(timed(strongly_connected_components, graph))
        cols = st.columns(3)
        cols[0].metric("Groups", f"{len(sizes):,}")
        cols[1].metric("With 2 or more accounts", f"{(sizes > 1).sum():,}")
        cols[2].metric("Largest group", f"{sizes.max():,} accounts")
        values, counts = np.unique(sizes, return_counts=True)
        st.dataframe(pd.DataFrame({"accounts in group": values, "number of groups": counts}), hide_index=True)
        st.write("A cycle always lies inside one group. Accounts alone in their group can be skipped in the cycle search.")

elif name == "Cycle search":
    left, right = st.columns(2)
    limit = left.slider("Most accounts in a cycle (k)", 2, 12, 6)
    hours = right.slider("Time limit in hours", 12, 240, 96, step=12)
    if st.button("Run on the full network", type="primary"):
        cycles = timed(find_cycles, graph, limit)
        ordered = [c for c in cycles if time_ordered_transactions(graph, c, hours)]
        st.write(f"Found **{len(cycles):,}** loops. **{len(ordered):,}** are in time order within {hours} hours.")
        table = pd.DataFrame({"all loops": pd.Series([len(c) for c in cycles]).value_counts(),
                              "possible in time": pd.Series([len(c) for c in ordered]).value_counts()})
        table = table.fillna(0).astype(int).sort_index().rename_axis("accounts in cycle").reset_index()
        st.dataframe(table, hide_index=True)
        st.caption("Open “Suspicious patterns” to look at single cycles.")

elif name == "Sliding window":
    account = pick_account("window")
    account_title(account)
    left, right = st.columns(2)
    direction = left.radio("Direction", ["Fan-out (pays many)", "Fan-in (is paid by many)"], horizontal=True)
    hours = right.slider("Window in hours", 12, 240, 96, step=12)
    out = direction.startswith("Fan-out")
    ids = timed(fan_transactions, graph, account, "out" if out else "in", hours)
    people = np.unique((graph.dst if out else graph.src)[ids])
    st.write(f"Most different partners within {hours} hours: **{len(people):,}**.")
    if len(people) >= 80:
        st.info("Too many partners to draw clearly.")
    elif len(people):
        st.plotly_chart(network_figure(graph_of_edges(graph, ids), highlight=[account]))
    if len(people):
        show_transactions(graph, ids)

else:
    k = st.slider("How many accounts to keep (k)", 5, 100, 10)
    ranked = timed(rank_accounts, load_table("account_indicators.parquet"), k)
    st.dataframe(ranked[["rank", "account_id", "score", "reason"]], hide_index=True, width="stretch")
