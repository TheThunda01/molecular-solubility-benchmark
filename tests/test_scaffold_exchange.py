"""Checks for the matched scaffold comparison, including arm-specific leakage."""

import csv
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from xml.etree import ElementTree

import numpy as np

from solubility_benchmark import scaffold_exchange as study


class ExchangeTests(unittest.TestCase):
    def setUp(self):
        self.group = study.Group("A", (0, 1, 2), tuple(range(3, 14)))

    def test_deduplication_and_eligibility_without_outcomes(self):
        identities = ["a", "b", "b", "c", "d", "e", "f"]
        labels = ["A", "A", "A", "B", "C", "<ACYCLIC>", "<ACYCLIC>"]
        self.assertEqual(
            study.groups(identities, labels), [study.Group("A", (0, 1), (3, 4, 5, 6))]
        )
        with self.assertRaisesRegex(ValueError, "multiple scaffold"):
            study.groups(["a", "a"], ["A", "B"])

    def test_all_arms_keep_budget_and_hold_out_the_same_identity(self):
        rows = dict(study.plan(self.group, 4, 8))
        self.assertEqual(rows, dict(study.plan(self.group, 4, 8)))
        self.assertNotEqual(rows, dict(study.plan(self.group, 5, 8)))
        for mode, comparisons in rows.items():
            width = 1 if mode == "one" else 2
            self.assertEqual({v.test for v in comparisons}, set(self.group.members))
            for trial in comparisons:
                for arm in trial[1:]:
                    self.assertNotIn(trial.test, arm)
                    self.assertEqual(len(arm), 8)
                    self.assertEqual(len(set(arm)), 8)
                for arm in (trial.outside, trial.reshuffled):
                    self.assertFalse(set(arm) & set(self.group.members))
                self.assertEqual(len(set(trial.same) & set(self.group.members)), width)
                for a, b in [
                    (trial.outside, trial.same),
                    (trial.same, trial.reshuffled),
                    (trial.outside, trial.reshuffled),
                ]:
                    self.assertEqual(a[:-width], b[:-width])
                    self.assertEqual(len(set(a) & set(b)), 8 - width)
        pair = replace(self.group, members=(0, 1))
        both = dict(study.plan(pair, 2, 8))
        self.assertEqual(both["one"], both["all"])

    def test_invalid_pools_fail_before_selection(self):
        for invalid in [
            replace(self.group, outside=(3, 4, 5)),
            replace(self.group, outside=tuple(range(2, 15))),
            replace(self.group, members=(0, 1, 1)),
        ]:
            with self.assertRaises(ValueError):
                list(study.plan(invalid, 0, 8))

    def test_fit_matches_normal_equations_and_ignores_heldout_label(self):
        rng = np.random.default_rng(17)
        x, y = rng.normal(size=(14, 4)), rng.normal(size=14)
        for trial in dict(study.plan(self.group, 3, 8))["all"]:
            for rows in trial[1:]:
                train = list(rows)
                mu, sd = x[train].mean(0), x[train].std(0)
                z = (x[train] - mu) / sd
                baseline = y[train].mean()
                weights = np.linalg.solve(
                    z.T @ z + np.eye(z.shape[1]), z.T @ (y[train] - baseline)
                )
                expected = baseline + ((x[trial.test] - mu) / sd) @ weights
                changed = y.copy()
                changed[trial.test] = np.nan
                actual = study.predict(x, changed, rows, [trial.test])
                np.testing.assert_allclose(
                    actual, [[expected, baseline]], rtol=1e-11, atol=1e-12
                )

    def test_weighting_and_exclusions_are_different_estimands(self):
        scores = np.array([[2.0, 8.0, 10.0]])
        result = study.aggregate(scores, np.array([2, 4, 8]))
        self.assertAlmostEqual(result["equal_identity"][0], 116 / 14)
        self.assertAlmostEqual(result["equal_scaffold"][0], 20 / 3)
        self.assertAlmostEqual(result["scaffold_without_largest"][0], 5)
        self.assertAlmostEqual(result["identity_without_largest"][0], 6)
        with self.assertRaises(ValueError):
            study.aggregate(scores, np.array([3, 3, 3]))

    def test_archived_summary_from_group_rows_and_draw_rows(self):
        def read(name):
            with (study.REFERENCE / name).open(encoding="utf-8", newline="") as stream:
                return list(csv.DictReader(stream))

        summaries = read("summary.csv")
        draws, groups = read("by-draw.csv"), read("by-scaffold.csv")
        self.assertEqual((len(summaries), len(draws), len(groups)), (16, 320, 284))
        for row in summaries:

            def select(items, fields, row=row):
                return [r for r in items if all(r[key] == row[key] for key in fields)]

            members = select(groups, ("model", "exchange"))
            sample = select(draws, ("model", "exchange", "weighting"))
            self.assertEqual(len({r["draw"] for r in sample}), 20)
            self.assertEqual(len({r["scaffold_sha256"] for r in members}), 71)
            if row["weighting"].endswith("_without_largest"):
                members = [r for r in members if int(r["identities"]) != 253]
            size = [int(r["identities"]) for r in members]
            self.assertEqual(len(size), int(row["scaffolds"]))
            self.assertEqual(sum(size), int(row["identities"]))
            weights = size if "identity" in row["weighting"] else None
            for field in (
                *study.ARMS,
                "same_minus_outside",
                "reshuffled_minus_outside",
                "same_minus_reshuffled",
            ):
                group_mean = np.average(
                    [float(r[field]) for r in members], weights=weights
                )
                draw_mean = np.mean([float(r[field]) for r in sample])
                self.assertAlmostEqual(group_mean, float(row[field]), delta=1.1e-9)
                self.assertAlmostEqual(draw_mean, float(row[field]), delta=1.1e-9)
            values = [float(r["same_minus_outside"]) for r in sample]
            self.assertEqual(min(values), float(row["draw_min"]))
            self.assertEqual(max(values), float(row["draw_max"]))
            self.assertEqual(
                sum(float(r["same_minus_outside"]) < 0 for r in members),
                int(row["scaffolds_lower"]),
            )

    def test_full_reference_study(self):
        # Refit the complete paired design on each CI platform.
        study.check_outputs(study.study())

    def test_figure_and_changed_output(self):
        image = study.figure(
            (study.REFERENCE / "summary.csv").read_text(encoding="utf-8")
        )
        self.assertEqual(
            image, (study.REFERENCE / "error-change.svg").read_text(encoding="utf-8")
        )
        self.assertEqual(len(ElementTree.fromstring(image).findall(".//{*}circle")), 4)
        with self.assertRaises(ValueError):
            study.figure("model,exchange,weighting\n")
        with tempfile.TemporaryDirectory() as tmp:
            receipt = json.loads((study.REFERENCE / "design.json").read_text())
            (Path(tmp) / "design.json").write_text(json.dumps(receipt))
            with self.assertRaisesRegex(ValueError, "Changed"):
                study.check_outputs({"design.json": "{}"}, Path(tmp))
