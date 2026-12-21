# Molecular solubility benchmark

**How much does a solubility model’s score change when related structures stay together?** The random forest’s root mean squared error (RMSE) rose from **0.694 to 0.934** in log₁₀ molar-solubility units when the grouping rule changed. The two test sets share only **47 of 226 records** each, so the grouping rule and the test records change together.

[Compare all three models](#example-results) · [Hold the test molecule fixed](studies/scaffold-exchange/) · [Inspect the split audit](audit/report.md) · [Run the benchmark](#quick-start)

## Why this project

A prediction score depends on which compounds train and test the model. This project uses [1,128 records from DeepChem’s processed Delaney table](docs/data-provenance.md) to compare a mean baseline, ridge regression, and a random forest. It contrasts an identity-grouped random split with a scaffold-grouped split, then examines held-out errors by distance from training descriptors.

The [data notes](docs/data-provenance.md) distinguish the 1,128 records used here from the 1,144 rows in the [supporting table](https://doi.org/10.1021/ci034243x.s001) for [Delaney’s paper](https://doi.org/10.1021/ci034243x). The [chemistry guide](docs/biology-and-concepts.md) explains which structural features the comparison uses.

## What it does

- Computes nine explicit RDKit descriptors (numerical structure summaries) from SMILES (Simplified Molecular Input Line Entry System) strings, excluding the source's ESOL prediction and supplied descriptors.
- Keeps repeated canonical structures together in both outer partitions and training-only cross-validation.
- Reports root mean squared error (RMSE), mean absolute error (MAE), the coefficient of determination (R²), structural similarity, and distance-binned errors with group counts.
- Records data provenance, source hashes, software versions, and fixed split fingerprints.
- Checks outer train/test membership against the split manifest and exports inner validation rows without fitting a model. The recorded folds can be replayed during a new search.
- Exports **frozen held-out predictions** and verifies their row identities, observed values, and six reconstructed metric rows independently of model fitting.
- Provides an optional Plotly inspector that traces frozen prediction errors to source rows, with a split/model selector and common-axis static panels.

The [audit report](audit/report.md) and [practical-use guide](docs/practical-use.md) explain how to reuse these partitions in another notebook.

## Quick start

Use Python 3.12. For an exact refit on Apple Silicon, follow the [tested source build](docs/verification.md#apple-silicon-installation) first. The standard macOS package gave different forest predictions on the tested machine. For a standard installation, start here.

```sh
python -m venv .venv
```

Activate it with `source .venv/bin/activate` on macOS/Linux, or `.venv\Scripts\Activate.ps1` in PowerShell. Then:

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m solubility_benchmark --output reproduced-results/analysis
python -m solubility_benchmark.audit --output reproduced-results/audit
python -m solubility_benchmark.predictions verify examples/heldout-predictions
```

The two-column subset is included, so these commands work offline after installation. The analysis and audit now default to separate directories under `reproduced-results/`. The [split manifest](results/split_manifest.json) identifies the outer training and test rows. The [recorded assignments](audit/assignments.csv) also identify the inner folds used for model selection.

To create a fresh prediction bundle, run `python -m solubility_benchmark.predictions export --output predictions-001`, then verify it with `python -m solubility_benchmark.predictions verify predictions-001`. The destination must not exist. Export refits the recorded configurations on their training partitions; verification does not fit anything. Neither command replaces the recorded results.

The optional `python scripts/rebuild_dataset.py` downloads and verifies the pinned sources before recreating the subset.

### Check the archive separately from a fresh fit

Run `python -m solubility_benchmark.predictions verify examples/heldout-predictions` to check the 1,356 saved predictions against all six archived metric rows. This calculation requires no model fitting.

The full check runs two searches in temporary directories, each at the original tolerances (`rtol=1e-9`, `atol=1e-10`).

| Question | Command |
| --- | --- |
| Can the code independently generate all ten validation sets, reproduce the scores and pass a second search on the archived sets? | `python scripts/check_reproduction.py` |
| Can it reproduce the search using only the archived validation sets? | `python scripts/check_reproduction.py --recorded-folds` |

Both searches compare all 16 training candidates, the selected settings and six final score rows. A changed validation set fails the check even if all scores agree. The full check also accepts the older `--require-regenerated-folds` spelling.

The [portable ordering rule](docs/verification.md#reconstructing-the-original-folds) rebuilt all 2,256 assignment rows without reading the archived folds. On Apple Silicon, both searches matched the [original results](results/metrics.csv) when scikit-learn was built with floating-point contraction disabled.

## Example results

All three models had higher RMSE under the scaffold-grouped partition. Lower RMSE indicates smaller prediction errors.

| Partition | Mean-baseline RMSE | Ridge RMSE | Random-forest RMSE |
| --- | ---: | ---: | ---: |
| Identity-grouped random | 2.088 | 0.911 | 0.694 |
| Scaffold-grouped | 2.266 | 1.250 | 0.934 |

Errors are in **log₁₀ molar-solubility units**. Both partitions contain 902 training and 226 test records. The two test sets overlap only partly, so the comparison cannot isolate the effect of scaffold overlap.

![All three models have higher error on the scaffold split. Each test set has 226 records and only 47 appear in both.](docs/figures/test-set-errors.svg)

**Figure 1. Errors under the two fixed partition rules.** The [figure builder](scripts/build_error_figure.py) reads the [saved scores](results/metrics.csv) and counts shared source rows in the [split assignments](audit/assignments.csv). Run `python scripts/build_error_figure.py` to redraw it without refitting the models. The [original chart](results/model_errors.png) remains in the archived analysis.

The audit exports **2,256 assignment rows**, one per source record under each strategy. Canonical-identity overlap across train/test is zero under both rules. Scaffold overlap is zero under the scaffold rule; the random rule reports its overlap. These checks describe the supplied group definitions, not every possible chemical relationship.

The [prediction example](examples/heldout-predictions/README.md) contains **1,356 test-role rows**: 226 for each of six split/model pairs. Its observed values and predictions reconstruct the existing RMSE, MAE, and R² at the recorded tolerance. This is a reproducibility result, not a new performance experiment.

![Frozen residuals for the three models under both split rules on common axes](docs/figures/frozen-residuals.png)

**Figure 2. Inspect the sign and spread of individual errors.** Residuals are predicted minus observed log₁₀ molar solubility. Every panel has 226 test records, and the combined display contains 405 distinct source records; records repeat across models and partly across splits. The [Plotly inspection guide](docs/prediction-inspection.md) explains the interactive source-row view and reproduces the [vector figure](docs/figures/frozen-residuals.svg) from the verified frozen predictions without fitting models. This diagnostic does not provide a new blind evaluation or confidence interval.

See the [generated analysis](results/report.md), [structural similarity](results/structural_similarity.csv), and [distance/error summaries](results/distance_error_bins.csv). Different scaffold keys can still represent similar chemistry; distance bins are diagnostics, not calibrated reliability limits.

The [offline error viewer](docs/prediction-inspection.md) lets you move between source rows with a keyboard or pick a point on a chart. Each view uses the same axes.

### Does training on related structures help the same test molecule?

The [matched scaffold study](studies/scaffold-exchange/) tests 604 distinct structures while keeping each training set at 600. For ridge regression, mean absolute error fell from 0.844 to 0.818 when all other members of the test scaffold were included, with equal weight per scaffold. Error fell for 51 of 71 groups. [Inspect the comparison and its controls](studies/scaffold-exchange/summary.csv).

### How well do models trained on ring structures predict acyclic solubility?

The original scaffold split placed all 317 acyclic records in training because they share the empty Murcko scaffold. A separate sensitivity analysis holds out that entire group and trains on the 811 remaining records. Model settings are selected by cross-validation within the 268 training scaffolds. The two partitions share zero canonical identities.

![RMSE on 317 acyclic records, training mean 2.413, ridge 0.997 and random forest 0.820](examples/acyclic-holdout/errors.png)

The forest’s RMSE was **0.820 log₁₀ mol/L** on this specific group. The original scaffold test covers different records. Each score therefore answers a different transfer question. The acyclic group pools chemically diverse compounds under one structural convention.

Run `python -m solubility_benchmark.acyclic_holdout --output reproduced-results/acyclic --check-reference` in a fresh output directory to recreate the chart and [scores, split fingerprints and selected settings](examples/acyclic-holdout/scores.json). The check compares both partitions, the selected settings and all nine scores. New runs also record the five validation groups by their row fingerprints. [The original example](docs/methods.md#sensitivity-analysis-for-acyclic-records) did not record those fingerprints, so this comparison cannot establish that the inner folds match. This analysis followed inspection of the original benchmark.

## Practical use and limitations

Use the benchmark to check reproducibility or examine how partition choices affect a modeling claim. Model selection uses grouped cross-validation (CV), keeping specified related records together within training data. The audit exposes those assignments without using held-out targets to choose partitions.

Prediction rows expose observed outcomes so their metrics can be checked. A record held out in one strategy can be training data in the other; the combined export is not a label-blind training resource. Keep these outcomes out of new model choices if you intend to continue treating the same rows as held out. The exporter uses the recorded parameters without a new search, and refuses changed source fingerprints, incompatible runtime versions, or an existing destination.

One fixed partition per strategy supplies no confidence interval or external validation. The benchmark leaves missing experimental pH, temperature, assay method, and solid-form information unresolved. It defines chemical identity through the specified RDKit conventions, without salt stripping, neutralization, or tautomer standardization. A passing audit verifies recorded computational choices; it does not validate measurements, predictions, therapeutic value, or performance on new chemistry.

The [practical-use guide](docs/practical-use.md) separates implemented checks from operator responsibilities and future work. The [bounded literature review](docs/literature-review.md) records how the evidence informed this update.

## Documentation

| Start here | Purpose |
| --- | --- |
| [Project context](docs/project-context.md) | Background, motivation, and main themes. |
| [Biology and chemistry concepts](docs/biology-and-concepts.md) | What solubility, descriptors, and evaluation metrics represent. |
| [Methods and limitations](docs/methods.md) | Split rules, acyclic handling, model grids, and interpretive limits. |
| [Glossary](docs/glossary.md) and [assumptions](docs/assumptions.md) | Vocabulary, design rationales, checks and failure consequences. |
| [Reference audit](docs/reference-audit.json) and [review record](docs/review-2026-10-20.md) | Source verification and corrections. |
| [Maintenance review, 21 October 2026](docs/review-2026-10-21.md) | Source checks, Windows test support and fresh reproduction. |
| [References](docs/references.md) | Source attribution and the claims each source supports. |
| [Data provenance](docs/data-provenance.md) and [reuse terms](data/LICENSE.md) | Source chain, row counts, hashes, and licensing. |
| [Data dictionary](docs/data-dictionary.md) | Inputs, descriptors, and output meanings. |
| [Practical use](docs/practical-use.md) | Worked audit use, checks, and prioritized improvements. |
| [Literature review](docs/literature-review.md), [original search log](docs/search-log.json), and [round 2 update](docs/search-update-02.json) | Scope-specific searches, screening, and source-to-code decisions. |
| [Verification](docs/verification.md) | Executed checks and reproduction record. |
| [Prediction inspection](docs/prediction-inspection.md) | Optional Plotly view, source-row hover, residual convention, and reproduction. |

## Development and reuse

The original tests check input validation, target leakage, split separation, scaling, metrics, and undefined R². Audit tests check exported membership, reference mismatches, deterministic output, and input protection. Prediction tests check exact held-out membership, source-row mapping, independent arithmetic, corrupted bundles, and refitting without parameter search. The broken-symlink check is separate and reports a skip when the operating system cannot create a symlink; the other output-protection checks still run. CI runs the suite on Ubuntu and Windows. Run the tests and numerical reproduction check before contributing; see [CONTRIBUTING.md](CONTRIBUTING.md).

The measurements originate from [Delaney's 2004 supporting data](https://doi.org/10.1021/ci034243x.s001), distributed as a processed benchmark by DeepChem. The original development sample, released supporting table, and common benchmark have different row counts, explained in [provenance](docs/data-provenance.md).

**Software: MIT. Data adaptation: CC BY-NC 4.0.** The software license does not override the data's noncommercial condition. Read [data attribution and reuse](data/LICENSE.md) before redistributing or using the measurements. No endorsement by the source authors, ACS, DeepChem, or RDKit is implied.
