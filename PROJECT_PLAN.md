# Project Plan and Progress Tracker

**Project:** Algorithmic Analysis of Financial Transaction Networks for Identifying Suspicious Transaction Patterns
**Course:** CS-332 Design and Analysis of Algorithms, Group 06
**Team:** Khansa Aslam (242887), Nayab Gul (242864), Amna Batool (242881)
**Repository:** <https://github.com/Khansa279/financial-transaction-network-analysis>

Status key: ✅ done · 🔄 in progress · 📝 planned, awaiting approval · ⏳ not started

| Phase | Title | Status |
|---|---|---|
| 0 | Project setup | ✅ Done |
| 1 | Dataset analysis, preprocessing and graph construction | ✅ Done |
| 2 | Algorithm selection, implementation and pattern analysis | ✅ Done |
| 3 | Complexity analysis, experimental evaluation and results | ✅ Done |
| 4 | Interactive application, integration and final documentation | 🔄 App done; report and slides pending |

**Working method:** each phase is planned, approved, implemented, tested and documented before the next phase starts. Milestones are committed and pushed by the team.

---

## Project decisions

| Decision | Choice | Date |
|---|---|---|
| Datasets | IBM AML HI-Small only. AMLSim is not used. Controlled tests use small hand-built and generated graphs, and `HI-Small_Patterns.txt` provides labelled ground truth. | 2026-12-11 |
| Final report format | Word document (.docx), IEEE conference layout | 2026-12-11 |
| Version control | Local git repo on branch `main`, remote `origin` set to the GitHub repo above | 2026-12-11 |
| Core algorithms | Written by hand. NetworkX is used only to check our results independently. | 2026-12-11 |

---

## Dataset facts (measured 2026-12-11, read-only profiling of the raw files)

| Fact | Value |
|---|---|
| Transactions (`HI-Small_Trans.csv`) | 5,078,345 rows, 11 columns, no missing values |
| Time span | 2022-09-01 00:00 to 2022-09-18 16:18 (minute resolution) |
| Laundering-labelled transactions | 5,177 (about 0.10%). Rare, so precision, recall and F1 are required. |
| Unique accounts, keyed by (bank, account) | 515,088. Keying by account number alone gives 515,080, so 8 account numbers are reused across banks and the vertex key must be (bank, account). |
| Distinct directed sender-to-receiver pairs | 1,015,736, about 5 transactions per pair on average, so repeated transfers between the same accounts are common and must be kept |
| Self-transfers (sender = receiver) | 591,212 (Reinvestment 481,056; ACH 71,347; Bitcoin 26,317; others) |
| Payment formats | Cheque, Credit Card, ACH, Cash, Reinvestment, Wire, Bitcoin |
| Currencies | 15. 72,170 rows have different paid and received currencies. When the currencies match, the amounts always match. |
| Amount paid | min 0.000001, median 1,414.54, max 1.05 × 10¹² (in the original currency, not yet converted to USD) |
| Fully identical rows | 9 (kept, since they may be real repeated transactions) |
| Highest degrees | out-degree 168,672 (a very large hub account); in-degree 1,084 |
| Accounts that only receive / only send | 18,089 / 94,448 |
| Accounts involved in at least one labelled transaction | 6,357 |
| `HI-Small_accounts.csv` | 518,581 rows. All 515,088 transaction accounts appear in it. |
| `HI-Small_Patterns.txt` | 370 laundering attempts covering 3,209 transactions: CYCLE 54, GATHER-SCATTER 51, BIPARTITE 49, FAN-OUT 48, SCATTER-GATHER 44, STACK 43, RANDOM 41, FAN-IN 40 |

**Note:** the patterns file covers 3,209 of the 5,177 labelled transactions. The other 1,968 labelled transactions have no pattern type. Phase 1 confirmed this: all 3,209 pattern transactions matched exactly one row, each labelled 1. Phase 3 will evaluate against both the pattern file and the labels.

Further facts from Phase 1 (full detail in `docs/dataset.md`):

| Fact | Value |
|---|---|
| Bank codes differing only by leading zeros (e.g. `0038437` vs `038437`) | 30,528 raw codes would become 30,470 if zeros were stripped, so codes are kept as written |
| Exchange rates derived from the data (BFS over currency pairs) | 15 currencies, 201 pairs; median conversion error 1.9 × 10⁻⁶; all rows with more than 1% error are below 1 USD (cent rounding) |
| Laundering by format | ACH 4,483 of 5,177 (87%); Reinvestment and Wire 0 |
| Labelled self-transfers | 11 |
| Activity after 2022-09-10 | Only 1,108 transactions, 655 (59%) of them labelled. Time-window analyses must allow for this. |
| Labelled CYCLE attempts | 2–12 accounts, finished within 96 h |
| Labelled FAN-IN / FAN-OUT attempts | At most 16 counterparts, finished within 96 h |
| Busiest accounts | All at bank 070; the top account has 168,672 outgoing transactions to 14,230 distinct receivers |

---

## Phase 0: Project setup ✅

| Task | Status |
|---|---|
| Inspect the project folder and dataset files | ✅ |
| Create the modular folder structure (`src/*`, `app/views`, `tests`, `results`, `docs`, `notebooks`) | ✅ |
| Create a virtual environment `.venv` and install dependencies (`requirements.txt`) | ✅ pandas 3.1.2, numpy 2.4.6, pyarrow 26.0.1, streamlit 1.68.0, networkx 3.6.1, pytest 9.2.0, plus matplotlib, plotly, pyvis, jupyter, python-docx |
| `.gitignore` (datasets and `.venv` excluded, verified) | ✅ |
| `README.md` with setup steps and dataset instructions | ✅ |
| `pytest.ini` and smoke test `tests/test_setup.py` | ✅ 4/4 passing |
| `git init` (branch `main`) and remote `origin` connected | ✅ Remote reachable and empty. No commits yet (the team commits). |
| Profile the raw dataset to inform Phase 1 | ✅ See "Dataset facts" |

---

## Phase 1: Dataset analysis, preprocessing and graph construction ✅

**Goal:** turn the raw CSV into a validated, documented directed weighted multigraph that keeps every transaction.

**Result:** complete. The full graph is built with V = 515,088 and E = 5,078,345, matching the raw file exactly. 50/50 tests pass. The preprocessing pipeline takes about 76 s, and building the graph takes about 5.3 s (counting sort, both directions). The graph uses 249 MB with 4 edge attributes.

### 1.1 Design decisions (all implemented as proposed)

| Topic | Proposal | Reason |
|---|---|---|
| Vertex identity | `(bank, account)` mapped to an integer ID from 0 to V−1 | 8 account numbers repeat across banks. Integer IDs make array-based adjacency possible. |
| Edge identity | One edge per transaction, `tx_id` = original row number | Repeated transfers between the same two accounts are kept as separate edges, as the PRD requires |
| Edge attributes | `amount_paid`, `currency_paid`, `amount_received`, `currency_received`, `amount_usd`, `timestamp`, `payment_format`, `is_laundering`, `is_self_loop` | Keeps every original field and adds derived fields |
| Currency normalization | USD rates taken from the dataset's own 72,170 cross-currency rows (median exchange ratio for each currency), checked for consistency | Makes amounts comparable without outside data. Original amounts are kept too. |
| Self-transfers | Kept in the graph and flagged with `is_self_loop` | Removing them would lose information. Cycle analysis will skip them, since a transfer to yourself is not money moving between accounts. |
| Graph storage | **Compressed sparse row (CSR) adjacency lists**: for outgoing edges, an `out_offsets` array of size V+1 plus an `out_edges` array of size E; the same pair of arrays for incoming edges | This is an adjacency list stored as two flat arrays. 5M edges take tens of MB instead of several GB of Python objects. Neighbours of v are `out_edges[out_offsets[v]:out_offsets[v+1]]`. |
| Graph construction | Counting sort on the sender (and again on the receiver) | O(V+E) time and O(V+E) space. The construction itself is a DAA topic we can analyse. |
| Combined view | Separate `aggregate_pairs()` table: one row per (sender, receiver) with transaction count, total USD, first and last timestamp | For analyses that need simple edges. Original transactions are untouched. |
| Processed storage | Parquet in `data/processed/` | Fast to reload (seconds instead of about 60 s for the CSV) and keeps data types |

### 1.2 Files created

| File | Purpose |
|---|---|
| `src/preprocessing/loader.py` | Read the raw CSV, check the header, rename the duplicate `Account` columns, set data types; fail with a clear error if the schema is unexpected |
| `src/preprocessing/currency.py` | Work out USD exchange rates from cross-currency rows and convert amounts |
| `src/preprocessing/patterns.py` | Parse `HI-Small_Patterns.txt` into attempt ID, pattern type, description and transaction fields, and match each listed transaction to its `tx_id` |
| `src/preprocessing/preprocess.py` | Pipeline run with `python -m src.preprocessing.preprocess`. Writes `transactions.parquet`, `accounts.parquet` (integer ID, bank, account, entity) and `pattern_transactions.parquet`, and logs every step it takes |
| `src/graph/transaction_graph.py` | `TransactionGraph` class: CSR construction by counting sort; `out_edges(v)`, `in_edges(v)`, `successors(v)`, `predecessors(v)`, degrees, edge attribute lookup, `from_dataframe`, `from_edge_list` (for tests), `aggregate_pairs`, and subgraph extraction (by set of accounts or by time window) |
| `src/graph/stats.py` | Graph statistics: V, E, degree distributions, self-loops, number of parallel edges |
| `src/visualization/network_plot.py` | PyVis and Plotly rendering of small subgraphs |
| `notebooks/01_dataset_exploration.ipynb` | Exploratory analysis: amount distribution (log scale), formats, currencies, labels, daily volume, degree distribution, pattern-type breakdown, and first network pictures of one labelled CYCLE and one FAN-OUT attempt |
| `tests/fixtures/*.csv` | Small hand-built transaction files whose correct results are known |
| `tests/test_loader.py`, `test_currency.py`, `test_patterns.py`, `test_graph.py` | See 1.3 |
| `docs/dataset.md` | Dataset schema, field meanings, profiling results, preprocessing steps |
| `docs/graph_representation.md` | Graph model, CSR layout with a diagram, construction pseudocode, time and space complexity |
| `docs/algorithmic_opportunities.md` | Which algorithmic problems the graph supports, as input for Phase 2 |

### 1.3 Tests

- **Loader:** the duplicate `Account` header is handled; an unexpected schema raises a clear error; data types are correct.
- **Currency:** a same-currency row converts to an equal amount; derived rates reproduce the cross-currency amounts within a small tolerance.
- **Patterns parser:** a small fixture file gives the right attempt count, pattern types and transactions; every listed transaction matches a `tx_id` in the full data.
- **Graph:** empty graph; single account; one self-loop; parallel edges kept (3 transfers A→B give 3 edges); out-degrees sum to E and in-degrees sum to E; each edge appears exactly once in both the outgoing and incoming lists; the combined view is correct; subgraph extraction is correct.
- **Check against NetworkX:** on random graphs and on a real sample, every account's neighbours and degrees must match a NetworkX `MultiDiGraph`.
- **Full-data check:** the graph built from the full data has V = 515,088 and E = 5,078,345, matching the raw CSV.

All tests listed above are implemented (`tests/test_loader.py` 7, `test_currency.py` 7, `test_patterns.py` 7, `test_preprocess.py` 5, `test_graph.py` 20, `test_setup.py` 4): **50 passed**.

### 1.4 Deliverables and done-criteria

- [x] Preprocessing pipeline runs end to end (`python -m src.preprocessing.preprocess`); raw files unchanged (checked by a test)
- [x] Processed Parquet files plus a preprocessing log; statistics in `results/dataset_summary.json`
- [x] `TransactionGraph` built on the full data and matching the raw counts
- [x] All Phase 1 tests passing (50/50)
- [x] Exploration notebook (`notebooks/01_dataset_exploration.ipynb`, executed) with real statistics and figures `results/figures/fig01`–`fig07`, including network drawings of a labelled CYCLE and FAN-OUT attempt (PNG plus interactive HTML)
- [x] `docs/dataset.md`, `docs/graph_representation.md`, `docs/algorithmic_opportunities.md`

Final validation on the real data (2026-12-12, one-off checks outside the test suite):

| Check | Result |
|---|---|
| Every raw CSV row compared with the processed table and the graph | 5,078,345 rows, 0 differences |
| Graph vs NetworkX on one real hour (16,412 accounts, 19,537 transactions) | All neighbours match |
| One fixed exchange rate per currency | Rates vary by less than 0.02% on amounts of 100 units or more |
| Labelled CYCLE attempts | All 54 form a closed loop; 49 are in strictly increasing time order |
| Labelled fans with at least 3 counterparts | FAN-OUT 32 of 48, FAN-IN 31 of 40. This limits the recall any detector with that threshold can reach. |

### 1.5 Issues found and resolved

| Issue | Resolution |
|---|---|
| Duplicate `Account` header | Header checked exactly, then renamed explicitly |
| Some bank codes differ only by leading zeros (`0038437`, `038437`) | Codes kept as strings; zeros stripped only to join with the reference file |
| Rows below 1 USD don't fit a fixed exchange rate | Caused by cent rounding in the data; documented in `docs/dataset.md` §4 |
| PyVis HTML writing fails on Windows (default text encoding) | HTML written as UTF-8 explicitly |

### 1.6 Known limitations

- `amount_usd` uses one fixed rate per currency (the data shows rates don't change over time, apart from rounding).
- The patterns file is incomplete ground truth (38% of labelled transactions have no attempt).
- The interactive HTML figures (about 0.7 MB each) are excluded from git and are regenerated by running the notebook.

---

## Phase 2: Algorithm selection, implementation and pattern analysis ✅

**Goal:** hand-written BFS and DFS, plus a small, justified set of additional algorithms that the team can explain.

**Result:** complete. Full explanations are in `docs/algorithms.md`. 174/174 tests pass.

| Algorithm | File | Purpose |
|---|---|---|
| BFS | `src/algorithms/bfs.py` | Reachable accounts, hop levels, shortest path |
| DFS | `src/algorithms/dfs.py` | Transaction chains, back edges (cycles) |
| Kosaraju | `src/algorithms/scc.py` | Interconnected groups; narrows the cycle search |
| Cycle search (backtracking) + time check (greedy) | `src/algorithms/cycles.py` | Circular transfers that are possible in time |
| Sorting + sliding window | `src/algorithms/fans.py` | Fan-in and fan-out |
| Min-heap top-k | `src/algorithms/heap.py` | Account ranking |

`src/analysis/account_ranking.py` runs everything on the full network (about a minute).

**Changes from the first shortlist:** Kosaraju replaced Tarjan (same cost, easier to explain). Time-respecting BFS was dropped (the cycle time check covers the need). Dijkstra and PageRank were left out.

**Main results**

| Finding | Value |
|---|---|
| Groups with 2 or more accounts | 2,928; the largest has 17,075 accounts, the next 12 |
| Loops of up to 12 accounts | 12,885, of which 2,686 are time-ordered within 96 h |
| Labelled CYCLE attempts found | 54 of 54 as loops, 49 also time-ordered |
| Accounts with 10+ partners in 96 h | 2,727 fan-in, 2,316 fan-out |
| Share of accounts with a laundering label, by score | 1.1% (score 0), 11.3% (score 1), 36.4% (score 2) |

**Problems found and fixed:** the cycle search missed cycles of exactly the maximum length (off by one; now covered by a test against NetworkX), and the time check copied all timestamps for every cycle (about 100 s reduced to about 2 s).

**Deliverables**

- [x] Working BFS and DFS
- [x] Justified selection of additional algorithms
- [x] Additional algorithms and pattern-analysis functions
- [x] Unit tests, checked against NetworkX or brute force
- [x] Documentation of each algorithm and its role

---

## Phase 3: Complexity, experiments and evaluation ✅

**Goal:** show in theory and in practice how the algorithms perform, and how useful the findings are.

**Deliverables**

- [x] Pseudocode, correctness proofs, time and space complexity: `docs/complexity_and_proofs.md`
- [x] Time and memory measurements: `src/analysis/benchmark.py`, `results/performance/`
- [x] Evaluation with precision, recall and F1: `src/analysis/evaluation.py`, `results/evaluation.json`
- [x] Charts `results/figures/fig08` to `fig15`: `src/visualization/experiment_plots.py`
- [x] Results and conclusions: `docs/experiments.md`

**Main results**

| Finding | Value |
|---|---|
| Growth exponent on random graphs (1 = linear) | 0.97 to 1.11 for all five graph algorithms |
| Full network, 5 million transactions | BFS 0.7 s, DFS 1.0 s, Kosaraju 3.3 s, cycle search 4.3 s, fan-out 10.9 s |
| Cycles of 4+ accounts, without / with the time check | Precision 0.01 / 0.51, recall 1.00 / 0.84, F1 0.01 / 0.63 |
| Fans (10+ partners) | Recall about 0.5, precision below 0.01: a weak signal alone |
| First 100 accounts of our ranking | 44% have a label, against 22% for the busiest accounts and 1.2% overall |

**Problem found and fixed:** the first timings were distorted by a slow spell of the laptop. Repeats are now interleaved and everything was measured again.

---

## Phase 4: Application, integration and final documents 🔄

- [x] Streamlit app with six pages (`app/`): overview, network explorer, algorithm lab, performance & evaluation, suspicious patterns, account investigation
- [x] Demo scenarios and expected viva questions: `docs/demo_scenarios.md`
- [x] App tests on the real data: `tests/test_app.py`
- [ ] IEEE conference-format report in Word (.docx)
- [ ] Presentation slides
- [ ] Final README

---

## Progress log

| Date | Update |
|---|---|
| 2026-12-11 | Phase 0 complete: structure, environment, README, tests (4/4), git init, GitHub remote connected. Dataset profiled. Phase 1 plan written and awaiting approval. |
| 2026-12-11 | Phase 1 complete: preprocessing pipeline, exchange rates derived from the data, ground truth parsed (3,209/3,209 matched), CSR `TransactionGraph` built by counting sort (V = 515,088, E = 5,078,345), executed exploration notebook with 7 figures, 3 docs, 50/50 tests passing. |
| 2026-12-14 | Phase 2 complete: BFS, DFS, Kosaraju, cycle search with time check, fan detection and account ranking, run on the full network. 174/174 tests passing. |
| 2026-12-14 | Phase 3 complete: pseudocode and proofs, benchmarks on random and real graphs, evaluation against the labels, 8 charts. |
| 2026-12-14 | Phase 4 app complete: six pages, demo scenarios, 17 app tests. 196/196 tests passing. Report and slides still to do. |
| 2026-12-26 | App redesign: charcoal theme with one meaning per colour, Algorithm Lab (input, output, measured time, complexity, time-window scope, BFS vs DFS and heap vs sort comparisons), larger clickable Network Explorer, cycle matches split into exact-transaction vs same-accounts, explainable account score. Page files moved to `app/views/` so direct page links work on a fresh server. 199/199 tests passing. |
