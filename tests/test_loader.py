import pandas as pd
import pytest

from src.preprocessing.loader import (
    EXPECTED_TRANSACTION_HEADER,
    TRANSACTION_COLUMNS,
    SchemaError,
    load_transactions,
    read_header,
)


def test_raw_header_has_two_account_columns(mini_trans_path):
    header = read_header(mini_trans_path)
    assert header == EXPECTED_TRANSACTION_HEADER
    assert header.count("Account") == 2


def test_columns_renamed_and_tx_id_added(mini_trans_path):
    df = load_transactions(mini_trans_path)
    assert list(df.columns) == ["tx_id", *TRANSACTION_COLUMNS]
    assert df["tx_id"].tolist() == list(range(8))
    # Sender and receiver accounts are both kept, not merged into one column.
    assert df.loc[0, "from_account"] == "A1" and df.loc[0, "to_account"] == "B1"


def test_types(mini_trans_path):
    df = load_transactions(mini_trans_path)
    assert pd.api.types.is_datetime64_any_dtype(df["timestamp"])
    assert df.loc[3, "timestamp"] == pd.Timestamp("2022-09-01 01:00")
    assert df["amount_paid"].dtype == "float64"
    assert df["is_laundering"].tolist() == [0, 0, 0, 1, 1, 0, 0, 0]


def test_bank_codes_keep_leading_zeros(mini_trans_path):
    df = load_transactions(mini_trans_path)
    banks = set(df["from_bank"])
    assert {"001", "01"} <= banks  # distinct codes are not merged


def test_nrows(mini_trans_path):
    assert len(load_transactions(mini_trans_path, nrows=3)) == 3


def test_wrong_header_raises(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("Timestamp,Sender,Receiver,Amount\n2022/09/01 00:00,A,B,1\n")
    with pytest.raises(SchemaError):
        load_transactions(bad)


def test_bad_timestamp_raises(tmp_path, mini_trans_path):
    lines = mini_trans_path.read_text().splitlines()
    lines[1] = lines[1].replace("2022/09/01 00:00", "not-a-date")
    bad = tmp_path / "bad_ts.csv"
    bad.write_text("\n".join(lines))
    with pytest.raises(ValueError):
        load_transactions(bad)
