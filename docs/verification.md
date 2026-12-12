# Verification record

## Platform comparison

The [saved prediction bundle](../examples/heldout-predictions/) passed independent arithmetic and membership checks on Apple Silicon. A fresh study on macOS arm64 with Python 3.12.16 and the [pinned requirements](../requirements.txt) matched the outer split manifest but **failed numerical reproduction**. The [reference workflow](https://github.com/TheThunda01/molecular-solubility-benchmark/actions/runs/48865161821) passed on Linux and Windows.

| Partition and model | [Saved RMSE](../results/metrics.csv) | Rerun RMSE |
| --- | ---: | ---: |
| Identity-grouped random · random forest | 0.693754 | 0.691156 |
| Scaffold-grouped · ridge | 1.250412 | 1.210852 |
| Scaffold-grouped · random forest | 0.933623 | 0.927398 |

Each of these three pairs differed on RMSE, mean absolute error and R². The other three pairs were within tolerance. The scaffold-grouped ridge fit selected an alpha of 100 on the rerun and 10 in the [saved analysis](../results/analysis.json). This comparison does not identify the cause.

The [reproduction check](../scripts/check_reproduction.py) reports all differing scores and checks the selected parameters. Relative tolerance remains `1e-9` and absolute tolerance `1e-10`. The [bundle tests](../tests/test_predictions.py) now test saved files independently of fresh exports, so a refit failure still fails the suite while the saved-file checks can finish.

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
