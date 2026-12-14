# Pseudocode, Correctness and Complexity (Phase 3)

`docs/algorithms.md` explains the algorithms in plain language. This page gives the formal version. Measured results are in `docs/experiments.md`.

**Notation.** V = number of accounts, E = number of transactions, Out(u) = receivers of u's transactions, In(u) = senders of u's incoming transactions. The graph is stored as adjacency lists, so reading all of Out(u) costs O(1 + out-degree of u), and the sum of all out-degrees is E.

"Space" means extra memory beyond the graph itself, which takes O(V + E). Dictionary operations are counted as O(1), their expected cost.

## Summary

| Algorithm | Best | Worst | Extra space |
|---|---|---|---|
| Graph construction (counting sort) | O(V + E) | O(V + E) | O(V + E) |
| BFS | O(1): the start has no receivers | O(V + E) | O(V) |
| DFS | O(1): the start has no receivers | O(V + E) | O(V + E) |
| Kosaraju | O(V + E) | O(V + E) | O(V) |
| Cycle search, limit k | O(V + E log E): there are no cycles | O(V · dᵏ) | O(V + E) + output |
| Time check of one cycle | O(km log m) | O(k²m log m) | O(km) |
| Sliding-window fans | O(V + E): already in time order* | O(V + E log E) | O(V + largest degree) |
| Heap top-k | O(V + k log k) | O(V log k) | O(k) |

\* This depends on the library's sorting method. The general bound is O(V + E log E).

Average case: for BFS and DFS the cost is proportional to the part of the network that is actually reached. For the heap, if scores come in random order, only about k·ln(V/k) items ever enter the full heap, so the average is O(V + k log k · log(V/k)), close to linear.

Graph construction is covered in `docs/graph_representation.md`.

---

## 1. BFS

```
BFS(G, s)
1  level[s] ← 0;  parent[s] ← none;  Q ← [s]
2  while Q is not empty
3      u ← DEQUEUE(Q)
4      for each v in Out(u)
5          if v has no level
6              level[v] ← level[u] + 1;  parent[v] ← u
7              ENQUEUE(Q, v)
8  return level, parent
```

**Claim.** When BFS ends, level[v] is the minimum number of transfers δ(v) from s to v, for every reachable v.

**Proof.**
1. *Levels are never too small.* level[v] is set from level[u] + 1 along a real transaction u → v, so it is the length of a real path. Hence level[v] ≥ δ(v).
2. *The queue is in level order.* The queue only ever holds accounts of level d followed by accounts of level d + 1. This is true at the start, and stays true because removing an account of level d adds accounts of level d + 1 at the back.
3. *Levels are never too large.* Suppose some account has a level that is too large, or none, and let v be one with the smallest δ(v). Let u be the account before v on a shortest path, so δ(v) = δ(u) + 1. By the choice of v, level[u] = δ(u). When u is removed from the queue, either v has no level and gets δ(u) + 1 = δ(v), or it was given one earlier by an account removed before u, which by (2) has level ≤ level[u], so level[v] ≤ δ(u) + 1 = δ(v). Both contradict the assumption. ∎

**Time.** Line 5 lets each account enter the queue once, so line 3 runs at most V times. Line 4 runs once per transaction of each visited account, at most E times in total. T = O(V) + O(E) = **O(V + E)**.

**Space.** Queue, levels and parents hold at most V entries each: **O(V)**.

---

## 2. DFS

```
DFS(G, s)
1  state[s] ← ACTIVE;  S ← [(s, Out(s))]
2  while S is not empty
3      (u, remaining) ← TOP(S)
4      if remaining is empty
5          state[u] ← FINISHED;  POP(S)
6      else
7          v ← take next from remaining
8          if v = u                  skip                  // self-transfer
9          else if v not seen        state[v] ← ACTIVE;  parent[v] ← u;  PUSH(S, (v, Out(v)))
10         else if state[v] = ACTIVE     report back edge (u, v)
```

**Claim.** The part of the network reachable from s contains a cycle of two or more accounts if and only if DFS reports a back edge.

**Proof.**
- (⇐) The active accounts are exactly those on the stack, and each was reached from the one below it. If (u, v) is reported, v is on the stack below u, so there is a path v → … → u. Adding u → v closes a cycle.
- (⇒) Take a cycle, and let v be its first account that DFS visits. Let u be the account before v on the cycle. When v becomes active, no other account of the cycle has been visited, and they form a path from v to u. DFS does not finish v before everything reachable from v through unvisited accounts has been visited and finished (white-path theorem), so u is read while v is still active. When u's transaction to v is read, v is ACTIVE and (u, v) is reported. ∎

**Time.** Each account is pushed and popped once, and each transaction is taken once in line 7: **O(V + E)**.

**Space.** The stack keeps the receiver list of each active account. Their total length is at most E: **O(V + E)**.

---

## 3. Kosaraju's strongly connected components

```
KOSARAJU(G)
1  F ← empty list
2  for each account r not yet seen
3      DFS from r along transactions; append each account to F when it finishes
4  for each account r in F, in REVERSE order
5      if r has no component
6          search from r AGAINST the direction of transactions,
           entering only accounts without a component
7          everything reached becomes one new component
```

**Lemma.** Let X and Y be different components with a transaction from X into Y. Then the last account of X to finish in round 1 finishes after every account of Y.

*Proof.* Let x be the first account visited in X ∪ Y.
- If x is in X: every account of X and Y can be reached from x through unvisited accounts, so all of them finish before x. So x, in X, finishes last.
- If x is in Y: all of Y finishes by the time x finishes. No account of X can be reached from Y, otherwise X and Y would be one component. So X is visited later and finishes later. ∎

**Claim.** Each search in line 6 collects exactly one component.

**Proof.** By induction on the searches. Assume all components collected so far are correct, and let r be the next root, in component C. No account of C has been collected, so the search reaches all of C, because its accounts can all reach r. Could it enter an account of another, uncollected component D? That would need a transaction from D into C. By the lemma, D would contain an account that finished after all of C, including r. But roots are taken in reverse finishing order, so that account would already have been a root and D would be collected. Contradiction. ∎

**Time.** Round 1 reads every transaction once and round 2 reads every incoming transaction once: O(V + E) + O(V + E) = **O(V + E)**.

**Space.** Order, stack, component numbers: **O(V)**. The reversed graph is already part of our representation.

---

## 4. Cycle search with a length limit

```
FIND-CYCLES(G, k)
1  comp ← KOSARAJU(G)
2  keep only transfers between different accounts of the same component
3  for each account s in a component of 2 or more accounts
4      dist[v] ← fewest transfers from v back to s, using accounts numbered ≥ s     // reversed BFS
5      EXTEND([s], s)

EXTEND(path, u)
6  for each different receiver v of u
7      if v = s                                    report path as a cycle
8      else if v not on path and dist[v] exists and |path| + dist[v] ≤ k
9          append v to path;  EXTEND(path, v);  remove v from path
```

**Claim.** Every simple cycle of 2 to k accounts is reported exactly once, and nothing else is reported.

**Proof.**
- *Only valid cycles.* A path is made of real transfers, has no repeated account (line 8), and line 7 closes it with a real transfer back to s. Line 8 gives |path| + dist[v] ≤ k with dist[v] ≥ 1, so after adding v the path has at most k accounts.
- *None missed.* All accounts of a cycle reach each other, so they share a component, and lines 1–2 remove nothing that is needed. Let C be a cycle with smallest account s and n ≤ k accounts: s = c₁ → c₂ → … → cₙ → s. When the path is [c₁ … cᵢ], consider adding cᵢ₊₁. It is not on the path. The rest of C leads from cᵢ₊₁ back to s in n − i transfers using only accounts numbered ≥ s, so dist[cᵢ₊₁] ≤ n − i. Hence |path| + dist ≤ i + (n − i) = n ≤ k, and line 8 allows it. By induction the search builds all of C and reports it.
- *No duplicates.* dist only contains accounts numbered ≥ s, so a cycle is only found from its smallest account. From there, its order of accounts is fixed. ∎

**Time.** Let d ≥ 2 bound the number of different receivers, and of different senders, of an account inside its component. From each start, the reversed BFS looks at no more than about dᵏ transfers, and a path can be extended in at most d ways, up to k times: **O(V · dᵏ)** in the worst case. This cannot be avoided in general, because the number of cycles itself can grow exponentially with k. The length limit and the component step keep it practical for our network.

**Space.** Reduced lists O(V + E), path O(k), plus the reported cycles.

---

## 5. Time check of a cycle

```
TIME-ORDERED(cycle c₁ … c_k, limit L)
1  for each step i: T_i ← sorted times of the transactions from account i to the next
2  for each starting step f
3      for each time t₀ in T_f
4          now ← t₀
5          for the next k − 1 steps i, going round the cycle
6              now ← earliest time in T_i later than now       // binary search
7              if there is none, stop this attempt
8          if now − t₀ ≤ L, remember the trip if it is the shortest so far
9  return the shortest trip, or none
```

**Claim.** If a time-ordered trip within L exists, the algorithm finds one, and it returns a shortest one.

**Proof.** Fix the first transaction t₀ and any valid trip t₀ < t₁ < … < t_{k−1}. Let g₀ = t₀, g₁, … be the greedy choices. We show gᵢ ≤ tᵢ by induction. It is true for i = 0. If gᵢ ≤ tᵢ, then tᵢ₊₁ > tᵢ ≥ gᵢ, so tᵢ₊₁ is one of the options for the greedy step, which takes the earliest, so gᵢ₊₁ ≤ tᵢ₊₁. The greedy trip therefore never gets stuck when a valid trip exists, and ends no later than it. Since all first transactions are tried, the shortest trip overall is found. ∎

**Time.** At most km choices of first transaction, each followed by k − 1 binary searches of O(log m): **O(k² m log m)**, where m is the largest number of transactions in one step.

---

## 6. Sliding-window fans

```
LARGEST-FAN(transactions of one account, window W)
1  sort the transactions by time;  left ← 1;  best ← 0;  count ← empty
2  for right ← 1 to n
3      count[partner(right)] ← count[partner(right)] + 1
4      while time(right) − time(left) > W
5          count[partner(left)] ← count[partner(left)] − 1
6          if it became 0, remove that partner from count
7          left ← left + 1
8      best ← max(best, number of partners in count)
9  return best
```

**Claim.** best is the largest number of different partners in any window of length W.

**Proof.** *Invariant:* at line 8, count describes exactly the transactions left … right, and left is the earliest transaction with time(right) − time(left) ≤ W. Lines 3–7 keep count correct, and since times are sorted, left only ever has to move forward. So at line 8 the window is the longest one ending at `right`. Any other window ending there is contained in it and cannot have more partners. Every window ends at some transaction, so the maximum over all `right` is the answer. ∎

**Time.** For an account with n transactions: sorting O(n log n). `right` moves n times and `left` at most n times in total, so the loop is O(n), not O(n²). Summed over all accounts: **O(V + E log E)**.

**Space.** O(n) for the current account, plus one result per account.

---

## 7. Top-k with a min-heap

```
TOP-K(items, k)
1  H ← empty min-heap
2  for each item x
3      if |H| < k               add x at the end and SIFT-UP
4      else if x > H.top        replace H.top by x and SIFT-DOWN
5  remove the smallest item repeatedly; return the items in reverse order
```

**Claim.** The result is the k largest items, in descending order.

**Proof.** *Invariant:* after reading i items, H holds the min(i, k) largest of them. It holds at the start. When H is full and x ≤ H.top, there are already k items at least as large as x, so leaving x out is safe. When x > H.top, the top is the smallest of k + 1 items, so dropping it keeps the k largest. After the last item, H holds the k largest overall. Line 5 removes them from smallest to largest, so reversing gives descending order. ∎

**Time.** A heap of k items has height ⌊log₂ k⌋, so each sift costs O(log k). Over V items: **O(V log k)**, plus O(k log k) for line 5. **Space:** O(k).
