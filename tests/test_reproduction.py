"""Regression checks for the diagnostics, separate from estimator refits."""
from copy import deepcopy
import json
import unittest

from scripts.check_reproduction import ROOT, compare_metrics


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.saved = json.loads((ROOT / "results/analysis.json").read_text(encoding="utf-8"))["metrics"]

    def test_limits_and_all_differences(self):
        rerun = deepcopy(self.saved)
        rerun[0]["r2"] += 1e-11
        self.assertEqual(compare_metrics(rerun, self.saved), [])
        rerun[1]["r2"] += 1e-6
        rerun[3]["mae_log10_mol_l"] += .1
        rerun[5]["rmse_log10_mol_l"] = float("nan")
        messages = compare_metrics(rerun, self.saved)
        self.assertEqual(len(messages), 3)
        for message, row in zip(messages, (1, 3, 5), strict=True):
            self.assertIn(self.saved[row]["split"] + "/" + self.saved[row]["model"], message)
            self.assertIn("saved", message)
            self.assertIn("rerun", message)

    def test_missing_or_reordered_rows_fail(self):
        with self.assertRaisesRegex(ValueError, "six"):
            compare_metrics(self.saved[:-1], self.saved)
        with self.assertRaisesRegex(ValueError, "identity"):
            compare_metrics(self.saved[::-1], self.saved)
