# Algorithmic Analysis of Financial Transaction Networks

CS-332 Design and Analysis of Algorithms, Group 06
Khansa Aslam (242887), Nayab Gul (242864), Amna Batool (242881)
Instructor: Dr. Qurat-ul-Ain

This project models financial transactions as a directed, weighted, temporal multigraph. It uses hand-implemented graph algorithms, with BFS and DFS as the foundation, to find transaction structures that may be suspicious: chains, cycles, fan-in, fan-out and interconnected account groups. The detected patterns are analytical indicators. They are **not** proof of financial crime.

> Status: Phases 0–3 complete (setup, graph construction, algorithms, experiments and evaluation). In Phase 4 the app is ready; the report and slides are still to come. See [PROJECT_PLAN.md](PROJECT_PLAN.md) for the full plan and progress.

New to the project? [PROJECT_GUIDE.txt](PROJECT_GUIDE.txt) explains how to run it and how it works, step by step.

## Dataset

Primary dataset: **IBM AML HI-Small** (synthetic), from <https://github.com/IBM/AML-Data> (the files are hosted on Kaggle: *IBM Transactions for Anti Money Laundering*).

Download these three files and place them **unchanged** in `data/raw/`:

| File | Contents |
|---|---|
| `HI-Small_Trans.csv` | Transactions: timestamp, sender bank/account, receiver bank/account, amounts and currencies, payment format, `Is Laundering` label |
| `HI-Small_accounts.csv` | Account-to-bank/entity mapping |
| `HI-Small_Patterns.txt` | Labelled laundering attempts grouped by pattern type (ground truth for evaluation) |

The raw files are never modified. Processed outputs go to `data/processed/`. Both folders are excluded from git.

## Setup

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

Tested with Python 3.11.

## Preprocessing and graph construction

```bash
python -m src.preprocessing.preprocess
```

This reads `data/raw/` (without changing it) and writes Parquet files to `data/processed/` and statistics to `results/dataset_summary.json`. It takes about 75 seconds. Then load the graph in Python:

```python
from src.graph.transaction_graph import load_transaction_graph
graph = load_transaction_graph("data/processed")   # V = 515,088 accounts, E = 5,078,345 transactions
graph.successors(0), graph.out_degree(0), graph.edge(0)
```

The exploration notebook is `notebooks/01_dataset_exploration.ipynb`. Documentation is in `docs/`:
[dataset.md](docs/dataset.md), [graph_representation.md](docs/graph_representation.md), [algorithmic_opportunities.md](docs/algorithmic_opportunities.md).

## Pattern analysis

```bash
python -m src.analysis.account_ranking
```

Finds connected groups, circular transfers, fan-in and fan-out, and ranks accounts for review. It takes about a minute and writes its results to `results/`. Each algorithm is explained in [docs/algorithms.md](docs/algorithms.md).

## Experiments

```bash
python -m src.analysis.benchmark                # time and memory, about 10-15 minutes
python -m src.analysis.evaluation               # precision, recall, F1
python -m src.visualization.experiment_plots    # charts
```

Pseudocode and proofs are in [docs/complexity_and_proofs.md](docs/complexity_and_proofs.md), results and conclusions in [docs/experiments.md](docs/experiments.md).

## Application

```bash
streamlit run app/main.py
```

Run the preprocessing and pattern analysis first. The app opens in the browser (dark theme) and has six pages:

| Page | What it shows |
|---|---|
| Overview | Dataset size, ground truth (5,177 labelled transactions vs 3,209 in the 370 known attempts), daily activity, payment formats, pattern types, key findings, and a shortcut to every algorithm |
| Network Explorer | Large interactive graph around one account (senders left, receivers right), BFS reachability rings and BFS shortest paths. Click an account or arrow for details; "Centre on" moves to that account |
| Algorithm Lab | Run BFS, DFS, Kosaraju SCC, cycle search, the sliding window or min-heap top-k on the full network or a time window, with measured time, complexity, output drawing and table. Comparisons: BFS vs DFS from the same start (live time and memory), min-heap vs full sort on the same scores, cycle search against k |
| Performance & Evaluation | Saved benchmarks against theory (log-log slopes), memory, cycle search and top-k experiments, and precision/recall/F1 against the labels |
| Suspicious Patterns | Time-ordered cycles (exact transaction match vs same accounts only), fan-in/fan-out, DFS chains, strongly connected groups |
| Account Investigation | Heap review queue, the score's three indicators, rank, pattern involvement, connected accounts and transactions |

Colours have one meaning each: amber = selected account, red = laundering-labelled transaction, grey = ordinary, green = a check that passed. The page files are in `app/views/` (not `app/pages/`, which Streamlit would treat as its older multipage layout and run without `app/main.py`). A walkthrough for the demonstration is in [docs/demo_scenarios.md](docs/demo_scenarios.md).

## Running tests

```bash
python -m pytest
```

## Repository structure

```
data/raw/            original dataset files (not in git)
data/processed/      preprocessed data (not in git)
notebooks/           exploratory analysis
src/preprocessing/   loading and cleaning
src/graph/           graph construction (adjacency lists)
src/algorithms/      hand-implemented algorithms (BFS, DFS, ...)
src/analysis/        pattern detection and account prioritization
src/visualization/   plotting helpers
app/                 Streamlit application
tests/               pytest test suite
results/             figures and performance measurements
docs/                design and algorithm documentation
```

## Principles

- BFS, DFS and the other selected algorithms are implemented by hand. NetworkX is used only to check our results independently.
- All statistics, outputs and performance numbers come from real runs. None are made up.
