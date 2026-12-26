"""What each implemented algorithm does: shown in the Algorithm Lab and on the overview.

Only algorithms that exist in src/algorithms are listed here.
"""

ALGORITHMS = {
    "BFS": {
        "problem": "Which accounts can money reach, and in how few transfers?",
        "input": "Start account, hop limit, optional target, graph scope",
        "output": "Reached accounts by level, BFS tree, shortest path",
        "time": "O(V + E)",
        "space": "O(V)",
        "source": "src/algorithms/bfs.py",
    },
    "DFS": {
        "problem": "Where does a chain of payments lead, and does it come back?",
        "input": "Start account, graph scope",
        "output": "Visit order, chain depth, back edges (each closes a cycle)",
        "time": "O(V + E)",
        "space": "O(V + E)",
        "source": "src/algorithms/dfs.py",
    },
    "Kosaraju SCC": {
        "problem": "Which groups of accounts can all reach each other?",
        "input": "Graph scope",
        "output": "Strongly connected component of every account",
        "time": "O(V + E)",
        "space": "O(V)",
        "source": "src/algorithms/scc.py",
    },
    "Cycle search": {
        "problem": "Which loops of payments exist, and could money really go round them?",
        "input": "Most accounts per cycle (k), time limit, graph scope",
        "output": "All simple cycles ≤ k; the time-ordered ones with their transactions",
        "time": "O(V · dᵏ) worst case",
        "space": "O(V + E) + output",
        "source": "src/algorithms/cycles.py",
    },
    "Sliding window": {
        "problem": "How many different partners does one account deal with in a short time?",
        "input": "Account, direction (fan-in / fan-out), window length",
        "output": "Most distinct partners in any window, and that window's transactions",
        "time": "O(n log n), n = its transactions",
        "space": "O(n)",
        "source": "src/algorithms/fans.py",
    },
    "Min-heap top-k": {
        "problem": "Which k accounts should be reviewed first?",
        "input": "k, accounts to include",
        "output": "k highest-scoring accounts, best first",
        "time": "O(V log k)",
        "space": "O(k)",
        "source": "src/algorithms/heap.py",
    },
}
