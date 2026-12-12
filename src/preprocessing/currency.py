"""Derive USD exchange rates from the dataset itself and convert amounts.

Rows whose payment currency differs from the receiving currency reveal an
exchange rate: ``amount_received / amount_paid`` = how many units of the
receiving currency one unit of the paying currency buys.

1. For every pair of currencies, take the median observed ratio (the median
   is robust to rounding on tiny amounts).
2. Treat currencies as vertices and observed pairs as edges. Starting from US
   Dollar, a breadth-first search assigns each reachable currency its USD rate
   by multiplying ratios along the BFS tree path.

Time: O(R + C + P), where R = cross-currency rows, C = currencies and
P = currency pairs observed.
"""
from __future__ import annotations

from collections import deque

import numpy as np
import pandas as pd

BASE_CURRENCY = "US Dollar"


def pair_ratios(df: pd.DataFrame) -> pd.DataFrame:
    """Median exchange ratio for each observed (currency_paid, currency_received) pair.

    Returns columns: currency_paid, currency_received, ratio, n_rows.
    ``ratio`` = units of currency_received per one unit of currency_paid.
    """
    cross = df[df["currency_paid"].astype(str) != df["currency_received"].astype(str)]
    cross = cross[(cross["amount_paid"] > 0) & (cross["amount_received"] > 0)]
    out = (
        cross.assign(
            currency_paid=cross["currency_paid"].astype(str),
            currency_received=cross["currency_received"].astype(str),
            ratio=cross["amount_received"] / cross["amount_paid"],
        )
        .groupby(["currency_paid", "currency_received"], observed=True)["ratio"]
        .agg(ratio="median", n_rows="size")
        .reset_index()
    )
    return out


def derive_usd_rates(df: pd.DataFrame, base: str = BASE_CURRENCY) -> dict[str, float]:
    """Return {currency: USD value of one unit}, found by BFS over currency pairs.

    Raises ValueError if some currency in the data cannot be connected to the
    base currency through observed exchanges.
    """
    ratios = pair_ratios(df)
    # Undirected adjacency: an observed (a -> b, r) also gives (b -> a, 1/r).
    # For each direction, keep the estimate backed by the most rows.
    best: dict[tuple[str, str], tuple[float, int]] = {}
    for a, b, r, n in ratios.itertuples(index=False):
        for key, val in (((a, b), r), ((b, a), 1.0 / r)):
            if key not in best or n > best[key][1]:
                best[key] = (val, n)
    adjacency: dict[str, list[tuple[str, float]]] = {}
    for (a, b), (r, _) in best.items():
        adjacency.setdefault(a, []).append((b, r))

    # BFS from the base currency. One unit of `nxt` = (1 / r) units of `cur`,
    # where r = units of nxt per unit of cur.
    usd_rate = {base: 1.0}
    queue = deque([base])
    while queue:
        cur = queue.popleft()
        for nxt, r in adjacency.get(cur, []):
            if nxt not in usd_rate:
                usd_rate[nxt] = usd_rate[cur] / r
                queue.append(nxt)

    all_currencies = set(df["currency_paid"].astype(str)) | set(df["currency_received"].astype(str))
    missing = all_currencies - usd_rate.keys()
    if missing:
        raise ValueError(f"No exchange path to {base} for: {sorted(missing)}")
    return usd_rate


def to_usd(amounts: pd.Series, currencies: pd.Series, rates: dict[str, float]) -> pd.Series:
    """Convert amounts to USD with the given per-currency rates."""
    factor = currencies.astype(str).map(rates).astype("float64")
    if factor.isna().any():
        unknown = sorted(set(currencies[factor.isna()].astype(str)))
        raise ValueError(f"No USD rate for currencies: {unknown}")
    return amounts * factor


def conversion_error(df: pd.DataFrame, rates: dict[str, float]) -> pd.Series:
    """Relative difference between USD(paid) and USD(received) for each cross-currency row.

    Small values mean that a single fixed rate per currency explains the data.
    """
    cross = df[df["currency_paid"].astype(str) != df["currency_received"].astype(str)]
    paid = to_usd(cross["amount_paid"], cross["currency_paid"], rates)
    recv = to_usd(cross["amount_received"], cross["currency_received"], rates)
    return (paid - recv).abs() / np.maximum(paid.abs(), 1e-12)
