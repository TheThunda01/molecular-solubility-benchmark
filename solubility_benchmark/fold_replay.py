"""Rebuild training-only CV indices from the checked-in split audit."""

import csv
import json
from pathlib import Path

import numpy as np

from .audit import build_assignments
from .splitting import digest_indices

AUDIT = Path(__file__).resolve().parents[1] / "audit"


def validation_hashes(train, folds):
    """Identify validation sets by source rows, not offsets in a training array."""
    return [digest_indices(train[valid]) for _, valid in folds]


def recorded_folds(dataset, splits, input_sha256, directory=AUDIT):
    """Validate pinned membership before returning local indices for the search.

    The current splitter can assign different validation folds to tied groups.
    Its outer assignments and source identities must still match the archive.
    """
    audit = json.loads((directory / "audit.json").read_text(encoding="utf-8"))
    if audit["input"]["sha256"] != input_sha256 or audit["input"]["rows"] != len(dataset.y):
        raise ValueError("Recorded folds require the original input bytes and row count")

    current, _ = build_assignments(dataset)
    expected = {(row["split"], row["source_row_index"]): row for row in current}
    assignments = {}
    with (directory / "assignments.csv").open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != list(current[0]):
            raise ValueError("Unexpected assignment columns")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError("Incomplete or extra assignment fields")
            key = (row["split"], int(row["source_row_index"]))
            if key not in expected or key in assignments:
                raise ValueError(f"Unknown or duplicate assignment {key}")
            fold = row.pop("inner_validation_fold")
            if any(str(expected[key].get(name)) != value for name, value in row.items()):
                raise ValueError(f"Assignment identity or partition changed for {key}")
            if row["partition"] == "test" and fold != "":
                raise ValueError(f"Test row assigned to a training fold for {key}")
            assignments[key] = fold
    if assignments.keys() != expected.keys():
        raise ValueError("Missing assignment rows")

    result = {}
    for method, (train, test) in splits.items():
        summary = audit["splits"][method]
        if (digest_indices(train) != summary["train_indices_sha256"]
                or digest_indices(test) != summary["test_indices_sha256"]):
            raise ValueError(f"{method}: outer assignments changed")
        groups = dataset.canonical if method == "random" else dataset.scaffolds
        records = summary["inner_folds"]
        count = min(5, len({groups[i] for i in train}))
        if len(records) != count:
            raise ValueError(f"{method}: unexpected number of validation folds")
        ids = [assignments[method, int(i)] for i in train]
        if set(ids) != {str(i) for i in range(count)}:
            raise ValueError(f"{method}: invalid or missing validation fold")
        labels = np.array(ids, dtype=int)
        folds = []
        for i, record in enumerate(records):
            fit = np.flatnonzero(labels != i)
            valid = np.flatnonzero(labels == i)
            fit_rows, valid_rows = train[fit], train[valid]
            for keys in (groups, dataset.canonical):
                if {keys[j] for j in fit_rows} & {keys[j] for j in valid_rows}:
                    raise ValueError(f"{method}: group crosses validation fold {i}")
            if (record["validation_fold"] != i
                    or record["fit_rows"] != len(fit)
                    or record["validation_rows"] != len(valid)
                    or record["fit_indices_sha256"] != digest_indices(fit_rows)
                    or record["validation_indices_sha256"] != digest_indices(valid_rows)):
                raise ValueError(f"{method}: fold {i} does not match the split audit")
            folds.append((fit, valid))
        result[method] = folds
    return result
