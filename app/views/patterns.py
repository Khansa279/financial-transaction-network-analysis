"""Suspicious Patterns: cycles, fans, chains and strongly connected groups found by the algorithms."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app import theme
from app.common import load_components, load_graph, load_json, load_table, pattern_attempts, pick_account, show_transactions
from src.algorithms.bfs import path_from_parents
from src.algorithms.dfs import dfs
from src.algorithms.fans import fan_transactions
from src.algorithms.scc import component_sizes
from src.analysis.account_ranking import FAN_THRESHOLD, MAX_CYCLE_LENGTH, WINDOW_HOURS
from src.analysis.evaluation import EXACT, NO_MATCH, SAME_ACCOUNTS, cycle_match_types
from src.visualization.interactive import graph_of_edges, network_figure

MATCH_COLORS = {EXACT: theme.CONFIRMED, SAME_ACCOUNTS: theme.SERIES[1], NO_MATCH: theme.NORMAL}


@st.cache_data(show_spinner=False)
def cycles_with_matches() -> pd.DataFrame:
    cycles = load_table("time_ordered_cycles.csv").copy()
    cycles["match"] = cycle_match_types(cycles, pattern_attempts())
    return cycles


def show_cycles(graph) -> None:
    cycles = cycles_with_matches()
    left, right = st.columns([2, 3])
    with left:
        counts = cycles.groupby(["length", "match"]).size().unstack(fill_value=0)
        fig = go.Figure()
        for kind in (EXACT, SAME_ACCOUNTS, NO_MATCH):
            if kind in counts:
                fig.add_bar(x=counts.index, y=counts[kind], name=kind, marker_color=MATCH_COLORS[kind],
                            hovertemplate=f"%{{x}} accounts: %{{y}} cycles ({kind})<extra></extra>")
        fig.update_layout(title=f"Time-ordered cycles (≤ {WINDOW_HOURS} h) by size and match<br><sup>"
                                "compared with the CYCLE attempts of the patterns file</sup>",
                          barmode="stack", height=340, margin={"t": 90})
        fig.update_xaxes(title_text="accounts in the cycle", dtick=1)
        fig.update_yaxes(title_text="cycles")
        theme.chart(fig, key="cyc_bars")
        theme.note(f"Exact transactions: the trip uses exactly the transactions of a labelled attempt. "
                   f"Same accounts only: the accounts of an attempt, but at least one transaction differs "
                   f"(often a parallel transfer in the same minute). Cycles of 3–{MAX_CYCLE_LENGTH} accounts.")
    with right:
        a, b = st.columns(2)
        shortest, longest = a.slider("Accounts in the cycle", 3, MAX_CYCLE_LENGTH, (4, MAX_CYCLE_LENGTH), key="cyc_len")
        kinds = b.multiselect("Match with labelled attempts", [EXACT, SAME_ACCOUNTS, NO_MATCH],
                              default=[EXACT, SAME_ACCOUNTS, NO_MATCH], key="cyc_kinds")
        shown = cycles[cycles.length.between(shortest, longest) & cycles.match.isin(kinds)]
        shown = shown.sort_values("length", ascending=False, kind="stable").reset_index(drop=True)
        st.caption(f"{len(shown)} cycles · {int((shown.match == EXACT).sum())} exact · "
                   f"{int((shown.match == SAME_ACCOUNTS).sum())} same accounts only")
        if shown.empty:
            return
        table = shown.assign(first=[a.split()[0] for a in shown.accounts])[["length", "first", "match", "accounts"]]
        event = st.dataframe(table, hide_index=True, width="stretch", height=250, on_select="rerun",
                             selection_mode="single-row", key="cyc_table",
                             column_config={"length": "accounts", "first": "smallest account",
                                            "accounts": "accounts in order"})
    rows = event.selection.rows if event is not None else []
    row = shown.loc[rows[0] if rows and rows[0] < len(shown) else 0]
    ids = [int(x) for x in row.tx_ids.split()]
    graph_col, side = st.columns([3, 2])
    with graph_col:
        theme.chart(network_figure(graph_of_edges(graph, ids), circle=[int(a) for a in row.accounts.split()],
                                   height=520), key="cyc_fig")
        theme.graph_legend("account", "labelled", "normal")
    with side:
        theme.section(f"{row.length}-account cycle", "select a row above to change it")
        st.markdown(f"Match: <span style='color:{MATCH_COLORS[row.match]}'>**{row.match}**</span>",
                    unsafe_allow_html=True)
        times = graph.edge_data["timestamp"][ids]
        st.metric("Time for one trip round", f"{(times.max() - times.min()) / np.timedelta64(1, 'h'):.1f} h")
        st.metric("USD on the first step", f"${graph.edge_data['amount_usd'][ids[0]]:,.2f}")
        st.metric("Steps with a labelled transaction", f"{int(graph.edge_data['is_laundering'][ids].sum())} of {len(ids)}")
    show_transactions(graph, ids)


def show_fans(graph) -> None:
    left, right = st.columns([1, 2])
    direction = left.radio("Direction", ["Fan-out (pays many)", "Fan-in (is paid by many)"], key="fan_dir")
    column, way, centre = (("fan_out", "out", "src_id") if direction.startswith("Fan-out")
                           else ("fan_in", "in", "dst_id"))
    table = load_table("account_indicators.parquet")
    low, high = right.slider(f"Different partners within {WINDOW_HOURS} h", FAN_THRESHOLD, 60, (12, 20), key="fan_range")
    attempts = pattern_attempts()
    known = set(attempts.loc[attempts.pattern_type == ("FAN-OUT" if way == "out" else "FAN-IN"), centre])
    found = table[table[column].between(low, high)].sort_values(column, ascending=False, kind="stable")
    found = found.assign(known=found.account_id.isin(known))
    right.caption(f"{len(found):,} accounts · {int(found.known.sum())} are the centre of a known "
                  f"{'FAN-OUT' if way == 'out' else 'FAN-IN'} attempt. Many ordinary accounts also fan out, "
                  "so a fan alone is a weak signal.")
    if found.empty:
        return
    sizes = found.set_index("account_id")
    account = left.selectbox("Account", sizes.index[:300].tolist(), key="fan_account",
                             format_func=lambda a: f"{a} · {sizes.loc[a, column]} partners"
                                                   + (" · known attempt" if sizes.loc[a, 'known'] else ""))
    ids = fan_transactions(graph, account, way, WINDOW_HOURS)
    graph_col, side = st.columns([3, 1])
    with graph_col:
        theme.chart(network_figure(graph_of_edges(graph, ids), highlight=[account], flow_centre=account,
                                   height=600), key="fan_fig")
        theme.graph_legend("selected", "account", "labelled", "receiver" if way == "out" else "sender")
    with side:
        times = graph.edge_data["timestamp"][ids]
        st.metric("Distinct partners", f"{sizes.loc[account, column]}")
        st.metric("Transactions in window", f"{len(ids)}")
        st.metric("Window used", f"{(times.max() - times.min()) / np.timedelta64(1, 'h'):.1f} h")
        st.metric("Labelled transactions", f"{int(graph.edge_data['is_laundering'][ids].sum())}")
    show_transactions(graph, ids)


def show_chains(graph) -> None:
    account = pick_account("chain", "Start account")
    result = dfs(graph, account)
    deepest = max(result.depth.values())
    if deepest == 0:
        st.info("This account has not paid any other account.")
        return
    length = st.slider("Transfers to show", 1, 20, 8, key="chain_len")
    chain = path_from_parents(result.parent, max(result.depth, key=result.depth.get))[:length + 1]
    ids = np.concatenate([graph.edges_between(a, b) for a, b in zip(chain, chain[1:])])
    cols = st.columns(3)
    cols[0].metric("Deepest DFS chain", f"{deepest:,} transfers")
    cols[1].metric("Shown", f"{len(chain) - 1} transfers")
    cols[2].metric("Labelled transactions shown", f"{int(graph.edge_data['is_laundering'][ids].sum())}")
    theme.chart(network_figure(graph_of_edges(graph, ids), highlight=[account], line=chain, height=320), key="chain_fig")
    theme.graph_legend("selected", "account", "labelled", "normal")
    theme.note("A DFS chain shows how accounts are connected; it is not checked for time order.")
    show_transactions(graph, ids)


def show_groups(graph) -> None:
    component = load_components()
    sizes = component_sizes(component)
    by_size = np.argsort(-sizes, kind="stable")
    options = [int(c) for c in by_size if 3 <= sizes[c] <= 80][:300]
    left, right = st.columns([1, 2])
    group = left.selectbox("Group", options, key="scc_group", format_func=lambda c: f"Group {c} · {sizes[c]} accounts")
    right.caption(f"{(sizes > 1).sum():,} groups have 2+ accounts. The largest ({sizes.max():,} accounts) "
                  "is too big to draw; groups of 3–80 accounts can be selected.")
    small = graph.subgraph(np.flatnonzero(component == group))
    graph_col, side = st.columns([3, 1])
    with graph_col:
        theme.chart(network_figure(small, height=600), key="scc_fig")
        theme.graph_legend("account", "labelled", "normal")
    with side:
        st.metric("Accounts", f"{small.num_vertices}")
        st.metric("Transactions inside", f"{small.num_edges:,}")
        st.metric("Labelled inside", f"{int(small.edge_data['is_laundering'].sum())}")
        st.dataframe(pd.DataFrame({"account": small.vertex_ids, "sent": small.out_degrees(),
                                   "received": small.in_degrees()}), hide_index=True, width="stretch", height=300)


SECTIONS = {"Cycles": show_cycles, "Fan-in / fan-out": show_fans, "Chains": show_chains,
            "Strongly connected groups": show_groups}

theme.header("Suspicious patterns", "Structures found by the algorithms; labels are used only for comparison",
             "Investigation")
summary = load_json("pattern_summary.json")
matches = cycles_with_matches().match
cols = st.columns(5)
cols[0].metric("Time-ordered cycles (3+)", f"{len(matches):,}")
cols[1].metric("Exact transaction match", f"{int((matches == EXACT).sum())}")
cols[2].metric("Same accounts only", f"{int((matches == SAME_ACCOUNTS).sum())}")
cols[3].metric(f"Fan-in / fan-out ≥ {FAN_THRESHOLD}",
               f"{summary['fans']['fan_in_accounts']:,} / {summary['fans']['fan_out_accounts']:,}")
cols[4].metric("Connected groups (2+)", f"{summary['components']['with_2_or_more_accounts']:,}")
network = load_graph()
section = st.segmented_control("Pattern", list(SECTIONS), default="Cycles", key="pattern_section") or "Cycles"
SECTIONS[section](network)
