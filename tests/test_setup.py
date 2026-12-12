"""Phase 0 smoke test: project packages import and dataset files are present."""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"


def test_packages_import():
    import src.algorithms  # noqa: F401
    import src.analysis  # noqa: F401
    import src.graph  # noqa: F401
    import src.preprocessing  # noqa: F401
    import src.visualization  # noqa: F401


@pytest.mark.parametrize(
    "name", ["HI-Small_Trans.csv", "HI-Small_accounts.csv", "HI-Small_Patterns.txt"]
)
def test_raw_dataset_present(name):
    path = RAW / name
    if not path.exists():
        pytest.skip(f"{name} not downloaded (see README)")
    assert path.stat().st_size > 0
