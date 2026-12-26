"""Interactive Plotly drawings of small transaction networks for the app.

Only drawing happens here: the accounts and transactions to draw are chosen
by the algorithms. NetworkX is used for the spring layout only.
"""
from __future__ import annotations

from collections.abc import Iterable

import networkx as nx
import numpy as np
import plotly.graph_objects as go

from src.graph.transaction_graph import TransactionGraph

MAX_DRAWN_ACCOUNTS = 150

# Colours of the app's dark theme. Each has one meaning.
SURFACE = "#1c1c1e"
TEXT = "#ece6da"
MUTED = "#9b958a"
SELECTED = "#e0ad4b"     # account(s) chosen by the user
LAUNDERING = "#cf6450"   # pair of accounts with at least one laundering-labelled transaction
NORMAL = "#7d786f"       # everything else
RING = "#45433f"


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
            angle = 2 * np.pi * i / len(accounts) + 0.35 * d
            position[account] = (d * np.cos(angle), d * np.sin(angle))
    return position


def _spread(items: list[int], x: float, height: float = 1.0) -> dict[int, tuple[float, float]]:
    if len(items) == 1:
        return {items[0]: (x, 0.0)}
    return {a: (x, height * (1 - 2 * i / (len(items) - 1))) for i, a in enumerate(items)}


def _flow(centre: int, ids: list[int], pairs) -> dict[int, tuple[float, float]]:
    """Senders on the left, receivers on the right, accounts doing both above and below the centre."""
    senders = {u for u, v in pairs if v == centre and u != centre}
    receivers = {v for u, v in pairs if u == centre and v != centre}
    both = sorted(senders & receivers)
    position = {centre: (0.0, 0.0)}
    position.update(_spread(sorted(senders - receivers), -1.0))
    position.update(_spread(sorted(receivers - senders), 1.0))
    for i, a in enumerate(both):
        side = 1 if i % 2 == 0 else -1
        step = 0.28 * (i // 2 + 1)
        position[a] = (0.22 * ((i // 2) % 3 - 1), side * min(step, 1.0) + side * 0.02 * (i // 8))
    for a in ids:  # accounts linked only to other partners
        position.setdefault(a, (0.0, -1.15))
    return position


def _line(order: list[int]) -> dict[int, tuple[float, float]]:
    return {a: (float(i), 0.18 * (i % 2)) for i, a in enumerate(order)}


def network_figure(small: TransactionGraph, highlight: Iterable[int] = (), circle: list[int] | None = None,
                   level: dict[int, int] | None = None, flow_centre: int | None = None,
                   line: list[int] | None = None, height: int = 560) -> go.Figure:
    """Draw a small graph: one arrow per pair of accounts, details on hover.

    Layout: ``level`` (BFS rings around the start), ``circle`` (accounts in
    cycle order), ``flow_centre`` (senders left, receivers right of one
    account), ``line`` (a path from left to right), otherwise a spring layout.
    ``highlight`` lists the accounts the user selected.

    Every account point and every arrow midpoint carries ``customdata`` so the
    app can react to clicks: ``["account", id]`` or ``["pair", sender, receiver]``.
    """
    if small.num_vertices > MAX_DRAWN_ACCOUNTS:
        raise ValueError(f"at most {MAX_DRAWN_ACCOUNTS} accounts can be drawn clearly")
    ids = small.vertex_ids.tolist()
    labelled = small.edge_data.get("is_laundering", np.zeros(small.num_edges, dtype=np.int8)).tolist()
    pairs: dict[tuple[int, int], list] = {}
    for u, v, usd, bad in zip(small.src.tolist(), small.dst.tolist(), small.edge_data["amount_usd"].tolist(),
                              labelled):
        if u != v:
            entry = pairs.setdefault((ids[u], ids[v]), [0, 0.0, 0])
            entry[0] += 1
            entry[1] += usd
            entry[2] += int(bad)

    if level:
        position = _rings({i: level[i] for i in level if i in set(ids)})
    elif circle:
        position = {a: (float(np.cos(np.pi / 2 - 2 * np.pi * i / len(circle))),
                        float(np.sin(np.pi / 2 - 2 * np.pi * i / len(circle)))) for i, a in enumerate(circle)}
    elif flow_centre is not None:
        position = _flow(flow_centre, ids, pairs)
    elif line:
        position = _line(line)
    else:
        drawn = nx.DiGraph()  # used for the layout only
        drawn.add_nodes_from(ids)
        drawn.add_edges_from(pairs)
        position = {a: tuple(p) for a, p in nx.spring_layout(drawn, seed=7, k=1.6 / np.sqrt(len(ids))).items()}
    for a in ids:
        position.setdefault(a, (0.0, 0.0))

    fig = go.Figure()
    if level:  # faint guide rings, one per BFS level
        for d in sorted(set(level.values()) - {0}):
            fig.add_shape(type="circle", x0=-d, y0=-d, x1=d, y1=d, line={"color": RING, "width": 1, "dash": "dot"}, layer="below")

    special = set(highlight)
    labelled_pairs = [p for p, (_, _, bad) in pairs.items() if bad]
    # Normal arrows first, labelled ones on top.
    for (u, v), (n, usd, bad) in sorted(pairs.items(), key=lambda item: item[1][2] > 0):
        (x0, y0), (x1, y1) = position[u], position[v]
        width = 1.1 + min(2.2, np.log10(max(usd, 1)) / 4)
        fig.add_annotation(x=x1, y=y1, ax=x0, ay=y0, xref="x", yref="y", axref="x", ayref="y", text="",
                           showarrow=True, arrowhead=2, arrowsize=1.0,
                           arrowwidth=width + (1.0 if bad else 0), arrowcolor=LAUNDERING if bad else NORMAL,
                           opacity=1.0 if bad else 0.75, standoff=12 if v in special else 8,
                           startstandoff=12 if u in special else 8)
    if pairs:  # invisible points on the arrows carry the hover text and react to clicks
        keys = list(pairs)
        fig.add_scatter(
            x=[0.45 * position[u][0] + 0.55 * position[v][0] for u, v in keys],
            y=[0.45 * position[u][1] + 0.55 * position[v][1] for u, v in keys],
            mode="markers", marker={"size": 14, "color": SURFACE, "opacity": 0.01}, name="transfer",
            customdata=[["pair", u, v] for u, v in keys], hoverinfo="text",
            selected={"marker": {"opacity": 0.5, "color": SELECTED}}, unselected={"marker": {"opacity": 0.01}},
            hovertext=[f"<b>{u} → {v}</b><br>{n} transaction(s) · ${usd:,.2f}"
                       + (f"<br><span style='color:{LAUNDERING}'>{bad} labelled as laundering</span>" if bad else "")
                       for (u, v), (n, usd, bad) in pairs.items()])

    sent = {a: 0 for a in ids}
    received = {a: 0 for a in ids}
    for (u, v), (n, _, _) in pairs.items():
        sent[u] += n
        received[v] += n
    touched = {a for p in labelled_pairs for a in p}
    hover = []
    for a in ids:
        text = f"<b>Account {a}</b><br>sends {sent[a]} · receives {received[a]} (drawn)"
        if level and a in level:
            text += f"<br>{level[a]} transfer(s) from the start"
        if a in touched:
            text += f"<br><span style='color:{LAUNDERING}'>in a labelled transaction</span>"
        hover.append(text)
    fig.add_scatter(
        x=[position[a][0] for a in ids], y=[position[a][1] for a in ids], mode="markers+text", name="account",
        text=[str(a) for a in ids], textposition="top center",
        textfont={"size": [12 if a in special else 10 for a in ids],
                  "color": [SELECTED if a in special else MUTED for a in ids]},
        marker={"size": [22 if a in special else 13 for a in ids],
                "color": [SELECTED if a in special else NORMAL for a in ids],
                "line": {"color": [TEXT if a in special else SURFACE for a in ids], "width": 2}},
        customdata=[["account", a, 0] for a in ids], hoverinfo="text", hovertext=hover,
        selected={"marker": {"opacity": 1, "size": 26}},
        unselected={"marker": {"opacity": 1}, "textfont": {"color": MUTED}})

    fig.update_layout(showlegend=False, height=height, margin={"l": 10, "r": 10, "t": 10, "b": 10},
                      paper_bgcolor=SURFACE, plot_bgcolor=SURFACE, dragmode="pan", clickmode="event+select",
                      hoverlabel={"bgcolor": "#232325", "bordercolor": "#2e2d2b", "font": {"color": TEXT}})
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False, scaleanchor="x" if (level or circle) else None)
    return fig
