import streamlit as st

from app.common import account_title, load_table
from src.analysis.account_ranking import FAN_THRESHOLD, MIN_CYCLE_LENGTH, WINDOW_HOURS, explain, rank_accounts

st.title("Account ranking")
st.write(f"""One point for each structure an account takes part in:
- a time-ordered **cycle** of {MIN_CYCLE_LENGTH} or more accounts,
- **fan-in**: received from {FAN_THRESHOLD} or more accounts within {WINDOW_HOURS} hours,
- **fan-out**: paid {FAN_THRESHOLD} or more accounts within {WINDOW_HOURS} hours.

Equal scores are ordered by total USD moved. The score is a review order, **not a probability of fraud**.""")

table = load_table("account_indicators.parquet")
left, right = st.columns(2)
k = left.slider("Accounts to show", 10, 100, 20, step=10)
hide = right.toggle("Leave out very large accounts (over 5,000 transactions)",
                    help="Their size alone makes them look like fans.")
ranked = rank_accounts(table[table.n_in + table.n_out <= 5000] if hide else table, k)
st.dataframe(ranked[["rank", "account_id", "score", "reason", "n_in", "n_out", "usd_in", "usd_out"]],
             hide_index=True, width="stretch",
             column_config={"account_id": "account", "n_in": "received", "n_out": "sent",
                            "usd_in": st.column_config.NumberColumn("USD received", format="compact"),
                            "usd_out": st.column_config.NumberColumn("USD sent", format="compact")})

st.subheader("Why is this account here?")
text = st.text_input("Account ID", value=str(ranked.account_id[0])).strip()
if not text.isdecimal() or int(text) >= len(table):
    st.warning(f"Enter an account ID from 0 to {len(table) - 1:,}.")
    st.stop()
row = next(table.loc[[int(text)]].itertuples())
account_title(int(text))
cols = st.columns(4)
cols[0].metric("Score", f"{row.score} of 3")
cols[1].metric("Time-ordered cycles", f"{row.cycles:,}", help="1 point if at least 1")
cols[2].metric("Fan-in partners", f"{row.fan_in:,}", help=f"1 point from {FAN_THRESHOLD}")
cols[3].metric("Fan-out partners", f"{row.fan_out:,}", help=f"1 point from {FAN_THRESHOLD}")
st.write("**Reason:** " + explain(row))
