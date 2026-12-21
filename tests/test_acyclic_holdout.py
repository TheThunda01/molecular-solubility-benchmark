from copy import deepcopy
import json
import unittest

from solubility_benchmark.acyclic_holdout import ROOT, check_reference, partition


class AcyclicHoldoutTests(unittest.TestCase):
    def test_outer_membership_and_settings_must_match_even_if_scores_agree(self):
        saved = json.loads((ROOT / "examples/acyclic-holdout/scores.json").read_text(encoding="utf-8"))
        check_reference(dict(saved, validation_indices_sha256=["new"] * 5), saved)
        for key in ("test_indices_sha256", "train_indices_sha256", "training_selected_parameters"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                check_reference(dict(saved, **{key: None}), saved)

    def test_missing_nonfinite_or_changed_metrics_fail_the_check(self):
        saved = json.loads((ROOT / "examples/acyclic-holdout/scores.json").read_text(encoding="utf-8"))
        for kind in ("missing", "nan", "changed"):
            result = deepcopy(saved)
            scores = result["scores"]["ridge"]
            if kind == "missing":
                scores.pop("r2")
            elif kind == "changed":
                scores["r2"] += 0.001
            else:
                scores["r2"] = float("nan")
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, "ridge"):
                check_reference(result, saved)

    def test_holds_out_every_acyclic_row(self):
        train, test = partition(["ring", "<ACYCLIC>", "ring", "<ACYCLIC>"], ["a", "b", "a", "c"])
        self.assertEqual(train.tolist(), [0, 2])
        self.assertEqual(test.tolist(), [1, 3])

    def test_rejects_identity_overlap(self):
        with self.assertRaisesRegex(ValueError, "identity"):
            partition(["ring", "<ACYCLIC>", "<ACYCLIC>"], ["x", "x", "y"])

    def test_rejects_empty_training_partition(self):
        with self.assertRaisesRegex(ValueError, "training"):
            partition(["<ACYCLIC>", "<ACYCLIC>"], ["p", "q"])
