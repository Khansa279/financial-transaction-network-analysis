from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"
PROCESSED = Path(__file__).resolve().parents[1] / "data" / "processed"


@pytest.fixture
def mini_trans_path() -> Path:
    return FIXTURES / "mini_trans.csv"


@pytest.fixture
def mini_raw_dir(tmp_path) -> Path:
    """A raw-data folder that holds the fixture files under the real dataset names."""
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "HI-Small_Trans.csv").write_bytes((FIXTURES / "mini_trans.csv").read_bytes())
    (raw / "HI-Small_accounts.csv").write_bytes((FIXTURES / "mini_accounts.csv").read_bytes())
    (raw / "HI-Small_Patterns.txt").write_bytes((FIXTURES / "mini_patterns.txt").read_bytes())
    return raw
