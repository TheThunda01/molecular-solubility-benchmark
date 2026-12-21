"""Independent reconstruction and target-free invariants for the fold allocator."""

import csv
import random
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from solubility_benchmark.audit import build_assignments
from solubility_benchmark.data import load_dataset
from solubility_benchmark.group_order import group_order
from solubility_benchmark.splitting import training_folds

ROOT = Path(__file__).resolve().parents[1]


class OrderTests(unittest.TestCase):
    def test_empty_sorted_and_small_ties(self):
        self.assertEqual(group_order([]), [])
        self.assertEqual(group_order([1, 1, 2, 3]), [3, 2, 1, 0])
        self.assertEqual(group_order([3, 1, 1, 2]), [0, 3, 2, 1])

    def test_full_permutations_around_every_branch_and_padding_boundary(self):
        rng = random.Random(2026)
        for n in (
            2,
            3,
            7,
            8,
            9,
            15,
            16,
            17,
            31,
            32,
            33,
            59,
            255,
            256,
            257,
            287,
            288,
            289,
            511,
            512,
            513,
            893,
            1025,
            2048,
        ):
            for sizes in (
                [2] + [1] * (n - 1),
                list(range(n, 0, -1)),
                [rng.randint(1, 8) for _ in range(n)],
            ):
                with self.subTest(length=n, start=sizes[:3]):
                    before = sizes.copy()
                    order = group_order(sizes)
                    self.assertEqual(sorted(order), list(range(n)))
                    self.assertEqual(
                        [sizes[i] for i in order], sorted(sizes, reverse=True)
                    )
                    self.assertEqual(sizes, before)
                    self.assertEqual(group_order(np.array(sizes)), order)

    def test_row_order_does_not_change_the_fold_for_a_group(self):
        groups = list("aaabbbbccddefghijk")

        def mapping(keys):
            folds = training_folds(keys)
            result = {}
            for fold, (fit, valid) in enumerate(folds):
                self.assertTrue(len(fit) and len(valid))
                self.assertEqual(sorted([*fit, *valid]), list(range(len(keys))))
                for row in valid:
                    self.assertEqual(result.setdefault(keys[row], fold), fold)
            return result

        self.assertEqual(mapping(groups), mapping(groups[::-1]))
        self.assertEqual(len(training_folds(["x", "x", "y"])), 2)
        with self.assertRaises(ValueError):
            training_folds(["x", "x"])
        with self.assertRaises(ValueError):
            training_folds([["x"], ["y"]])

    def test_all_assignments_regenerate_without_reading_saved_membership(self):
        data = load_dataset(ROOT / "data/delaney_subset.csv")
        data.y = np.full_like(data.y, np.nan)
        with (
            patch("builtins.open", side_effect=AssertionError("no saved data")),
            patch.object(Path, "open", side_effect=AssertionError("no saved data")),
        ):
            rows, _ = build_assignments(data)
        with (ROOT / "audit/assignments.csv").open(
            newline="", encoding="utf-8"
        ) as stream:
            expected = list(csv.DictReader(stream))
        self.assertEqual(len(expected), 2256)
        for row, saved in zip(rows, expected, strict=True):
            self.assertEqual({key: str(v) for key, v in row.items()}, saved)
