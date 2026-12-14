# Algorithmic Opportunities (input to Phase 2)

This assessment is based on the measured structure of the HI-Small graph (`docs/dataset.md`, `docs/graph_representation.md`) and the measured sizes of the labelled pattern attempts. It lists the candidates considered after Phase 1. **The final selection differs slightly** (Kosaraju instead of Tarjan, no time-respecting BFS) and is explained in `docs/algorithms.md`.

## 1. What the data tells us

| Observation (measured) | Consequence for algorithm design |
|---|---|
| \|V\| = 515,088, \|E\| = 5,078,345, density 3.8 × 10⁻⁶ | Adjacency-list algorithms with O(V+E) cost are practical; anything O(V²) or O(VE) on the full graph is not |
| A few accounts at bank 070 have huge out-degree (168,672 and 103,018 transactions; 14,230 and 8,846 distinct receivers) | Unbounded traversals from ordinary accounts may reach these hubs and then a large part of the graph. Exploration should support a **hop limit** and report hubs separately. |
| 80% of edges are repeats of an existing (u, v) pair; the median pair has 2 transactions and the maximum has 51 | Reachability only needs *distinct* neighbours, so a traversal should skip repeated pairs. Time-aware analysis needs the individual edges. |
| 591,212 self-loops (11 of them labelled) | Self-loops are not money moving between accounts. Cycle analysis excludes them and reports the labelled ones separately. |
| Labelled CYCLE attempts involve 2–12 accounts ("Max N hops" with N ≤ 12) and finish within 96 h | Cycle search can be **limited to length k ≈ 12** and to a time window of about 4 days |
| FAN-IN / FAN-OUT attempts reach at most 16 counterparts ("Max 16-degree") within 96 h | Fan detection = **distinct counterparts within a sliding time window**, not total degree, since hubs have huge total degree and are mostly ordinary activity |
| GATHER-SCATTER and SCATTER-GATHER attempts have up to 28–32 transactions over up to 202 h | Need time-ordered (temporal) path reasoning: money has to arrive at an account before it leaves |
| Laundering edges have a different amount distribution (median 5,879 USD vs 891 USD) and 87% are ACH | Useful *indicators* for account prioritisation, used transparently and not as a classifier |
| The patterns file covers 62% of labelled transactions | Evaluation must report recall for each pattern type and against all labels separately |

## 2. Candidate algorithms

| # | Algorithm | Problem in our network | Graph features used | Expected cost | Recommendation |
|---|---|---|---|---|---|
| 1 | **BFS** (manual, queue) | Accounts reachable from a chosen account, hop level of each, minimum-hop path between two accounts | Direction; distinct neighbours | O(V+E) | **Mandatory** |
| 2 | **DFS** (manual, iterative with an explicit stack, so deep graphs don't hit Python's recursion limit) | Traversal order, transaction chains, finding edges that point back to an earlier account (cycle evidence) | Direction | O(V+E) | **Mandatory** |
| 3 | **Tarjan's strongly connected components** (iterative DFS) | Groups of accounts that can all reach each other. **Every directed cycle lies inside one such group**, so the cycle search only runs there. | Direction | O(V+E) | **Recommended**: it makes cycle search practical on 5M edges |
| 4 | **Cycle enumeration with a length limit k**, run inside each strongly connected group, **followed by a time-order check** | Lists circular transfer structures of length ≤ k; keeps only cycles whose transactions can be ordered with increasing time | Direction, timestamps | Grows with the number of cycles; limited by k and the window | **Recommended**: directly targets CYCLE attempts |
| 5 | **Time-respecting BFS (earliest arrival)** | Chains of transfers that are chronologically possible (STACK, SCATTER-GATHER, GATHER-SCATTER) | Direction, timestamps | O(V + E log E) with edges sorted by time | **Recommended**: the temporal counterpart of BFS |
| 6 | **Sorting plus a sliding time window (two pointers)** | Fan-in and fan-out: distinct counterparts per account within Δt | Timestamps, parallel edges | O(E log E) (sort) + O(E) (scan) | **Recommended**: directly targets FAN-IN and FAN-OUT |
| 7 | **Heap-based top-k ranking** | Ranks accounts by a transparent score (degrees, amounts, how often they appear in detected structures) | All indicators | O(V log k) | **Recommended** for account prioritisation |
| 8 | Dijkstra's algorithm | Cheapest path under some edge cost | Needs non-negative costs | O((V+E) log V) | **Not recommended**: amounts don't define a natural cost of *moving* money, and minimum-hop paths (BFS) answer the actual question |
| 9 | PageRank / centrality | Influence of an account | Whole-graph iteration | O(k(V+E)) | Optional; probably dominated by the bank-070 hubs |
| 10 | Union-Find (weakly connected components) | Accounts connected when direction is ignored | — | O(E α(V)) | Optional; likely one giant component, so of little value |

## 3. Recommended Phase 2 set

1. BFS: reachability, hop levels, minimum-hop paths, with an optional hop limit.
2. DFS: traversal order, finding edges that point back to an earlier account, chain exploration.
3. Tarjan's strongly connected components: interconnected account groups, and a smaller search space for cycles.
4. Cycle enumeration with a length limit k, plus the time-order check: circular structures.
5. Time-respecting BFS: chronologically possible transaction chains.
6. Sliding-window fan-in and fan-out detection.
7. Heap-based top-k account prioritisation using documented indicators.

Each has a clear purpose, fits a directed temporal multigraph, can be analysed (pseudocode, correctness, complexity), and can be evaluated against a labelled pattern type. Items 8–10 stay out unless Phase 2 finds a concrete need.
