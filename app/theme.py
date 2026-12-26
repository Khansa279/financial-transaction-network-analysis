"""Visual identity of the app: colours, Plotly template, page styles and small layout pieces.

Only presentation lives here. No analysis is done in this file.
"""
from __future__ import annotations

from html import escape

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

# Surfaces and inks
BACKGROUND = "#151516"
SURFACE = "#1c1c1e"
RAISED = "#232325"
BORDER = "#2e2d2b"
GRID = "#2a2927"
TEXT = "#ece6da"
MUTED = "#9b958a"
FAINT = "#6e6a63"

# Meanings. Each colour has ONE job across the whole app.
SELECTED = "#e0ad4b"    # the account(s) the user chose
LAUNDERING = "#cf6450"  # a transaction the dataset labels as laundering
NORMAL = "#7d786f"      # an ordinary transaction or account
CONFIRMED = "#4fa274"   # a check that passed (time-ordered, exact match)

# Categorical series, in fixed order (validated for contrast on the dark surface;
# lines also get distinct marker symbols, so identity never rests on colour alone).
SERIES = ["#c48f2e", "#2ba3bb", "#cf6450", "#4fa274", "#c46b9e"]
SYMBOLS = ["circle", "square", "diamond", "triangle-up", "x"]

# Fixed colour per algorithm, so a series keeps its colour on every chart.
ALGORITHM_COLORS = {
    "BFS": SERIES[0], "DFS": SERIES[1], "Kosaraju": SERIES[2],
    "Fan-out window": SERIES[3], "Graph construction": SERIES[4],
}
ALGORITHM_SYMBOLS = dict(zip(ALGORITHM_COLORS, SYMBOLS))

pio.templates["ledger"] = go.layout.Template(layout=go.Layout(
    paper_bgcolor=SURFACE,
    plot_bgcolor=SURFACE,
    font={"family": "Segoe UI, Helvetica Neue, Arial, sans-serif", "color": MUTED, "size": 12},
    title={"font": {"color": TEXT, "size": 14}, "x": 0, "xanchor": "left", "y": 0.97, "yanchor": "top",
           "pad": {"l": 4}},
    colorway=SERIES,
    xaxis={"gridcolor": GRID, "linecolor": BORDER, "zerolinecolor": BORDER, "tickcolor": BORDER,
           "title": {"font": {"color": MUTED, "size": 12}}, "automargin": True},
    yaxis={"gridcolor": GRID, "linecolor": BORDER, "zerolinecolor": BORDER, "tickcolor": BORDER,
           "title": {"font": {"color": MUTED, "size": 12}}, "automargin": True},
    legend={"bgcolor": "rgba(0,0,0,0)", "font": {"color": TEXT, "size": 12}, "orientation": "h",
            "yanchor": "top", "y": -0.2, "xanchor": "left", "x": 0, "title": {"text": ""}},
    hoverlabel={"bgcolor": RAISED, "bordercolor": BORDER, "font": {"color": TEXT, "size": 12}},
    margin={"l": 10, "r": 16, "t": 56, "b": 10},
    bargap=0.28,
))
pio.templates.default = "ledger"

CSS = f"""
<style>
[data-testid="stHeader"] {{ background: transparent; }}
.block-container {{ padding-top: 3.4rem; padding-bottom: 3rem; max-width: 1500px; }}
h1, h2, h3 {{ letter-spacing: -0.01em; }}
[data-testid="stMetric"] {{ background: {SURFACE}; border: 1px solid {BORDER}; padding: 0.7rem 0.9rem; }}
[data-testid="stMetricLabel"] p {{ color: {MUTED}; font-size: 0.78rem; text-transform: uppercase;
    letter-spacing: 0.06em; }}
[data-testid="stMetricValue"] {{ font-variant-numeric: tabular-nums; }}
[data-testid="stPlotlyChart"] {{ border: 1px solid {BORDER}; }}
[data-testid="stSidebarNav"] a span {{ font-size: 0.92rem; }}
.page-head {{ border-bottom: 1px solid {BORDER}; padding-bottom: 0.7rem; margin-bottom: 1.1rem; }}
.page-head .eyebrow {{ color: {SELECTED}; font-size: 0.72rem; letter-spacing: 0.14em; text-transform: uppercase;
    margin-right: 0.8rem; }}
.page-head h1 {{ margin: 0.1rem 0 0.15rem 0; padding: 0; font-size: 1.65rem; color: {TEXT}; }}
.page-head .sub {{ color: {MUTED}; font-size: 0.9rem; }}
.section {{ color: {TEXT}; font-size: 0.8rem; letter-spacing: 0.1em; text-transform: uppercase;
    border-bottom: 1px solid {BORDER}; padding: 0.2rem 0 0.35rem 0; margin: 1.3rem 0 0.7rem 0; }}
.section span {{ color: {MUTED}; text-transform: none; letter-spacing: 0; margin-left: 0.6rem; font-size: 0.82rem; }}
.spec {{ display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); border: 1px solid {BORDER};
    background: {SURFACE}; margin-bottom: 0.9rem; }}
.spec > div {{ padding: 0.6rem 0.85rem; border-right: 1px solid {BORDER}; }}
.spec > div:last-child {{ border-right: none; }}
.spec .k {{ color: {MUTED}; font-size: 0.7rem; letter-spacing: 0.1em; text-transform: uppercase; }}
.spec .v {{ color: {TEXT}; font-size: 0.9rem; margin-top: 0.15rem; }}
.spec .v.mono {{ font-family: Consolas, 'Cascadia Mono', monospace; color: {SELECTED}; }}
.finding {{ border-left: 2px solid {SELECTED}; padding: 0.35rem 0 0.35rem 0.8rem; margin-bottom: 0.55rem;
    background: {SURFACE}; }}
.finding b {{ color: {TEXT}; font-variant-numeric: tabular-nums; }}
.finding div {{ color: {MUTED}; font-size: 0.86rem; }}
.legend {{ display: flex; flex-wrap: wrap; gap: 1.2rem; color: {MUTED}; font-size: 0.82rem; margin: 0.35rem 0; }}
.legend i {{ display: inline-block; vertical-align: middle; margin-right: 0.4rem; }}
.legend .dot {{ width: 11px; height: 11px; border-radius: 50%; }}
.legend .ring {{ width: 9px; height: 9px; border-radius: 50%; border: 2px solid {SELECTED}; background: {NORMAL}; }}
.legend .line {{ width: 20px; height: 0; border-top: 2px solid; }}
.idcard {{ border: 1px solid {BORDER}; background: {SURFACE}; padding: 0.7rem 0.9rem; margin-bottom: 0.8rem;
    display: flex; flex-wrap: wrap; gap: 2.2rem; }}
.idcard .k {{ color: {MUTED}; font-size: 0.7rem; letter-spacing: 0.1em; text-transform: uppercase; }}
.idcard .v {{ color: {TEXT}; font-size: 0.95rem; font-variant-numeric: tabular-nums; }}
.idcard .v.sel {{ color: {SELECTED}; font-weight: 600; }}
.algo {{ display: flex; flex-direction: column; gap: 0.35rem; min-height: 8.2rem; }}
.algo b {{ color: {TEXT}; }}
.algo .q {{ color: {MUTED}; font-size: 0.82rem; flex-grow: 1; }}
.algo .c {{ font-family: Consolas, 'Cascadia Mono', monospace; color: {SELECTED}; font-size: 0.85rem; }}
.note {{ color: {FAINT}; font-size: 0.8rem; margin-top: 0.2rem; }}
@media (max-width: 760px) {{ .spec {{ grid-template-columns: 1fr 1fr; }}
    .spec > div {{ border-bottom: 1px solid {BORDER}; }} .idcard {{ gap: 1rem; }} }}
</style>
"""


def apply() -> None:
    """Add the page styles. Call once per run, before drawing anything."""
    st.html(CSS)


def header(title: str, subtitle: str = "", eyebrow: str = "") -> None:
    tag = f'<span class="eyebrow">{escape(eyebrow)}</span>' if eyebrow else ""
    st.html(f'<div class="page-head"><h1>{escape(title)}</h1><div class="sub">{tag}{escape(subtitle)}</div></div>')


def section(title: str, note: str = "") -> None:
    st.html(f'<div class="section">{escape(title)}<span>{escape(note)}</span></div>')


def spec(items: dict[str, str], mono: tuple[str, ...] = ("Time", "Extra space")) -> None:
    """One row of labelled facts: problem, input, output, complexity."""
    cells = "".join(f'<div><div class="k">{escape(k)}</div><div class="v{" mono" if k in mono else ""}">'
                    f'{escape(v)}</div></div>' for k, v in items.items())
    st.html(f'<div class="spec" style="grid-template-columns: repeat({len(items)}, minmax(0, 1fr))">{cells}</div>')


def finding(value: str, text: str) -> None:
    st.html(f'<div class="finding"><b>{escape(value)}</b><div>{escape(text)}</div></div>')


def id_card(items: dict[str, str], selected: str | None = None) -> None:
    cells = "".join(f'<div><div class="k">{escape(k)}</div><div class="v{" sel" if k == selected else ""}">'
                    f'{escape(v)}</div></div>' for k, v in items.items())
    st.html(f'<div class="idcard">{cells}</div>')


def algorithm_tile(name: str, question: str, complexity: str) -> None:
    st.html(f'<div class="algo"><b>{escape(name)}</b><div class="q">{escape(question)}</div>'
            f'<div class="c">{escape(complexity)}</div></div>')


def note(text: str) -> None:
    st.html(f'<div class="note">{escape(text)}</div>')


def graph_legend(*keys: str) -> None:
    """Legend for network drawings. Keys: selected, account, labelled, normal, level."""
    parts = {
        "selected": f'<span><i class="dot" style="background:{SELECTED}"></i>selected account</span>',
        "account": f'<span><i class="dot" style="background:{NORMAL}"></i>account</span>',
        "labelled": f'<span><i class="line" style="border-color:{LAUNDERING};border-top-width:3px"></i>'
                    'has a laundering-labelled transaction</span>',
        "normal": f'<span><i class="line" style="border-color:{NORMAL};border-top-width:1px"></i>'
                  'no labelled transaction</span>',
        "level": f'<span><i class="dot" style="background:{SERIES[1]}"></i>ring = transfers from the start</span>',
        "sender": f'<span>left column: pays the selected account</span>',
        "receiver": f'<span>right column: is paid by it</span>',
    }
    st.html('<div class="legend">' + "".join(parts[k] for k in keys) + "</div>")


def chart(fig: go.Figure, key: str | None = None, **kwargs):
    """Show a Plotly figure with the app template (not Streamlit's own chart theme)."""
    return st.plotly_chart(fig, theme=None, width="stretch", key=key, config={"displaylogo": False}, **kwargs)


def duration(seconds: float) -> str:
    if seconds >= 1:
        return f"{seconds:.2f} s"
    if seconds >= 0.001:
        return f"{seconds * 1000:.1f} ms"
    return f"{seconds * 1e6:.0f} µs"
