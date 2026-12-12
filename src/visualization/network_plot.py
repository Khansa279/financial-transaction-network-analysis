"""Plot styling and small-network rendering (static PNG via matplotlib, interactive HTML via PyVis).

NetworkX is used here only for node *layout*, which is a drawing concern.
None of the project's algorithms rely on it.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np

from src.graph.transaction_graph import TransactionGraph

# Validated categorical palette (fixed order), plus text and grid inks.
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
NORMAL_COLOR = SERIES[0]
LAUNDERING_COLOR = SERIES[1]
TEXT = "#191919"
TEXT_SECONDARY = "#666666"
GRID = "#e6e6e6"


def apply_style() -> None:
    """Shared matplotlib style for all project figures: thin marks, quiet axes and grid."""
    plt.rcParams.update({
        "figure.dpi": 110,
        "savefig.dpi": 160,
        "savefig.bbox": "tight",
        "font.size": 10,
        "axes.titlesize": 11,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "axes.edgecolor": GRID,
        "axes.labelcolor": TEXT_SECONDARY,
        "axes.grid": True,
        "axes.axisbelow": True,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.prop_cycle": plt.cycler(color=SERIES),
        "grid.color": GRID,
        "grid.linewidth": 0.8,
        "xtick.color": TEXT_SECONDARY,
        "ytick.color": TEXT_SECONDARY,
        "text.color": TEXT,
        "lines.linewidth": 2,
        "legend.frameon": False,
    })


def _account_labels(graph: TransactionGraph, labels: dict[int, str] | None) -> dict[int, str]:
    """Label for each local vertex: the given label for its global id, else the id itself."""
    labels = labels or {}
    return {v: labels.get(int(graph.vertex_ids[v]), str(graph.vertex_ids[v])) for v in range(graph.num_vertices)}


def _collapsed_digraph(graph: TransactionGraph) -> nx.DiGraph:
    """One drawn arrow per (src, dst) pair, carrying the number of transactions."""
    g = nx.DiGraph()
    g.add_nodes_from(range(graph.num_vertices))
    for u, v in zip(graph.src.tolist(), graph.dst.tolist()):
        if g.has_edge(u, v):
            g[u][v]["count"] += 1
        else:
            g.add_edge(u, v, count=1)
    return g


def draw_transaction_subgraph(
    graph: TransactionGraph,
    title: str,
    path: str | Path | None = None,
    labels: dict[int, str] | None = None,
    highlight: set[int] | None = None,
    layout: str = "spring",
    ax=None,
):
    """Static drawing of a small subgraph.

    Edge labels show the USD total and, for repeated pairs, the number of
    transactions. Vertices whose global id is in ``highlight`` are drawn in
    the laundering color.
    """
    if graph.num_vertices > 200:
        raise ValueError("too many vertices for a readable static drawing (max 200)")
    g = _collapsed_digraph(graph)
    if layout == "circular":
        # Place accounts around the circle in the order money first reaches
        # them (chronological when timestamps exist), so a cycle reads in order.
        order_key = graph.edge_data.get("timestamp", np.arange(graph.num_edges))
        seen: list[int] = []
        for e in np.argsort(order_key, kind="stable"):
            for v in (int(graph.src[e]), int(graph.dst[e])):
                if v not in seen:
                    seen.append(v)
        seen += [v for v in g.nodes if v not in seen]
        circle = nx.circular_layout(seen)
        pos = {v: circle[v] for v in seen}
    elif layout == "star":
        # Highest-degree account in the centre, all others around it.
        hub = int(np.argmax(graph.out_degrees() + graph.in_degrees()))
        pos = nx.shell_layout(g, nlist=[[hub], [v for v in g.nodes if v != hub]])
    else:
        pos = nx.spring_layout(g, seed=7, k=1.5 / np.sqrt(max(graph.num_vertices, 1)))

    own_fig = ax is None
    if own_fig:
        fig, ax = plt.subplots(figsize=(7, 5.5))
    highlight = highlight or set()
    node_colors = [LAUNDERING_COLOR if int(graph.vertex_ids[v]) in highlight else NORMAL_COLOR
                   for v in g.nodes]
    nx.draw_networkx_nodes(g, pos, ax=ax, node_size=260, node_color=node_colors,
                           edgecolors="white", linewidths=2)
    nx.draw_networkx_edges(g, pos, ax=ax, edge_color=TEXT_SECONDARY, width=1.2, arrowsize=14,
                           node_size=260, connectionstyle="arc3,rad=0.08")
    # Labels sit just outside each node (pushed away from the centre) so long ids stay readable.
    centre = np.mean(list(pos.values()), axis=0) if pos else np.zeros(2)
    label_pos = {}
    for v, p in pos.items():
        direction = p - centre
        norm = np.linalg.norm(direction)
        label_pos[v] = p + (direction / norm * 0.12 if norm > 1e-9 else np.array([0, -0.12]))
    nx.draw_networkx_labels(g, label_pos, labels=_account_labels(graph, labels), ax=ax,
                            font_size=7.5, font_color=TEXT)

    if "amount_usd" in graph.edge_data:
        totals: dict[tuple[int, int], float] = {}
        for u, v, a in zip(graph.src.tolist(), graph.dst.tolist(), graph.edge_data["amount_usd"].tolist()):
            totals[(u, v)] = totals.get((u, v), 0.0) + a
        edge_labels = {
            (u, v): f"${totals[(u, v)]:,.0f}" + (f" ({d['count']}x)" if d["count"] > 1 else "")
            for u, v, d in g.edges(data=True)
        }
        nx.draw_networkx_edge_labels(g, pos, edge_labels=edge_labels, ax=ax, font_size=6.5,
                                     font_color=TEXT_SECONDARY, bbox={"fc": "white", "ec": "none", "pad": 0.5})
    ax.set_title(title)
    ax.margins(0.12)  # room for the labels placed outside the nodes
    ax.axis("off")
    if path is not None and own_fig:
        fig.savefig(path)
    return ax


def subgraph_to_pyvis(
    graph: TransactionGraph,
    path: str | Path,
    labels: dict[int, str] | None = None,
    highlight: set[int] | None = None,
) -> Path:
    """Write an interactive HTML view of a subgraph. Hovering an edge shows each transaction."""
    from pyvis.network import Network

    net = Network(height="600px", width="100%", directed=True, cdn_resources="in_line")
    names = _account_labels(graph, labels)
    highlight = highlight or set()
    for v in range(graph.num_vertices):
        gid = int(graph.vertex_ids[v])
        net.add_node(v, label=names[v], title=f"account_id {gid}",
                     color=LAUNDERING_COLOR if gid in highlight else NORMAL_COLOR)
    frame = graph.edge_frame()
    for row in frame.itertuples(index=False):
        parts = [f"edge {row.edge_id}"]
        for col in ("timestamp", "amount_usd", "payment_format", "is_laundering"):
            if hasattr(row, col):
                val = getattr(row, col)
                parts.append(f"{col}: {val:,.2f}" if col == "amount_usd" else f"{col}: {val}")
        net.add_edge(int(row.src), int(row.dst), title="\n".join(parts), color=TEXT_SECONDARY)
    path = Path(path)
    # Write as UTF-8 explicitly: pyvis's own writer uses the OS default
    # encoding, which fails on Windows for the inlined JavaScript.
    path.write_text(net.generate_html(notebook=False), encoding="utf-8")
    return path
