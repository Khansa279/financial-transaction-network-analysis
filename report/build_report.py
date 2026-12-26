"""Build the IEEE conference-style project report (Word).

Run from the project root:   python report/build_report.py
Writes report/Project_Report_IEEE.docx. The first page is left empty for a cover page.
Numbers come from results/*.json and results/performance/*.csv where practical.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "results" / "figures"
OUT = ROOT / "report" / "Project_Report_IEEE.docx"

SUMMARY = json.loads((ROOT / "results" / "dataset_summary.json").read_text(encoding="utf-8"))
PATTERNS = json.loads((ROOT / "results" / "pattern_summary.json").read_text(encoding="utf-8"))
EVAL = json.loads((ROOT / "results" / "evaluation.json").read_text(encoding="utf-8"))
REAL = pd.read_csv(ROOT / "results" / "performance" / "scaling_real.csv")
RANDOM = pd.read_csv(ROOT / "results" / "performance" / "scaling_random.csv")

COLUMN = Inches(3.45)
FONT = "Times New Roman"
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]

doc = Document()
counters = {"section": 0, "sub": 0, "fig": 0, "table": 0, "eq": 0}


# ------------------------------------------------------------------ styling helpers
def set_font(run, size=10, bold=False, italic=False, small_caps=False, mono=False):
    run.font.name = "Courier New" if mono else FONT
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Courier New" if mono else FONT)
    run.font.size = Pt(size)
    run.bold, run.italic = bold, italic
    run.font.small_caps = small_caps
    return run


def para(text="", size=10, align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent=True, before=0, after=0, bold=False,
         italic=False, keep=False):
    p = doc.add_paragraph()
    p.alignment = align
    fmt = p.paragraph_format
    fmt.first_line_indent = Inches(0.14) if indent else Inches(0)
    fmt.space_before, fmt.space_after = Pt(before), Pt(after)
    fmt.line_spacing = 1.0
    fmt.keep_with_next = keep
    if text:
        add_rich(p, text, size, bold, italic)
    return p


def add_rich(p, text, size=10, bold=False, italic=False):
    """Text with *italic* and **bold** spans."""
    parts = []
    i = 0
    while i < len(text):
        if text.startswith("**", i):
            j = text.index("**", i + 2)
            parts.append((text[i + 2:j], True, italic)); i = j + 2
        elif text[i] == "*":
            j = text.index("*", i + 1)
            parts.append((text[i + 1:j], bold, True)); i = j + 1
        else:
            j = min([k for k in (text.find("**", i), text.find("*", i)) if k != -1] or [len(text)])
            parts.append((text[i:j], bold, italic)); i = j
    for chunk, b, it in parts:
        set_font(p.add_run(chunk), size, b, it)


def heading(title):
    counters["section"] += 1
    counters["sub"] = 0
    p = para(align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, before=8, after=4, keep=True)
    set_font(p.add_run(f"{ROMAN[counters['section'] - 1]}. {title}"), 10, small_caps=True)


def subheading(title):
    counters["sub"] += 1
    p = para(align=WD_ALIGN_PARAGRAPH.LEFT, indent=False, before=4, after=2, keep=True)
    set_font(p.add_run(f"{chr(64 + counters['sub'])}. {title}"), 10, italic=True)


def bullets(items):
    for item in items:
        p = para(indent=False)
        p.paragraph_format.left_indent = Inches(0.2)
        p.paragraph_format.first_line_indent = Inches(-0.12)
        set_font(p.add_run("• "), 10)
        add_rich(p, item)


def equation(text):
    counters["eq"] += 1
    p = para(indent=False, before=2, after=2, align=WD_ALIGN_PARAGRAPH.LEFT)
    stops = p.paragraph_format.tab_stops
    stops.add_tab_stop(Inches(1.72), WD_TAB_ALIGNMENT.CENTER)
    stops.add_tab_stop(Inches(3.45), WD_TAB_ALIGNMENT.RIGHT)
    set_font(p.add_run("\t"), 10)
    set_font(p.add_run(text), 10, italic=True)
    set_font(p.add_run(f"\t({counters['eq']})"), 10)


def figure(path, caption, width=COLUMN):
    """Image and caption in ONE paragraph that Word keeps in one column."""
    counters["fig"] += 1
    p = para(indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, before=4, after=6)
    p.paragraph_format.keep_together = True
    p.add_run().add_picture(str(path), width=width)
    p.add_run().add_break(WD_BREAK.LINE)
    set_font(p.add_run(f"Fig. {counters['fig']}. "), 8)
    add_rich(p, caption, 8)
    return counters["fig"]


def borders(cell, **edges):
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_borders = OxmlElement("w:tcBorders")
    for edge, value in edges.items():
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), value)
        el.set(qn("w:sz"), "6" if value != "nil" else "0")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "000000")
        tc_borders.append(el)
    tc_pr.append(tc_borders)


def table(title, header, rows, widths, notes=None, align_right_from=1):
    counters["table"] += 1
    cap = para(indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, before=6, keep=True)
    set_font(cap.add_run(f"TABLE {ROMAN[counters['table'] - 1]}"), 8, small_caps=False)
    cap2 = para(indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, after=2, keep=True)
    set_font(cap2.add_run(title), 8, small_caps=True)
    t = doc.add_table(rows=len(rows) + 1, cols=len(header))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for row in t.rows:  # a row never breaks across columns or pages
        tr_pr = row._tr.get_or_add_trPr()
        tr_pr.append(OxmlElement("w:cantSplit"))
    for r, values in enumerate([header] + rows):
        for c, value in enumerate(values):
            cell = t.cell(r, c)
            cell.width = Inches(widths[c])
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(1)
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if (c >= align_right_from and r > 0) else (
                WD_ALIGN_PARAGRAPH.CENTER if r == 0 else WD_ALIGN_PARAGRAPH.LEFT)
            text = str(value)
            bold = text.startswith("**")
            set_font(p.add_run(text.strip("*")), 8, bold=(r == 0) or bold)
            p.paragraph_format.keep_with_next = r < len(rows)
            p.paragraph_format.keep_together = True
            edges = {}
            if r == 0:
                edges.update(top="single", bottom="single")
            if r == len(rows):
                edges.update(bottom="single")
            edges.setdefault("left", "nil"); edges.setdefault("right", "nil")
            borders(cell, **edges)
    if notes:
        n = para(notes, size=7, indent=False, before=2, after=6)
    else:
        para(after=4, indent=False)
    return counters["table"]


def columns(section, number):
    sect_pr = section._sectPr
    for old in sect_pr.findall(qn("w:cols")):
        sect_pr.remove(old)
    cols = OxmlElement("w:cols")
    cols.set(qn("w:num"), str(number))
    cols.set(qn("w:space"), "360")  # 0.25 inch between columns
    sect_pr.append(cols)


def page_setup(section):
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.top_margin, section.bottom_margin = Inches(0.75), Inches(1.0)
    section.left_margin = section.right_margin = Inches(0.625)


def new_section(kind, cols):
    section = doc.add_section(kind)
    page_setup(section)
    columns(section, cols)
    return section


def fmt(x, digits=2):
    return f"{x:.{digits}f}"


# ------------------------------------------------------------------ document defaults
normal = doc.styles["Normal"]
normal.font.name = FONT
normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
normal.font.size = Pt(10)

# Page 1: intentionally empty (for the cover page).
first = doc.sections[0]
page_setup(first)
columns(first, 1)
doc.add_paragraph()

# Title block (single column).
new_section(WD_SECTION.NEW_PAGE, 1)
p = para(align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, after=10)
set_font(p.add_run("Algorithmic Analysis of Financial Transaction Networks for Identifying "
                   "Suspicious Transaction Patterns"), 24)

authors = doc.add_table(rows=1, cols=3)
authors.alignment = WD_TABLE_ALIGNMENT.CENTER
for cell, (name, reg) in zip(authors.rows[0].cells, [("Khansa Aslam", "242887"), ("Nayab Gul", "242864"),
                                                      ("Amna Batool", "242881")]):
    cell.width = Inches(2.4)
    lines = [(name, 11, False), (f"Registration No. {reg}", 10, False),
             ("CS-332 Design and Analysis of Algorithms", 10, True), ("Group 06", 10, False)]
    first_line = True
    for text, size, italic in lines:
        q = cell.paragraphs[0] if first_line else cell.add_paragraph()
        first_line = False
        q.alignment = WD_ALIGN_PARAGRAPH.CENTER
        q.paragraph_format.space_after = Pt(0)
        set_font(q.add_run(text), size, italic=italic)
para(after=6, indent=False)

# Body: two columns.
new_section(WD_SECTION.CONTINUOUS, 2)

d, g, pt = SUMMARY["dataset"], SUMMARY["graph"], SUMMARY["patterns"]
cyc = {(r["method"], r["min_accounts"]): r for r in EVAL["cycles"]}
loose4, strict4, strict3 = cyc[("all loops", 4)], cyc[("time-ordered", 4)], cyc[("time-ordered", 3)]
rank = {(r["ranking"], r["k"]): r for r in EVAL["ranking"]}
comps = PATTERNS["components"]
in_groups_share = 23_247 / g["num_vertices"]

# ------------------------------------------------------------------ abstract
p = para(indent=True, after=4)
set_font(p.add_run("Abstract"), 9, bold=True, italic=True)
set_font(p.add_run("—This paper models 5,078,345 synthetic bank transactions between 515,088 accounts (IBM AML "
                   "HI-Small) as a directed, weighted, temporal multigraph and applies hand-implemented algorithms "
                   "to find structures associated with money laundering. Graphs are built in linear time with "
                   "counting sort into compressed adjacency lists. Breadth-first and depth-first search explore "
                   "the network; Kosaraju's algorithm finds strongly connected components and reduces the cycle "
                   f"search to {100 * in_groups_share:.1f}% of the accounts; a length-limited backtracking search "
                   "lists cycles, and a greedy procedure checks whether money could actually have travelled round "
                   "each one in time order; a sorting and sliding-window method detects fan-in and fan-out; and a "
                   "min-heap selects the top-k accounts for review. Each algorithm is given with its correctness "
                   "argument and time and space complexity, and the measured growth on random and real graphs "
                   "agrees with theory (log-log slopes between 0.75 and 1.18). Evaluated against the dataset's "
                   "labels, which the algorithms never read, the time-order check raises cycle precision from "
                   f"{loose4['precision']:.3f} to {strict4['precision']:.2f} while keeping recall at "
                   f"{strict4['recall']:.2f}. All methods are available in an interactive application that runs "
                   "them live, measures them and compares them on equivalent inputs."), 9, bold=True)

p = para(indent=True, after=6)
set_font(p.add_run("Index Terms"), 9, bold=True, italic=True)
set_font(p.add_run("—graph algorithms, breadth-first search, depth-first search, strongly connected components, "
                   "cycle enumeration, greedy algorithms, sliding window, heaps, anti-money laundering."), 9,
         bold=True)

# ------------------------------------------------------------------ I. introduction
heading("Introduction")
para("Money laundering hides the origin of funds by moving them through chains of accounts. A single transfer "
     "rarely looks suspicious; the *structure* of many transfers does. Typical structures include circular "
     "transfers that return money to its source (cycles), one account paying many accounts (fan-out), many "
     "accounts paying one (fan-in) and long chains of intermediaries. These are graph questions: accounts are "
     "vertices, transactions are directed edges, and the structures are paths, cycles and neighbourhoods.")
para("The difficulty is scale. A network with millions of transactions rules out quadratic algorithms and makes "
     "naive cycle enumeration impractical. This project studies which classical algorithms answer each question "
     "efficiently, proves that they are correct, measures whether their running time grows as predicted, and "
     "checks how well their findings agree with labelled laundering attempts.")
para("The contributions are: (i) a linear-time construction of a temporal multigraph with 5.08 million edges; "
     "(ii) six algorithmic components with correctness proofs and complexity analysis, all written by hand; "
     "(iii) an experimental study on random and real graphs; (iv) an evaluation against two kinds of ground "
     "truth; and (v) an interactive application, the *Algorithm Lab*, in which every algorithm can be run, timed "
     "and compared on equivalent inputs. Detected patterns are treated as reasons for review, not as evidence of "
     "a crime.")

# ------------------------------------------------------------------ II. related work
heading("Background and Related Work")
para("Breadth-first search (BFS) and depth-first search (DFS) are the standard linear-time graph traversals [1]. "
     "Strongly connected components (SCCs) can be found in O(V + E) time by Tarjan's single-pass algorithm [2] or "
     "by Kosaraju's two-pass algorithm [3]; we use the latter because each pass is an ordinary DFS, which makes the "
     "proof easy to follow. Johnson's algorithm enumerates all elementary cycles in O((V + E)(c + 1)) time for c "
     "cycles [4]; since the number of cycles can be exponential, practical systems bound the cycle length. The IBM "
     "AML datasets [5], [6] provide synthetic transactions with labelled laundering attempts of eight pattern types, "
     "generated by a multi-agent simulator. Much recent work on these data trains graph neural networks; our aim is "
     "different: transparent, provably correct algorithms whose cost and output can be explained. NetworkX [7] is "
     "used only to check our results in the tests.")

# ------------------------------------------------------------------ III. dataset
heading("Dataset and Preprocessing")
subheading("IBM AML HI-Small")
para(f"The transaction file has {g['num_edges']:,} rows from 1 to 18 September 2022, with sender and receiver "
     "(bank, account), amounts in 15 currencies, payment format and a binary laundering label. The patterns file "
     f"lists {pt['attempts']} laundering attempts with their type. Table I summarises the data. Only "
     f"{100 * d['laundering_rate']:.2f}% of transactions are labelled, so accuracy is meaningless and we report "
     "precision, recall and F1.")
table("Dataset summary", ["Property", "Value"], [
    ["Transactions (edges, E)", f"{g['num_edges']:,}"],
    ["Accounts (vertices, V)", f"{g['num_vertices']:,}"],
    ["Distinct ordered sender–receiver pairs", f"{g['distinct_directed_pairs']:,}"],
    ["Self-transfers", f"{g['self_loops']:,}"],
    ["Largest out-degree / in-degree", f"{g['max_out_degree']:,} / {g['max_in_degree']:,}"],
    ["Density of distinct pairs", "3.8 × 10⁻⁶"],
    ["Laundering-labelled transactions", f"{d['laundering_transactions']:,}"],
    ["  … inside the known pattern attempts", f"{pt['transactions_listed']:,}"],
    ["  … with no pattern type", f"{pt['labelled_transactions_not_in_patterns']:,}"],
    ["Known attempts (8 pattern types)", f"{pt['attempts']}"],
    ["Accounts in a labelled transaction", f"{d['accounts_in_laundering']:,}"],
], [2.2, 1.1])
para("Two kinds of ground truth must be kept apart. The 5,177 labelled transactions mark *all* laundering; the "
     f"patterns file groups only {pt['transactions_listed']:,} of them into typed attempts, leaving "
     f"{pt['labelled_transactions_not_in_patterns']:,} without a pattern. Cycle and fan detection are therefore "
     "scored against the typed attempts, while account rules and the ranking are scored against all labels.")
subheading("Preprocessing")
para("Accounts are keyed by the pair (bank, account), because eight account numbers occur at two banks, and bank "
     "codes are kept as strings so leading zeros are not lost. No rows are removed: identical rows, self-transfers "
     "and repeated transfers between the same pair are kept as separate edges. Amounts are converted to USD with "
     "rates derived from the data itself: the median ratio of received to paid amount is computed for each of the "
     "201 observed currency pairs, and a BFS over the currency graph from US Dollar multiplies the ratios along "
     "each path. The median relative conversion error is 1.9 × 10⁻⁶, and every row with more than 1% error is "
     "below 1 USD, where cents are rounded. Each of the 3,209 pattern transactions matches exactly one row.")

# ------------------------------------------------------------------ IV. graph
heading("Graph Model and Construction")
para("The network is a directed, weighted, temporal multigraph G = (V, E). Each transaction is one edge u → v "
     "with attributes time, USD amount, payment format and label. The graph is very sparse, so an adjacency "
     "matrix (|V|² ≈ 2.65 × 10¹¹ cells) is impossible and adjacency lists are required.")
para("We store both outgoing and incoming lists in compressed sparse row (CSR) form: an offsets array of length "
     "V + 1 and an edge array of length E for each direction. Edge attributes are stored column-wise by edge id. "
     "Grouping edges by sender is a sort on integer keys in 0 … V − 1, so *counting sort* builds each direction in "
     "O(V + E) time instead of O(E log E). After the prefix-sum step, offsets[k] equals the number of keys smaller "
     "than k, which is exactly the first position of key k in sorted order; scanning items left to right makes the "
     "sort stable, so each vertex's edges stay in transaction order. The full graph occupies about 249 MB, "
     "including four attribute columns.")

# ------------------------------------------------------------------ V. algorithms
heading("Algorithms")
para("Table II lists the six components. Kosaraju narrows the network, cycle search runs only inside the "
     "components it finds, the sliding window measures fans, and the heap ranks accounts using both; BFS and DFS "
     "explore the neighbourhood of any account. Formal proofs are in the project documentation; the key argument "
     "of each is summarised below.")
table("Implemented algorithms and their complexity", ["Algorithm", "Question answered", "Time", "Space"], [
    ["BFS", "Reachable accounts, fewest hops", "O(V+E)", "O(V)"],
    ["DFS (iterative)", "Chains; back edges close cycles", "O(V+E)", "O(V+E)"],
    ["Kosaraju SCC", "Groups that all reach each other", "O(V+E)", "O(V)"],
    ["Cycle search", "All simple cycles of ≤ k accounts", "O(V·dᵏ)", "O(V+E)"],
    ["Greedy time check", "Is the cycle time-ordered?", "O(k²m log m)", "O(km)"],
    ["Sliding window", "Most distinct partners in Δt", "O(V+E log E)", "O(V+Δ)"],
    ["Min-heap top-k", "k accounts to review first", "O(V log k)", "O(k)"],
], [0.78, 1.37, 0.75, 0.55], notes="d: distinct receivers per account inside a component; m: transactions per "
                                     "cycle step; Δ: largest degree.", align_right_from=9)

subheading("Breadth-First Search")
para("A FIFO queue processes all accounts at distance δ before any at distance δ + 1, so the first time an account "
     "is reached is along a path with the fewest transfers. Each account enters the queue once and each "
     "transaction is read once, giving O(V + E) time and O(V) space. An optional hop limit restricts the search to "
     "nearby accounts. From account 277970, the centre of a labelled fan-out, BFS finds 16, 50 and 172 accounts at "
     "levels 1–3; without a limit it reaches 172,043 accounts (33% of the network) in up to 50 levels, so mere "
     "reachability is weak evidence and only near levels are informative.")

subheading("Depth-First Search")
para("DFS marks accounts as unseen, active (on the current chain) or finished. A transfer to an active account "
     "is a *back edge* and closes a cycle; by the white-path theorem, a reachable cycle always produces one. An "
     "explicit stack replaces recursion because the search reaches a depth of 3,519 accounts, beyond Python's "
     "default recursion limit. The stack holds the remaining receiver list of every active account, so the extra "
     "space is O(V + E), which the memory experiments confirm.")

subheading("Strongly Connected Components (Kosaraju)")
para("The first DFS pass records finishing order; the second searches the reversed graph in reverse finishing "
     "order, and each search collects exactly one component, because a component with an edge into another always "
     "contains an account that finishes later. Both passes are linear, and the stored incoming lists make the "
     f"reversed graph free. The network has {comps['total']:,} components, only "
     f"{comps['with_2_or_more_accounts']:,} with two or more accounts (largest {comps['largest'][0]:,}). Since "
     f"every cycle lies inside one component, the cycle search needs only 23,247 accounts "
     f"({100 * in_groups_share:.1f}%).")

subheading("Cycle Search and the Greedy Time Check")
para("Cycles of at most k accounts are enumerated by backtracking inside each component (Algorithm 1). Each cycle "
     "is reported only from its smallest account, so it is listed once, and a reversed BFS gives the distance "
     "back to the start, which prunes any path that can no longer close within k. The worst case is "
     "O(V · dᵏ), unavoidable because the number of cycles itself can be exponential; inside the components an "
     "account has only 1.35 distinct receivers on average, so k = 12 is practical.")
para("A loop in the graph does not mean that money travelled round it. For each candidate first transaction, the "
     "time check repeatedly takes the *earliest later* transaction on the next step, found by binary search. "
     "Greedy is safe: by induction, the greedy arrival time at each step is no later than that of any valid trip, "
     "so it never gets stuck when a solution exists. The shortest trip within 96 hours is kept.")
code = ["Algorithm 1: Cycle search with time check",
        "FIND-CYCLES(G, k, L)",
        " 1 comp ← KOSARAJU(G); keep edges inside comps",
        " 2 for each account s in a comp of ≥2 accounts",
        " 3   dist ← reversed BFS to s over ids ≥ s",
        " 4   EXTEND([s], s)",
        "EXTEND(path, u)",
        " 5 for each distinct receiver v of u",
        " 6   if v = s: report path",
        " 7   elif v ∉ path and |path|+dist[v] ≤ k:",
        " 8     push v; EXTEND(path, v); pop v",
        "TIME-ORDERED(c₁…c_k, L)",
        " 9 for each first step f and time t₀ in T_f",
        "10   now ← t₀",
        "11   for the next k−1 steps i:",
        "12     now ← earliest time in T_i > now",
        "13   keep trip if complete and now−t₀ ≤ L"]
for i, line in enumerate(code):
    q = para(indent=False, before=4 if i == 0 else 0, after=4 if i == len(code) - 1 else 0)
    set_font(q.add_run(line), 7.5, bold=(i == 0), mono=(i != 0))

subheading("Fan Detection with a Sliding Window")
para("For each account, transactions are sorted by time and two pointers maintain the longest window of at most "
     "96 hours ending at each transaction, with a count of each partner. Every transaction enters and leaves the "
     "window once, so the scan is linear and sorting dominates: O(V + E log E). A threshold of 10 distinct "
     "partners was chosen from the distribution over all accounts (about 0.5% reach it), not from the labels.")

subheading("Account Ranking with a Min-Heap")
para("An account scores one point for each of: being on a time-ordered cycle of three or more accounts, fan-in "
     "of at least 10 partners and fan-out of at least 10 partners within 96 hours; ties are broken by USD moved. "
     "A min-heap of size k keeps the best accounts seen so far, so an account is discarded only when k better "
     "ones are held. This costs O(V log k) instead of O(V log V) for sorting. The score is a review order, not a "
     "probability of laundering.")

# ------------------------------------------------------------------ VI. application
heading("Interactive Application")
para("A Streamlit application presents the work in six pages and reuses the same modules as the experiments, so "
     "no algorithm is duplicated in the interface. A consistent colour code is used throughout: amber marks the "
     "account the user selected, red a laundering-labelled transaction, grey ordinary activity and green a check "
     "that passed. The overview (Fig. 1) separates the two kinds of ground truth and links every algorithm to the "
     "Algorithm Lab.")
figure(FIG / "app" / "fig_app_overview.png", "Overview page: dataset totals, the two kinds of ground truth, daily "
       "activity, payment formats, pattern types and findings computed from the saved results.")
para("The Network Explorer (Fig. 2) draws the neighbourhood of one account with senders on the left and receivers "
     "on the right; clicking an account or an arrow shows its details and transactions, and BFS views show "
     "reachability rings and shortest paths. Only bounded subgraphs are drawn, never the full network.")
figure(FIG / "app" / "fig_app_explorer.png", "Network Explorer for account 90433. The red arrow carries a "
       "laundering-labelled transaction; the selected account is amber.")
para("In the Algorithm Lab (Fig. 3) the user selects an algorithm, gives its input (start account, hop limit, k, "
     "time window, or the full network) and runs it. Every algorithm is presented the same way: problem, input, "
     "output, time and space complexity, then the measured running time, the input size, a drawing and a table. "
     "The comparison tab (Fig. 4) runs BFS and DFS from the same start on the same graph and confirms that both "
     "visit the same 172,043 accounts and examine the same 2,742,441 edges; with equal work, DFS used about twice "
     "the peak memory of BFS on this input. A second comparison runs the min-heap and a full sort on the same "
     "515,088 scores and checks that both return identical accounts.")
figure(FIG / "app" / "fig_app_lab_bfs.png", "Algorithm Lab running BFS from account 277970 with a hop limit of 3: "
       "specification row, measured time, BFS rings and accounts per level.")
figure(FIG / "app" / "fig_app_lab_compare.png", "BFS and DFS compared on an equivalent input: same start, same "
       "graph, same visited set; median time and peak memory.")
para("The Suspicious Patterns page (Fig. 5) lists the time-ordered cycles, fans, DFS chains and components with "
     "the transactions behind each. Cycle matches are shown precisely: an *exact transaction* match uses exactly "
     "the transactions of a labelled attempt, whereas a *same accounts only* match has the attempt's accounts but "
     "at least one different transfer, often a parallel transfer in the same minute. The Account Investigation "
     "page (Fig. 6) shows the review queue and, for one account, the three score indicators with their thresholds "
     "and points, its rank, its pattern involvement and its partners.")
figure(FIG / "app" / "fig_app_patterns.png", "Suspicious Patterns: time-ordered cycles by size and match type, and a "
       "12-account cycle whose time-ordered trip uses three unlabelled transfers (a same-accounts match).")
figure(FIG / "app" / "fig_app_accounts.png", "Account Investigation: heap review queue, the explainable score "
       "indicators, activity, pattern involvement and connected accounts.")

# ------------------------------------------------------------------ VII. experiments
heading("Experimental Results")
subheading("Setup")
para("Experiments ran on a laptop with an Intel processor (8 logical cores), 8 GB of memory, Windows 11 and Python "
     "3.11. Times are the median of five *interleaved* rounds (every case once, then all cases again) with garbage "
     "collection paused; peak extra memory is measured with tracemalloc in a separate run. Random graphs use fixed "
     "seeds. The growth exponent is the slope of log(time) against log(work), where work is the number of accounts "
     "and transactions an algorithm reads; a slope of 1 means linear growth.")


subheading("Scaling")
rows = []
for name in ["Graph construction", "BFS", "DFS", "Kosaraju", "Fan-out window"]:
    r, i = RANDOM[RANDOM.algorithm == name], REAL[REAL.algorithm == name]
    slope = lambda part: np.polyfit(np.log(part.work), np.log(part.seconds), 1)[0]
    rows.append([name, fmt(slope(r)), fmt(slope(i)), f"{i.seconds.iloc[-1]:.2f} s"])
table("Measured growth exponents (expected ≈ 1)", ["Algorithm", "Random", "IBM", "Full network"], rows,
      [1.25, 0.6, 0.6, 0.85])
para("All exponents lie between 0.75 and 1.18 (Table III, Figs. 7–8), consistent with the linear bounds and far "
     "from quadratic growth. Slightly superlinear values on random graphs are attributed to data outgrowing the "
     "processor cache. The fan algorithm grows sublinearly on the IBM prefixes because most of its cost is per "
     "account, and accounts grow only 13× while transactions grow 100×. The whole network is processed in "
     "seconds. Experiments varying only E or only V confirm that both terms of O(V + E) matter.")
new_section(WD_SECTION.CONTINUOUS, 1)
figure(FIG / "fig08_time_random.png", "Running time on random graphs with E = 5V, from 6,000 to 768,000 "
       "accounts plus transactions (log-log axes; dashed line: exactly linear growth).", width=Inches(7.2))
figure(FIG / "fig10_time_real.png", "Running time on the IBM network, using the first n transactions up to all "
       "5,078,345.", width=Inches(7.2))
new_section(WD_SECTION.CONTINUOUS, 2)
subheading("Memory")
mem = RANDOM[RANDOM.V == RANDOM.V.max()].set_index("algorithm").peak_mb
para(f"At 128,000 accounts DFS needs {mem['DFS']:.1f} MB against {mem['BFS']:.1f} MB for BFS, almost five times "
     "as much (Fig. 9), exactly as the analysis predicts: the DFS stack holds receiver lists, O(V + E), while the "
     "BFS queue holds accounts, O(V). Memory exponents are 1.00–1.03 for every algorithm.")
figure(FIG / "fig09_memory_random.png", "Peak extra memory on random graphs (log-log axes).")
subheading("Cycle Search and the Length Limit")
para("On a random graph with 1,000 accounts the number of cycles grows by about 2.6 times per extra account "
     "allowed, from 27 at k = 4 to 45,914 at k = 12, and the time follows (Fig. 10): the exponential worst case "
     "is real. On the IBM network the time stays near 4 s for every k, because Kosaraju leaves few accounts with "
     "few receivers. On denser networks the limit k would be essential.")
figure(FIG / "fig12_cycle_length.png", "Cycles found and running time against the length limit k.")
subheading("Heap versus Sorting")
para("Selecting the best k of 1,000,000 scores, the Python heap takes 0.13 s for k = 100 against 0.50 s for the "
     "built-in sort, about four times faster even though the sort is compiled C code (Fig. 11). For k = 10,000 "
     "sorting wins on constant factors. The heap is the right choice because reviewers need a short list.")
figure(FIG / "fig13_heap_vs_sort.png", "Top-k selection: min-heap O(V log k) against full sort O(V log V).")

# ------------------------------------------------------------------ VIII. evaluation
heading("Evaluation Against the Labels")
para("The labels are used only here. With TP the correct findings, FP the incorrect ones and FN the missed "
     "labelled cases:")
equation("Precision = TP / (TP + FP)")
equation("Recall = TP / (TP + FN)")
equation("F1 = 2 · Precision · Recall / (Precision + Recall)")
subheading("Cycles")
rows = [[("All loops" if m == "all loops" else "Time-ordered"), f"{n}+", f"{r['found']:,}", str(r["correct"]),
         f"{r['precision']:.3f}", f"{r['recall']:.2f}", f"{r['f1']:.2f}"]
        for (m, n), r in cyc.items()]
rows[-1] = ["**" + c + "**" for c in rows[-1]]
table("Cycle detection against labelled CYCLE attempts", ["Method", "Size", "Found", "TP", "P", "R", "F1"], rows,
      [0.85, 0.38, 0.5, 0.35, 0.45, 0.4, 0.4], align_right_from=1,
      notes="A found cycle is correct when it has the same set of accounts as an attempt (account-set match).")
para(f"Searching for loops alone finds every labelled cycle but buries it among thousands of ordinary ones "
     f"(Table IV). The time check raises precision for cycles of four or more accounts from "
     f"{loose4['precision']:.3f} to {strict4['precision']:.2f} and F1 from {loose4['f1']:.2f} to "
     f"{strict4['f1']:.2f}, while recall stays at {strict4['recall']:.2f} (Fig. 12). This is the main result: "
     "structure alone is not enough, and time makes it useful.")
para("The match is defined on account sets, not transactions. Of the 31 time-ordered cycles with four or more "
     "accounts that match an attempt's accounts, only 5 use exactly the attempt's transactions; in the other 26 "
     "the greedy check chose a different transfer between the same accounts, typically a parallel transfer in the "
     "same minute with a different amount. Checking amounts around the cycle is a possible refinement.")
figure(FIG / "fig14_cycle_evaluation.png", "Precision, recall and F1 of cycle detection before and after the "
       "time-order check.")
subheading("Fans, Accounts and Review Order")
fan = {(r["pattern"], r["threshold"]): r for r in EVAL["fans"]}
fi, fo = fan[("FAN-IN", 10)], fan[("FAN-OUT", 10)]
para(f"At the threshold of 10 partners, fan-in finds the centre of {100 * fi['recall']:.0f}% of labelled fan-in "
     f"attempts and fan-out {100 * fo['recall']:.0f}% of fan-outs, but precision stays below 1% for every "
     "threshold because many ordinary accounts have the same shape. Fans are a weak signal on their own.")
acc_rows = [[r["rule"].replace(">=", "≥"), f"{r['found']:,}", f"{r['correct']:,}", f"{r['precision']:.3f}",
             f"{r['recall']:.3f}"] for r in EVAL["accounts"]]
table("Account rules against accounts in a labelled transaction", ["Rule", "Flagged", "TP", "P", "R"], acc_rows,
      [1.35, 0.55, 0.45, 0.5, 0.5])
para("Every rule beats the 1.2% baseline (Table V); being on a time-ordered cycle is the strongest (precision "
     "0.48, 39 times random). Recall is low because 90% of labelled accounts belong to pattern types or sizes we "
     "do not target. For the review order (Fig. 13), our score places "
     f"{100 * rank[('our score', 50)]['precision']:.0f}% labelled accounts in the first 50, against "
     f"{100 * rank[('most transactions', 50)]['precision']:.0f}% when ranking by number of transactions and "
     f"{100 * rank[('most USD moved', 50)]['precision']:.0f}% by USD moved. The first 15 places are very large "
     "accounts whose labels mostly reflect their size; without them the score still places 49% labelled accounts "
     "among the remaining 35, against 6% for transaction count.")
figure(FIG / "fig15_ranking.png", "Share of labelled accounts among the first k accounts of each review order.")

# ------------------------------------------------------------------ IX. discussion
heading("Discussion and Limitations")
bullets([
    "The data are synthetic; results on real bank data may differ.",
    "A missing label is treated as not laundering, and the patterns file covers only 62% of labelled transactions.",
    "The 96-hour window and the 12-account limit were informed by the labelled attempts, so cycle recall may be "
    "optimistic for new data; the fan threshold did not use labels.",
    "Only cycles and fans are searched for explicitly; STACK, BIPARTITE, RANDOM, GATHER-SCATTER and SCATTER-GATHER "
    "attempts are not targeted.",
    "Cycle matching uses account sets; exact transaction matches are far fewer (5 of 31).",
    "Absolute running times depend on the machine; the growth rates are the reproducible result.",
])

# ------------------------------------------------------------------ X. conclusion
heading("Conclusion")
para("Classical algorithms, chosen to fit the structure of the data, analyse a network of five million "
     "transactions in seconds on a laptop. Linear-time construction and traversal make exploration cheap; "
     "Kosaraju's components shrink the exponential cycle search to a small fraction of the network; a greedy, "
     "provably safe time check turns structurally possible loops into chronologically possible ones and raises "
     "precision fifty-fold; and a heap produces a short, explainable review list. Measurements agree with the "
     "theoretical bounds, and the interactive Algorithm Lab lets each result be reproduced and compared live. "
     "Future work includes time-respecting path search for the chain-like pattern types and amount consistency "
     "checks around cycles.")

heading("Acknowledgment")
para("The authors thank Dr. Qurat-ul-Ain, instructor of CS-332 Design and Analysis of Algorithms, for her guidance.")

# ------------------------------------------------------------------ references (unnumbered heading in IEEE style)
p = para(align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, before=8, after=4, keep=True)
set_font(p.add_run("References"), 10, small_caps=True)
refs = [
    "T. H. Cormen, C. E. Leiserson, R. L. Rivest, and C. Stein, *Introduction to Algorithms*, 3rd ed. Cambridge, "
    "MA, USA: MIT Press, 2009.",
    "R. Tarjan, “Depth-first search and linear graph algorithms,” *SIAM J. Comput.*, vol. 1, no. 2, pp. 146–160, "
    "1972.",
    "M. Sharir, “A strong-connectivity algorithm and its applications in data flow analysis,” *Comput. Math. "
    "Appl.*, vol. 7, no. 1, pp. 67–72, 1981.",
    "D. B. Johnson, “Finding all the elementary circuits of a directed graph,” *SIAM J. Comput.*, vol. 4, no. 1, "
    "pp. 77–84, 1975.",
    "E. Altman, J. Blanuša, L. von Niederhäusern, B. Egressy, A. Anghel, and K. Atasu, “Realistic synthetic "
    "financial transactions for anti-money laundering models,” in *Proc. NeurIPS Datasets and Benchmarks Track*, "
    "2023.",
    "IBM, “AML-Data: Synthetic transaction data for anti-money laundering,” GitHub repository. [Online]. "
    "Available: https://github.com/IBM/AML-Data",
    "A. A. Hagberg, D. A. Schult, and P. J. Swart, “Exploring network structure, dynamics, and function using "
    "NetworkX,” in *Proc. 7th Python in Science Conf. (SciPy)*, 2008, pp. 11–15.",
]
for i, ref in enumerate(refs, start=1):
    q = para(indent=False, size=8)
    q.paragraph_format.left_indent = Inches(0.28)
    q.paragraph_format.first_line_indent = Inches(-0.28)
    set_font(q.add_run(f"[{i}]\t"), 8)
    q.paragraph_format.tab_stops.add_tab_stop(Inches(0.28))
    add_rich(q, ref, 8)

OUT.parent.mkdir(parents=True, exist_ok=True)
doc.save(OUT)
print("wrote", OUT)
