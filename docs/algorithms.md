# Algorithms (Phase 2)

Each section explains what problem the algorithm solves, why we need it, how it works, why it is correct, what it costs and what its output tells us. V = accounts, E = transactions.

All algorithms are written by hand in `src/algorithms/`. NetworkX is used only in the tests, to check our answers. Pseudocode and formal proofs are in `docs/complexity_and_proofs.md`; measurements and evaluation are in `docs/experiments.md`.

## Overview

| Algorithm | File | Question it answers | Time | Extra space |
|---|---|---|---|---|
| BFS | `bfs.py` | Who can this account reach, in how few transfers? | O(V + E) | O(V) |
| DFS | `dfs.py` | Where does a chain of transfers lead, and does it come back? | O(V + E) | O(V + E) |
| Kosaraju | `scc.py` | Which accounts can all reach each other? | O(V + E) | O(V) |
| Cycle search (backtracking) + time check (greedy) | `cycles.py` | Which loops exist, and could money really have gone round them? | Exponential in the length limit k in the worst case | O(V + E) + output |
| Sorting + sliding window | `fans.py` | Who deals with many accounts in a short time? | O(V + E log E) | O(V + largest degree) |
| Min-heap top-k | `heap.py` | Which k accounts should be reviewed first? | O(V log k) | O(k) |

How they fit together: Kosaraju narrows the network → cycle search runs only there → the sliding window finds fans → the heap ranks accounts using both. BFS and DFS explore the network around any account.

**Why other algorithms were left out**

| Algorithm | Reason |
|---|---|
| Tarjan | Same result and same O(V + E) as Kosaraju, but harder to explain |
| Dijkstra | Needs a meaningful cost per transfer; an amount of money is not a cost |
| Time-respecting BFS | The time check on cycles already covers the time question we need |
| PageRank | Would mainly highlight the few very large accounts at bank 070, which plain counts already show |

---

## 1. Breadth-First Search

**Problem and need.** Starting from one account, find every account money could reach and the fewest transfers needed. This answers "how closely are these two accounts connected?"

**How it works.** Put the start account in a queue. Repeatedly take the first account out and add every receiver not seen before. Accounts come out in order of distance: first 1 transfer away, then 2, and so on.

**Example.** A→B, A→C, B→D, C→D gives levels A = 0, B = 1, C = 1, D = 2.

**Why it is correct.** The queue is first-in-first-out, so all accounts at distance d are processed before any at distance d + 1. An account is therefore first found from an account at the smallest possible distance, and its level is the true minimum.

**Cost.** Each account enters the queue once and each transaction is read once: O(V + E). The queue, levels and parents hold at most V entries: O(V).

**Output.** Visiting order, level of each account, and parent links that give the shortest path. `max_hops` limits the search to nearby accounts.

**Real result.** From account 277970 (the centre of a labelled fan-out), 16 accounts are 1 transfer away, 50 are at level 2 and 172 at level 3. With no limit, BFS reaches 172,043 accounts (33% of the network) in up to 50 levels. Being reachable is therefore weak evidence on its own, and nearby levels are the useful ones.

## 2. Depth-First Search

**Problem and need.** Follow money along a chain, and notice when it returns to an account already on that chain.

**How it works.** Go to a new receiver whenever possible; step back when there is none. Each account is *not seen*, *active* (on the current chain) or *finished*. A transfer to an **active** account is a *back edge*, which closes a cycle.

**Example.** A→B→C→A: when DFS is at C, A is still active, so C→A is a back edge and the cycle is A, B, C.

**Why it is correct.** If u→v is a back edge, v is active, so there is a path v → … → u, and the edge closes it. Conversely, take any cycle and let v be the first of its accounts that DFS visits. All the others are reached before v finishes, so when DFS reads the cycle's last transfer into v, v is still active. That transfer is a back edge.

**Cost.** Each account is opened once and each transaction read once: O(V + E). We use our own stack instead of recursion: on the real network DFS went 3,519 accounts deep, beyond Python's default limit of 1,000 calls. The stack holds the receiver lists of the active accounts, at most O(V + E).

**Output.** Visiting order, finishing order, chains (parent links) and back edges.

**Note.** DFS tells us *whether* there is a cycle and gives some of them. It does not list them all, which is why section 4 is needed.

## 3. Kosaraju's strongly connected components

**Problem and need.** Find groups in which every account can reach every other. Every cycle lies completely inside one group, so accounts alone in their group can be skipped when looking for cycles.

**How it works.**
1. Run DFS over the whole graph and note the order in which accounts *finish*.
2. Take accounts in reverse finishing order and search along *reversed* transfers. Everything reached in one go is one group.

**Why it is correct.** If group X has a transfer into group Y, the last account of X finishes after every account of Y. Reverse finishing order therefore starts with X. With transfers reversed, X no longer leads into Y, so the search cannot leak into a group that has not been collected yet. It collects exactly one group each time.

**Cost.** Two passes: O(V + E). Our graph already stores incoming transfers, so there is no reversed graph to build.

**Real result.** 494,769 groups, of which only 2,928 have 2 or more accounts. The largest has 17,075 accounts; the next has 12. **Cycle search therefore only has to look at 23,247 of 515,088 accounts (4.5%).**

## 4. Cycle search with a length limit

### 4a. Finding the loops: backtracking

**Problem and need.** List every loop A → B → … → A with at most k accounts.

**How it works.** Start a path at an account and extend it one receiver at a time. If the next receiver is the start, record a cycle. If no extension works, remove the last account and try another (backtrack). Two rules avoid wasted work:
- **No duplicates:** a cycle is only listed from its smallest account number.
- **Early stop:** a reversed BFS gives the number of transfers needed to return to the start. If that no longer fits within k, the path is abandoned.

**Why it is correct.** Every possible extension is tried except those that cannot return to the start within k accounts, so no valid cycle is lost. Each cycle has exactly one smallest account, so it is listed exactly once.

**Cost.** Up to O(V · dᵏ) for d different receivers per account, which is exponential in k, because there can be that many cycles. This is why k is limited. In practice it is fast, because inside the groups an account has only 1.35 different receivers on average.

**Why k = 12?** It covers the longest labelled cycle, and the full search takes about 5 seconds.

### 4b. Time check: greedy

**Problem and need.** A loop in the graph does not mean money went round it: A→B may have happened *after* B→C. We check whether one transaction per step can be chosen so that each is later than the one before, all within 96 hours.

**How it works.** For each possible first transaction, always take the **earliest later** transaction for the next step (found with binary search).

**Why greedy is correct.** Suppose a valid trip uses a later transaction at some step. Replacing it with the earliest one means arriving sooner, so every following transaction is still available. The greedy choice never loses a solution.

**Cost.** O(k² · m · log m) for k accounts with at most m transactions per step.

**Real result.**

| Cycle length | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | Total |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Loops in the graph | 3,693 | 563 | 220 | 275 | 404 | 625 | 841 | 1,057 | 1,327 | 1,670 | 2,210 | 12,885 |
| Time-ordered within 96 h | 2,514 | 116 | 18 | 8 | 7 | 5 | 6 | 1 | 6 | 4 | 1 | 2,686 |

- The time check removes 98% of loops with 4 or more accounts (8,629 → 56).
- All 54 labelled CYCLE attempts are found as loops. 49 of them pass the time check; the other 5 are not in strict time order in the data.
- 31 of the 56 time-ordered cycles with 4 or more accounts involve exactly the accounts of a labelled attempt. Only 5 of these 31 also use exactly the attempt's transactions; in the other 26 the time check picked at least one different transfer between the same accounts (often a parallel transfer in the same minute). The app shows the two cases separately.

**Output.** The accounts on each cycle and one valid sequence of transactions (`results/time_ordered_cycles.csv`, 3 or more accounts). Two-account loops are ordinary two-way business, so they do not count towards the ranking.

## 5. Fan-in and fan-out with a sliding window

**Problem and need.** Find accounts that pay, or are paid by, many *different* accounts within a short time. Total counts are not enough: 10 partners in two weeks is ordinary, 10 in four days is less so.

**How it works.** Sort the account's transactions by time. Move a right pointer forward, adding partners. When the window becomes longer than 96 hours, move the left pointer forward and remove the partners that drop out. Remember the largest number of different partners.

**Why it is correct.** For each right end, the left pointer stops at the earliest transaction still inside 96 hours. That is the largest window ending there, so it contains the most partners. The best over all right ends is the best overall.

**Cost.** Each transaction enters and leaves the window once, which is linear. Sorting dominates: O(V + E log E).

**Why a threshold of 10 partners?** It was set from how common it is among all accounts, not from the laundering labels: 2,727 accounts reach it for fan-in and 2,316 for fan-out, about 0.5% each.

**Limitation.** Many legitimate accounts (shops, employers) also look like fans. And only 32 of 48 labelled fan-outs and 31 of 40 fan-ins have even 3 partners, so the small ones cannot be recognised by shape.

## 6. Account ranking with a min-heap

**Problem and need.** With 515,088 accounts, reviewers need a short list.

**Score: one point each for**
- being on a time-ordered cycle of 3 or more accounts,
- fan-in of 10 or more partners within 96 hours,
- fan-out of 10 or more partners within 96 hours.

Equal scores are ordered by total USD moved.

**How the heap works.** Keep the best k accounts so far, with the *weakest* at the top. A new account only has to beat that one; if it does, it replaces it and sinks to its place.

**Why it is correct.** An account is only discarded when k accounts at least as good are already held, so it cannot belong to the top k.

**Cost.** O(V log k), compared with O(V log V) for sorting everything. Memory is O(k).

**Real result.** The labels were *not* used for the score. Comparing afterwards:

| Score | Accounts | Involved in a labelled transaction | Share |
|---|---|---|---|
| 0 | 509,668 | 5,712 | 1.1% |
| 1 | 5,299 | 601 | 11.3% |
| 2 | 121 | 44 | 36.4% |

No account scored 3. A higher score does point to more labelled accounts, but most accounts with a score of 1 or 2 are **not** labelled, and 5,712 labelled accounts score 0. The score is a review order, **not a probability of fraud**. The first 15 places go to very large accounts at bank 070. All of them have some labelled transactions, but only 0.14% of their activity, close to the 0.10% of the whole dataset, so this mostly reflects their size.

---

## Running it

```bash
python -m src.analysis.account_ranking
```

This takes about a minute and writes `results/pattern_summary.json`, `results/time_ordered_cycles.csv` and `results/top_accounts.csv` (the top 100, each with its reasons).

## Note on comparing cycles with the labels

The data often has two transfers between the same accounts in the same minute, one labelled and one not, with different amounts (for example 8,463 USD and 317 USD). Our time check does not look at amounts, so it may pick either. Cycles are therefore compared with labelled attempts by the **accounts** involved, not by exact transactions. Checking that amounts stay similar around a cycle is a possible improvement.
