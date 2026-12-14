import numpy as np
import pandas as pd
import streamlit as st

from app.common import load_components, load_graph, load_table, pick_account, show_transactions
from src.algorithms.bfs import path_from_parents
from src.algorithms.dfs import dfs
from src.algorithms.fans import fan_transactions
from src.algorithms.scc import component_sizes
from src.analysis.account_ranking import FAN_THRESHOLD, WINDOW_HOURS
from src.visualization.interactive import graph_of_edges, network_figure


def show_cycles(graph) -> None:
    st.write(f"Loops of 3 to 12 accounts whose payments are in time order within {WINDOW_HOURS} hours.")
    cycles = load_table("time_ordered_cycles.csv")
    attempts = load_table("pattern_transactions.parquet")
    attempts = attempts[attempts.pattern_type.astype(str) == "CYCLE"]
    # tx_id equals the edge id in the full graph.
    labelled = {frozenset(graph.src[ids.to_numpy("int64")].tolist()) for _, ids in attempts.groupby("attempt_id").tx_id}
    cycles["match"] = [frozenset(map(int, a.split())) in labelled for a in cycles.accounts]

    left, right = st.columns(2)
    shortest, longest = left.slider("Accounts in the cycle", 3, 12, (4, 12))
    only = right.toggle("Only cycles that match a labelled attempt")
    shown = cycles[cycles.length.between(shortest, longest) & (cycles.match | (not only))]
    shown = shown.sort_values("length", ascending=False, kind="stable").reset_index(drop=True)
    st.write(f"**{len(shown)}** cycles, **{int(shown.match.sum())}** with exactly the accounts of a labelled attempt.")
    if shown.empty:
        return

    def title(i: int) -> str:
        return f"{i + 1}. {shown.length[i]} accounts" + (" (matches a labelled attempt)" if shown.match[i] else "")

    row = shown.loc[st.selectbox("Cycle", shown.index.tolist(), format_func=title)]
    ids = [int(x) for x in row.tx_ids.split()]
    st.plotly_chart(network_figure(graph_of_edges(graph, ids), circle=[int(a) for a in row.accounts.split()]))
    show_transactions(graph, ids)
    st.caption("The data sometimes has two transfers between the same accounts in the same minute, with different amounts "
               "and only one of them labelled. Our time check does not compare amounts, so it may show the other one.")


def show_fans(graph) -> None:
    direction = st.radio("Direction", ["Fan-out (pays many)", "Fan-in (is paid by many)"], horizontal=True)
    column, way = ("fan_out", "out") if direction.startswith("Fan-out") else ("fan_in", "in")
    st.write(f"Accounts with at least {FAN_THRESHOLD} different partners within {WINDOW_HOURS} hours. "
             "Many ordinary accounts look like this too, so a fan alone is a weak signal.")
    table = load_table("account_indicators.parquet")
    low, high = st.slider("Different partners", FAN_THRESHOLD, 60, (12, 20))
    found = table[table[column].between(low, high)].sort_values(column, ascending=False, kind="stable")
    st.write(f"**{len(found):,}** accounts." + (" The first 300 can be selected." if len(found) > 300 else ""))
    if found.empty:
        return
    sizes = found.set_index("account_id")[column]
    account = st.selectbox("Account", sizes.index[:300].tolist(), format_func=lambda a: f"{a} ({sizes[a]} partners)")
    ids = fan_transactions(graph, account, way, WINDOW_HOURS)
    st.plotly_chart(network_figure(graph_of_edges(graph, ids), highlight=[account]))
    show_transactions(graph, ids)


def show_chains(graph) -> None:
    st.write("DFS follows payments from one account to the next: A → B → C → D.")
    account = pick_account("chain", "Starting account ID")
    result = dfs(graph, account)
    deepest = max(result.depth.values())
    if deepest == 0:
        st.info("This account has not paid any other account.")
        return
    length = st.slider("Transfers to show", 1, 15, 5)
    chain = path_from_parents(result.parent, max(result.depth, key=result.depth.get))[:length + 1]
    st.write(f"The deepest chain DFS found has **{deepest:,}** transfers. Its first {len(chain) - 1}:")
    st.markdown(" → ".join(map(str, chain)))
    ids = np.concatenate([graph.edges_between(a, b) for a, b in zip(chain, chain[1:])])
    st.plotly_chart(network_figure(graph_of_edges(graph, ids), highlight=[account]))
    show_transactions(graph, ids)
    st.caption("DFS chains show connections. They are not checked for time order.")


def show_groups(graph) -> None:
    st.write("Groups in which every account can reach every other account (Kosaraju).")
    component = load_components()
    sizes = component_sizes(component)
    st.write(f"**{(sizes > 1).sum():,}** groups have 2 or more accounts. The largest has {sizes.max():,} "
             "and is too big to draw.")
    by_size = np.argsort(-sizes, kind="stable")
    options = [int(c) for c in by_size if 3 <= sizes[c] <= 80][:300]
    group = st.selectbox("Group", options, format_func=lambda c: f"Group {c} ({sizes[c]} accounts)")
    small = graph.subgraph(np.flatnonzero(component == group))
    st.plotly_chart(network_figure(small))
    st.dataframe(pd.DataFrame({"account": small.vertex_ids, "sent inside group": small.out_degrees(),
                               "received inside group": small.in_degrees()}), hide_index=True)


SECTIONS = {"Cycles": show_cycles, "Fan-in and fan-out": show_fans, "Chains": show_chains, "Connected groups": show_groups}

st.title("Suspicious patterns")
network = load_graph()
section = st.segmented_control("Pattern", list(SECTIONS), default="Cycles") or "Cycles"
SECTIONS[section](network)
