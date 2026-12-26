"""Network Explorer: one account's neighbourhood, BFS reachability and shortest paths, drawn large."""
import numpy as np
import pandas as pd
import streamlit as st

from app import theme
from app.common import account_card, clicked, load_graph, pick_account, show_transactions
from src.algorithms.bfs import bfs, path_from_parents, shortest_path
from src.visualization.interactive import graph_of_edges, network_figure

GRAPH_HEIGHT = 680


def own_transactions(graph, account):
    """Outgoing and incoming transaction ids of an account, without transfers to itself."""
    out_ids, in_ids = graph.out_edge_ids(account), graph.in_edge_ids(account)
    return out_ids[graph.dst[out_ids] != account], in_ids[graph.src[in_ids] != account]


def partners(graph, ids: np.ndarray, other: np.ndarray) -> pd.DataFrame:
    usd, bad = graph.edge_data["amount_usd"], graph.edge_data["is_laundering"]
    frame = pd.DataFrame({"account": other[ids], "usd": usd[ids], "labelled": bad[ids]})
    return (frame.groupby("account").agg(transactions=("usd", "size"), usd=("usd", "sum"), labelled=("labelled", "sum"))
            .sort_values("usd", ascending=False).reset_index())


def selection_panel(graph, event, account: int, key: str, path_parent: dict | None = None) -> None:
    """React to a click on the drawing: an account or a transfer between two accounts."""
    data = clicked(event)
    if not data:
        theme.note("Click an account or an arrow in the drawing for its details.")
        return
    if data[0] == "account":
        other = int(data[1])
        out_ids, in_ids = own_transactions(graph, other)
        usd = graph.edge_data["amount_usd"]
        theme.section(f"Account {other}")
        st.metric("Sent", f"{len(out_ids):,} · ${usd[out_ids].sum():,.0f}")
        st.metric("Received", f"{len(in_ids):,} · ${usd[in_ids].sum():,.0f}")
        labelled = int(graph.edge_data["is_laundering"][np.concatenate([out_ids, in_ids])].sum())
        st.metric("Laundering-labelled", f"{labelled:,}")
        if path_parent is not None and other in path_parent:
            path = path_from_parents(path_parent, other)
            st.caption("BFS path from the start: " + " → ".join(map(str, path)))
        if other != account and st.button(f"Centre on {other}", key=f"{key}_centre", width="stretch"):
            st.session_state["explore_goto"] = other
            st.rerun()
    else:
        u, v = int(data[1]), int(data[2])
        ids = graph.edges_between(u, v)
        theme.section(f"{u} → {v}")
        st.metric("Transactions", f"{len(ids):,}")
        st.metric("USD", f"${graph.edge_data['amount_usd'][ids].sum():,.2f}")
        st.metric("Laundering-labelled", f"{int(graph.edge_data['is_laundering'][ids].sum())}")
        theme.note("Listed below the drawing.")


def pair_transactions(graph, event) -> None:
    """Full-width list of the transactions behind a clicked arrow."""
    data = clicked(event)
    if data and data[0] == "pair":
        u, v = int(data[1]), int(data[2])
        theme.section(f"Transactions {u} → {v}", "selected arrow")
        show_transactions(graph, graph.edges_between(u, v), limit=300)


def neighbourhood(graph, account: int) -> None:
    out_ids, in_ids = own_transactions(graph, account)
    usd, bad = graph.edge_data["amount_usd"], graph.edge_data["is_laundering"]
    both = np.concatenate([out_ids, in_ids])
    cols = st.columns(5)
    cols[0].metric("Sent", f"{len(out_ids):,}")
    cols[1].metric("Received", f"{len(in_ids):,}")
    cols[2].metric("USD sent", f"${usd[out_ids].sum():,.0f}")
    cols[3].metric("USD received", f"${usd[in_ids].sum():,.0f}")
    cols[4].metric("Laundering-labelled", f"{int(bad[both].sum()):,}")
    paid, paid_by = partners(graph, out_ids, graph.dst), partners(graph, in_ids, graph.src)

    graph_col, side = st.columns([3, 1])
    with side:
        limit = st.slider("Largest partners drawn per side", 5, 60, 20, key="explore_limit")
        only_bad = st.toggle("Only pairs with labelled transactions", key="explore_bad")
        if only_bad:
            paid, paid_by = paid[paid.labelled > 0], paid_by[paid_by.labelled > 0]
        near_out, near_in = set(paid.account[:limit]), set(paid_by.account[:limit])
        drawn = np.concatenate([out_ids[np.isin(graph.dst[out_ids], list(near_out))],
                                in_ids[np.isin(graph.src[in_ids], list(near_in))]])
    with graph_col:
        if len(drawn):
            event = theme.chart(network_figure(graph_of_edges(graph, drawn), highlight=[account],
                                               flow_centre=account, height=GRAPH_HEIGHT),
                                key="explore_fig", on_select="rerun", selection_mode="points")
            theme.graph_legend("selected", "account", "labelled", "normal", "sender", "receiver")
        else:
            event = None
            st.info("Nothing to draw: no transfers with other accounts" + (" that carry a label." if only_bad else "."))
    with side:
        selection_panel(graph, event, account, "explore_sel")
    pair_transactions(graph, event)

    money = {"usd": st.column_config.NumberColumn("USD", format="dollar"),
             "labelled": st.column_config.NumberColumn("labelled tx")}
    out_tab, in_tab, tx_tab = st.tabs([f"Paid to · {len(paid):,}", f"Received from · {len(paid_by):,}",
                                       f"Transactions · {len(both):,}"])
    out_tab.dataframe(paid.head(500), hide_index=True, width="stretch", column_config=money)
    in_tab.dataframe(paid_by.head(500), hide_index=True, width="stretch", column_config=money)
    with tx_tab:
        show_transactions(graph, both)


def reachability(graph, account: int) -> None:
    graph_col, side = st.columns([3, 1])
    with side:
        hops = st.slider("Hop limit", 1, 6, 2, key="explore_hops")
        limit = st.slider("Accounts drawn (BFS order)", 10, 120, 50, key="explore_reach_draw")
    result = bfs(graph, account, hops)
    levels = pd.Series(result.level).value_counts().sort_index()
    with side:
        st.metric("Reachable accounts", f"{len(result.order):,}")
        st.dataframe(pd.DataFrame({"transfers away": levels.index, "accounts": levels.values}),
                     hide_index=True, width="stretch")
    shown = result.order[:limit]
    with graph_col:
        if len(shown) < 2:
            st.info("This account has not paid any other account.")
            return
        tree = np.concatenate([graph.edges_between(result.parent[v], v) for v in shown[1:]])
        event = theme.chart(network_figure(graph_of_edges(graph, tree), highlight=[account],
                                           level={v: result.level[v] for v in shown}, height=GRAPH_HEIGHT),
                            key="explore_reach_fig", on_select="rerun", selection_mode="points")
        theme.graph_legend("selected", "account", "labelled", "level")
    with side:
        selection_panel(graph, event, account, "explore_reach_sel", result.parent)
    pair_transactions(graph, event)


def path_between(graph, start: int) -> None:
    left, right = st.columns([1, 3])
    target = int(left.number_input("To account ID", 0, graph.num_vertices - 1, 64100, key="explore_to"))
    path = shortest_path(graph, start, target)
    if not path:
        st.warning(f"Money cannot get from {start} to {target} by following payments in this dataset.")
        return
    if len(path) == 1:
        st.info("Both fields contain the same account.")
        return
    right.metric("Fewest transfers (BFS)", f"{len(path) - 1}")
    edges = np.concatenate([graph.edges_between(a, b) for a, b in zip(path, path[1:])])
    graph_col, side = st.columns([3, 1])
    with graph_col:
        event = theme.chart(network_figure(graph_of_edges(graph, edges), highlight=[start, target], line=path,
                                           height=340), key="explore_path_fig", on_select="rerun",
                            selection_mode="points")
        theme.graph_legend("selected", "account", "labelled", "normal")
        theme.note("Connection only: the payments on this path are not checked for time order.")
    with side:
        selection_panel(graph, event, start, "explore_path_sel")
    show_transactions(graph, edges)


theme.header("Network Explorer", "Directed transaction graph around a selected account", "Network")
network = load_graph()
top_left, top_right = st.columns([2, 1])
with top_left:
    chosen = pick_account("explore")
with top_right:
    view = st.segmented_control("View", ["Neighbourhood", "Reachability", "Shortest path"],
                                default="Neighbourhood", key="explore_view") or "Neighbourhood"
account_card(chosen)
if view == "Reachability":
    reachability(network, chosen)
elif view == "Shortest path":
    path_between(network, chosen)
else:
    neighbourhood(network, chosen)
