"""Directed, weighted, temporal multigraph of financial transactions.

Model
-----
* Vertex: one bank account, identified by an integer 0 .. V-1.
* Edge: one transaction from the sender to the receiver, identified by an
  integer 0 .. E-1. Parallel edges (several transactions between the same
  two accounts) and self-loops are kept, because each transaction has its
  own amount and timestamp.
* Edge attributes are stored column-wise in ``edge_data`` (one NumPy array
  per attribute, indexed by edge id), e.g. amount_usd, timestamp, label.

Storage: adjacency lists in CSR (compressed sparse row) form
-------------------------------------------------------------
The outgoing adjacency list of every vertex is stored in two flat arrays::

    out_offsets : length V + 1
    out_edges   : length E, edge ids grouped by sender

The ids of the edges leaving vertex v are
``out_edges[out_offsets[v] : out_offsets[v + 1]]``. A second pair of arrays
(``in_offsets``, ``in_edges``) holds the incoming lists grouped by receiver,
so predecessors can be found as cheaply as successors.
``out_targets[i] = dst[out_edges[i]]`` and ``in_sources[i] = src[in_edges[i]]``
are cached so neighbour lookups need no second indirection.

This is a standard adjacency-list representation. It takes O(V + E) memory
and gives O(1) access to the start of each list. Using flat arrays instead of
one Python list per vertex keeps 5 million edges in tens of megabytes
instead of gigabytes.

Construction (counting sort, see ``counting_sort_by_key``): O(V + E) time.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from pathlib import Path

import numpy as np
import pandas as pd


def counting_sort_by_key(keys: Sequence[int], num_keys: int) -> tuple[np.ndarray, np.ndarray]:
    """Group the positions 0..n-1 by their key with a stable counting sort.

    Returns ``(offsets, order)`` where ``order`` lists positions sorted by key
    (ties keep their original order) and the positions with key k are
    ``order[offsets[k] : offsets[k + 1]]``.

    Steps:
      1. count[k]   = number of positions with key k          O(n)
      2. offsets    = prefix sums of count                    O(K)
      3. scan positions in order; place each at the next free
         slot of its key's block                               O(n)
    Time O(n + K), extra space O(n + K).
    """
    key_list = keys.tolist() if isinstance(keys, np.ndarray) else list(keys)
    n = len(key_list)

    # 1. Count occurrences of each key.
    count = [0] * num_keys
    for k in key_list:
        count[k] += 1

    # 2. Prefix sums: offsets[k] = first slot of key k's block.
    offsets = [0] * (num_keys + 1)
    running = 0
    for k in range(num_keys):
        offsets[k] = running
        running += count[k]
    offsets[num_keys] = running

    # 3. Stable placement: scanning positions left to right keeps ties in order.
    next_slot = offsets[:num_keys]  # a copy: list slicing copies
    order = [0] * n
    for pos, k in enumerate(key_list):
        order[next_slot[k]] = pos
        next_slot[k] += 1

    # Edge ids fit in 32 bits for any graph below 2^31 edges, halving memory.
    order_dtype = np.int32 if n < 2**31 else np.int64
    return np.asarray(offsets, dtype=np.int64), np.asarray(order, dtype=order_dtype)


class TransactionGraph:
    """Directed multigraph with per-edge attributes and CSR adjacency lists."""

    def __init__(
        self,
        num_vertices: int,
        src: Sequence[int],
        dst: Sequence[int],
        edge_data: dict[str, Sequence] | None = None,
        vertex_ids: Sequence[int] | None = None,
    ) -> None:
        """Build the graph.

        Args:
            num_vertices: V. Vertices are 0 .. V-1 (some may have no edges).
            src, dst: sender and receiver of each edge; edge e = (src[e], dst[e]).
            edge_data: optional {attribute name: values}, each of length E.
            vertex_ids: optional original id of each vertex, used when this
                graph is a relabelled subgraph of a larger graph. Defaults to
                0 .. V-1.
        """
        self.src = np.asarray(src, dtype=np.int32)
        self.dst = np.asarray(dst, dtype=np.int32)
        if self.src.shape != self.dst.shape or self.src.ndim != 1:
            raise ValueError("src and dst must be 1-D sequences of equal length")
        if num_vertices < 0:
            raise ValueError("num_vertices must be non-negative")
        if len(self.src) and (
            min(self.src.min(), self.dst.min()) < 0
            or max(self.src.max(), self.dst.max()) >= num_vertices
        ):
            raise ValueError("edge endpoint outside 0 .. num_vertices-1")
        self._n = int(num_vertices)

        self.edge_data: dict[str, np.ndarray] = {}
        for name, values in (edge_data or {}).items():
            arr = np.asarray(values)
            if len(arr) != len(self.src):
                raise ValueError(f"edge attribute {name!r} has {len(arr)} values, expected {len(self.src)}")
            self.edge_data[name] = arr

        if vertex_ids is None:
            self.vertex_ids = np.arange(self._n, dtype=np.int64)
        else:
            self.vertex_ids = np.asarray(vertex_ids, dtype=np.int64)
            if len(self.vertex_ids) != self._n:
                raise ValueError("vertex_ids must have one entry per vertex")

        # Build both adjacency lists with counting sort: O(V + E).
        self.out_offsets, self.out_edges = counting_sort_by_key(self.src, self._n)
        self.in_offsets, self.in_edges = counting_sort_by_key(self.dst, self._n)
        self.out_targets = self.dst[self.out_edges]
        self.in_sources = self.src[self.in_edges]

    # ------------------------------------------------------------------ constructors
    @classmethod
    def from_edge_list(
        cls,
        edges: Iterable[tuple],
        num_vertices: int | None = None,
    ) -> "TransactionGraph":
        """Build from ``(u, v)`` or ``(u, v, {attr: value})`` tuples (handy for tests).

        If ``num_vertices`` is omitted it is 1 + the largest endpoint.
        Every attribute that appears on any edge becomes a column; missing
        values are NaN.
        """
        edges = list(edges)
        src = [e[0] for e in edges]
        dst = [e[1] for e in edges]
        attrs = [e[2] if len(e) > 2 else {} for e in edges]
        names = sorted({k for a in attrs for k in a})
        edge_data = {k: [a.get(k, np.nan) for a in attrs] for k in names}
        if num_vertices is None:
            num_vertices = 1 + max(src + dst) if edges else 0
        return cls(num_vertices, src, dst, edge_data)

    @classmethod
    def from_transactions(
        cls,
        transactions: pd.DataFrame,
        num_vertices: int,
        attributes: Sequence[str] = (),
    ) -> "TransactionGraph":
        """Build from a processed transaction table with ``src_id``/``dst_id`` columns."""
        edge_data = {}
        for name in attributes:
            col = transactions[name]
            if isinstance(col.dtype, pd.CategoricalDtype):
                edge_data[name] = col.astype(str).to_numpy()
            elif pd.api.types.is_datetime64_any_dtype(col):
                edge_data[name] = col.to_numpy().astype("datetime64[s]")
            else:
                edge_data[name] = col.to_numpy()
        return cls(
            num_vertices,
            transactions["src_id"].to_numpy(),
            transactions["dst_id"].to_numpy(),
            edge_data,
        )

    # ------------------------------------------------------------------ size
    @property
    def num_vertices(self) -> int:
        return self._n

    @property
    def num_edges(self) -> int:
        return len(self.src)

    def __repr__(self) -> str:
        return f"TransactionGraph(V={self.num_vertices:,}, E={self.num_edges:,}, attrs={list(self.edge_data)})"

    # ------------------------------------------------------------------ adjacency
    def _check_vertex(self, v: int) -> None:
        if not 0 <= v < self._n:
            raise IndexError(f"vertex {v} outside 0 .. {self._n - 1}")

    def out_degree(self, v: int) -> int:
        """Number of transactions sent by v (parallel edges counted). O(1)."""
        self._check_vertex(v)
        return int(self.out_offsets[v + 1] - self.out_offsets[v])

    def in_degree(self, v: int) -> int:
        """Number of transactions received by v (parallel edges counted). O(1)."""
        self._check_vertex(v)
        return int(self.in_offsets[v + 1] - self.in_offsets[v])

    def out_degrees(self) -> np.ndarray:
        """Out-degree of every vertex. O(V)."""
        return np.diff(self.out_offsets)

    def in_degrees(self) -> np.ndarray:
        """In-degree of every vertex. O(V)."""
        return np.diff(self.in_offsets)

    def out_edge_ids(self, v: int) -> np.ndarray:
        """Ids of the edges leaving v, in original transaction order. O(1) view."""
        self._check_vertex(v)
        return self.out_edges[self.out_offsets[v] : self.out_offsets[v + 1]]

    def in_edge_ids(self, v: int) -> np.ndarray:
        """Ids of the edges entering v, in original transaction order. O(1) view."""
        self._check_vertex(v)
        return self.in_edges[self.in_offsets[v] : self.in_offsets[v + 1]]

    def successors(self, v: int) -> np.ndarray:
        """Receiver of each edge leaving v (repeats for parallel edges). O(1) view."""
        self._check_vertex(v)
        return self.out_targets[self.out_offsets[v] : self.out_offsets[v + 1]]

    def predecessors(self, v: int) -> np.ndarray:
        """Sender of each edge entering v (repeats for parallel edges). O(1) view."""
        self._check_vertex(v)
        return self.in_sources[self.in_offsets[v] : self.in_offsets[v + 1]]

    def unique_successors(self, v: int) -> np.ndarray:
        """Distinct accounts v has sent money to, sorted."""
        return np.unique(self.successors(v))

    def unique_predecessors(self, v: int) -> np.ndarray:
        """Distinct accounts v has received money from, sorted."""
        return np.unique(self.predecessors(v))

    def edges_between(self, u: int, v: int) -> np.ndarray:
        """Ids of all transactions u -> v. O(out_degree(u))."""
        ids = self.out_edge_ids(u)
        return ids[self.successors(u) == v]

    def has_edge(self, u: int, v: int) -> bool:
        return bool(len(self.edges_between(u, v)))

    # ------------------------------------------------------------------ attributes
    def edge(self, e: int) -> dict:
        """All attributes of edge e as a dict, including its endpoints."""
        if not 0 <= e < self.num_edges:
            raise IndexError(f"edge {e} outside 0 .. {self.num_edges - 1}")
        record = {"edge_id": int(e), "src": int(self.src[e]), "dst": int(self.dst[e])}
        for name, arr in self.edge_data.items():
            value = arr[e]
            record[name] = value.item() if hasattr(value, "item") else value
        return record

    def edge_frame(self, edge_ids: Sequence[int] | None = None) -> pd.DataFrame:
        """Edges (all, or the given ids) as a DataFrame with their attributes."""
        ids = np.arange(self.num_edges) if edge_ids is None else np.asarray(edge_ids, dtype=np.int64)
        cols = {"edge_id": ids, "src": self.src[ids], "dst": self.dst[ids]}
        cols.update({k: v[ids] for k, v in self.edge_data.items()})
        return pd.DataFrame(cols)

    # ------------------------------------------------------------------ derived graphs
    def edge_subgraph(self, edge_mask: np.ndarray) -> "TransactionGraph":
        """Graph of the selected edges and the vertices they touch.

        Vertices are relabelled 0 .. V'-1 in increasing order of their old
        id. ``vertex_ids`` keeps the original ids. Attributes are copied.
        """
        edge_mask = np.asarray(edge_mask, dtype=bool)
        if edge_mask.shape != (self.num_edges,):
            raise ValueError("edge_mask must have one entry per edge")
        src, dst = self.src[edge_mask], self.dst[edge_mask]
        kept = np.unique(np.concatenate([src, dst]))
        return self._relabelled(kept, src, dst, edge_mask)

    def subgraph(self, vertices: Iterable[int]) -> "TransactionGraph":
        """Induced subgraph: the given vertices and every edge between them."""
        kept = np.unique(np.fromiter(vertices, dtype=np.int64))
        if len(kept) and (kept[0] < 0 or kept[-1] >= self._n):
            raise IndexError("subgraph vertex outside the graph")
        member = np.zeros(self._n, dtype=bool)
        member[kept] = True
        edge_mask = member[self.src] & member[self.dst]
        return self._relabelled(kept, self.src[edge_mask], self.dst[edge_mask], edge_mask)

    def time_window(self, start, end) -> "TransactionGraph":
        """Edges with ``start <= timestamp < end`` (needs a 'timestamp' attribute)."""
        if "timestamp" not in self.edge_data:
            raise KeyError("graph has no 'timestamp' edge attribute")
        ts = self.edge_data["timestamp"]
        start, end = np.datetime64(start, "s"), np.datetime64(end, "s")
        return self.edge_subgraph((ts >= start) & (ts < end))

    def _relabelled(self, kept, src, dst, edge_mask) -> "TransactionGraph":
        new_id = np.full(self._n, -1, dtype=np.int64)
        new_id[kept] = np.arange(len(kept))
        edge_data = {k: v[edge_mask] for k, v in self.edge_data.items()}
        return TransactionGraph(len(kept), new_id[src], new_id[dst], edge_data, self.vertex_ids[kept])

    def aggregate_pairs(self, amount_attr: str | None = "amount_usd") -> pd.DataFrame:
        """One row per distinct (src, dst) pair. The multigraph itself is unchanged.

        Columns: src, dst, n_transactions, plus total_<amount_attr> and
        first/last timestamp when those attributes exist.
        """
        frame = pd.DataFrame({"src": self.src, "dst": self.dst})
        aggs = {"n_transactions": ("src", "size")}
        if amount_attr and amount_attr in self.edge_data:
            frame[amount_attr] = self.edge_data[amount_attr]
            aggs[f"total_{amount_attr}"] = (amount_attr, "sum")
        if "timestamp" in self.edge_data:
            frame["timestamp"] = self.edge_data["timestamp"]
            aggs["first_timestamp"] = ("timestamp", "min")
            aggs["last_timestamp"] = ("timestamp", "max")
        return frame.groupby(["src", "dst"], sort=True).agg(**aggs).reset_index()

    def memory_bytes(self) -> int:
        """Bytes used by the structure arrays and edge attributes."""
        arrays = [self.src, self.dst, self.vertex_ids, self.out_offsets, self.out_edges,
                  self.in_offsets, self.in_edges, self.out_targets, self.in_sources,
                  *self.edge_data.values()]
        return int(sum(a.nbytes for a in arrays))


# Attributes loaded by default when building the full graph.
DEFAULT_EDGE_ATTRIBUTES = (
    "tx_id",
    "timestamp",
    "amount_usd",
    "amount_paid",
    "currency_paid",
    "payment_format",
    "is_laundering",
    "is_self_loop",
)


def load_transaction_graph(
    processed_dir: str | Path,
    attributes: Sequence[str] = DEFAULT_EDGE_ATTRIBUTES,
) -> TransactionGraph:
    """Build the full graph from the Parquet files written by the preprocessing step."""
    processed_dir = Path(processed_dir)
    accounts = pd.read_parquet(processed_dir / "accounts.parquet", columns=["account_id"])
    tx = pd.read_parquet(processed_dir / "transactions.parquet", columns=["src_id", "dst_id", *attributes])
    return TransactionGraph.from_transactions(tx, num_vertices=len(accounts), attributes=attributes)
