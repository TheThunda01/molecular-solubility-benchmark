"""Check regenerated scores and replay the full archived training search."""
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


def check_run(recorded):
    """Check final scores in either run and the entire search on recorded folds."""
    expected = json.loads((ROOT / "results/analysis.json").read_text(encoding="utf-8"))
    expected_split = json.loads((ROOT / "results/split_manifest.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as temporary:
        actual = study(ROOT / "data/delaney_subset.csv", Path(temporary),
                       use_recorded_folds=recorded)
        actual_split = json.loads((Path(temporary) / "split_manifest.json").read_text(encoding="utf-8"))
        if actual_split != expected_split:
            raise SystemExit("Split/provenance mismatch")
        differences = compare_metrics(actual["metrics"], expected["metrics"])
        if actual["selected_hyperparameters"] != expected["selected_hyperparameters"]:
            differences.append("Model-selection mismatch")
        audit = json.loads((ROOT / "audit/audit.json").read_text(encoding="utf-8"))
        fold_changes = []
        for method, records in audit["splits"].items():
            saved = [fold["validation_indices_sha256"] for fold in records["inner_folds"]]
            observed = actual["inner_validation"]["validation_indices_sha256"][method]
            changed = sum(a != b for a, b in zip(observed, saved, strict=True))
            if changed:
                fold_changes.append(f"{method}: {changed}/{len(saved)} validation folds differ from the audit")
        if recorded:
            differences.extend(compare_training_cv(Path(temporary) / "training_cv.csv",
                                                   ROOT / "results/training_cv.csv"))
        return differences, fold_changes


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--recorded-folds", action="store_true",
                      help="Run only the recorded design, checking all 16 training candidates")
    mode.add_argument("--require-regenerated-folds", action="store_true",
                      help="Also require independent fold generation to reproduce exact membership")
    args = parser.parse_args(argv)

    failures = []
    for recorded in ([True] if args.recorded_folds else [False, True]):
        label = "Recorded" if recorded else "Regenerated"
        differences, fold_changes = check_run(recorded)
        if fold_changes:
            for change in fold_changes:
                print(f"{label} fold mismatch: {change}", file=sys.stderr)
            if recorded or args.require_regenerated_folds:
                failures.extend(f"{label}: {change}" for change in fold_changes)
        else:
            print(f"{label} validation folds match the audit.")
        if differences:
            failures.extend(f"{label}: {item}" for item in differences)
        else:
            print(f"{label} run: six metric rows, selected parameters and outer splits matched.")
            if recorded and not fold_changes:
                print("All 16 training candidates matched the archived selections, means and standard deviations.")
    if failures:
        raise SystemExit("Reproduction failed (rtol=1e-9, atol=1e-10)\n" + "\n".join(failures))


if __name__ == "__main__":
    main()
