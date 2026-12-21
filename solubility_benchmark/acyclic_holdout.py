"""Evaluate a fixed sensitivity scenario using the bundled Delaney measurements."""

import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.dummy import DummyRegressor

from .analysis import model_specs, regression_metrics, tune
from .data import load_dataset
from .fold_replay import validation_hashes
from .splitting import digest_indices, training_folds

ROOT = Path(__file__).resolve().parents[1]


def partition(scaffolds, identities):
    if len(scaffolds) != len(identities):
        raise ValueError("Scaffold and identity lists must align")
    acyclic = np.asarray(scaffolds) == "<ACYCLIC>"
    train, test = np.flatnonzero(~acyclic), np.flatnonzero(acyclic)
    if not len(train) or len(test) < 2:
        raise ValueError("Need ring-containing training rows and at least two acyclic test rows")
    if {identities[i] for i in train} & {identities[i] for i in test}:
        raise ValueError("Canonical identity appears in both partitions")
    return train, test


def evaluate():
    data = ROOT / "data/delaney_subset.csv"
    digest = hashlib.sha256(data.read_bytes()).hexdigest()
    if digest != json.loads((ROOT / "data/manifest.json").read_text())["subset_sha256"]:
        raise ValueError("Pinned input SHA-256 mismatch")
    dataset = load_dataset(data)
    train, test = partition(dataset.scaffolds, dataset.canonical)
    groups = [dataset.scaffolds[i] for i in train]
    x, y = dataset.X[train], dataset.y[train]
    models = {"training_mean": DummyRegressor(strategy="mean").fit(x, y)}
    settings = {}
    folds = training_folds(groups)
    for name in model_specs():
        models[name], settings[name], _ = tune(x, y, groups, name, folds=folds)
    return {
        "validation_indices_sha256": validation_hashes(train, folds),
        "input_sha256": digest, "test_rule": "empty Murcko scaffold",
        "train_rows": len(train), "test_rows": len(test),
        "train_scaffolds": len(set(groups)), "canonical_identity_overlap": 0,
        "train_indices_sha256": digest_indices(train), "test_indices_sha256": digest_indices(test),
        "training_selected_parameters": settings,
        "scores": {name: regression_metrics(dataset.y[test], model.predict(dataset.X[test]))
                   for name, model in models.items()},
    }


def check_reference(result, reference):
    """Compare the complete archived scenario without assuming identical inner folds."""
    # The original export recorded the outer partitions only. New reports
    # identify each validation set so it can be compared between reruns.
    keys = ("input_sha256", "test_rule", "train_rows", "test_rows", "train_scaffolds",
            "canonical_identity_overlap", "train_indices_sha256", "test_indices_sha256",
            "training_selected_parameters")
    for key in keys:
        if key not in result or key not in reference or result[key] != reference[key]:
            raise ValueError(f"Acyclic comparison differs for {key}")
    models = {"training_mean", "ridge", "random_forest"}
    metrics = {"rmse_log10_mol_l", "mae_log10_mol_l", "r2"}
    for report in (result, reference):
        if set(report.get("scores", {})) != models:
            raise ValueError("Expected all three models")
        for name in models:
            if set(report["scores"][name]) != metrics:
                raise ValueError(f"Incomplete scores for {name}")
    for name in sorted(models):
        for metric in sorted(metrics):
            actual, saved = result["scores"][name][metric], reference["scores"][name][metric]
            if not all(type(v) in (int, float) and np.isfinite(v) for v in (actual, saved)):
                raise ValueError(f"Expected finite scores for {name}/{metric}")
            if not np.isclose(actual, saved, rtol=1e-9, atol=1e-10):
                raise ValueError(f"Acyclic comparison differs for {name}/{metric}")


def write_chart(result, path):
    scores = result["scores"]
    names = ["training_mean", "ridge", "random_forest"]
    values = [scores[name]["rmse_log10_mol_l"] for name in names]
    fig, ax = plt.subplots(figsize=(7.2, 3.2), layout="constrained")
    bars = ax.barh(["Training mean", "Ridge", "Random forest"], values,
                   color=["#64748b", "#286a82", "#286a82"])
    ax.bar_label(bars, fmt="%.3f", padding=5)
    ax.set_xlim(0, max(values) * 1.18)
    ax.invert_yaxis()
    ax.set_xlabel("Root mean squared error (log10 mol/L)")
    ax.set_title(f"Error on {result['test_rows']} held-out acyclic records", loc="left")
    fig.savefig(path, dpi=160)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New directory for the report and chart")
    parser.add_argument("--check-reference", action="store_true",
                        help="Compare the outer split, selected settings and scores with the saved example")
    args = parser.parse_args()
    out = args.output
    if out.exists():
        parser.error("choose a new output directory")
    result = evaluate()
    out.mkdir(parents=True)
    (out / "scores.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    write_chart(result, out / "errors.png")
    if args.check_reference:
        path = ROOT / "examples/acyclic-holdout/scores.json"
        try:
            check_reference(result, json.loads(path.read_text(encoding="utf-8")))
        except ValueError as error:
            parser.exit(1, f"{error}. Results saved in {out}\n")
        print("Outer partitions, settings and nine scores matched. "
              "The original example has no inner-fold fingerprints.")


if __name__ == "__main__":
    main()
