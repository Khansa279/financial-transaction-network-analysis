import pandas as pd
import plotly.express as px
import streamlit as st

from app.common import load_json, load_table
from src.visualization.experiment_plots import growth_exponent
from src.visualization.network_plot import SERIES


def lines(frame, x, y, color, title, **kwargs):
    fig = px.line(frame, x=x, y=y, color=color, markers=True, title=title, color_discrete_sequence=SERIES, **kwargs)
    fig.update_layout(height=400, margin={"t": 50}, legend_title=None)
    # Label log axes at powers of ten only.
    fig.for_each_xaxis(lambda axis: axis.update(dtick=1) if axis.type == "log" else None)
    fig.for_each_yaxis(lambda axis: axis.update(dtick=1) if axis.type == "log" else None)
    return fig


st.title("Performance and evaluation")
st.caption("Saved measurements (median of 5 rounds). Nothing is measured while this page is open.")
speed, memory, cycles, quality = st.tabs(["Running time", "Memory", "Cycle search", "Match with the labels"])

with speed:
    source = st.radio("Graphs", ["Random graphs (E = 5V)", "IBM data"], horizontal=True)
    data = load_table("performance/scaling_real.csv" if source == "IBM data" else "performance/scaling_random.csv")
    st.plotly_chart(lines(data, "work", "seconds", "algorithm", "Running time against size (both axes logarithmic)",
                          log_x=True, log_y=True, labels={"work": "accounts + transactions read"}))
    st.dataframe(pd.DataFrame([{"algorithm": a, "growth exponent": round(growth_exponent(p.work, p.seconds), 2),
                                "seconds at largest size": round(p.seconds.iloc[-1], 2)}
                               for a, p in data.groupby("algorithm", sort=False)]), hide_index=True)
    st.write("An exponent of 1 means linear growth: twice the size, twice the time. An exponent of 2 would be quadratic.")

with memory:
    data = load_table("performance/scaling_random.csv")
    st.plotly_chart(lines(data, "work", "peak_mb", "algorithm", "Peak extra memory on random graphs",
                          log_x=True, log_y=True, labels={"work": "accounts + transactions read", "peak_mb": "MB"}))
    st.write("DFS needs more memory than BFS because its stack keeps the receiver list of every account on the "
             "current chain.")

with cycles:
    data = load_table("performance/cycle_length.csv")
    data["graph"] = data.graph.map({"random": "Random graph (1,000 accounts)", "real": "IBM data"})
    left, right = st.columns(2)
    left.plotly_chart(lines(data, "k", "cycles", "graph", "Cycles of at most k accounts", log_y=True))
    right.plotly_chart(lines(data, "k", "seconds", "graph", "Running time", log_y=True))
    st.write("On the random graph the number of cycles grows exponentially with k. On the IBM data the time hardly "
             "changes, because accounts inside the connected groups have few different receivers.")

with quality:
    result = load_json("evaluation.json")
    st.write("**Precision:** how much of what we flag is labelled. **Recall:** how much of what is labelled we flag. "
             "**F1:** the balance of both. The algorithms do not read the labels. The 96-hour window and the 12-account "
             "limit were chosen after seeing how long and large the labelled attempts are.")
    st.subheader("Cycles")
    table = pd.DataFrame(result["cycles"])
    st.dataframe(table, hide_index=True)
    before, after = table[table.min_accounts == 4].precision
    st.write("Checking the time order is what makes cycles useful: precision for cycles of 4 or more accounts rises "
             f"from {before:.2f} to {after:.2f}.")
    st.subheader("Review order")
    ranking = pd.DataFrame(result["ranking"])
    ranking["percent"] = 100 * ranking.precision
    fig = lines(ranking, "k", "percent", "ranking", "Accounts with a laundering label among the first k",
                log_x=True, labels={"percent": "% with a label", "k": "accounts reviewed"})
    fig.update_xaxes(tickvals=[50, 100, 500, 1000, 5000], ticktext=["50", "100", "500", "1,000", "5,000"])
    st.plotly_chart(fig)
    st.caption("The first 15 places of our score are very large accounts. All have a label, mostly because of their size.")
    st.subheader("Fans")
    st.dataframe(pd.DataFrame(result["fans"]), hide_index=True)
    st.subheader("Accounts")
    st.dataframe(pd.DataFrame(result["accounts"]), hide_index=True)
