"""Keep the recorded model-selection design independent of regenerated folds."""

from contextlib import redirect_stdout
import csv
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from scripts.check_reproduction import compare_training_cv
from solubility_benchmark import analysis, audit
from solubility_benchmark.data import load_dataset
from solubility_benchmark.fold_replay import recorded_folds, validation_hashes
from solubility_benchmark.splitting import make_split


ROOT = Path(__file__).resolve().parents[1]


class FoldReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = ROOT / "data/delaney_subset.csv"
        cls.data = load_dataset(path)
        cls.digest = hashlib.sha256(path.read_bytes()).hexdigest()
        cls.splits = {key: make_split(cls.data, key) for key in ("random", "scaffold")}
        cls.reference = json.loads((ROOT / "audit/audit.json").read_text())
        with (ROOT / "audit/assignments.csv").open(newline="") as stream:
            cls.rows = list(csv.DictReader(stream))

    def replay(self, rows):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "audit.json").write_text(json.dumps(self.reference))
            with (root / "assignments.csv").open("w", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(self.rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            return recorded_folds(self.data, self.splits, self.digest, root)

    def test_reordered_records_cover_only_training_rows_and_match_audit(self):
        with patch.object(audit, "training_folds",
                          side_effect=lambda groups: list(reversed(analysis.training_folds(groups)))):
            folds = self.replay(reversed(self.rows))
        for method, (train, test) in self.splits.items():
            valid = np.concatenate([train[v] for _, v in folds[method]])
            np.testing.assert_array_equal(np.sort(valid), np.sort(train))
            self.assertFalse(set(test) & set(valid))
            expected = self.reference["splits"][method]["inner_folds"]
            self.assertEqual(validation_hashes(train, folds[method]),
                             [row["validation_indices_sha256"] for row in expected])

    def test_missing_duplicate_and_mismatched_rows_fail(self):
        with self.assertRaisesRegex(ValueError, "Missing"):
            self.replay(self.rows[:-1])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.replay(self.rows + self.rows[:1])
        for change in ({"canonical_group_sha256": "x"}, {"partition": "test"}):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "identity"):
                self.replay([{**self.rows[0], **change}, *self.rows[1:]])

    def test_no_test_row_or_invalid_fold_can_enter_search(self):
        for role, bad_id, message in (("test", "0", "Test row"), ("train", "", "invalid"),
                                      ("train", "5", "invalid")):
            rows = [row.copy() for row in self.rows]
            next(row for row in rows if row["partition"] == role)["inner_validation_fold"] = bad_id
            with self.subTest(role=role, fold=bad_id), self.assertRaisesRegex(ValueError, message):
                self.replay(rows)

    def test_relabeling_even_whole_folds_fails_against_recorded_hashes(self):
        rows = [row.copy() for row in self.rows]
        for row in rows:
            key = row["inner_validation_fold"]
            row["inner_validation_fold"] = {"0": "1", "1": "0"}.get(key, key)
        with self.assertRaisesRegex(ValueError, "does not match the split audit"):
            self.replay(rows)

    def test_changed_input_rejected_before_fitting_or_writing(self):
        with TemporaryDirectory() as directory, patch.object(analysis, "tune") as search:
            data = Path(directory) / "copy.csv"
            data.write_bytes((ROOT / "data/delaney_subset.csv").read_bytes() + b"\n")
            output = Path(directory) / "analysis"
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                analysis.study(data, output, use_recorded_folds=True)
            search.assert_not_called()
            self.assertFalse(output.exists())

    def test_check_compares_unselected_candidates_and_mean_and_spread(self):
        saved = ROOT / "results/training_cv.csv"
        self.assertEqual(compare_training_cv(saved, saved), [])
        with saved.open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        item = next(row for row in rows if row["selected"] == "False")
        item.update(mean_inner_rmse="nan", std_inner_rmse="5", selected="True")
        with TemporaryDirectory() as directory:
            file = Path(directory) / "candidates.csv"
            with file.open("w", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            self.assertEqual(len(compare_training_cv(file, saved)), 3)

    def test_default_commands_leave_the_archives_alone(self):
        with patch.object(analysis, "study", return_value={"metrics": []}) as study, redirect_stdout(io.StringIO()):
            analysis.main(["--recorded-folds"])
            self.assertEqual(study.call_args.args[1], ROOT / "reproduced-results/analysis")
            self.assertTrue(study.call_args.kwargs["use_recorded_folds"])
        result = {"assignment_rows": 0, "reference": {"checked": False}}
        with patch.object(audit, "audit_dataset", return_value=result) as export, redirect_stdout(io.StringIO()):
            self.assertEqual(audit.main([]), 0)
            self.assertEqual(export.call_args.args[1], ROOT / "reproduced-results/audit")
