"""End-to-end preprocessing of the IBM AML HI-Small dataset.

Run from the project root:

    python -m src.preprocessing.preprocess

Reads (never modifies) data/raw/ and writes:

    data/processed/transactions.parquet          every transaction plus derived columns
    data/processed/accounts.parquet              account_id <-> (bank, account) plus entity info
    data/processed/pattern_transactions.parquet  labelled pattern attempts linked to tx_id
    data/processed/exchange_rates.csv            USD rates derived from the data
    data/processed/preprocessing_log.txt         log of every step
    results/dataset_summary.json                 statistics reported in the docs

Every step is listed in docs/dataset.md.
"""
from __future__ import annotations

import argparse
import json
import logging
import time
from pathlib import Path

import numpy as np
import pandas as pd

from src.graph.stats import graph_summary
from src.graph.transaction_graph import TransactionGraph

from .currency import conversion_error, derive_usd_rates, pair_ratios, to_usd
from .loader import load_accounts, load_transactions
from .patterns import match_to_transactions, parse_patterns

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
SUMMARY_PATH = ROOT / "results" / "dataset_summary.json"

TRANSACTIONS_FILE = "HI-Small_Trans.csv"
ACCOUNTS_FILE = "HI-Small_accounts.csv"
PATTERNS_FILE = "HI-Small_Patterns.txt"

log = logging.getLogger("preprocess")


def build_account_table(tx: pd.DataFrame, accounts_ref: pd.DataFrame) -> pd.DataFrame:
    """Assign an integer account_id to every distinct (bank, account) in the transactions.

    The key is (bank code as written, account number), because 8 account
    numbers occur at more than one bank. Ids follow the sorted key order, so
    they are reproducible. Entity information is joined from the reference
    file, whose Bank ID has no leading zeros.
    """
    senders = tx[["from_bank", "from_account"]].set_axis(["bank", "account"], axis=1)
    receivers = tx[["to_bank", "to_account"]].set_axis(["bank", "account"], axis=1)
    accounts = (
        pd.concat([senders, receivers], ignore_index=True)
        .drop_duplicates()
        .sort_values(["bank", "account"], kind="stable")
        .reset_index(drop=True)
    )
    accounts.insert(0, "account_id", np.arange(len(accounts), dtype=np.int32))

    ref = accounts_ref.copy()
    ref["bank_key"] = ref["bank_id"].str.lstrip("0")
    accounts["bank_key"] = accounts["bank"].str.lstrip("0")
    accounts = accounts.merge(
        ref[["bank_key", "account", "bank_name", "entity_id", "entity_name"]],
        on=["bank_key", "account"],
        how="left",
    ).drop(columns="bank_key")
    if len(accounts) != accounts["account_id"].nunique():
        raise RuntimeError("account reference file matched an account more than once")
    return accounts


def attach_account_ids(tx: pd.DataFrame, accounts: pd.DataFrame) -> None:
    """Add src_id / dst_id columns (in place) by looking up the (bank, account) key."""
    keys = accounts["bank"] + "|" + accounts["account"]
    lookup = pd.CategoricalDtype(categories=keys, ordered=False)
    for side, col in (("from", "src_id"), ("to", "dst_id")):
        codes = (tx[f"{side}_bank"] + "|" + tx[f"{side}_account"]).astype(lookup).cat.codes
        if (codes < 0).any():
            raise RuntimeError(f"{col}: some accounts were not found in the account table")
        tx[col] = codes.astype(np.int32).to_numpy()


def run(raw_dir: Path = RAW_DIR, processed_dir: Path = PROCESSED_DIR, summary_path: Path = SUMMARY_PATH) -> dict:
    processed_dir.mkdir(parents=True, exist_ok=True)
    summary: dict = {}
    t_start = time.perf_counter()

    # 1. Load and validate the raw files.
    log.info("Loading %s", raw_dir / TRANSACTIONS_FILE)
    tx = load_transactions(raw_dir / TRANSACTIONS_FILE)
    accounts_ref = load_accounts(raw_dir / ACCOUNTS_FILE)
    log.info("Loaded %d transactions, %d reference accounts", len(tx), len(accounts_ref))
    summary["raw"] = {
        "transactions": int(len(tx)),
        "reference_accounts": int(len(accounts_ref)),
        "missing_values": {c: int(n) for c, n in tx.isna().sum().items() if n},
        "timestamp_min": str(tx["timestamp"].min()),
        "timestamp_max": str(tx["timestamp"].max()),
        "fully_duplicated_rows": int(tx.drop(columns="tx_id").duplicated().sum()),
        "non_positive_amounts": int(((tx["amount_paid"] <= 0) | (tx["amount_received"] <= 0)).sum()),
    }
    if summary["raw"]["missing_values"]:
        log.warning("Missing values found: %s", summary["raw"]["missing_values"])

    # 2. Currency normalisation using rates observed in the data itself.
    rates = derive_usd_rates(tx)
    tx["amount_usd"] = to_usd(tx["amount_paid"], tx["currency_paid"], rates)
    err = conversion_error(tx, rates)
    pd.Series(rates, name="usd_per_unit").rename_axis("currency").sort_index().to_csv(
        processed_dir / "exchange_rates.csv"
    )
    log.info("Derived USD rates for %d currencies; median/99th pct/max relative error %.2e / %.2e / %.2e",
             len(rates), err.median(), err.quantile(0.99), err.max())
    summary["currency"] = {
        "currencies": len(rates),
        "cross_currency_rows": int(len(err)),
        "currency_pairs_observed": int(len(pair_ratios(tx))),
        "usd_rates": {k: rates[k] for k in sorted(rates)},
        "conversion_relative_error": {
            "median": float(err.median()),
            "p99": float(err.quantile(0.99)),
            "max": float(err.max()),
        },
    }

    # 3. Accounts -> integer vertex ids.
    accounts = build_account_table(tx, accounts_ref)
    attach_account_ids(tx, accounts)
    tx["is_self_loop"] = tx["src_id"] == tx["dst_id"]
    log.info("Built %d accounts; %d self-transfers flagged", len(accounts), int(tx["is_self_loop"].sum()))

    # 4. Ground-truth pattern attempts.
    patterns = match_to_transactions(parse_patterns(raw_dir / PATTERNS_FILE), tx)
    unmatched = int((patterns["n_matches"] == 0).sum())
    ambiguous = int((patterns["n_matches"] > 1).sum())
    if unmatched:
        log.warning("%d pattern transactions not found in the transaction file", unmatched)
    matched_ids = patterns["tx_id"].dropna().astype("int64")
    labelled = tx["is_laundering"] == 1
    tx["pattern_attempt_id"] = pd.Series(-1, index=tx.index, dtype="int32")
    tx.loc[matched_ids.to_numpy(), "pattern_attempt_id"] = patterns.loc[matched_ids.index, "attempt_id"].to_numpy()
    summary["patterns"] = {
        "attempts": int(patterns["attempt_id"].nunique()),
        "transactions_listed": int(len(patterns)),
        "matched": int(len(patterns) - unmatched),
        "unmatched": unmatched,
        "ambiguous_matches": ambiguous,
        "attempts_by_type": patterns.groupby("pattern_type", observed=True)["attempt_id"].nunique().sort_index().to_dict(),
        "transactions_by_type": patterns["pattern_type"].value_counts().sort_index().to_dict(),
        "listed_transactions_labelled_1": int(tx.loc[matched_ids.to_numpy(), "is_laundering"].eq(1).sum()),
        "labelled_transactions_not_in_patterns": int((labelled & (tx["pattern_attempt_id"] < 0)).sum()),
    }
    log.info("Patterns: %d attempts, %d transactions, %d unmatched, %d ambiguous",
             summary["patterns"]["attempts"], len(patterns), unmatched, ambiguous)

    # 5. Dataset statistics (used in docs/dataset.md).
    summary["dataset"] = {
        "accounts": int(len(accounts)),
        "accounts_without_entity_info": int(accounts["entity_id"].isna().sum()),
        "laundering_transactions": int(labelled.sum()),
        "laundering_rate": float(labelled.mean()),
        "accounts_in_laundering": int(pd.unique(np.concatenate([tx.loc[labelled, "src_id"], tx.loc[labelled, "dst_id"]])).size),
        "payment_formats": tx["payment_format"].value_counts().to_dict(),
        "laundering_by_format": tx.loc[labelled, "payment_format"].value_counts().to_dict(),
        "currencies_paid": tx["currency_paid"].value_counts().to_dict(),
        "amount_usd_quantiles": {str(q): float(v) for q, v in tx["amount_usd"].quantile([0, 0.25, 0.5, 0.75, 0.99, 1]).items()},
        "transactions_per_day": {str(k.date()): int(v) for k, v in tx.groupby(tx["timestamp"].dt.floor("D")).size().items()},
        "laundering_per_day": {str(k.date()): int(v) for k, v in tx[labelled].groupby(tx["timestamp"].dt.floor("D")).size().items()},
    }

    # 6. Write processed files.
    tx.to_parquet(processed_dir / "transactions.parquet", index=False)
    accounts.to_parquet(processed_dir / "accounts.parquet", index=False)
    patterns.to_parquet(processed_dir / "pattern_transactions.parquet", index=False)
    log.info("Wrote processed files to %s", processed_dir)

    # 7. Build the graph once to validate it against the raw counts.
    t0 = time.perf_counter()
    graph = TransactionGraph.from_transactions(tx, len(accounts), ("tx_id", "timestamp", "amount_usd", "is_laundering"))
    build_seconds = time.perf_counter() - t0
    g = graph_summary(graph)
    if g["num_edges"] != len(tx) or g["num_vertices"] != len(accounts):
        raise RuntimeError("graph size does not match the processed tables")
    g["build_seconds"] = round(build_seconds, 2)
    summary["graph"] = g
    log.info("Graph: %s (built in %.1fs)", graph, build_seconds)

    summary["runtime_seconds"] = round(time.perf_counter() - t_start, 1)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    log.info("Summary written to %s (total %.1fs)", summary_path, summary["runtime_seconds"])
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    parser.add_argument("--processed-dir", type=Path, default=PROCESSED_DIR)
    parser.add_argument("--summary", type=Path, default=SUMMARY_PATH)
    args = parser.parse_args()
    args.processed_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(args.processed_dir / "preprocessing_log.txt", mode="w", encoding="utf-8"),
        ],
    )
    run(args.raw_dir, args.processed_dir, args.summary)


if __name__ == "__main__":
    main()
