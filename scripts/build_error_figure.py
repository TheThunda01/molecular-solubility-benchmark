"""Draw the README error comparison from the recorded metrics and split audit."""
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]


def read_rows(path):
    with (ROOT / path).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def main():
    assignments = read_rows("audit/assignments.csv")
    splits = {"random": "Identity-grouped random", "scaffold": "Scaffold-grouped"}
    models = {"training_mean": "Training mean", "ridge": "Ridge", "random_forest": "Random forest"}
    test_sets = {
        split: {r["source_row_index"] for r in assignments
                if r["split"] == split and r["partition"] == "test"}
        for split in splits
    }
    counts = {len(rows) for rows in test_sets.values()}
    if len(counts) != 1:
        raise ValueError("The equal-size comparison requires two equally sized test sets.")
    size = counts.pop()
    shared = len(test_sets["random"] & test_sets["scaffold"])
    metrics = read_rows("results/metrics.csv")
    if any(int(r["test_rows"]) != size for r in metrics):
        raise ValueError("Test counts disagree with the split audit.")
    errors = {(r["model"], r["split"]): float(r["rmse_log10_mol_l"]) for r in metrics}

    plt.rcParams.update({"svg.fonttype": "none", "svg.hashsalt": "split-comparison"})
    fig, ax = plt.subplots(figsize=(9, 4))
    ink = "#203449"
    title = "The two test sets contain different records"
    note = f"Each has {size} test records. Only {shared} appear in both."
    fig.text(.045, .91, title, fontsize=16, weight="bold", color=ink)
    fig.text(.045, .83, note, fontsize=12, color=ink)
    fig.subplots_adjust(left=.215, right=.96, top=.69, bottom=.17)
    for (split, label), offset, color in zip(splits.items(), [-.18, .18], ["#00746D", "#45599B"]):
        bars = ax.barh([i + offset for i in range(len(models))],
                       [errors[m, split] for m in models], height=.30, color=color, label=label)
        ax.bar_label(bars, fmt="%.3f", padding=5, fontsize=11, color=ink)
    ax.set_yticks(range(len(models)), models.values(), fontsize=11)
    ax.invert_yaxis()
    ax.set_xlim(0, max(errors.values()) * 1.17)
    ax.set_xlabel("Root mean squared error (log₁₀ mol/L)   ·   Lower is better", fontsize=11, color=ink)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, colors=ink)
    ax.set_axisbelow(True)
    ax.grid(axis="x", color="#E3EBEF")
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1), ncol=2, frameon=False, borderaxespad=0)
    fig.savefig(ROOT / "docs/figures/test-set-errors.svg",
                metadata={"Title": title, "Description": note, "Date": None})
    plt.close(fig)


if __name__ == "__main__":
    main()
