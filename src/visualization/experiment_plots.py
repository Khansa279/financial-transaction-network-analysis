"""Draw the Phase 3 charts from the saved measurements.

    python -m src.visualization.experiment_plots

Reads results/performance/*.csv and results/evaluation.json. Nothing is
measured or invented here.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.visualization.network_plot import SERIES, TEXT_SECONDARY, apply_style

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "results" / "performance"
FIGURES = ROOT / "results" / "figures"
ALGORITHMS = ["Graph construction", "BFS", "DFS", "Kosaraju", "Fan-out window"]
LINE = {"marker": "o", "markersize": 6, "markeredgecolor": "white"}


def growth_exponent(size, seconds) -> float:
    """Slope on log-log axes: about 1 means linear growth, 2 means quadratic."""
    return float(np.polyfit(np.log(size), np.log(seconds), 1)[0])


def save(fig, name: str) -> None:
    fig.tight_layout()
    fig.savefig(FIGURES / name)
    plt.close(fig)


def scaling(frame: pd.DataFrame, column: str, ylabel: str, title: str, name: str) -> None:
    """One panel per algorithm, with a dashed line showing exactly linear growth."""
    fig, axes = plt.subplots(1, 5, figsize=(15, 3.4), sharex=True, sharey=True)
    for ax, algorithm in zip(axes, ALGORITHMS):
        part = frame[frame.algorithm == algorithm]
        size, y = part.work.to_numpy(), part[column].to_numpy()
        ax.loglog(size, y[-1] * size / size[-1], "--", color=TEXT_SECONDARY, linewidth=1.5, label="linear growth")
        ax.loglog(size, y, color=SERIES[0], label="measured", **LINE)
        ax.set_title(f"{algorithm}\nexponent {growth_exponent(size, y):.2f}")
        ax.set_xlabel("Accounts + transactions read")
    axes[0].set_ylabel(ylabel)
    axes[0].legend(loc="upper left", fontsize=8)
    fig.suptitle(title, x=0.01, ha="left", fontweight="bold")
    save(fig, name)


def main() -> None:
    apply_style()
    random = pd.read_csv(DATA / "scaling_random.csv")
    scaling(random, "seconds", "Seconds (median of 5)", "Running time on random graphs (E = 5V)", "fig08_time_random.png")
    scaling(random, "peak_mb", "Peak extra memory (MB)", "Memory on random graphs (E = 5V)", "fig09_memory_random.png")
    scaling(pd.read_csv(DATA / "scaling_real.csv"), "seconds", "Seconds (median of 5)",
            "Running time on the IBM data (first n transactions)", "fig10_time_real.png")

    vary = pd.read_csv(DATA / "vary_v_or_e.csv")
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), sharey=True)
    for ax, varied, fixed in ((axes[0], "E", "V = 20,000 fixed"), (axes[1], "V", "E = 300,000 fixed")):
        for algorithm, color in zip(["BFS", "DFS", "Kosaraju"], SERIES):
            part = vary[(vary.varied == varied) & (vary.algorithm == algorithm)]
            ax.plot(part[varied] / 1000, part.seconds, color=color, label=algorithm, **LINE)
        ax.set_title(f"Only {varied} grows ({fixed})")
        ax.set_xlabel(f"{varied} (thousands)")
        ax.set_ylim(bottom=0)
    axes[0].set_ylabel("Seconds (median of 5)")
    axes[0].legend()
    save(fig, "fig11_vary_v_or_e.png")

    cycles = pd.read_csv(DATA / "cycle_length.csv")
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    for graph, color, label in (("random", SERIES[0], "Random graph (V = 1,000, E = 3,000)"),
                                ("real", SERIES[1], "IBM data (full network)")):
        part = cycles[cycles.graph == graph]
        axes[0].semilogy(part.k, part.cycles, color=color, label=label, **LINE)
        axes[1].semilogy(part.k, part.seconds, color=color, label=label, **LINE)
    axes[0].set_title("Cycles found")
    axes[1].set_title("Running time")
    axes[0].set_ylabel("Cycles of at most k accounts")
    axes[1].set_ylabel("Seconds (median of 5)")
    for ax in axes:
        ax.set_xlabel("Length limit k")
    axes[0].legend(fontsize=8)
    save(fig, "fig12_cycle_length.png")

    heap = pd.read_csv(DATA / "heap_vs_sort.csv")
    heap = heap[heap.n == heap.n.max()]
    fig, ax = plt.subplots(figsize=(6, 3.8))
    ax.semilogx(heap.k, heap.heap_seconds, color=SERIES[0], label="Our heap", **LINE)
    ax.semilogx(heap.k, heap.sort_seconds, color=SERIES[1], label="Python's built-in sort", **LINE)
    ax.set_ylim(bottom=0)
    ax.set_xlabel("k (how many accounts to keep)")
    ax.set_ylabel("Seconds (median of 5)")
    ax.set_title("Top-k of 1,000,000 scores")
    ax.legend()
    save(fig, "fig13_heap_vs_sort.png")

    result = json.loads((ROOT / "results" / "evaluation.json").read_text(encoding="utf-8"))
    rows = pd.DataFrame(result["cycles"])
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), sharey=True)
    for ax, method in zip(axes, ("all loops", "time-ordered")):
        part = rows[rows.method == method]
        x = np.arange(len(part))
        for i, (metric, color) in enumerate(zip(("precision", "recall", "f1"), SERIES)):
            bars = ax.bar(x + (i - 1) * 0.26, part[metric], 0.22, color=color, label=metric.replace("f1", "F1"))
            ax.bar_label(bars, fmt="%.2f", fontsize=8, color=TEXT_SECONDARY)
        ax.set_xticks(x, [f"{m}+ accounts" for m in part.min_accounts])
        ax.set_title("All loops" if method == "all loops" else "Time-ordered within 96 h")
        ax.grid(axis="x", visible=False)
    axes[0].set_ylim(0, 1.2)
    axes[0].set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    axes[0].legend(ncols=3, loc="upper left", fontsize=8)
    save(fig, "fig14_cycle_evaluation.png")

    ranking = pd.DataFrame(result["ranking"])
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    for name, color in zip(("our score", "most transactions", "most USD moved"), SERIES):
        part = ranking[ranking.ranking == name]
        ax.semilogx(part.k, 100 * part.precision, color=color, label=name[0].upper() + name[1:], **LINE)
    base = 100 * next(r for r in result["accounts"] if "baseline" in r["rule"])["precision"]
    ax.axhline(base, linestyle="--", linewidth=1.5, color=TEXT_SECONDARY, label=f"Any account: {base:.1f}%")
    ax.set_xticks([50, 100, 500, 1000, 5000], ["50", "100", "500", "1,000", "5,000"])
    ax.minorticks_off()
    ax.set_ylim(bottom=0)
    ax.set_xlabel("Number of accounts reviewed")
    ax.set_ylabel("% with a laundering label")
    ax.set_title("How useful is the review order?")
    ax.legend(fontsize=8)
    save(fig, "fig15_ranking.png")


if __name__ == "__main__":
    main()
