import pytest

from src.preprocessing.loader import load_transactions
from src.preprocessing.patterns import PatternFileError, match_to_transactions, parse_patterns
from tests.conftest import FIXTURES


def test_parse_attempts():
    p = parse_patterns(FIXTURES / "mini_patterns.txt")
    assert len(p) == 3
    assert p["attempt_id"].tolist() == [0, 0, 1]
    assert p["pattern_type"].astype(str).tolist() == ["CYCLE", "CYCLE", "STACK"]
    assert p["pattern_detail"].tolist() == ["Max 3 hops", "Max 3 hops", ""]
    assert p.loc[0, "from_account"] == "B1"


def test_match_to_transactions(mini_trans_path):
    p = match_to_transactions(parse_patterns(FIXTURES / "mini_patterns.txt"), load_transactions(mini_trans_path))
    assert p["tx_id"].tolist() == [3, 4, 0]
    assert p["n_matches"].tolist() == [1, 1, 1]


def test_unmatched_line_reported(tmp_path, mini_trans_path):
    f = tmp_path / "p.txt"
    f.write_text(
        "BEGIN LAUNDERING ATTEMPT - FAN-IN:  Max 2-degree Fan-In\n"
        "2022/09/05 00:00,009,Z9,002,B1,1.00,US Dollar,1.00,US Dollar,ACH,1\n"
        "END LAUNDERING ATTEMPT - FAN-IN\n"
    )
    p = match_to_transactions(parse_patterns(f), load_transactions(mini_trans_path))
    assert p["n_matches"].tolist() == [0]
    assert p["tx_id"].isna().all()


@pytest.mark.parametrize(
    "content",
    [
        "2022/09/01 00:00,001,A1,002,B1,1,US Dollar,1,US Dollar,ACH,1\n",  # outside an attempt
        "BEGIN LAUNDERING ATTEMPT - CYCLE\n",  # never closed
        "BEGIN LAUNDERING ATTEMPT - CYCLE\nEND LAUNDERING ATTEMPT - STACK\n",  # mismatched END
        "BEGIN LAUNDERING ATTEMPT - CYCLE\n2022/09/01 00:00,001,A1\nEND LAUNDERING ATTEMPT - CYCLE\n",  # short line
    ],
)
def test_malformed_files_raise(tmp_path, content):
    f = tmp_path / "bad.txt"
    f.write_text(content)
    with pytest.raises(PatternFileError):
        parse_patterns(f)
