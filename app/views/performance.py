"""Performance and Evaluation: saved measurements against theory, and detected patterns against the labels."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from app import theme
from app.charts import WORK, cycle_k_charts, heap_chart, scaling_chart
from app.common import load_json, load_table
from src.visualization.experiment_plots import growth_exponent

THEORY = {  # algorithm: (time complexity, expected log-log slope against V + E)
    "Graph construction": ("O(V + E) counting sort", 1.0),
    "BFS": ("O(V + E)", 1.0),
    "DFS": ("O(V + E)", 1.0),
    "Kosaraju": ("O(V + E)", 1.0),
    "Fan-out window": ("O(V + E log E)", 1.0),
}
SOURCES = {"Random graphs (E = 5V)": "performance/scaling_random.csv",
           "IBM network (first n transactions)": "performance/scaling_real.csv"}

theme.header("Performance & evaluation", "Saved measurements: median of 5 interleaved rounds. "
             "Nothing is re-measured while this page is open.", "Design and analysis")
runtime, theory, memory, cycles, topk, quality = st.tabs(
    ["Runtime", "Theory vs measured", "Memory", "Cycle search", "Top-k", "Evaluation"])

with runtime:
    source = st.radio("Graphs", list(SOURCES), horizontal=True, key="perf_source")
    data = load_table(SOURCES[source])
    theme.chart(scaling_chart(data, "seconds", "Running time against input size<br><sup>Same graphs for every "
                              "algorithm. They solve different problems, so compare growth, not values</sup>", "seconds"),
                key="perf_time")
    vary = load_table("performance/vary_v_or_e.csv")
    left, right = st.columns(2)
    for col, varied, other in ((left, "E", "V"), (right, "V", "E")):
        part = vary[vary.varied == varied]
        fixed = int(part[other].iloc[0])
        with col:
            theme.chart(scaling_chart(part, "seconds", f"Only {varied} grows ({other} = {fixed:,})", "seconds",
                                      x=varied, x_title=f"{varied} ({'transactions' if varied == 'E' else 'accounts'})",
                                      log=False), key=f"perf_vary_{varied}")

with theory:
    random, real = load_table(SOURCES["Random graphs (E = 5V)"]), load_table(SOURCES["IBM network (first n transactions)"])
    rows = []
    for name, (bound, slope) in THEORY.items():
        r, i = random[random.algorithm == name], real[real.algorithm == name]
        rows.append({"algorithm": name, "theory": bound, "expected slope": slope,
                     "measured slope, random": round(growth_exponent(r.work, r.seconds), 2),
                     "measured slope, IBM": round(growth_exponent(i.work, i.seconds), 2),
                     "full IBM network": theme.duration(i.seconds.iloc[-1])})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    theme.note("Slope of log(time) against log(work). 1 means linear: twice the work, twice the time. "
               "2 would be quadratic.")
    left, right = st.columns([1, 3])
    name = left.selectbox("Algorithm", list(THEORY), key="perf_theory_alg")
    graphs = left.radio("Graphs", list(SOURCES), key="perf_theory_src")
    part = load_table(SOURCES[graphs])
    part = part[part.algorithm == name].sort_values("work")
    c = float(np.median(part.seconds / part.work))  # constant that best fits time = c · work
    fig = go.Figure()
    fig.add_scatter(x=part.work, y=part.seconds, mode="lines+markers", name="measured",
                    line={"color": theme.ALGORITHM_COLORS[name], "width": 2}, marker={"size": 8})
    fig.add_scatter(x=part.work, y=c * part.work, mode="lines", name="c · (V + E), fitted constant",
                    line={"color": theme.MUTED, "width": 1.5, "dash": "dash"})
    fig.update_layout(title=f"{name}: measured time against a linear model", height=380)
    fig.update_xaxes(title_text=WORK, type="log", dtick=1, tickformat="~s")
    fig.update_yaxes(title_text="seconds (log scale)", type="log", dtick=1)
    with right:
        theme.chart(fig, key="perf_theory_fig")

with memory:
    data = load_table("performance/scaling_random.csv")
    theme.chart(scaling_chart(data, "peak_mb", "Peak extra memory against input size<br><sup>tracemalloc, random "
                              "graphs with E = 5V</sup>", "MB"), key="perf_mem")
    largest = data[data.V == data.V.max()].set_index("algorithm").peak_mb
    theme.note(f"At V = {data.V.max():,}: DFS {largest['DFS']:.0f} MB vs BFS {largest['BFS']:.0f} MB. The DFS stack "
               "keeps the remaining receiver list of every account on the current chain (O(V + E)); the BFS queue "
               "holds accounts only (O(V)).")

with cycles:
    count, seconds = cycle_k_charts(load_table("performance/cycle_length.csv"))
    left, right = st.columns(2)
    with left:
        theme.chart(count, key="perf_k_count")
    with right:
        theme.chart(seconds, key="perf_k_time")
    theme.note("Worst case O(V · dᵏ): exponential in k on the random graph. On the IBM network, Kosaraju leaves few "
               "accounts with few receivers, so the time stays flat.")

with topk:
    theme.chart(heap_chart(load_table("performance/heap_vs_sort.csv")), key="perf_heap")
    theme.note("Heap O(n log k) against sorting O(n log n). The heap wins for small k; for large k Python's sort, "
               "written in C, wins on constant factors.")

with quality:
    summary = load_json("dataset_summary.json")
    data, patterns = summary["dataset"], summary["patterns"]
    result = load_json("evaluation.json")
    theme.section("Two kinds of ground truth")
    cols = st.columns(4)
    cols[0].metric("Labelled transactions", f"{data['laundering_transactions']:,}",
                   help="is_laundering = 1 in the transaction file")
    cols[1].metric("In known attempts", f"{patterns['transactions_listed']:,}",
                   help=f"{patterns['attempts']} attempts in HI-Small_Patterns.txt")
    cols[2].metric("Labelled, no pattern type", f"{patterns['labelled_transactions_not_in_patterns']:,}")
    cols[3].metric("Accounts involved", f"{data['accounts_in_laundering']:,}",
                   help="Accounts that send or receive at least one labelled transaction")
    theme.note("Cycles and fans are scored against the attempts in the patterns file. Account rules and the ranking "
               "are scored against all labelled transactions. The algorithms never read the labels. The 96 h window "
               "and 12-account limit were chosen after looking at the attempts, so cycle recall may be optimistic.")

    theme.section("Cycles", "a found cycle counts as correct when it has the same set of accounts as a CYCLE attempt")
    table = pd.DataFrame(result["cycles"])
    table["case"] = table.method + ", " + table.min_accounts.astype(str) + "+ accounts"
    fig = go.Figure()
    for metric, colour, symbol in (("precision", theme.SERIES[0], "circle"), ("recall", theme.SERIES[1], "square"),
                                   ("f1", theme.SERIES[3], "diamond")):
        fig.add_bar(x=table.case, y=table[metric], name=metric.upper() if metric == "f1" else metric,
                    marker_color=colour, text=[f"{v:.2f}" for v in table[metric]], textposition="outside",
                    textfont={"size": 10, "color": theme.MUTED}, cliponaxis=False)
    fig.update_layout(title="Cycle detection against labelled CYCLE attempts<br><sup>The time-order check is what "
                            "makes cycles useful: it removes most loops that money could not have travelled</sup>",
                      barmode="group", height=420, margin={"t": 90})
    fig.update_yaxes(title_text="score", range=[0, 1.12])
    theme.chart(fig, key="perf_eval_cycles")
    st.dataframe(table[["method", "min_accounts", "found", "actual", "correct", "precision", "recall", "f1"]],
                 hide_index=True, width="stretch")

    theme.section("Fans", "is the centre of each labelled FAN-IN / FAN-OUT attempt among the flagged accounts?")
    fans = pd.DataFrame(result["fans"])
    fig = make_subplots(rows=1, cols=2, shared_yaxes=True, subplot_titles=("FAN-IN", "FAN-OUT"))
    for i, pattern in enumerate(("FAN-IN", "FAN-OUT"), start=1):
        part = fans[fans.pattern == pattern]
        for metric, colour, symbol in (("precision", theme.SERIES[0], "circle"), ("recall", theme.SERIES[1], "square")):
            fig.add_scatter(x=part.threshold, y=part[metric], mode="lines+markers", name=metric, legendgroup=metric,
                            showlegend=i == 1, line={"color": colour, "width": 2},
                            marker={"symbol": symbol, "size": 8}, row=1, col=i)
        fig.update_xaxes(title_text="minimum distinct partners in 96 h", row=1, col=i)
    fig.update_yaxes(title_text="score", row=1, col=1)
    fig.update_layout(title="Fan detection against labelled fan attempts<br><sup>Raising the threshold trades "
                            "recall for precision; precision stays low because ordinary accounts fan out too</sup>",
                      height=380, margin={"t": 90})
    fig.update_annotations(font={"size": 12, "color": theme.MUTED})
    theme.chart(fig, key="perf_eval_fans")

    theme.section("Accounts and ranking", f"against the {data['accounts_in_laundering']:,} accounts "
                  "in a labelled transaction")
    left, right = st.columns([1, 1])
    with left:
        st.dataframe(pd.DataFrame(result["accounts"])[["rule", "found", "correct", "precision", "recall", "f1"]],
                     hide_index=True, width="stretch")
    with right:
        ranking = pd.DataFrame(result["ranking"])
        fig = go.Figure()
        for (name, part), colour, symbol in zip(ranking.groupby("ranking", sort=False), theme.SERIES, theme.SYMBOLS):
            fig.add_scatter(x=part.k, y=100 * part.precision, mode="lines+markers", name=name,
                            line={"color": colour, "width": 2}, marker={"symbol": symbol, "size": 8},
                            hovertemplate=f"{name}<br>first %{{x:,}}: %{{y:.1f}}% labelled<extra></extra>")
        fig.update_layout(title="Precision of the first k accounts in each review order", height=360)
        fig.update_xaxes(title_text="accounts reviewed (k)", type="log", tickvals=[50, 100, 500, 1000, 5000],
                         ticktext=["50", "100", "500", "1,000", "5,000"])
        fig.update_yaxes(title_text="% in a labelled transaction", ticksuffix="%", rangemode="tozero")
        theme.chart(fig, key="perf_eval_rank")
        theme.note("The first places of our score are very large accounts, all labelled, mostly because of their size.")
