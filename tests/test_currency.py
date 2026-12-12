import pandas as pd
import pytest

from src.preprocessing.currency import conversion_error, derive_usd_rates, pair_ratios, to_usd
from src.preprocessing.loader import load_transactions


def test_pair_ratios(mini_trans_path):
    df = load_transactions(mini_trans_path)
    ratios = pair_ratios(df)
    assert len(ratios) == 1
    row = ratios.iloc[0]
    assert (row.currency_paid, row.currency_received) == ("US Dollar", "Euro")
    assert row.ratio == pytest.approx(0.9)
    assert row.n_rows == 2


def test_derived_rates(mini_trans_path):
    rates = derive_usd_rates(load_transactions(mini_trans_path))
    assert rates["US Dollar"] == 1.0
    assert rates["Euro"] == pytest.approx(1 / 0.9)


def test_to_usd(mini_trans_path):
    df = load_transactions(mini_trans_path)
    rates = derive_usd_rates(df)
    usd = to_usd(df["amount_paid"], df["currency_paid"], rates)
    assert usd[0] == pytest.approx(100.0)  # USD stays the same
    assert usd[4] == pytest.approx(200 / 0.9)  # 200 EUR


def test_rates_reproduce_cross_currency_rows(mini_trans_path):
    df = load_transactions(mini_trans_path)
    err = conversion_error(df, derive_usd_rates(df))
    assert len(err) == 2
    assert err.max() < 1e-12


def test_chained_rates_via_bfs():
    # Yen is only exchanged with Euro, so its USD rate needs two BFS steps.
    df = pd.DataFrame({
        "amount_paid": [100.0, 100.0],
        "currency_paid": ["US Dollar", "Euro"],
        "amount_received": [90.0, 15000.0],
        "currency_received": ["Euro", "Yen"],
    })
    rates = derive_usd_rates(df)
    assert rates["Yen"] == pytest.approx((100 / 90) / 150)


def test_unreachable_currency_raises():
    df = pd.DataFrame({
        "amount_paid": [10.0, 5.0],
        "currency_paid": ["US Dollar", "Yen"],
        "amount_received": [9.0, 5.0],
        "currency_received": ["Euro", "Yen"],
    })
    with pytest.raises(ValueError, match="Yen"):
        derive_usd_rates(df)


def test_unknown_currency_in_conversion_raises():
    with pytest.raises(ValueError):
        to_usd(pd.Series([1.0]), pd.Series(["Peso"]), {"US Dollar": 1.0})
