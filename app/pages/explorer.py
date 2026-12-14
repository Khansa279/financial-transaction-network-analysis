import numpy as np
import pandas as pd
import streamlit as st

from app.common import account_title, load_graph, pick_account, show_transactions
from src.algorithms.bfs import bfs, shortest_path
from src.visualization.interactive import graph_of_edges, network_figure


def one_account(graph) -> None:
    account = pick_account("explore")
    account_title(account)
    out_ids, in_ids = graph.out_edge_ids(account), graph.in_edge_ids(account)
    out_ids, in_ids = out_ids[graph.dst[out_ids] != account], in_ids[graph.src[in_ids] != account]
    usd = graph.edge_data["amount_usd"]

    cols = st.columns(4)
    cols[0].metric("Transactions sent", f"{len(out_ids):,}")
    cols[1].metric("Transactions received", f"{len(in_ids):,}")
    cols[2].metric("USD sent", f"${usd[out_ids].sum():,.0f}")
    cols[3].metric("USD received", f"${usd[in_ids].sum():,.0f}")
    st.caption("Transfers from an account to itself are not counted.")

    def partners(ids: np.ndarray, other: np.ndarray) -> pd.DataFrame:
        frame = pd.DataFrame({"account": other[ids], "usd": usd[ids]})
        return (frame.groupby("account").usd.agg(transactions="size", usd="sum")
                .sort_values("usd", ascending=False).reset_index())

    paid, paid_by = partners(out_ids, graph.dst), partners(in_ids, graph.src)
    limit = st.slider("Largest partners to draw in each direction", 5, 35, 15)
    near = list(set(paid.account[:limit]) | set(paid_by.account[:limit]))
    drawn = np.concatenate([out_ids[np.isin(graph.dst[out_ids], near)], in_ids[np.isin(graph.src[in_ids], near)]])
    if len(drawn):
        st.plotly_chart(network_figure(graph_of_edges(graph, drawn), highlight=[account]))
        st.caption("Orange: the selected account. Arrows point from sender to receiver. Hover over an arrow for amounts.")
    else:
        st.info("This account only has transfers to itself.")

    left, right = st.columns(2)
    money = {"usd": st.column_config.NumberColumn("USD", format="dollar")}
    left.subheader(f"Paid {len(paid):,} accounts")
    left.dataframe(paid.head(500), hide_index=True, width="stretch", column_config=money)
    right.subheader(f"Received from {len(paid_by):,} accounts")
    right.dataframe(paid_by.head(500), hide_index=True, width="stretch", column_config=money)

    st.subheader("Accounts reachable by following payments (BFS)")
    hops = st.slider("Maximum number of transfers", 1, 8, 3)
    levels = pd.Series(bfs(graph, account, hops).level).value_counts().sort_index()
    st.dataframe(pd.DataFrame({"transfers away": levels.index, "accounts": levels.values}), hide_index=True)
    st.subheader("Transactions")
    show_transactions(graph, np.concatenate([out_ids, in_ids]))


def path_between(graph) -> None:
    st.write("BFS finds a connection with the fewest transfers, following the direction of payments.")
    left, right = st.columns(2)
    last = graph.num_vertices - 1
    start = int(left.number_input("From account ID", 0, last, 227609))
    target = int(right.number_input("To account ID", 0, last, 64100))
    path = shortest_path(graph, start, target)
    if not path:
        st.warning("Money cannot get from the first account to the second by following payments in this dataset.")
        return
    if len(path) == 1:
        st.info("Both fields contain the same account.")
        return
    st.success(f"Fewest transfers: {len(path) - 1}")
    st.markdown(" → ".join(map(str, path)))
    edges = np.concatenate([graph.edges_between(a, b) for a, b in zip(path, path[1:])])
    if len(path) <= 80:
        st.plotly_chart(network_figure(graph_of_edges(graph, edges), highlight=[start, target]))
    st.caption("This shows which accounts are connected. It does not check that the payments happened in this order.")
    show_transactions(graph, edges)


st.title("Network explorer")
network = load_graph()
view = st.segmented_control("View", ["One account", "Path between two accounts"], default="One account")
if view == "Path between two accounts":
    path_between(network)
else:
    one_account(network)
