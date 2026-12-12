"""Loading and schema validation for the IBM AML transaction files.

The raw transaction CSV has two columns that are both named ``Account`` (the
sender account and the receiver account). pandas would silently rename the
second one to ``Account.1``, so we never rely on the raw header names.
Instead, the header is checked against the expected layout and then replaced
with explicit snake_case names.
"""
from __future__ import annotations

import csv
from pathlib import Path

import pandas as pd

# Exact header of HI-Small_Trans.csv, as found by inspecting the raw file.
EXPECTED_TRANSACTION_HEADER = [
    "Timestamp",
    "From Bank",
    "Account",
    "To Bank",
    "Account",
    "Amount Received",
    "Receiving Currency",
    "Amount Paid",
    "Payment Currency",
    "Payment Format",
    "Is Laundering",
]

# Names used everywhere in the project, in the same order as the raw header.
TRANSACTION_COLUMNS = [
    "timestamp",
    "from_bank",
    "from_account",
    "to_bank",
    "to_account",
    "amount_received",
    "currency_received",
    "amount_paid",
    "currency_paid",
    "payment_format",
    "is_laundering",
]

TIMESTAMP_FORMAT = "%Y/%m/%d %H:%M"

# Bank codes keep their leading zeros: "0038437" and "038437" both occur in the
# data, so converting them to integers would merge distinct codes.
_DTYPES = {
    "timestamp": "string",
    "from_bank": "string",
    "from_account": "string",
    "to_bank": "string",
    "to_account": "string",
    "amount_received": "float64",
    "currency_received": "category",
    "amount_paid": "float64",
    "currency_paid": "category",
    "payment_format": "category",
    "is_laundering": "int8",
}

EXPECTED_ACCOUNT_HEADER = ["Bank Name", "Bank ID", "Account Number", "Entity ID", "Entity Name"]
ACCOUNT_COLUMNS = ["bank_name", "bank_id", "account", "entity_id", "entity_name"]


class SchemaError(ValueError):
    """Raised when a raw file does not have the expected column layout."""


def read_header(path: str | Path) -> list[str]:
    """Return the first CSV row of a file (its header) without loading the rest."""
    with open(path, newline="", encoding="utf-8") as f:
        return next(csv.reader(f))


def validate_header(header: list[str], expected: list[str], name: str) -> None:
    """Raise SchemaError if ``header`` differs from ``expected``."""
    if [h.strip() for h in header] != expected:
        raise SchemaError(
            f"{name}: unexpected header.\n  expected: {expected}\n  found:    {header}"
        )


def parse_timestamps(values: pd.Series) -> pd.Series:
    """Parse 'YYYY/MM/DD HH:MM' strings. Invalid values raise an error."""
    return pd.to_datetime(values, format=TIMESTAMP_FORMAT)


def load_transactions(path: str | Path, nrows: int | None = None) -> pd.DataFrame:
    """Load the raw transaction CSV with validated, renamed and typed columns.

    Adds ``tx_id``, the 0-based row number in the raw file, so every processed
    record can be traced back to its original line.
    """
    validate_header(read_header(path), EXPECTED_TRANSACTION_HEADER, Path(path).name)
    df = pd.read_csv(
        path,
        header=0,
        names=TRANSACTION_COLUMNS,
        dtype=_DTYPES,
        nrows=nrows,
    )
    df["timestamp"] = parse_timestamps(df["timestamp"])
    df.insert(0, "tx_id", pd.RangeIndex(len(df), dtype="int64"))
    return df


def load_accounts(path: str | Path) -> pd.DataFrame:
    """Load the account/entity reference file with validated, renamed columns."""
    validate_header(read_header(path), EXPECTED_ACCOUNT_HEADER, Path(path).name)
    return pd.read_csv(path, header=0, names=ACCOUNT_COLUMNS, dtype="string")
