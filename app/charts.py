"""Chart builders for the saved benchmark results, shared by the Algorithm Lab and the Performance page."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from app import theme

WORK = "work: accounts + transactions read"


def _log_ticks(fig: go.Figure) -> None:
    fig.update_xaxes(type="log", dtick=1, tickformat="~s")
    fig.update_yaxes(type="log", dtick=1)


def scaling_chart(data: pd.DataFrame, y: str, title: str, unit: str, x: str = "work",
                  x_title: str = WORK, log: bool = True) -> go.Figure:
    """One line per algorithm. Colours and marker symbols are fixed per algorithm."""
    fig = go.Figure()
    for name, part in data.groupby("algorithm", sort=False):
        part = part.sort_values(x)
        fig.add_scatter(x=part[x], y=part[y], mode="lines+markers", name=name,
                        line={"color": theme.ALGORITHM_COLORS.get(name), "width": 2},
                        marker={"symbol": theme.ALGORITHM_SYMBOLS.get(name), "size": 8},
                        hovertemplate=f"{name}<br>{x} %{{x:,}}<br>%{{y:.3g}} {unit}<extra></extra>")
    fig.update_layout(title=title, height=380)
    fig.update_xaxes(title_text=x_title)
    fig.update_yaxes(title_text=unit + (" (log scale)" if log else ""))
    if log:
        _log_ticks(fig)
    return fig


def heap_chart(data: pd.DataFrame) -> go.Figure:
    """Heap against sort, one panel per input size n."""
    sizes = sorted(data.n.unique())
    fig = make_subplots(rows=1, cols=len(sizes), shared_yaxes=True,
                        subplot_titles=[f"n = {n:,}" for n in sizes], horizontal_spacing=0.04)
    for i, n in enumerate(sizes, start=1):
        part = data[data.n == n]
        for column, name, colour, symbol in (("heap_seconds", "min-heap top-k", theme.SERIES[0], "circle"),
                                             ("sort_seconds", "full sort", theme.SERIES[1], "square")):
            fig.add_scatter(x=part.k, y=part[column], mode="lines+markers", name=name, legendgroup=name,
                            showlegend=i == 1, line={"color": colour, "width": 2},
                            marker={"symbol": symbol, "size": 8}, row=1, col=i,
                            hovertemplate=f"{name}<br>k = %{{x:,}}<br>%{{y:.3g}} s<extra></extra>")
        fig.update_xaxes(type="log", dtick=1, title_text="k", row=1, col=i)
    fig.update_yaxes(type="log", dtick=1, title_text="seconds (log scale)", row=1, col=1)
    fig.update_yaxes(type="log", dtick=1)
    fig.update_layout(title="Top-k selection time against k", height=360)
    fig.update_annotations(font={"size": 12, "color": theme.MUTED})
    return fig


def cycle_k_charts(data: pd.DataFrame) -> tuple[go.Figure, go.Figure]:
    names = {"random": "random graph (1,000 V, 3,000 E)", "real": "IBM network (full)"}
    figs = []
    for y, title, unit in (("cycles", "Cycles with at most k accounts", "cycles"),
                           ("seconds", "Cycle search time", "seconds")):
        fig = go.Figure()
        for (graph, part), colour, symbol in zip(data.groupby("graph", sort=False), theme.SERIES, theme.SYMBOLS):
            fig.add_scatter(x=part.k, y=part[y], mode="lines+markers", name=names.get(graph, graph),
                            line={"color": colour, "width": 2}, marker={"symbol": symbol, "size": 8},
                            hovertemplate=f"k = %{{x}}<br>%{{y:,.3g}} {unit}<extra></extra>")
        fig.update_layout(title=title, height=360)
        fig.update_xaxes(title_text="k (most accounts per cycle)", dtick=1)
        fig.update_yaxes(title_text=f"{unit} (log scale)", type="log", dtick=1)
        figs.append(fig)
    return figs[0], figs[1]
