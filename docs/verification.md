# Verification record

## Reconstructing the original folds

**Why this matters.** Two fits can use the same outer test rows but select different models if equally sized training groups move between validation sets. In the [earlier implementation](https://github.com/TheThunda01/molecular-solubility-benchmark/blob/0d764b8f8d977683daf69d8c48107b3bf6213994/solubility_benchmark/splitting.py), the two largest scaffold groups had 317 and 254 rows. Fifteen groups had two rows apiece and 17 had three. The random partition contained 884 singleton groups and nine doublets. The [recorded assignments](../audit/assignments.csv) allow those counts to be checked.

**Method.** We compared fold membership after changing only the order in which equal-sized groups entered the greedy allocator. The local default, a stable size sort in either direction and a heap sort each disagreed with the archive. The fixed rules below matched every row. They were selected against the recorded design, so this is a reconstruction. The check does not identify the original processor or compiler.

1. Compute counts in sorted group-label order from the outer training rows. The [ordering function](../solubility_benchmark/group_order.py) receives only those counts. It returns a permutation of group indices.
2. Use the explicit eight-lane comparison order described below, then reverse the ascending order. Assign each group to the fold with the fewest rows, breaking load ties by the lowest fold number. Recompute the ten validation fingerprints before fitting any candidate.
3. Compare the regenerated audit with the original, then repeat the full search separately using the [recorded assignments](../solubility_benchmark/fold_replay.py). The [tests](../tests/test_group_order.py) also reconstruct all rows with outcomes replaced by missing values and file reads disabled during allocation.

**Result on macOS arm64, December 21, 2026.** The regenerated CSV matched the original byte for byte. All 902 training assignments per split, all ten validation fingerprints and both test memberships matched. Ridge again selected 10 for the scaffold split, with test RMSE 1.250412. Under the source build below, both searches matched all 16 candidate means, standard deviations and selections and all six test rows. Under the standard Mac wheel the same assignments and ridge scores matched, but the two forest test rows and forest cross-validation scores still differed. The reference files and numerical tolerances are unchanged.

### Ordering details

[NumPy 2.3.5 dispatches indirect sorts](https://github.com/numpy/numpy/blob/v2.3.5/numpy/_core/src/npysort/quicksort.cpp#L110-L140) according to the build and available hardware. Its [pinned sorting library](https://github.com/intel/x86-simd-sort/tree/6a7a01da4b0dfde108aa626a2364c954e2c50fe1) supplies the [block partition](https://github.com/intel/x86-simd-sort/blob/6a7a01da4b0dfde108aa626a2364c954e2c50fe1/src/xss-common-argsort.h) and [comparison network](https://github.com/intel/x86-simd-sort/blob/6a7a01da4b0dfde108aa626a2364c954e2c50fe1/src/xss-network-keyvaluesort.hpp) behind this Python implementation. See the [Intel license](third-party/x86-simd-sort.txt).

For an already ordered vector, retain its order before reversal. For up to 256 groups, pad to a power of two with larger sentinel keys and merge by strict compare-exchange. For larger inputs, take the upper median of eight evenly spaced samples and partition in blocks of 32 with eight indices per stripe. After twice the integer part of log₂(group count) partition levels, use a fixed median-of-three rule with small stable sorts. These rules describe this benchmark’s implementation. They do not promise identical ordering for other NumPy inputs. For a new study without historical assignments, a simple explicit label order for ties is easier to audit.

### Apple Silicon installation

The controlled refit used Apple Clang 21, Python 3.12.16, [uv](https://docs.astral.sh/uv/) and the [pinned requirements](../requirements.txt). Use a fresh environment and a C/C++ toolchain. Disabling the cache ensures the source build cannot reuse a previously compiled scikit-learn wheel. The flags are scoped to that installation.

```sh
uv venv --python 3.12.16 .venv
CFLAGS="-ffp-contract=off" CXXFLAGS="-ffp-contract=off" \
  uv pip install --python .venv/bin/python --no-cache \
  --no-binary scikit-learn -Ccompile-args=-j3 -r requirements.txt
uv pip check --python .venv/bin/python
.venv/bin/python -m unittest discover -s tests
.venv/bin/python scripts/check_reproduction.py
.venv/bin/python -m solubility_benchmark.audit --output reproduced-results/audit
cmp audit/assignments.csv reproduced-results/audit/assignments.csv
```

## Platform comparison

The following experiments used the previous, platform-dependent group ordering. The original figures are retained to show how the discrepancy was isolated.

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

The default command requires identical outer splits and validation membership for both searches. It checks every candidate in [training_cv.csv](../results/training_cv.csv), including unselected settings, and compares final settings and all six metric rows at relative tolerance `1e-9` and absolute tolerance `1e-10`. Either search can fail the command. The older `--require-regenerated-folds` flag is equivalent to the default.

Use `--recorded-folds` to run only the replay. It checks the input bytes, groups, outer assignments and fold fingerprints before fitting. A successful replay alone gives no evidence about independent fold generation.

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
