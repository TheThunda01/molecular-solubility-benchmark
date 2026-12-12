"""Rerun the complete benchmark and compare all six numerical summaries."""
import argparse
import csv
import json
from pathlib import Path
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from solubility_benchmark.analysis import study


def compare_metrics(actual, expected):
    """Report each differing score without changing the reference tolerances."""
    if len(actual) != 6 or len(expected) != 6:
        raise ValueError("Expected six model/partition rows in both sets of results")
    differences = []
    for computed, saved in zip(actual, expected, strict=True):
        for key in ("split", "model", "train_rows", "test_rows"):
            if computed[key] != saved[key]:
                raise ValueError(f"Metric identity mismatch for {key}: {computed[key]} vs {saved[key]}")
        for key in ("rmse_log10_mol_l", "mae_log10_mol_l", "r2"):
            reference, value = saved[key], computed[key]
            if not np.isclose(value, reference, rtol=1e-9, atol=1e-10):
                differences.append(
                    f"{saved['split']}/{saved['model']}/{key}: saved {reference!r}, rerun {value!r}"
                )
    return differences


def compare_training_cv(actual_file, expected_file):
    """Compare all candidates, including those that did not win the search."""
    def read(path):
        with path.open(newline="", encoding="utf-8") as stream:
            return list(csv.DictReader(stream))

    actual, expected = read(actual_file), read(expected_file)
    if len(actual) != 16 or len(expected) != len(actual):
        raise ValueError("Expected all 16 training search candidates")
    differences = []
    for computed, saved in zip(actual, expected, strict=True):
        if any(computed[key] != saved[key] for key in ("split", "model", "parameters")):
            raise ValueError("Training candidate identity mismatch")
        label = f"{saved['split']}/{saved['model']} {saved['parameters']}"
        if computed["selected"] != saved["selected"]:
            differences.append(f"{label}: selection changed")
        for key in ("mean_inner_rmse", "std_inner_rmse"):
            a, b = float(computed[key]), float(saved[key])
            if not np.isclose(a, b, rtol=1e-9, atol=1e-10):
                differences.append(f"{label}/{key}: saved {b!r}, rerun {a!r}")
    return differences


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recorded-folds", action="store_true",
                        help="Replay the audited inner folds and check all training candidates")
    args = parser.parse_args()
    expected = json.loads((ROOT / "results/analysis.json").read_text(encoding="utf-8"))
    expected_split = json.loads((ROOT / "results/split_manifest.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as temporary:
        actual = study(ROOT / "data/delaney_subset.csv", Path(temporary),
                       use_recorded_folds=args.recorded_folds)
        actual_split = json.loads((Path(temporary) / "split_manifest.json").read_text(encoding="utf-8"))
        if actual_split != expected_split:
            raise SystemExit("Split/provenance mismatch")
        differences = compare_metrics(actual["metrics"], expected["metrics"])
        if actual["selected_hyperparameters"] != expected["selected_hyperparameters"]:
            differences.append("Model-selection mismatch")
        audit = json.loads((ROOT / "audit/audit.json").read_text(encoding="utf-8"))
        for method, records in audit["splits"].items():
            saved = [fold["validation_indices_sha256"] for fold in records["inner_folds"]]
            observed = actual["inner_validation"]["validation_indices_sha256"][method]
            changed = sum(a != b for a, b in zip(observed, saved, strict=True))
            if changed:
                differences.append(f"{method}: {changed}/{len(saved)} validation folds differ from the audit")
        if args.recorded_folds:
            differences.extend(compare_training_cv(Path(temporary) / "training_cv.csv",
                                                   ROOT / "results/training_cv.csv"))
        elif differences:
            differences.append("Use --recorded-folds for a separate check with the archived validation rows.")
        if differences:
            raise SystemExit("Reproduction failed (rtol=1e-9, atol=1e-10)\n" + "\n".join(differences))
    print("Reproduced six metric rows, selected parameters, outer splits and inner validation folds.")
    if args.recorded_folds:
        print("All 16 training candidates match the archived selections, mean errors and standard deviations.")


if __name__ == "__main__":
    main()
