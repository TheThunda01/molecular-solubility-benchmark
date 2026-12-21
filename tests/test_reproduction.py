"""Regression checks for the diagnostics, separate from estimator refits."""

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from unittest.mock import patch

from scripts.check_reproduction import ROOT, compare_metrics, main


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.saved = json.loads(
            (ROOT / "results/analysis.json").read_text(encoding="utf-8")
        )["metrics"]

    def test_limits_and_all_differences(self):
        rerun = deepcopy(self.saved)
        rerun[0]["r2"] += 1e-11
        self.assertEqual(compare_metrics(rerun, self.saved), [])
        rerun[1]["r2"] += 1e-6
        rerun[3]["mae_log10_mol_l"] += 0.1
        rerun[5]["rmse_log10_mol_l"] = float("nan")
        messages = compare_metrics(rerun, self.saved)
        self.assertEqual(len(messages), 3)
        for message, row in zip(messages, (1, 3, 5), strict=True):
            self.assertIn(
                self.saved[row]["split"] + "/" + self.saved[row]["model"], message
            )
            self.assertIn("saved", message)
            self.assertIn("rerun", message)

    def test_missing_or_reordered_rows_fail(self):
        with self.assertRaisesRegex(ValueError, "six"):
            compare_metrics(self.saved[:-1], self.saved)
        with self.assertRaisesRegex(ValueError, "identity"):
            compare_metrics(self.saved[::-1], self.saved)


class ReplayCommandTests(unittest.TestCase):
    def run_command(self, runs, *args):
        with (
            patch("scripts.check_reproduction.check_run", side_effect=runs) as check,
            redirect_stdout(io.StringIO()) as out,
            redirect_stderr(io.StringIO()) as err,
        ):
            main(list(args))
        return (
            [call.args[0] for call in check.call_args_list],
            out.getvalue(),
            err.getvalue(),
        )

    def test_default_and_explicit_strict_mode_require_all_memberships(self):
        runs = [([], ["random: 5/5 changed"]), ([], [])]
        for args in ([], ["--require-regenerated-folds"]):
            with (
                self.subTest(args=args),
                self.assertRaisesRegex(SystemExit, "5/5 changed"),
            ):
                self.run_command(runs, *args)

    def test_both_searches_are_identified(self):
        calls, stdout, stderr = self.run_command([([], []), ([], [])])
        self.assertEqual(calls, [False, True])
        self.assertEqual(stderr, "")
        self.assertIn("Regenerated validation folds match", stdout)
        self.assertIn("Recorded validation folds match", stdout)
        self.assertEqual(stdout.count("All 16 training candidates"), 2)

    def test_both_numerical_comparisons_and_recorded_membership_are_required(self):
        for runs in [
            [(["changed parameter"], []), ([], [])],
            [([], []), (["changed candidate"], [])],
            [([], ["fold drift"]), ([], ["recorded drift"])],
        ]:
            with (
                self.subTest(runs=runs),
                self.assertRaisesRegex(SystemExit, "Reproduction failed"),
            ):
                self.run_command(runs)

    def test_explicit_replay_never_relabels_a_native_fit(self):
        calls, stdout, stderr = self.run_command([([], [])], "--recorded-folds")
        self.assertEqual(calls, [True])
        self.assertNotIn("Regenerated", stdout + stderr)
        with self.assertRaisesRegex(SystemExit, "recorded drift"):
            self.run_command([([], ["recorded drift"])], "--recorded-folds")
