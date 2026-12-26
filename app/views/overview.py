import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from app import theme
from app.common import load_json
from app.lab_catalog import ALGORITHMS

summary = load_json("dataset_summary.json")
found = load_json("pattern_summary.json")
evaluation = load_json("evaluation.json")
raw, data, graph_info, patterns = summary["raw"], summary["dataset"], summary["graph"], summary["patterns"]

first, last = pd.Timestamp(raw["timestamp_min"]), pd.Timestamp(raw["timestamp_max"])
theme.header("Transaction network overview",
             f"{first:%d %b} – {last:%d %b %Y} · accounts are vertices, transactions are directed edges",
             "IBM AML HI-Small")

cols = st.columns(4)
cols[0].metric("Transactions", f"{graph_info['num_edges']:,}")
cols[1].metric("Accounts", f"{graph_info['num_vertices']:,}")
cols[2].metric("Labelled laundering", f"{data['laundering_transactions']:,}",
               help="Transactions with is_laundering = 1 in the transaction file.")
cols[3].metric("Known pattern attempts", f"{patterns['attempts']:,}",
               help="Attempts listed in HI-Small_Patterns.txt, each with a pattern type.")
theme.note(f"Ground truth: {data['laundering_transactions']:,} labelled transactions = "
           f"{patterns['transactions_listed']:,} inside the {patterns['attempts']} known attempts + "
           f"{patterns['labelled_transactions_not_in_patterns']:,} with no pattern type. "
           f"{100 * data['laundering_rate']:.2f}% of all transactions carry the label.")

# ---------------------------------------------------------------- activity and payment formats
days = pd.DataFrame({"all": data["transactions_per_day"], "labelled": data["laundering_per_day"]}).fillna(0)
days.index = pd.to_datetime(days.index)
left, right = st.columns([3, 2])
with left:
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.1, row_heights=[0.55, 0.45],
                        subplot_titles=("All transactions", "Laundering-labelled transactions"))
    fig.add_bar(x=days.index, y=days["all"], marker_color=theme.NORMAL, name="all",
                hovertemplate="%{x|%d %b}: %{y:,} transactions<extra></extra>", row=1, col=1)
    fig.add_bar(x=days.index, y=days["labelled"], marker_color=theme.LAUNDERING, name="labelled",
                hovertemplate="%{x|%d %b}: %{y:,} labelled<extra></extra>", row=2, col=1)
    fig.update_layout(title="Transactions per day<br><sup>Normal activity almost stops after 10 Sep; "
                            "labelled attempts already under way continue</sup>",
                      height=400, showlegend=False, margin={"t": 78})
    fig.update_annotations(font={"size": 12, "color": theme.MUTED}, x=0, xanchor="left")
    fig.update_yaxes(title_text="per day", tickformat="~s")
    fig.update_xaxes(tickformat="%d %b", dtick=2 * 86_400_000, row=2, col=1)
    theme.chart(fig)

with right:
    formats = pd.DataFrame({"all": data["payment_formats"], "labelled": data["laundering_by_format"]}).fillna(0)
    share = (100 * formats / formats.sum()).sort_values("all")
    fig = go.Figure()
    fig.add_bar(y=share.index, x=share["all"], orientation="h", name="share of all transactions",
                marker_color=theme.NORMAL, customdata=formats.loc[share.index, "all"],
                hovertemplate="%{y}: %{x:.1f}% of all (%{customdata:,})<extra></extra>")
    fig.add_bar(y=share.index, x=share["labelled"], orientation="h", name="share of labelled",
                marker_color=theme.LAUNDERING, customdata=formats.loc[share.index, "labelled"],
                hovertemplate="%{y}: %{x:.1f}% of labelled (%{customdata:,})<extra></extra>")
    ach = share.loc["ACH"]
    fig.update_layout(title=f"Payment formats<br><sup>ACH carries {ach['labelled']:.0f}% of labelled "
                            f"transactions but {ach['all']:.0f}% of all</sup>",
                      barmode="group", height=400, margin={"t": 78}, bargap=0.25, bargroupgap=0.08)
    fig.update_xaxes(title_text="% of transactions", ticksuffix="%")
    theme.chart(fig)

# ---------------------------------------------------------------- patterns and findings
left, right = st.columns([2, 3])
with left:
    attempts = pd.DataFrame({"attempts": patterns["attempts_by_type"],
                             "transactions": patterns["transactions_by_type"]}).sort_values("attempts")
    fig = go.Figure(go.Bar(y=attempts.index, x=attempts.attempts, orientation="h", marker_color=theme.LAUNDERING,
                           text=[f"{a} · {t:,} tx" for a, t in zip(attempts.attempts, attempts.transactions)],
                           textposition="outside", textfont={"color": theme.MUTED, "size": 11},
                           hovertemplate="%{y}: %{x} attempts<extra></extra>", cliponaxis=False))
    fig.update_layout(title=f"Known attempts by pattern type<br><sup>{patterns['attempts']} attempts, "
                            f"{patterns['transactions_listed']:,} transactions (patterns file)</sup>",
                      height=400, margin={"t": 78, "r": 70})
    fig.update_xaxes(title_text="attempts")
    theme.chart(fig)

with right:
    theme.section("Key findings", "computed from the saved results")
    cycles = {(r["method"], r["min_accounts"]): r for r in evaluation["cycles"]}
    loose, strict = cycles[("all loops", 4)], cycles[("time-ordered", 4)]
    comps = found["components"]
    ranking = {(r["ranking"], r["k"]): r for r in evaluation["ranking"]}
    fans = {(r["pattern"], r["threshold"]): r for r in evaluation["fans"]}
    fan_in = fans[("FAN-IN", found["settings"]["fan_threshold"])]
    theme.finding(f"{found['cycles']['total']:,} loops → {found['cycles']['time_ordered']:,} time-ordered",
                  f"Cycle search (≤ {found['settings']['max_cycle_length']} accounts) followed by the greedy time "
                  f"check (≤ {found['settings']['window_hours']} h). For cycles of 4+ accounts, precision against "
                  f"labelled attempts rises from {loose['precision']:.3f} to {strict['precision']:.2f}.")
    theme.finding(f"{comps['with_2_or_more_accounts']:,} of {comps['total']:,} strongly connected groups "
                  "have 2+ accounts",
                  f"Kosaraju shows that the cycle search can ignore every other account. "
                  f"The largest group has {comps['largest'][0]:,} accounts.")
    theme.finding(f"{100 * ranking[('our score', 50)]['precision']:.0f}% vs "
                  f"{100 * ranking[('most transactions', 50)]['precision']:.0f}% in the first 50",
                  "Share of accounts in a labelled transaction: pattern score (heap top-k) "
                  "against simply ranking by number of transactions.")
    theme.finding(f"Fan-in ≥ {found['settings']['fan_threshold']}: recall {fan_in['recall']:.2f}, "
                  f"precision {fan_in['precision']:.3f}",
                  f"{fan_in['found']:,} accounts receive from many partners within "
                  f"{found['settings']['window_hours']} h; most are ordinary, so a fan alone is a weak signal.")

# ---------------------------------------------------------------- entry to the Algorithm Lab
theme.section("Algorithm Lab", "run any implemented algorithm on this network")
cols = st.columns(len(ALGORITHMS))
for col, (name, info) in zip(cols, ALGORITHMS.items()):
    with col.container(border=True):
        theme.algorithm_tile(name, info["problem"], info["time"])
        if st.button("Open", key=f"open_{name}", width="stretch"):
            st.session_state["lab_algorithm"] = name
            st.switch_page("views/algorithms.py")
