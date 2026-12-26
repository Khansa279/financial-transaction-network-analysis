"""Compare detected patterns with the dataset's laundering labels.

Run from the project root, after src.analysis.account_ranking:

    python -m src.analysis.evaluation

    precision = correct findings / all findings       (how often are we right?)
    recall    = correct findings / all labelled cases (how much do we catch?)
    F1        = balance of the two

The labels are used ONLY here, never to detect anything. These numbers measure
how well a network pattern matches the labels, not whether somebody is guilty.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.algorithms.cycles import find_cycles
from src.algorithms.heap import top_k
from src.graph.transaction_graph import load_transaction_graph

from .account_ranking import FAN_THRESHOLD, MAX_CYCLE_LENGTH, WINDOW_HOURS, time_ordered_cycles

ROOT = Path(__file__).resolve().parents[2]


def scores(found: set, actual: set) -> dict:
    """Precision, recall and F1 of a set of findings."""
    correct = len(found & actual)
    precision = correct / len(found) if found else 0.0
    recall = correct / len(actual) if actual else 0.0
    f1 = 2 * precision * recall / (precision + recall) if correct else 0.0
    return {"found": len(found), "actual": len(actual), "correct": correct,
            "precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4)}


def evaluate_cycles(loops, ordered, attempts: pd.DataFrame) -> list[dict]:
    """Cycles count as the same when they involve exactly the same accounts."""
    labelled = {frozenset(a.src_id) for _, a in attempts[attempts.pattern_type == "CYCLE"].groupby("attempt_id")}
    rows = []
    for name, cycles in (("all loops", loops), ("time-ordered", [c for c, _ in ordered])):
        found = {frozenset(c) for c in cycles}
        for smallest in (2, 3, 4):
            rows.append({"method": name, "min_accounts": smallest,
                         **scores({c for c in found if len(c) >= smallest},
                                  {c for c in labelled if len(c) >= smallest})})
    return rows


EXACT, SAME_ACCOUNTS, NO_MATCH = "exact transactions", "same accounts only", "no labelled attempt"


def cycle_match_types(cycles: pd.DataFrame, attempts: pd.DataFrame) -> list[str]:
    """How each found cycle relates to the labelled CYCLE attempts.

    ``cycles`` has space-separated ``accounts`` and ``tx_ids`` (as in
    results/time_ordered_cycles.csv). ``attempts`` has attempt_id,
    pattern_type, tx_id and src_id.

    * exact transactions: the trip uses exactly the transactions of one attempt;
    * same accounts only: same set of accounts as an attempt, but at least one
      chosen transaction differs (e.g. a parallel transfer in the same minute);
    * no labelled attempt: no CYCLE attempt has this set of accounts.
    """
    attempts = attempts[attempts.pattern_type.astype(str) == "CYCLE"]
    by_accounts: dict[frozenset, set[frozenset]] = {}
    for _, attempt in attempts.groupby("attempt_id"):
        accounts = frozenset(attempt.src_id.astype(int).tolist())
        by_accounts.setdefault(accounts, set()).add(frozenset(attempt.tx_id.astype(int).tolist()))
    kinds = []
    for accounts, tx_ids in zip(cycles.accounts, cycles.tx_ids):
        trips = by_accounts.get(frozenset(map(int, str(accounts).split())))
        if trips is None:
            kinds.append(NO_MATCH)
        else:
            kinds.append(EXACT if frozenset(map(int, str(tx_ids).split())) in trips else SAME_ACCOUNTS)
    return kinds


def evaluate_fans(table: pd.DataFrame, attempts: pd.DataFrame) -> list[dict]:
    """Is the centre of each labelled fan among the accounts we flag?"""
    rows = []
    for pattern, column, centre in (("FAN-IN", "fan_in", "dst_id"), ("FAN-OUT", "fan_out", "src_id")):
        labelled = set(attempts.loc[attempts.pattern_type == pattern, centre])
        for threshold in (2, 3, 5, 10, 15, 20):
            found = set(table.account_id[table[column] >= threshold])
            rows.append({"pattern": pattern, "threshold": threshold, **scores(found, labelled)})
    return rows


def evaluate_accounts(table: pd.DataFrame, labelled: set) -> list[dict]:
    """Does each rule pick accounts that take part in any labelled transaction?"""
    rules = {
        "on a time-ordered cycle (3+)": table.cycles > 0,
        f"fan-in >= {FAN_THRESHOLD}": table.fan_in >= FAN_THRESHOLD,
        f"fan-out >= {FAN_THRESHOLD}": table.fan_out >= FAN_THRESHOLD,
        "score >= 1": table.score >= 1,
        "score >= 2": table.score >= 2,
        "every account (baseline)": table.score >= 0,
    }
    return [{"rule": name, **scores(set(table.account_id[mask]), labelled)} for name, mask in rules.items()]


def evaluate_ranking(table: pd.DataFrame, labelled: set) -> list[dict]:
    """Share of labelled accounts among the first k, for our ranking and two simple ones."""
    usd = table.usd_in + table.usd_out
    rankings = {
        "our score": zip(table.score, usd, table.account_id),
        "most transactions": zip(table.n_in + table.n_out, usd, table.account_id),
        "most USD moved": zip(usd, table.account_id),
    }
    rows = []
    for name, items in rankings.items():
        first = [item[-1] for item in top_k(items, 5_000)]
        for k in (50, 100, 500, 1_000, 5_000):
            correct = sum(a in labelled for a in first[:k])
            rows.append({"ranking": name, "k": k, "correct": correct, "precision": round(correct / k, 4)})
    return rows


def main() -> None:
    processed = ROOT / "data" / "processed"
    table = pd.read_parquet(processed / "account_indicators.parquet")
    tx = pd.read_parquet(processed / "transactions.parquet", columns=["tx_id", "src_id", "dst_id", "is_laundering"])
    attempts = pd.read_parquet(processed / "pattern_transactions.parquet")[["attempt_id", "pattern_type", "tx_id"]]
    attempts = attempts.astype({"pattern_type": str, "tx_id": "int64"}).merge(tx, on="tx_id")
    bad = tx[tx.is_laundering == 1]
    labelled = set(bad.src_id) | set(bad.dst_id)

    graph = load_transaction_graph(processed, ("timestamp",))
    loops = find_cycles(graph, MAX_CYCLE_LENGTH)
    ordered = time_ordered_cycles(graph, loops, WINDOW_HOURS)

    # Time-ordered cycles (3+) where every step has a labelled transaction, whatever its pattern type.
    labelled_pairs = set(zip(bad.src_id, bad.dst_id))
    big = [c for c, _ in ordered if len(c) >= 3]
    fully = sum(all((c[i], c[(i + 1) % len(c)]) in labelled_pairs for i in range(len(c))) for c in big)

    result = {
        "cycles": evaluate_cycles(loops, ordered, attempts),
        "time_ordered_cycles_3plus": {"total": len(big), "every_step_has_a_labelled_transaction": fully},
        "fans": evaluate_fans(table, attempts),
        "accounts": evaluate_accounts(table, labelled),
        "ranking": evaluate_ranking(table, labelled),
    }
    for name in ("cycles", "fans", "accounts", "ranking"):
        print(f"\n{name}\n{pd.DataFrame(result[name]).to_string(index=False)}")
    print(result["time_ordered_cycles_3plus"])
    (ROOT / "results" / "evaluation.json").write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
