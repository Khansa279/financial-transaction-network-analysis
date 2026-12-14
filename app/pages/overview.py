import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from app.common import load_graph, load_json
from src.visualization.network_plot import LAUNDERING_COLOR, NORMAL_COLOR

st.title("Dataset overview")
st.write("IBM AML HI-Small: synthetic bank transactions. Each account is a point in our network, "
         "and each transaction is an arrow from sender to receiver.")

summary = load_json("dataset_summary.json")
data, graph_info, patterns = summary["dataset"], summary["graph"], summary["patterns"]

cols = st.columns(4)
cols[0].metric("Transactions", f"{graph_info['num_edges']:,}")
cols[1].metric("Accounts", f"{graph_info['num_vertices']:,}")
cols[2].metric("Labelled as laundering", f"{data['laundering_transactions']:,}")
cols[3].metric("Share labelled", f"{100 * data['laundering_rate']:.2f}%")


def bars(values: dict, title: str, color: str, unit: str):
    frame = pd.DataFrame({"name": list(values), unit: list(values.values())}).sort_values(unit)
    fig = px.bar(frame, x=unit, y="name", orientation="h", title=title, color_discrete_sequence=[color])
    fig.update_layout(yaxis_title=None, height=340, margin={"t": 50, "b": 10})
    return fig


left, right = st.columns(2)
left.plotly_chart(bars(data["payment_formats"], "Transactions by payment format", NORMAL_COLOR, "transactions"))
right.plotly_chart(bars(data["laundering_by_format"], "Labelled transactions by payment format", LAUNDERING_COLOR,
                        "transactions"))


@st.cache_data(show_spinner=False)
def amount_histogram() -> pd.DataFrame:
    amounts = load_graph().edge_data["amount_usd"]
    counts, _ = np.histogram(np.log10(amounts), bins=np.arange(-5, 12))
    return pd.DataFrame({"amount": [f"10^{p}" for p in range(-5, 11)], "transactions": counts})


left, right = st.columns(2)
fig = px.bar(amount_histogram(), x="amount", y="transactions", title="Transaction amounts",
             color_discrete_sequence=[NORMAL_COLOR])
fig.update_layout(xaxis_title="USD, from this value up to 10 times as much", height=340, margin={"t": 50})
left.plotly_chart(fig)
right.plotly_chart(bars(patterns["attempts_by_type"], "Labelled laundering attempts by pattern", LAUNDERING_COLOR,
                        "attempts"))

days = pd.DataFrame({"transactions": data["transactions_per_day"], "labelled": data["laundering_per_day"]}).fillna(0)
days.index = pd.to_datetime(days.index)
left, right = st.columns(2)
for col, name, title, color in ((left, "transactions", "All transactions per day", NORMAL_COLOR),
                                (right, "labelled", "Labelled transactions per day", LAUNDERING_COLOR)):
    fig = px.line(days, y=name, title=title, markers=True, color_discrete_sequence=[color])
    fig.update_layout(xaxis_title=None, yaxis_title="transactions", height=300, margin={"t": 50})
    fig.update_yaxes(rangemode="tozero")
    col.plotly_chart(fig)
st.caption("Normal activity almost stops after 10 September, while labelled attempts that had already started continue. "
           "This comes from how the dataset was generated.")
