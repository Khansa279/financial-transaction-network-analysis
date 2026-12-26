# Demonstration Scenarios

Start the app a few minutes before the presentation, so that the network is already loaded:

```bash
streamlit run app/main.py
```

Every number below can be seen live in the app.

## 1. The problem (Overview)

- 5,078,345 transactions between 515,088 accounts, and only 0.10% are labelled as laundering.
- **Say:** "Looking at single transactions is not enough. We look at how accounts are connected."

## 2. Following money with BFS (Algorithm Lab → BFS)

- Keep the example *277970 · centre of a labelled fan-out*, press **Run BFS**. With 3 transfers, BFS reaches 239 accounts. Each ring in the picture is one transfer further away; the measured time and O(V + E) are shown next to each other.
- Move the hop limit to 0 (no limit): 172,043 accounts.
- Open **Compare algorithms → BFS vs DFS** and press Run: both visit the same 172,043 accounts, and DFS needs about twice the memory on this input.
- **Say:** "Almost everything is connected eventually, so only nearby accounts are meaningful."

## 3. Is there a connection? (Network Explorer → Shortest path)

- Type 227609 as the account and keep 64100 as the target. The shortest connection has 9 transfers. Click an arrow to list its transactions.
- The table shows amounts around 8,000 USD moving on, step after step.

## 4. The main result (Suspicious Patterns → Cycles)

- 56 cycles of 4 or more accounts could really have happened in this time order. 31 of them have the same accounts as a labelled attempt; 5 of those also use exactly the attempt's transactions.
- Open the first one: 12 accounts, and the money returns to where it started. It is a *same accounts only* match: the time check chose some small unlabelled transfers between the same accounts (9 of its 12 steps are labelled).
- **Say:** "Loops alone give thousands of false alarms. Checking the time order raises precision from 0.01 to 0.51."

## 5. A weak pattern (Suspicious Patterns → Fan-in / fan-out)

- More than 1,000 accounts pay 12 to 20 others within four days.
- **Say:** "Many ordinary accounts do this. Alone, it proves nothing, and our evaluation shows that."

## 6. Theory and practice (Performance & Evaluation)

- *Theory vs measured*: log-log slopes close to 1, as O(V + E) predicts; the dashed line is a fitted linear model.
- *Cycle search*: exponential on a random graph, almost flat on the IBM data.

## 7. Where to look first (Account Investigation)

- Show the reasons next to each account. Then switch on *Leave out very large accounts* and explain why: their size alone makes them look like fans.
- **Say:** "This is a review order, not a probability of fraud."

## Questions to expect

| Question | Short answer |
|---|---|
| Why not Dijkstra? | Our paths count transfers. An amount of money is not a cost, so BFS answers the real question. |
| Why Kosaraju before the cycle search? | Every cycle lies inside one connected group. Only 4.5% of accounts remain to be searched. |
| Is the cycle search exponential? | Yes, in the length limit k. It is fast here because accounts in the groups have only 1.35 different receivers on average. |
| Why is the greedy time check correct? | Taking the earliest later transaction never removes a later option. |
| Why a stack instead of recursion in DFS? | The search goes 3,519 accounts deep; Python allows about 1,000 nested calls. |
| How did you choose 96 hours and 12 accounts? | From the labelled attempts, so cycle recall may be optimistic for new data. The fan limit of 10 did not use labels. |
| Does this detect fraud? | No. It finds patterns worth a closer look in synthetic data. |
