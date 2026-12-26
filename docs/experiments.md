# Experiments and Evaluation (Phase 3)

Two questions are answered here:

1. **Performance:** do the algorithms grow the way the theory says?
2. **Usefulness:** how well do the patterns we find match the dataset's laundering labels?

Every number comes from a real run. To repeat them:

```bash
python -m src.analysis.benchmark                 # results/performance/*.csv
python -m src.analysis.evaluation                # results/evaluation.json
python -m src.visualization.experiment_plots     # results/figures/fig08 to fig15
```

Exact seconds depend on the computer; the growth pattern should not.

---

# Part A: Performance

## How we measured

- Laptop with an Intel processor (8 logical cores), 8 GB memory, Windows 11, Python 3.11.
- `time.perf_counter`, **median of 5 rounds**, garbage collector paused while timing.
- **Interleaved rounds:** every case is timed once, then all cases again. In our first attempt the five repeats of a case ran back to back, and a slow spell of the laptop made 500,000 transactions look slower than 5 million. We discarded those results and changed the method.
- Peak extra memory with `tracemalloc`, in a separate run because it slows the code.
- BFS and DFS start at the account with the most transfers. Their size is counted as the accounts and transactions they actually reach.

**Reading the growth exponent.** If time grows like nᵃ, then a is the slope on log-log axes. a = 1 is linear: double the size, double the time. a = 2 would be quadratic.

## A1. Random graphs, E = 5V (fig08, fig09)

From 1,000 accounts and 5,000 transactions up to 128,000 accounts and 640,000 transactions:

| Algorithm | Theory | Time exponent | Time at largest size | Memory exponent | Memory at largest size |
|---|---|---|---|---|---|
| Graph construction | O(V + E) | 1.11 | 0.94 s | 1.02 | 64.9 MB |
| BFS | O(V + E) | 1.11 | 0.37 s | 1.03 | 15.9 MB |
| DFS | O(V + E) | 1.08 | 0.55 s | 1.02 | 75.4 MB |
| Kosaraju | O(V + E) | 0.99 | 0.69 s | 1.02 | 18.2 MB |
| Fan-out window | O(V + E log E) | 0.97 | 2.42 s | 1.00 | 7.8 MB |

**What it shows.** All exponents are close to 1, which agrees with the theory and rules out quadratic growth. Values slightly above 1 are probably due to larger data no longer fitting in the processor's fast cache memory.

DFS needs almost five times the memory of BFS. That matches the theory: the DFS stack keeps the receiver lists of all active accounts, O(V + E), while BFS only needs O(V).

The log E factor of the fan algorithm is not visible. Each account sorts only its own short list, and the log factor is small.

## A2. Only E grows, or only V grows (fig11)

| | BFS | DFS | Kosaraju |
|---|---|---|---|
| V = 20,000; E from 100,000 to 500,000 (5×) | 0.07 → 0.18 s | 0.11 → 0.53 s | 0.10 → 0.63 s |
| E = 300,000; V from 20,000 to 100,000 (5×) | 0.12 → 0.28 s | 0.27 → 0.37 s | 0.28 → 0.45 s |

**What it shows.** Time rises with both V and E, as O(V + E) says. For DFS and Kosaraju, E matters more because there are more transactions than accounts. BFS depends less on E because it only does a quick check for each repeated receiver. These runs are short, so single points still wobble (for example DFS at V = 80,000); the trend is what counts.

## A3. Real data (fig10)

The first n transactions of the IBM file, up to all 5,078,345:

| Transactions | Construction | BFS | DFS | Kosaraju | Fan-out window |
|---|---|---|---|---|---|
| 50,000 | 0.06 s | 0.001 s | 0.001 s | 0.08 s | 0.46 s |
| 500,000 | 0.58 s | 0.007 s | 0.011 s | 0.83 s | 3.73 s |
| 1,000,000 | 1.29 s | 0.07 s | 0.09 s | 1.40 s | 6.16 s |
| 5,078,345 | 6.53 s | 0.69 s | 1.05 s | 3.28 s | 10.92 s |
| **Exponent** | 1.18 | 0.94 | 0.94 | 0.90 | 0.75 |

**What it shows.** The full network is processed in seconds on an ordinary laptop. The fan exponent is below 1 because most of its time is a fixed cost per *account*, and accounts grow more slowly than transactions here: from 50,000 to 5 million transactions (100×), accounts only grow from 41,142 to 515,088 (13×).

## A4. Cycle search and the length limit k (fig12)

| | k = 4 | k = 8 | k = 12 |
|---|---|---|---|
| Random graph (1,000 accounts): cycles | 27 | 1,064 | 45,914 |
| Random graph: time | 0.02 s | 0.06 s | 0.40 s |
| IBM network: cycles | 4,476 | 6,621 | 12,885 |
| IBM network: time | 4.1 s | 3.8 s | 4.3 s |

**What it shows.** On the random graph the number of cycles grows about 2.6 times for each extra account allowed: exponential growth, as the theory warns. On the IBM network the time hardly changes, because accounts inside the connected groups have only 1.35 different receivers on average. Most of the 4 seconds goes into finding the groups and preparing the lists.

**The worst case is real, but our data is far from it.** On a denser network the limit k would be essential.

## A5. Heap or sorting? (fig13)

Best k of 1,000,000 scores:

| k | 10 | 100 | 1,000 | 10,000 |
|---|---|---|---|---|
| Our heap, O(V log k) | 0.08 s | 0.13 s | 0.13 s | 0.63 s |
| Python's built-in sort, O(V log V) | 0.58 s | 0.50 s | 0.49 s | 0.44 s |

**What it shows.** For a short list (k = 100, our use) the heap is about 4 times faster, even though the built-in sort is compiled C code and ours is plain Python. For k = 10,000 sorting wins. The heap is the right choice *because* we need a short list.

---

# Part B: Do the patterns match the labels?

The labels were not used to find anything. They are only used here.

- **Precision:** of what we flagged, how much is labelled?
- **Recall:** of what is labelled, how much did we flag?
- **F1:** the balance of both.

Accuracy is not used: 98.8% of accounts have no label, so flagging nobody would already be 98.8% "accurate".

**Settings.** The window (96 h) and the longest cycle (12) were chosen in Phase 1 and 2 after looking at how long and how large the labelled attempts are. Cycle recall is therefore somewhat optimistic for new data. The fan threshold (10) was chosen without the labels.

## B1. Cycles (fig14)

A cycle counts as correct if it has exactly the accounts of a labelled CYCLE attempt. The 54 attempts involve 49 different groups of accounts. This is an account-set match, not a transaction match: of the 31 matching time-ordered cycles with 4+ accounts, only 5 use exactly the attempt's transactions.

| Method | Cycle size | Found | Labelled | Correct | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|
| All loops | 2+ | 8,477 | 49 | 49 | 0.006 | 1.00 | 0.01 |
| All loops | 4+ | 4,457 | 31 | 31 | 0.007 | 1.00 | 0.01 |
| Time-ordered | 2+ | 2,675 | 49 | 44 | 0.016 | 0.90 | 0.03 |
| Time-ordered | 3+ | 161 | 40 | 35 | 0.217 | 0.88 | 0.35 |
| **Time-ordered** | **4+** | **51** | **31** | **26** | **0.510** | **0.84** | **0.63** |

**What it shows.** This is our main result. Looking for loops alone finds every labelled cycle but buries it among thousands of ordinary ones. Adding the **time check** raises precision from 0.01 to 0.51 for cycles of 4 or more accounts, while still finding 84% of them.

Some "wrong" cycles are not entirely wrong: of the 172 time-ordered cycles with 3 or more accounts, 72 (42%) have a labelled transaction on every step, although not all belong to a CYCLE attempt.

*Counting note:* 172 and 56 cycles (3+ and 4+ accounts) become 161 and 51 here because the same accounts can form more than one cycle in a different order.

## B2. Fan-in and fan-out

Correct means the centre of a labelled fan is flagged.

| Partners needed | Fan-in: flagged | Precision | Recall | Fan-out: flagged | Precision | Recall |
|---|---|---|---|---|---|---|
| 3 | 67,668 | 0.001 | 0.95 | 53,036 | 0.001 | 0.79 |
| 5 | 10,623 | 0.003 | 0.82 | 23,959 | 0.001 | 0.63 |
| **10 (used)** | **2,727** | **0.007** | **0.51** | **2,316** | **0.009** | **0.49** |
| 15 | 1,658 | 0.005 | 0.21 | 350 | 0.023 | 0.19 |

**What it shows.** Fans alone are a **weak** signal. About half of the labelled centres are found, but more than 99% of the flagged accounts are not labelled fan centres. No threshold fixes this, because many ordinary accounts (shops, employers) have the same shape. Fans are useful only together with other evidence.

## B3. Accounts

6,357 of 515,088 accounts (1.2%) take part in a labelled transaction.

| Rule | Flagged | Correct | Precision | Recall | Compared with random choice |
|---|---|---|---|---|---|
| On a time-ordered cycle (3+) | 498 | 241 | 0.484 | 0.038 | 39× |
| Fan-in ≥ 10 | 2,727 | 292 | 0.107 | 0.046 | 9× |
| Fan-out ≥ 10 | 2,316 | 156 | 0.067 | 0.025 | 5× |
| Score ≥ 1 | 5,420 | 645 | 0.119 | 0.102 | 10× |
| Score ≥ 2 | 121 | 44 | 0.364 | 0.007 | 29× |

**What it shows.** Every rule beats random choice clearly, and cycles are the strongest. Recall is low: 90% of labelled accounts have a score of 0, because they belong to patterns we do not search for or to small ones that look ordinary.

## B4. Review order (fig15)

Share of labelled accounts among the first k:

| First k accounts | 50 | 100 | 500 | 1,000 | 5,000 |
|---|---|---|---|---|---|
| **Our score** | **64%** | **44%** | **14%** | **13%** | **12%** |
| Most transactions | 34% | 22% | 10% | 7% | 4% |
| Most USD moved | 16% | 14% | 6% | 4% | 3% |
| Any account | 1.2% | 1.2% | 1.2% | 1.2% | 1.2% |

**What it shows.** Our score gives a better review order than simply taking the busiest or richest accounts.

**Be careful with the 64%.** The first 15 places are very large accounts at bank 070. All 15 have a label, but only 633 of their 452,751 transactions are labelled (0.14%, close to the 0.10% of the whole dataset). With so much activity, having at least one is almost unavoidable. Without these 15, our score has 17 labelled accounts among the remaining 35 (49%), and "most transactions" has only 2 of 35 (6%). The advantage remains, and this is the fairer comparison.

---

# Conclusions

1. The measured growth agrees with the theory for every algorithm, and the full network of 5 million transactions is processed in seconds.
2. **Structure alone is not enough; time makes it useful.** The time check raises cycle precision from 0.01 to 0.51.
3. Fans are too common to be meaningful alone.
4. Combining simple, explainable indicators gives a better review order than account size.

# Limitations

- The data is synthetic. Results on real bank data may differ.
- A missing label is treated as "not laundering".
- We target cycles and fans. STACK, BIPARTITE, RANDOM, GATHER-SCATTER and SCATTER-GATHER attempts are not searched for as separate patterns.
- The time window and cycle length were informed by the labelled attempts (see *Settings*).
- A detected pattern is a reason to look closer, **not evidence of a crime**.
