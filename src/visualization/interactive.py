"""Interactive Plotly drawings of small transaction networks for the app."""
from __future__ import annotations

from collections.abc import Iterable

import networkx as nx
import numpy as np
import plotly.graph_objects as go

from src.graph.transaction_graph import TransactionGraph

from .network_plot import LAUNDERING_COLOR, NORMAL_COLOR, TEXT, TEXT_SECONDARY

MAX_DRAWN_ACCOUNTS = 80


def graph_of_edges(graph: TransactionGraph, edge_ids: Iterable[int]) -> TransactionGraph:
    """Small graph made of the given transactions only."""
    mask = np.zeros(graph.num_edges, dtype=bool)
    mask[np.asarray(list(edge_ids), dtype=np.int64)] = True
    return graph.edge_subgraph(mask)


def _rings(level: dict[int, int]) -> dict[int, tuple[float, float]]:
    """Start account in the centre; every account with level d on ring d, in visiting order."""
    by_level: dict[int, list[int]] = {}
    for account, d in level.items():
        by_level.setdefault(d, []).append(account)
    position = {}
    for d, accounts in by_level.items():
        for i, account in enumerate(accounts):
            angle = 2 * np.pi * i / len(accounts)
            position[account] = (d * np.cos(angle), d * np.sin(angle))
    return position


def network_figure(small: TransactionGraph, highlight: Iterable[int] = (), circle: list[int] | None = None,
                   level: dict[int, int] | None = None) -> go.Figure:
    """Draw a small graph: one arrow per pair of accounts, details on hover.

    ``highlight`` lists account ids drawn in orange. ``circle`` gives an order
    of account ids to place around a circle (used for cycles). ``level`` gives
    each account's BFS level, drawn as rings around the start.
    """
    if small.num_vertices > MAX_DRAWN_ACCOUNTS:
        raise ValueError(f"at most {MAX_DRAWN_ACCOUNTS} accounts can be drawn clearly")
    ids = small.vertex_ids.tolist()
    pairs: dict[tuple[int, int], list[float]] = {}
    for u, v, usd in zip(small.src.tolist(), small.dst.tolist(), small.edge_data["amount_usd"].tolist()):
        if u != v:
            pairs.setdefault((ids[u], ids[v]), []).append(usd)

    drawn = nx.DiGraph()  # used for the layout only
    drawn.add_nodes_from(ids)
    drawn.add_edges_from(pairs)
    if level:
        position = _rings({i: level[i] for i in level if i in drawn})
    elif circle:
        position = nx.circular_layout(circle)
    else:
        position = nx.spring_layout(drawn, seed=7)

    fig = go.Figure()
    for u, v in pairs:
        (x0, y0), (x1, y1) = position[u], position[v]
        fig.add_annotation(x=x1, y=y1, ax=x0, ay=y0, xref="x", yref="y", axref="x", ayref="y", text="",
                           showarrow=True, arrowhead=2, arrowsize=1.1, arrowwidth=1.3, arrowcolor="#9c9c9c",
                           standoff=9, startstandoff=9)
    if pairs:  # invisible points on the arrows carry the hover text
        fig.add_scatter(
            x=[0.4 * position[u][0] + 0.6 * position[v][0] for u, v in pairs],
            y=[0.4 * position[u][1] + 0.6 * position[v][1] for u, v in pairs],
            mode="markers", marker={"size": 16, "opacity": 0}, hoverinfo="text",
            hovertext=[f"{u} → {v}<br>{len(a)} transaction(s)<br>${sum(a):,.2f}" for (u, v), a in pairs.items()])
    special = set(highlight)
    fig.add_scatter(
        x=[position[i][0] for i in ids], y=[position[i][1] for i in ids], mode="markers",
        marker={"size": 16, "line": {"color": "white", "width": 2},
                "color": [LAUNDERING_COLOR if i in special else NORMAL_COLOR for i in ids]},
        hoverinfo="text", hovertext=[f"Account {i}" for i in ids])
    for i in ids:  # labels last, on white, so that arrows do not cross the numbers
        fig.add_annotation(x=position[i][0], y=position[i][1], text=str(i), showarrow=False, yshift=16,
                           font={"size": 10, "color": TEXT}, bgcolor="rgba(255,255,255,0.85)", borderpad=0)
    fig.update_layout(showlegend=False, height=480, margin={"l": 10, "r": 10, "t": 10, "b": 10},
                      plot_bgcolor="white", font={"color": TEXT_SECONDARY}, dragmode="pan")
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return fig
