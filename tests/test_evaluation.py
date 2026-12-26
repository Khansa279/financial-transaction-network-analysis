"""Checks for the Phase 3 evaluation and benchmark helpers."""
import numpy as np
import pandas as pd
import pytest

from src.analysis.benchmark import random_graph
from src.analysis.evaluation import (EXACT, NO_MATCH, SAME_ACCOUNTS, cycle_match_types, evaluate_cycles,
                                     evaluate_fans, scores)
from src.visualization.experiment_plots import growth_exponent


def test_scores():
    r = scores({1, 2, 3, 4}, {3, 4, 5})
    assert (r["correct"], r["precision"], r["recall"]) == (2, 0.5, 0.6667)
    assert r["f1"] == pytest.approx(4 / 7, abs=1e-4)
    assert scores(set(), {1})["f1"] == scores({1}, set())["f1"] == scores({1}, {2})["f1"] == 0


def test_cycles_compared_by_accounts():
    attempts = pd.DataFrame({"attempt_id": [0, 0, 0, 1, 1], "pattern_type": ["CYCLE"] * 3 + ["STACK"] * 2,
                             "src_id": [1, 2, 3, 7, 8], "dst_id": [2, 3, 1, 8, 9]})
    rows = evaluate_cycles([[1, 2, 3], [4, 5]], [([1, 2, 3], [0, 1, 2])], attempts)
    best = next(r for r in rows if r["method"] == "time-ordered" and r["min_accounts"] == 3)
    assert best["precision"] == best["recall"] == 1
    assert next(r for r in rows if r["method"] == "all loops" and r["min_accounts"] == 2)["precision"] == 0.5


def test_fans_use_the_centre_account():
    attempts = pd.DataFrame({"attempt_id": [0, 0, 1], "pattern_type": ["FAN-OUT", "FAN-OUT", "FAN-IN"],
                             "src_id": [0, 0, 2], "dst_id": [1, 2, 3]})
    table = pd.DataFrame({"account_id": range(4), "fan_in": [0, 0, 0, 2], "fan_out": [2, 0, 5, 0]})
    rows = {(r["pattern"], r["threshold"]): r for r in evaluate_fans(table, attempts)}
    assert (rows["FAN-OUT", 2]["correct"], rows["FAN-OUT", 2]["found"]) == (1, 2)
    assert rows["FAN-IN", 2]["recall"] == 1


def test_random_graph_is_reproducible():
    a, b = random_graph(50, 200, seed=3), random_graph(50, 200, seed=3)
    assert np.array_equal(a.src, b.src) and (a.num_vertices, a.num_edges) == (50, 200)


def test_growth_exponent():
    n = np.array([10.0, 100.0, 1000.0])
    assert growth_exponent(n, 3 * n) == pytest.approx(1)
    assert growth_exponent(n, n**2) == pytest.approx(2)


def test_cycle_match_types_separate_exact_and_account_set_matches():
    # Attempt 0 is the cycle 1 -> 2 -> 3 -> 1 using transactions 10, 11, 12.
    attempts = pd.DataFrame({"attempt_id": [0, 0, 0, 1, 1], "pattern_type": ["CYCLE"] * 3 + ["FAN-OUT"] * 2,
                             "tx_id": [10, 11, 12, 20, 21], "src_id": [1, 2, 3, 7, 7]})
    found = pd.DataFrame({"accounts": ["1 2 3", "2 3 1", "7 8 9", "7"],
                          "tx_ids": ["10 11 12", "11 12 99", "1 2 3", "20"]})
    assert cycle_match_types(found, attempts) == [EXACT, SAME_ACCOUNTS, NO_MATCH, NO_MATCH]
