"""Account Investigation: the review queue (heap top-k) and everything about one account."""
import numpy as np
import pandas as pd
import streamlit as st

from app import theme
from app.common import account_card, load_graph, load_table, pattern_attempts, pick_account, show_transactions
from src.analysis.account_ranking import FAN_THRESHOLD, MIN_CYCLE_LENGTH, WINDOW_HOURS, explain, rank_accounts
from src.visualization.interactive import graph_of_edges, network_figure

theme.header("Account investigation", "Review queue from the pattern score, and the evidence behind each account",
             "Investigation")
table = load_table("account_indicators.parquet")

# ---------------------------------------------------------------- review queue
theme.section("Review queue", "min-heap top-k: highest score first, ties broken by USD moved")
left, right = st.columns([1, 2])
k = left.slider("Accounts in the queue", 10, 100, 20, step=10, key="inv_k")
hide = right.toggle("Leave out very large accounts (> 5,000 transactions)", key="inv_hide",
                    help="Their size alone makes them look like fans.")
ranked = rank_accounts(table[table.n_in + table.n_out <= 5000] if hide else table, k)
queue = st.dataframe(
    ranked[["rank", "account_id", "score", "cycles", "fan_in", "fan_out", "usd_in", "usd_out", "reason"]],
    hide_index=True, width="stretch", height=280, on_select="rerun", selection_mode="single-row", key="inv_queue",
    column_config={"account_id": "account", "cycles": "time-ordered cycles", "fan_in": "fan-in partners",
                   "fan_out": "fan-out partners",
                   "usd_in": st.column_config.NumberColumn("USD received", format="compact"),
                   "usd_out": st.column_config.NumberColumn("USD sent", format="compact")})
theme.note(f"Score: 1 point for each of (1) on a time-ordered cycle of {MIN_CYCLE_LENGTH}+ accounts, (2) received from "
           f"{FAN_THRESHOLD}+ accounts within {WINDOW_HOURS} h, (3) paid {FAN_THRESHOLD}+ accounts within "
           f"{WINDOW_HOURS} h. It orders the review; it is not a probability of laundering. Select a row to open it.")
rows = queue.selection.rows if queue is not None else []
if rows and st.session_state.get("inv_last_row") != rows[0]:
    st.session_state["inv_last_row"] = rows[0]
    st.session_state["inv_goto"] = int(ranked.account_id[rows[0]])

# ---------------------------------------------------------------- one account
theme.section("Account")
account = pick_account("inv")
row = next(table.loc[[account]].itertuples())
usd = table.usd_in + table.usd_out
better = (table.score > row.score) | ((table.score == row.score) & (usd > row.usd_in + row.usd_out))
account_card(account, **{"Score": f"{row.score} of 3", "Rank": f"{int(better.sum()) + 1:,} of {len(table):,}"})

left, right = st.columns([2, 3])
with left:
    theme.section("Why this score")
    indicators = pd.DataFrame([
        {"indicator": f"Time-ordered cycles ({MIN_CYCLE_LENGTH}+ accounts)", "value": row.cycles,
         "rule": "≥ 1", "points": int(row.cycles > 0)},
        {"indicator": f"Fan-in partners in {WINDOW_HOURS} h", "value": row.fan_in,
         "rule": f"≥ {FAN_THRESHOLD}", "points": int(row.fan_in >= FAN_THRESHOLD)},
        {"indicator": f"Fan-out partners in {WINDOW_HOURS} h", "value": row.fan_out,
         "rule": f"≥ {FAN_THRESHOLD}", "points": int(row.fan_out >= FAN_THRESHOLD)},
    ])
    st.dataframe(indicators, hide_index=True, width="stretch")
    st.caption(explain(row).capitalize() + ".")

    graph = load_graph()
    out_ids, in_ids = graph.out_edge_ids(account), graph.in_edge_ids(account)
    out_ids, in_ids = out_ids[graph.dst[out_ids] != account], in_ids[graph.src[in_ids] != account]
    both = np.concatenate([out_ids, in_ids])
    amount, bad = graph.edge_data["amount_usd"], graph.edge_data["is_laundering"]
    theme.section("Activity", "self-transfers left out")
    a, b = st.columns(2)
    a.metric("Sent", f"{len(out_ids):,} · ${amount[out_ids].sum():,.0f}")
    b.metric("Received", f"{len(in_ids):,} · ${amount[in_ids].sum():,.0f}")
    a.metric("Accounts paid", f"{len(np.unique(graph.dst[out_ids])):,}")
    b.metric("Paid by", f"{len(np.unique(graph.src[in_ids])):,}")

    theme.section("Pattern involvement")
    cycles = load_table("time_ordered_cycles.csv")
    on = cycles[[str(account) in accs.split() for accs in cycles.accounts]]
    attempts = pattern_attempts()
    mine = attempts[(attempts.src_id == account) | (attempts.dst_id == account)]
    st.markdown(f"- On **{len(on)}** time-ordered cycle(s) found by the cycle search"
                + (f" (sizes {', '.join(map(str, sorted(on.length.unique())))})" if len(on) else ""))
    st.markdown(f"- Dataset label: **{int(bad[both].sum())}** of its {len(both):,} transactions are labelled "
                "laundering (not used by the score)")
    if len(mine):
        kinds = mine.groupby("pattern_type").attempt_id.nunique()
        st.markdown("- In known attempts: " + ", ".join(f"**{n}** {kind}" for kind, n in kinds.items()))
    else:
        st.markdown("- Not part of any known attempt in the patterns file")

with right:
    theme.section("Connected accounts", "largest 12 partners on each side")
    frame = pd.DataFrame({"partner": np.concatenate([graph.dst[out_ids], graph.src[in_ids]]),
                          "usd": amount[both], "side": ["out"] * len(out_ids) + ["in"] * len(in_ids), "id": both})
    top = frame.groupby(["side", "partner"]).usd.sum().reset_index().sort_values("usd", ascending=False)
    keep = pd.concat([top[top.side == "out"].head(12), top[top.side == "in"].head(12)])
    drawn = frame.merge(keep[["side", "partner"]], on=["side", "partner"]).id.to_numpy()
    if len(drawn):
        theme.chart(network_figure(graph_of_edges(graph, drawn), highlight=[account], flow_centre=account,
                                   height=520), key="inv_fig")
        theme.graph_legend("selected", "account", "labelled", "normal", "sender", "receiver")
    else:
        st.info("This account only transfers to itself.")

theme.section("Transactions")
out_tab, in_tab = st.tabs([f"Outgoing · {len(out_ids):,}", f"Incoming · {len(in_ids):,}"])
with in_tab:
    show_transactions(graph, in_ids)
with out_tab:
    show_transactions(graph, out_ids)
