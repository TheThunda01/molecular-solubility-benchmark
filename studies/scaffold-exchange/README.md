# Does a model benefit from seeing related structures?

In this matched comparison, the ridge model’s mean absolute error fell from **0.844 to 0.818** when its training set included every other available structure with the test molecule’s scaffold. Error fell for **51 of 71 scaffolds**. The other 20 had higher error.

[Results table](summary.csv) · [Every scaffold](by-scaffold.csv) · [Every draw](by-draw.csv) · [Reproduce the study](#reproduce-the-study)

![With equal weight per scaffold, including all available structures with the same scaffold changed ridge error by −0.026. Equal weight per structure gave −0.085. Omitting the largest group gave −0.025 and −0.057 respectively.](error-change.svg)

## Why compare the same structures?

In the [original benchmark](../../README.md#example-results) the two test sets share only 47 of 226 rows each. Changing both the training rule and the test molecules makes it difficult to explain a difference in error.

The literature already documents sensitivity to how data are divided. [Francoeur and Koes](https://doi.org/10.1021/acs.jcim.1c00331) reported scaffold cross-validation and separate test results for solubility prediction. [Li and colleagues](https://doi.org/10.1021/acs.jcim.5c02465) evaluated how split strategy and random seeds affected performance across five datasets. A [2026 review of small-molecule splits](https://doi.org/10.1038/s44386-026-00105-x) explains why different scaffolds can still be structurally similar.

The question left open for this dataset is narrower. With the test structure, descriptors, estimator and training budget held fixed, how much does error change when same-scaffold examples replace other training structures? A second comparison replaces those same training rows with examples from other scaffolds. It measures sensitivity to exchanging rows alone.

## How the study works

**Population.** The [Delaney subset](../../docs/data-provenance.md) has 1,128 records. Keep the first source row for each of 1,117 canonical isomeric structures. This avoids assigning two measurements of the same structure to training and test. It leaves any measurement disagreement unresolved. The [original benchmark](../../README.md) keeps all rows together by identity and is unchanged.

**Eligibility.** Group the 1,117 structures by [RDKit’s nonchiral Murcko scaffold](https://www.rdkit.org/docs/source/rdkit.Chem.Scaffolds.MurckoScaffold.html). Each of the 604 structures in 71 nonempty groups of at least two is a test case in turn. The other 316 acyclic structures and 197 singleton scaffolds are eligible only as training examples. An empty ring scaffold cannot identify a shared ring system, and singleton groups have no second member to contribute.

**Training sets.** For each scaffold and each of 20 draws, order the members and the outside pool separately by a SHA-256 key containing the fixed seed 2026, draw number, scaffold and original zero-based row. The [code](../../solubility_benchmark/scaffold_exchange.py) uses only structure information and row order to assign membership. The largest group has 253 members. Its outside pool of 864 leaves room for 600 training structures and 252 distinct alternatives.

| Comparison | Which structures train the model? |
| --- | --- |
| Outside | First 600 structures from other scaffolds. All members of the test scaffold are excluded. |
| Same scaffold | Keep the first 600 − *k* outside structures. Fill the remaining *k* positions with other members of the test scaffold. |
| Reshuffled outside | Keep the identical first 600 − *k* structures. Fill the *k* positions from the unused outside pool. |

In the **one** exchange, *k* = 1. Use the next member in the cyclic order. In the **all** exchange, *k* is the group size minus one. A two-member scaffold has the same training set under both exchanges. Larger groups exchange more rows in the all-member analysis. Every fit excludes its own test identity. A structure tested in one fit can train another.

**Estimation.** Fit a scaler on each training set and a ridge model with an intercept, penalty 1 and a Cholesky solver. Use the [nine descriptors](../../solubility_benchmark/data.py) from the original study. The second estimator predicts that set’s mean outcome. The estimators and penalty remain fixed across comparisons. The previously published test results were visible when this exploratory study was designed.

**Outcome.** Compute the absolute error in log₁₀(mol/L) for each target, average within each scaffold and average those scaffold means equally. Compare arms within the same draw, then average over draws. A negative difference means the same-scaffold arm had lower error. Equal weighting by structure gives each scaffold weight proportional to its number of test structures. We also recomputed both summaries without the largest test group to examine its influence. This changes the summary, leaving the original fits intact.

## What changed?

The main comparison uses ridge regression and all eligible members. Ranges show the smallest and largest average differences across the 20 draws. The draws reuse the same source data and do not provide independent replication or confidence intervals.

| Test weighting | Outside MAE | Same scaffold MAE | Reshuffled MAE | Change vs. outside | Draw range |
| --- | ---: | ---: | ---: | ---: | ---: |
| Each scaffold equally | 0.8443 | 0.8180 | 0.8444 | −0.0263 | −0.0299 to −0.0232 |
| Each scaffold, largest omitted | 0.8461 | 0.8212 | 0.8463 | −0.0249 | −0.0283 to −0.0215 |
| Each structure equally | 0.7812 | 0.6957 | 0.7768 | −0.0855 | −0.1067 to −0.0717 |
| Each structure, largest omitted | 0.8266 | 0.7696 | 0.8268 | −0.0571 | −0.0728 to −0.0444 |

- With one same-scaffold example, the equal-scaffold change was **−0.0095**. With all other members, the median of the 71 scaffold changes was **−0.0085**, compared with the mean of **−0.0263**. The full range across scaffolds was −0.3014 to +0.0134.
- Replacing the same number of rows with other outside structures changed the equal-scaffold average by **+0.00006**. The size of this control change depends on weighting.
- The training-mean baseline also improved by **0.0105** on average with all other members. Even an estimator with no structural inputs responds to changes in the training outcomes. The full difference cannot be attributed to learning scaffold chemistry.

**Conclusion.** The matched comparison shows a modest reduction in average ridge error for this set of eligible structures. The magnitude depends on whose errors receive the most weight. Shared scaffolds alone do not establish chemical similarity or comparable measurement conditions. [Llompart et al.](https://doi.org/10.1038/s41597-024-03105-6) examine experimental variation, ionization and data source in solubility prediction. This subset lacks the metadata to separate those factors. The study supplies no prospective performance estimate, causal interpretation or explanation for the entire original benchmark gap.

## Reproduce the study

After [installing the pinned environment](../../README.md#quick-start), run from the repository root.

```sh
python -m unittest discover -s tests -p test_scaffold_exchange.py
python -m solubility_benchmark.scaffold_exchange --check
python -m solubility_benchmark.scaffold_exchange --output reproduced-results/exchange
```

The last command needs a new directory. The check recomputes the [design](design.json), the 16 summaries, 320 draw rows, 284 scaffold rows and the [figure](../../solubility_benchmark/exchange_figure.py). Values are written to nine decimal places for comparison. The file [by-scaffold.csv](by-scaffold.csv) uses the same scaffold fingerprints as [the original audit](../../audit/assignments.csv). The labels `outside`, `same` and `reshuffled` are MAEs. Columns containing `minus` are signed differences. `scaffolds_lower` counts groups whose draw-averaged error declined relative to outside.

Data and derived tables credit [John S. Delaney (2004)](https://doi.org/10.1021/ci034243x.s001) and the processed DeepChem subset. The original [data terms](../../data/LICENSE.md) apply. The code follows the repository license.

### Search record

On 21 December 2026 a targeted [PubMed](https://pubmed.ncbi.nlm.nih.gov/) search returned 43 records across 3 queries, or **41 distinct PubMed IDs** after deduplication. All returned titles were screened. Abstracts were read selectively for relevance to aqueous solubility benchmarks, scaffold grouping and split sensitivity. The sources discussed above include additional material located by checking references, official documentation and publisher pages. This focused review cannot establish priority or exclude other work on the same question.

<details>
<summary>Queries and returned IDs</summary>

**15 records**

```text
("aqueous solubility"[tiab] OR ESOL[tiab]) AND (scaffold split*[tiab] OR "data splitting"[tiab] OR scaffold-based[tiab] OR "dataset splitting"[tiab])
```

PMIDs 31425906, 38778388, 34038123, 35148084, 42021373, 36634346, 41837761, 42906020, 42402875, 42222787, 42185606, 41521286, 42446683, 42045436, 43104545.

**23 records**

```text
("scaffold split"[tiab] OR "scaffold splitting"[tiab] OR "scaffold splits"[tiab]) AND (similarity[tiab] OR "distribution shift"[tiab] OR benchmarking[tiab] OR "generalization"[tiab])
```

PMIDs 40877984, 43120101, 43135134, 40016468, 40495205, 41940997, 42398307, 42803993, 41626480, 43086508, 42561623, 42679554, 42402875, 42856703, 42300227, 43041494, 42278280, 42929565, 43124536, 42565845, 43107582, 41947441, 43107936.

**5 records**

```text
("molecular property"[tiab] OR "molecular machine learning"[tiab] OR QSAR[tiab]) AND ("data splitting"[tiab] OR "data splits"[tiab]) AND ("similarity"[tiab] OR "scaffold"[tiab])
```

PMIDs 40495205, 41628301, 42929586, 39558572, 42056325.

</details>
