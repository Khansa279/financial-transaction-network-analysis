# Graph Representation

Implementation: `src/graph/transaction_graph.py` (class `TransactionGraph`) and `src/graph/stats.py`.

## 1. Model

The transaction network is a **directed, weighted, temporal multigraph** G = (V, E):

* **Vertices V:** bank accounts, identified by the pair (bank code, account number) and relabelled with integers 0 … |V|−1.
* **Edges E:** one directed edge u → v per transaction, from the sender u to the receiver v. Edge ids are 0 … |E|−1.
* **Multigraph:** the same ordered pair (u, v) can have many edges, because every transaction has its own amount and time. Self-loops (u = v) are allowed.
* **Edge attributes:** `tx_id` (link to the raw row), `timestamp`, `amount_usd` (the weight), `amount_paid`, `currency_paid`, `payment_format`, `is_laundering`, `is_self_loop`.

For the full dataset: **|V| = 515,088 and |E| = 5,078,345.**

| Property | Value |
|---|---|
| Self-loops | 591,212 |
| Distinct ordered pairs (u, v) | 1,015,736 |
| Parallel edges (edges beyond the first for each pair) | 4,062,609 |
| Isolated vertices | 0 |
| Accounts that only send / only receive | 94,448 / 18,089 |
| Max out-degree / max in-degree | 168,672 / 1,084 |
| Mean degree \|E\|/\|V\| | 9.86 |
| Density of distinct pairs, \|pairs\| / (\|V\|(\|V\|−1)) | 3.8 × 10⁻⁶ |

The graph is **very sparse**, so adjacency lists (O(V+E) memory) are the right choice. An adjacency matrix would need |V|² ≈ 2.65 × 10¹¹ cells.

## 2. Storage: adjacency lists in CSR form

A textbook adjacency list keeps one list per vertex. We store the same information in **compressed sparse row (CSR)** form: all lists are joined into one array, and a second array records where each vertex's list starts.

```
out_offsets  (length V+1):  0      3   4      6  6
out_edges    (length E)  :  [e0 e1 e2 | e3 | e4 e5 |  ]
                             vertex 0  v1   v2    v3
edges leaving v = out_edges[ out_offsets[v] : out_offsets[v+1] ]
```

Four arrays hold the structure:

| Array | Length | Meaning |
|---|---|---|
| `out_offsets` | V+1 | Start of each vertex's outgoing list |
| `out_edges` | E | Edge ids grouped by sender |
| `in_offsets` | V+1 | Start of each vertex's incoming list |
| `in_edges` | E | Edge ids grouped by receiver |

Two more arrays are cached so a neighbour lookup needs only one step: `out_targets[i] = dst[out_edges[i]]` and `in_sources[i] = src[in_edges[i]]`.

**Why CSR instead of a Python dict of lists:** both are adjacency lists with the same asymptotic costs. CSR keeps the 5 million edges in a few flat NumPy arrays (about 249 MB including four edge-attribute columns), whereas one Python object per edge would take several GB. Both directions are stored because fan-in analysis and backward exploration need predecessors as cheaply as successors.

**Edge attributes** are stored *column-wise*: one array per attribute, indexed by edge id. Grouping edges by vertex only reorders edge ids, so the attribute data is never copied or lost.

## 3. Construction with counting sort

Grouping edges by sender is a sort on integer keys in the range 0 … V−1. Counting sort does it in linear time:

```
COUNTING-SORT-BY-KEY(keys[0..n-1], K)
  1  count[0..K-1] ← 0
  2  for i ← 0 to n-1:                 count[keys[i]] ← count[keys[i]] + 1
  3  offsets[0] ← 0
  4  for k ← 0 to K-1:                 offsets[k+1] ← offsets[k] + count[k]
  5  next[0..K-1] ← offsets[0..K-1]
  6  for i ← 0 to n-1:                 // left to right, so the sort is stable
  7      order[next[keys[i]]] ← i
  8      next[keys[i]] ← next[keys[i]] + 1
  9  return offsets, order

BUILD-GRAPH(V, src[0..E-1], dst[0..E-1])
  1  out_offsets, out_edges ← COUNTING-SORT-BY-KEY(src, V)
  2  in_offsets,  in_edges  ← COUNTING-SORT-BY-KEY(dst, V)
  3  out_targets[i] ← dst[out_edges[i]]   for every i
  4  in_sources[i]  ← src[in_edges[i]]    for every i
```

**Why it is correct.** After line 4, `offsets[k]` equals the number of keys smaller than k, which is exactly the first position that a key-k item takes in sorted order. Each of the `count[k]` items with key k is written to a distinct slot in `offsets[k] … offsets[k+1]−1`, because `next[k]` starts at `offsets[k]` and goes up by one per item. So every position 0 … n−1 is filled exactly once and items are grouped by key. Items are scanned in increasing i, so items with the same key keep their original order (the sort is stable). Within a vertex, edges therefore stay in their original transaction order. The tests check the result against NumPy's stable sort (`tests/test_graph.py::test_counting_sort_matches_stable_sort`).

**Complexity.**

| Step | Time | Extra space |
|---|---|---|
| Counting (line 2) | O(E) | O(V) |
| Prefix sums (line 4) | O(V) | O(V) |
| Placement (lines 6–8) | O(E) | O(E) |
| **Build, both directions** | **O(V + E)** | **O(V + E)** |

A comparison sort would take O(E log E). Counting sort works here because the keys are small integers with a known bound, V. On the full graph, building both directions takes **about 5.3 s** in pure-Python loops, as measured by the preprocessing run.

## 4. Operation costs

| Operation | Method | Time |
|---|---|---|
| Out-/in-degree of v | `out_degree(v)`, `in_degree(v)` | O(1) |
| Outgoing / incoming edges of v | `out_edge_ids(v)`, `in_edge_ids(v)` | O(1) to locate; O(deg) to read |
| Successors / predecessors of v | `successors(v)`, `predecessors(v)` | O(1) to locate; O(deg) to read |
| Distinct successors | `unique_successors(v)` | O(deg log deg) |
| All transactions u → v | `edges_between(u, v)` | O(out_deg(u)) |
| Attributes of edge e | `edge(e)` | O(number of attributes) |
| All degrees | `out_degrees()`, `in_degrees()` | O(V) |
| Induced subgraph on a vertex set S | `subgraph(S)` | O(V + E) |
| Subgraph of selected edges / time window | `edge_subgraph(mask)`, `time_window(a, b)` | O(V + E) |
| Pair summary (one row per (u, v)) | `aggregate_pairs()` | O(E log E) (hash group-by) |

Subgraphs relabel their vertices 0 … V′−1 and keep the original ids in `vertex_ids`. Edge attributes, including `tx_id`, are copied, so every result can be traced back to raw transactions.

## 5. Summing repeated transfers without losing data

Some analyses (for example, counting distinct partners) only need to know *whether* u sent to v. `aggregate_pairs()` returns a **separate** table with one row per (u, v): number of transactions, total USD, and first and last timestamp. The multigraph itself is never modified.

## 6. Validation

| Test | What it checks |
|---|---|
| Hand-built fixtures (`tests/fixtures/`) | Known ids, degrees, parallel edges, self-loop, the `001` vs `01` bank-code case |
| Edge cases | Empty graph, single account, single self-loop, invalid input raises |
| Structure | Every edge appears exactly once in the outgoing lists and once in the incoming lists; degrees sum to E |
| NetworkX cross-check | Degrees and neighbour multisets of every vertex match `networkx.MultiDiGraph` on 3 random multigraphs |
| Full data | V = 515,088 and E = 5,078,345, matching the raw CSV; `tx_id` order preserved |

All of these pass (`python -m pytest`).
