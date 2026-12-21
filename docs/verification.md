# Verification record

## Platform comparison

The [saved predictions](../examples/heldout-predictions/) passed the arithmetic and row membership checks on Apple Silicon. A fresh fit initially reproduced the outer split but differed on three of six model and partition pairs. Two separate checks explained how to recover the recorded results in the tested environment.

### Which change affected each score?

The table shows root mean squared error (RMSE) on each fixed test set. The three other model and partition pairs stayed within tolerance throughout. The comparison used Python 3.12.16 on macOS arm64 and the [pinned packages](../requirements.txt). The last three columns use source builds of the same scikit-learn release with the indicated Clang setting.

| Partition and model | [Archive](../results/metrics.csv) | Standard install, new folds | Contraction on, recorded folds | Contraction off, new folds | Contraction off, recorded folds |
| --- | ---: | ---: | ---: | ---: | ---: |
| Identity-grouped random · random forest | 0.693754 | 0.691156 | 0.691156 | 0.693754 | 0.693754 |
| Scaffold-grouped · ridge | 1.250412 | 1.210852 | 1.250412 | 1.210852 | 1.250412 |
| Scaffold-grouped · random forest | 0.933623 | 0.927398 | 0.927398 | 0.933623 | 0.933623 |

The smaller ridge error with regenerated folds came from a different training search. It is a rerun result and does not replace the historical comparison. See the [controlled build instructions](https://github.com/TheThunda01/TheThunda01/blob/main/MAINTENANCE.md#reproducing-the-archived-model-results) and [Clang’s floating-point options](https://clang.llvm.org/docs/UsersManual.html). This experiment does not establish which flags the original package distributor used.

### Why matching outer splits was insufficient

Both reruns kept the same 902 training and 226 test rows per partition. Comparing the regenerated inner assignments with [the original audit](../audit/assignments.csv) revealed differences within the training portion.

| Grouping | Training rows with a different fold number | Validation sets with different membership |
| --- | ---: | ---: |
| Canonical identity | 744 / 902 | 5 / 5 |
| Scaffold | 67 / 902 | 3 / 5 |

The counts refer to the recorded fold numbers. A second comparison of row sets independent of fold numbering found zero matching sets for identity grouping and two for scaffold grouping. The fold sizes stayed the same. These differences cannot be explained by renumbering alone.

The [scikit-learn 1.8.0 implementation of GroupKFold](https://github.com/scikit-learn/scikit-learn/blob/1.8.0/sklearn/model_selection/_split.py) orders groups by size with `np.argsort`. [NumPy 2.3](https://numpy.org/doc/2.3/reference/generated/numpy.argsort.html) does not guarantee the relative order of equal values by default. This makes it important to inspect actual membership. The comparison did not isolate the reason for every changed assignment.

With regenerated scaffold folds, ridge selected an alpha of 100. Reusing the archived training assignments selected 10 and recovered the archived test score under both compiler settings. For the two random forests, changing the compiler setting recovered their scores with either fold assignment. The benchmark never chooses a configuration by comparing test errors.

### Same scores with different validation rows

The [Windows check](https://github.com/TheThunda01/molecular-solubility-benchmark/actions/runs/48938119086/job/150516280322) matched all six score rows and selected parameters. Its five identity-grouped validation hashes differed from the audit. The [Linux run](https://github.com/TheThunda01/molecular-solubility-benchmark/actions/runs/48938119086/job/150516280470) matched both. This is why the reproduction command reports the regenerated sets separately and repeats the search on the recorded sets.

### How to repeat both checks

Run the [checker](../scripts/check_reproduction.py) from the repository root after installation.

```sh
python scripts/check_reproduction.py
```

The default command runs two comparisons. Both require matching outer splits, settings and all six metric rows. A different numerical result in either run fails the command. Relative tolerance is `1e-9` and absolute tolerance is `1e-10`.

1. **Regenerated folds.** Recreate all training folds. Report each difference in validation membership, even when the selected settings and scores agree. Add `--require-regenerated-folds` to make any such difference fail the command too.
2. **Recorded folds.** Verify input bytes, [assignment rows, groups and fold fingerprints](../solubility_benchmark/fold_replay.py). Rerun the search and refit the models. Compare every candidate’s mean and standard deviation with [training_cv.csv](../results/training_cv.csv), including unselected settings. Any recorded fold mismatch fails. Use `--recorded-folds` to run just this comparison.

Two independent builds with contraction disabled and the recorded folds recovered all 16 candidate means and standard deviations and all six final score rows. Regenerating the folds on the same Mac still produced a different ridge selection. [Linux and Windows](https://github.com/TheThunda01/molecular-solubility-benchmark/actions/runs/48929847281) passed the earlier reference check.

## Earlier checks

Verified on October 20, 2026 with the versions pinned in `requirements.txt`.

- **Round 1: 32 unit tests passed:** the original 21 plus 11 split-audit tests. The original tests cover invalid structures and labels, descriptor shape, exclusion of the source prediction, equivalent-SMILES identity, scaffold groups, target-independent splitting, inner-group separation, training-only scaling/distance cutoffs, regression metrics, and an end-to-end constant-target report that renders undefined R² without failing. New tests cover target-independent assignments, duplicate grouping across outer and inner folds, blank test-row folds, output-field omissions, reference tampering, deterministic exports, source preservation, output collisions, and CLI errors.
- The complete study ran successfully on 1,128 records. Both fixed partitions have 902 training and 226 test rows.
- `scripts/check_reproduction.py` reran the full study in a temporary directory and reproduced all six metric rows, selected hyperparameters, and split fingerprints at the declared numerical tolerance.
- The split-audit command reconstructed 2,256 assignment rows, checked the recorded reference, and confirmed disjoint identity groups in both strategies and disjoint scaffold groups in the scaffold strategy. Existing data and scientific result files retain their baseline byte hashes.
- The rebuild transformation was exercised against the exact downloaded original and DeepChem byte streams. All 1,128 selected rows matched the original measured structure/target pairs, and the final subset's SHA-256 reproduced exactly.
- All three generated figures were opened and visually checked for readable labels and unclipped content.

These checks establish the stated computational behavior in this environment. They do not establish performance on another experimental collection or clinical use.

## Round 2: frozen held-out predictions

Also verified on October 20, 2026, for a distinct implementation scope:

- **49 tests passed:** the previous 32 plus 17 prediction-export/verification tests. New checks cover hand-calculated and undefined metrics, exact source-row truth and held-out membership, train-only refit inputs, no parameter search, duplicate JSON/key rejection, missing groups, altered predictions/metrics/source hashes, deterministic exports, and output protection.
- The separate example contains **1,356 predictions**, with 226 test records for each of six split/model pairings. Independent arithmetic reconstructs all six baseline metric rows at `rtol=1e-9`, `atol=1e-10`.
- The verifier uses no model fitting or the original metric implementation. Its result concerns row membership, source-observation correspondence, local baseline consistency, and file integrity. Receipt code/runtime metadata are informational and unauthenticated.
- Existing scientific result, data, split-audit, and license files remain unchanged. The original numerical reproduction check remains separate from prediction-bundle verification.
