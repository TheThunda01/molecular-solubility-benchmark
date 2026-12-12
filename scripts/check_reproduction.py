"""Rerun the complete benchmark and compare all six numerical summaries."""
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


def main():
    expected = json.loads((ROOT / "results/analysis.json").read_text(encoding="utf-8"))
    expected_split = json.loads((ROOT / "results/split_manifest.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as temporary:
        actual = study(ROOT / "data/delaney_subset.csv", Path(temporary))
        actual_split = json.loads((Path(temporary) / "split_manifest.json").read_text(encoding="utf-8"))
        if actual_split != expected_split:
            raise SystemExit("Split/provenance mismatch")
        differences = compare_metrics(actual["metrics"], expected["metrics"])
        if actual["selected_hyperparameters"] != expected["selected_hyperparameters"]:
            differences.append("Model-selection mismatch")
        if differences:
            raise SystemExit("Reproduction failed (rtol=1e-9, atol=1e-10)\n" + "\n".join(differences))
    print("Reproduced six model/partition metric rows, selected parameters, and split fingerprints.")


if __name__ == "__main__":
    main()
