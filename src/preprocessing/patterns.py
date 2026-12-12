"""Parse HI-Small_Patterns.txt, the ground truth of labelled laundering attempts.

File layout (found by inspecting the raw file)::

    BEGIN LAUNDERING ATTEMPT - FAN-OUT:  Max 16-degree Fan-Out
    2022/09/01 00:06,021174,800737690,012,80011F990,2848.96,Euro,2848.96,Euro,ACH,1
    ...
    END LAUNDERING ATTEMPT - FAN-OUT
    <blank line>

The transaction lines use the same 11 fields as HI-Small_Trans.csv. Each
attempt gets a sequential ``attempt_id``, and each of its transactions is
matched back to a ``tx_id`` in the main transaction table.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

import pandas as pd

from .loader import TRANSACTION_COLUMNS, _DTYPES, parse_timestamps

_BEGIN = re.compile(r"^BEGIN LAUNDERING ATTEMPT - (?P<type>[A-Z\-]+)(?::\s*(?P<detail>.*))?$")
_END = re.compile(r"^END LAUNDERING ATTEMPT - (?P<type>[A-Z\-]+)\s*$")

# Fields that identify a transaction (everything except the label).
MATCH_KEYS = TRANSACTION_COLUMNS[:-1]


class PatternFileError(ValueError):
    """Raised when the patterns file does not follow the expected structure."""


def parse_patterns(path: str | Path) -> pd.DataFrame:
    """Return one row per transaction listed in the patterns file.

    Columns: attempt_id, pattern_type, pattern_detail, followed by the 11
    transaction fields with the same names and types as ``load_transactions``.
    """
    rows: list[list] = []
    attempt_id = -1
    current: tuple[str, str] | None = None  # (type, detail) of the open attempt

    with open(path, newline="", encoding="utf-8") as f:
        for line_no, raw in enumerate(f, start=1):
            line = raw.strip()
            if not line:
                continue
            if m := _BEGIN.match(line):
                if current is not None:
                    raise PatternFileError(f"line {line_no}: BEGIN before previous END")
                attempt_id += 1
                current = (m["type"], (m["detail"] or "").strip())
            elif m := _END.match(line):
                if current is None or m["type"] != current[0]:
                    raise PatternFileError(f"line {line_no}: unmatched END {m['type']}")
                current = None
            else:
                if current is None:
                    raise PatternFileError(f"line {line_no}: transaction outside an attempt")
                fields = next(csv.reader([line]))
                if len(fields) != len(TRANSACTION_COLUMNS):
                    raise PatternFileError(
                        f"line {line_no}: expected {len(TRANSACTION_COLUMNS)} fields, got {len(fields)}"
                    )
                rows.append([attempt_id, current[0], current[1], *fields])
    if current is not None:
        raise PatternFileError("file ended inside an attempt")

    df = pd.DataFrame(rows, columns=["attempt_id", "pattern_type", "pattern_detail", *TRANSACTION_COLUMNS])
    df = df.astype({c: _DTYPES[c] for c in TRANSACTION_COLUMNS})
    df["attempt_id"] = df["attempt_id"].astype("int32")
    df["pattern_type"] = df["pattern_type"].astype("category")
    df["timestamp"] = parse_timestamps(df["timestamp"])
    return df


def match_to_transactions(patterns: pd.DataFrame, transactions: pd.DataFrame) -> pd.DataFrame:
    """Attach the ``tx_id`` of the matching row in the transaction table.

    A pattern line matches a transaction when all 10 identifying fields are
    equal. ``n_matches`` records how many transactions matched (0 = not found,
    more than 1 = identical duplicate rows exist). When there are several
    matches, the lowest tx_id is kept, and ``n_matches`` shows the ambiguity.
    """
    left = patterns.copy()
    right = transactions[["tx_id", *MATCH_KEYS]].copy()
    for frame in (left, right):  # compare categoricals as plain strings
        for c in ("currency_received", "currency_paid", "payment_format"):
            frame[c] = frame[c].astype(str)
    left["_row"] = range(len(left))
    merged = left.merge(right, on=MATCH_KEYS, how="left")
    counts = merged.groupby("_row")["tx_id"].count()
    first = merged.groupby("_row")["tx_id"].min()
    out = patterns.copy()
    out["tx_id"] = first.reindex(range(len(left))).astype("Int64").to_numpy()
    out["n_matches"] = counts.reindex(range(len(left)), fill_value=0).astype("int32").to_numpy()
    return out
