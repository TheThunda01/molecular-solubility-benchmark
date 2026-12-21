"""Matched training-set exchanges on the public Delaney subset."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .data import load_dataset
from .exchange_figure import figure

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "studies/scaffold-exchange"
INPUT = ROOT / "data/delaney_subset.csv"
SEED, DRAWS, TRAIN = 2026, 20, 600
MODELS = ("ridge", "training_mean")
MODES = ("one", "all")
ARMS = ("outside", "same", "reshuffled")


@dataclass(frozen=True)
class Group:
    key: str
    members: tuple[int, ...]
    outside: tuple[int, ...]


class Exchange(NamedTuple):
    test: int
    outside: tuple[int, ...]
    same: tuple[int, ...]
    reshuffled: tuple[int, ...]


def groups(identities, scaffolds):
    """Use only the first record per canonical identity. No outcomes enter."""
    first = {}
    by_scaffold = {}
    for i, (identity, key) in enumerate(zip(identities, scaffolds, strict=True)):
        if identity in first:
            if scaffolds[first[identity]] != key:
                raise ValueError("A canonical identity has multiple scaffold keys")
            continue
        first[identity] = i
        by_scaffold.setdefault(key, []).append(i)
    return [
        Group(
            key, tuple(members), tuple(i for i in first.values() if scaffolds[i] != key)
        )
        for key, members in sorted(by_scaffold.items())
        if key != "<ACYCLIC>" and len(members) >= 2
    ]


def plan(group, draw, budget=TRAIN):
    """Order each group and its complement deterministically, without using y."""
    if budget < len(group.members) - 1 or budget + len(group.members) - 1 > len(
        group.outside
    ):
        raise ValueError("Insufficient distinct structures for the two controls")
    if set(group.members) & set(group.outside) or len(
        set(group.members + group.outside)
    ) != (len(group.members) + len(group.outside)):
        raise ValueError("Duplicate identity in exchange pool")
    prefix = f"{SEED}|{draw}|{group.key}|".encode()

    def key(index):
        return hashlib.sha256(prefix + str(index).encode()).digest()

    order = tuple(sorted(group.outside, key=key))
    members = tuple(sorted(group.members, key=key))
    base = order[:budget]
    for mode in MODES:
        width = 1 if mode == "one" else len(members) - 1
        retained = base[: budget - width]
        control = retained + order[budget : budget + width]
        comparisons = []
        for i, target in enumerate(members):
            others = members[i + 1 :] + members[:i]
            comparisons.append(
                Exchange(target, base, retained + others[:width], control)
            )
        yield mode, comparisons


def predict(x, y, train, test):
    """The scaling and mean are refitted on exactly the same training rows."""
    train = np.array(train)
    fitted = make_pipeline(StandardScaler(), Ridge(alpha=1.0, solver="cholesky"))
    fitted.fit(x[train], y[train])
    return np.column_stack(
        (fitted.predict(x[list(test)]), np.full(len(test), y[train].mean()))
    )


def errors(x, y, comparisons):
    """Return mean absolute errors for three arms by two prespecified models."""
    test = [row.test for row in comparisons]
    base = predict(x, y, comparisons[0].outside, test)
    reshuffled = predict(x, y, comparisons[0].reshuffled, test)
    same = np.vstack([predict(x, y, row.same, (row.test,)) for row in comparisons])
    return np.abs(np.stack([base, same, reshuffled]) - y[test, None]).mean(axis=1)


def calculate(data, panels, draws=DRAWS, budget=TRAIN):
    """Fixed order: draw, scaffold, exchange size, training arm, model."""
    scores = np.empty((draws, len(panels), len(MODES), len(ARMS), len(MODELS)))
    design = hashlib.sha256()
    for d in range(draws):
        for j, group in enumerate(panels):
            for k, (mode, comparisons) in enumerate(plan(group, d, budget)):
                design.update(f"{d}|{group.key}|{mode}\n".encode())
                first = comparisons[0]
                for ids in (first.outside, first.reshuffled):
                    design.update(np.asarray(ids, dtype="<u4").tobytes())
                for row in comparisons:
                    design.update(
                        np.asarray((row.test, *row.same), dtype="<u4").tobytes()
                    )
                scores[d, j, k] = errors(data.X, data.y, comparisons)
    if not np.isfinite(scores).all():
        raise ValueError("Nonfinite error")
    return scores, design.hexdigest()


def aggregate(scores, sizes):
    """Keep equal-scaffold, equal-identity and leave-largest-out answers separate."""
    if len(sizes) < 2 or scores.shape[1] != len(sizes) or np.any(sizes <= 0):
        raise ValueError("Inconsistent scaffold counts")
    keep = sizes != sizes.max()
    if not keep.any():
        raise ValueError("No groups remain after removing the largest size")
    return {
        "equal_scaffold": scores.mean(axis=1),
        "equal_identity": np.average(scores, axis=1, weights=sizes),
        "scaffold_without_largest": scores[:, keep].mean(axis=1),
        "identity_without_largest": np.average(
            scores[:, keep], axis=1, weights=sizes[keep]
        ),
    }


def describe(values):
    outside, same, shuffled = values
    return dict(
        zip(
            (
                *ARMS,
                "same_minus_outside",
                "reshuffled_minus_outside",
                "same_minus_reshuffled",
            ),
            (
                outside,
                same,
                shuffled,
                same - outside,
                shuffled - outside,
                same - shuffled,
            ),
            strict=True,
        )
    )


def csv_text(rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow(
            {
                k: f"{v:.9f}" if isinstance(v, (float, np.floating)) else v
                for k, v in row.items()
            }
        )
    return stream.getvalue()


def tables(panels, scores):
    sizes = np.array([len(g.members) for g in panels])
    aggregated = aggregate(scores, sizes)
    by_group, by_draw, summary = [], [], []
    for m, model in enumerate(MODELS):
        for k, mode in enumerate(MODES):
            keys = {"model": model, "exchange": mode}
            group_error = scores[:, :, k, :, m].mean(axis=0)
            for j, g in enumerate(panels):
                fingerprint = hashlib.sha256(("scaffold:" + g.key).encode()).hexdigest()
                by_group.append(
                    {
                        **keys,
                        "scaffold_sha256": fingerprint,
                        "identities": sizes[j],
                        **describe(group_error[j]),
                    }
                )
            for weight, array in aggregated.items():
                values = array[:, k, :, m]
                differences = values[:, 1] - values[:, 0]
                for d, measurements in enumerate(values):
                    by_draw.append(
                        {
                            **keys,
                            "weighting": weight,
                            "draw": d,
                            **describe(measurements),
                        }
                    )
                included = (
                    sizes != sizes.max()
                    if weight.endswith("_without_largest")
                    else sizes > 0
                )
                summary.append(
                    {
                        **keys,
                        "weighting": weight,
                        "scaffolds": int(included.sum()),
                        "identities": int(sizes[included].sum()),
                        **describe(values.mean(axis=0)),
                        "draw_min": differences.min(),
                        "draw_max": differences.max(),
                        "scaffolds_lower": int(
                            (group_error[included, 1] < group_error[included, 0]).sum()
                        ),
                    }
                )
    return {
        "summary.csv": csv_text(summary),
        "by-draw.csv": csv_text(by_draw),
        "by-scaffold.csv": csv_text(by_group),
    }


def study():
    expected = json.loads((ROOT / "data/manifest.json").read_text(encoding="utf-8"))[
        "subset_sha256"
    ]
    if hashlib.sha256(INPUT.read_bytes()).hexdigest() != expected:
        raise ValueError("Delaney subset fingerprint changed")
    data = load_dataset(INPUT)
    panels = groups(data.canonical, data.scaffolds)
    sizes = [len(g.members) for g in panels]
    if (len(data.y), len(set(data.canonical)), len(sizes), sum(sizes), max(sizes)) != (
        1128,
        1117,
        71,
        604,
        253,
    ):
        raise ValueError("Unexpected study population")
    scores, digest = calculate(data, panels)
    design = {
        "input_sha256": expected,
        "design_sha256": digest,
        "training_identities": TRAIN,
        "eligible_identities": sum(sizes),
        "scaffolds": len(panels),
        "draws": DRAWS,
        "seed": SEED,
        "deduplication": "first row per canonical isomeric SMILES",
        "models": list(MODELS),
        "ridge_alpha": 1.0,
        "metric": "MAE in log10(mol/L)",
        "excluded_as_tests": {"acyclic": 316, "singleton_scaffold": 197},
    }
    reports = tables(panels, scores)
    return {
        **reports,
        "error-change.svg": figure(reports["summary.csv"]),
        "design.json": json.dumps(design, indent=2) + "\n",
    }


def check_outputs(outputs, reference=REFERENCE):
    for name, content in outputs.items():
        expected = (reference / name).read_text(encoding="utf-8")
        if content != expected:
            raise ValueError(f"Changed study output: {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--check", action="store_true")
    choice.add_argument("--output", type=Path, help="A new directory")
    args = parser.parse_args()
    if args.output and args.output.exists():
        parser.error("Use a new output directory")
    outputs = study()
    if args.check:
        check_outputs(outputs)
        print("Matched the design, 16 summaries, 320 draw rows and 284 scaffold rows.")
    else:
        args.output.mkdir(parents=True, exist_ok=False)
        for name, content in outputs.items():
            (args.output / name).write_text(content, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
