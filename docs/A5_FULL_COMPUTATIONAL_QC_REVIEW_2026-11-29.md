# RFdiffusion A5 — full computational QC consistency review

**Snapshot:** 2026-11-29T09:31:30Z  
**Benchmark:** Adaptyv `protein-design-skills/skills/protein-qc`, `main` resolved at review time to `59dd63374314baa2fb1f9864f190775bd7466647`  
**References checked:** `SKILL.md`, `references/binding-qc.md`, `references/expression-qc.md`, `references/structural-qc.md`, and `references/composite-scoring.md` at that commit  
**Reviewed CSV SHA-256:** `f361a3b573cd2d805253587a08f1e006185556e3c7fdb46cf3cf10af9034fe39`

## Verdict

**FULL BENCHMARK INCOMPLETE; CURRENT CSV IS NOT BENCHMARK-COMPLIANT.**

- All **20/20** designs now have complete local Boltz-2/ipSAE artifacts, and all identity, hash, asymmetric-score, aggregate, and confidence cross-checks pass.
- **1/20** passes the strict `ipSAE_min >0.61` gate; **19/20 fail that gate**. This is not a complete-benchmark pass count.
- **1/20** passes all *currently available* quick-reference checks used in this review. However, **0/20 are fully benchmark-evaluable**, because required metrics are missing.
- **0/20 valid standard composite scores** can be computed. The benchmark explicitly labels composite scoring as required for meaningful ranking.
- The current CSV uses the old Tamarind `i_pAE` fallback order. It matches neither the completed `ipSAE_min` ordering nor the required composite-ranking method.

The CSV was not modified. No jobs, new structure predictions, PyRosetta/ESM2/SaProt runs, uploads, or submission-preparation runs were performed.

## 1. Benchmark-scope correction

The earlier review was narrower than the current official benchmark. The complete quick reference also includes **pTM, interface BUNS, ESM2 PLL, folding ΔG, interface pLDDT, and additional physics/expression metrics**. Its liability guidance is broader than the earlier odd-cysteine/NG/NS/polybasic/hydrophobic-run scan.

Most importantly, the official document states **“Composite Scoring (Required for Ranking)”** and defines the standard composite using:

- `pLDDT` (30%);
- `ipTM` (20%);
- inverted `PAE_interaction` (20%);
- `shape_complementarity` (15%);
- normalized `ESM2 PLL` (15%).

`PAE_interaction`, shape complementarity, and ESM2 PLL are unavailable for every design. No composite values were imputed and no partial composite was presented as official.

## 2. Identity and score validation

All 20 designs passed:

- final-CSV ↔ source-score ↔ MPNN binder identity;
- source-PDB hash and independent Chain-B sequence checks;
- summary name/design-ID/sequence-hash and chain assignment checks;
- PAE, pLDDT, confidence, structure, and reference-table artifact hash checks;
- `ipSAE_min = min(A→B, B→A)` and strict-gate arithmetic;
- reference asymmetric/max row and confidence `iptm` agreement;
- complete 20-row aggregate coverage and `ipSAE_min` descending/name tie ordering.

Aggregate evidence:

- `ipsae_report.json`: `status=complete`, `completed_designs=20`, no missing designs, one strict-ipSAE pass;
- `ipsae_scores.csv` SHA-256: `35929eb57e87460248dd6a84b5c3ac2b322e5b6fb3535feb335566f249d470b4`;
- source scores CSV SHA-256: `74dba55b6ada7bca65bcc95d1982048f08a68138327429f06b8df01e4082b00a`.

The scorer remains the separate pinned Adaptyv `nipah_ipsae_pipeline` at `80e0d569…`, with 15/15 cutoffs. These are new Boltz 2.2.1 predictions, not recovered Tamarind AlphaFold metrics or an exact reference-notebook reproduction.

## 3. Available-metric cohort summary

| Available check | Designs passing | Boundary |
|---|---:|---|
| Complex mean pLDDT `>0.85` | **11/20** | Mean of all complex tokens; verified against Boltz confidence |
| Binder pLDDT within complex `>0.85` | **4/20** | Binder tokens in complex; **not** an independent binder-alone prediction |
| Model interface pLDDT `>0.80` | **9/20** | Boltz `complex_iplddt` |
| pTM `>0.70` | **12/20** | Boltz `ptm` |
| ipTM `>0.50` | **9/20** | Boltz `iptm` |
| Exact `ipSAE_min >0.61` | **1/20** | Minimum of both asymmetric directions |
| Instability index `<40` | **8/20** | BioPython 1.88 `ProteinAnalysis` |
| GRAVY `<0.4` | **20/20** | BioPython 1.88 |
| Even cysteine count | **20/20** | All sequences have an even count |
| Neutral-pI risk flag, pI 6.5–7.5 | **0 flagged** | Reference expression-QC warning range |

Only `hantaan-gc-a5-rfdiffusion-7_design0_n1` passes all of the available checks above that apply to it. That remains an **available-data result**, not a complete-benchmark pass.

## 4. Complete 20-design available-metric matrix

`C-pLDDT` = complex mean; `B-pLDDT*` = binder tokens within the complex, not binder-alone; `I-pLDDT` = model interface pLDDT; `II` = instability index.

| Row | Design | C-pLDDT | B-pLDDT* | I-pLDDT | pTM | ipTM | ipSAE_min | II | GRAVY | pI |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | `hantaan-gc-a5-rfdiffusion-6_design0_n1` | 0.817 | 0.616 | 0.754 | 0.698 | 0.365 | 0.005074 | 24.57 | -0.850 | 5.14 |
| 2 | `hantaan-gc-a5-rfdiffusion-3_design0_n1` | 0.804 | 0.585 | 0.678 | 0.662 | 0.164 | 0.000000 | 48.13 | -0.438 | 5.32 |
| 3 | `hantaan-gc-a5-rfdiffusion-8_design0_n0` | 0.830 | 0.648 | 0.762 | 0.789 | 0.734 | 0.167639 | 65.45 | -0.817 | 4.77 |
| 4 | `hantaan-gc-a5-rfdiffusion-8_design0_n1` | 0.853 | 0.712 | 0.787 | 0.756 | 0.409 | 0.005182 | 43.33 | 0.167 | 4.61 |
| 5 | `hantaan-gc-a5-rfdiffusion-2_design0_n1` | 0.872 | 0.816 | 0.818 | 0.639 | 0.126 | 0.000000 | 26.44 | -1.253 | 5.16 |
| 6 | `hantaan-gc-a5-rfdiffusion-3_design0_n0` | 0.792 | 0.572 | 0.714 | 0.667 | 0.198 | 0.000000 | 58.06 | -0.900 | 4.62 |
| 7 | **`hantaan-gc-a5-rfdiffusion-7_design0_n1`** | **0.919** | **0.923** | **0.911** | **0.819** | **0.885** | **0.640370** | **39.23** | **-0.930** | **5.51** |
| 8 | `hantaan-gc-a5-rfdiffusion-6_design0_n0` | 0.811 | 0.584 | 0.755 | 0.654 | 0.176 | 0.000000 | 30.18 | -0.450 | 4.74 |
| 9 | `hantaan-gc-a5-rfdiffusion-7_design0_n0` | 0.906 | 0.896 | 0.887 | 0.788 | 0.763 | 0.273081 | 64.70 | -1.109 | 5.44 |
| 10 | `hantaan-gc-a5-rfdiffusion-5_design0_n0` | 0.804 | 0.568 | 0.741 | 0.673 | 0.265 | 0.000000 | 51.70 | -1.299 | 5.17 |
| 11 | `hantaan-gc-a5-rfdiffusion-2_design0_n0` | 0.875 | 0.834 | 0.827 | 0.687 | 0.348 | 0.000000 | 43.00 | -1.543 | 5.08 |
| 12 | `hantaan-gc-a5-rfdiffusion-4_design0_n0` | 0.852 | 0.792 | 0.790 | 0.757 | 0.619 | 0.115489 | 34.20 | -1.581 | 8.92 |
| 13 | `hantaan-gc-a5-rfdiffusion-5_design0_n1` | 0.895 | 0.879 | 0.863 | 0.777 | 0.750 | 0.320707 | 42.97 | -1.218 | 5.11 |
| 14 | `hantaan-gc-a5-rfdiffusion-9_design0_n1` | 0.870 | 0.808 | 0.823 | 0.667 | 0.133 | 0.000000 | 24.94 | -0.503 | 5.42 |
| 15 | `hantaan-gc-a5-rfdiffusion-0_design0_n0` | 0.823 | 0.642 | 0.714 | 0.706 | 0.487 | 0.075156 | 42.72 | -0.303 | 4.74 |
| 16 | `hantaan-gc-a5-rfdiffusion-1_design0_n1` | 0.891 | 0.868 | 0.855 | 0.782 | 0.703 | 0.122386 | 57.38 | -1.748 | 8.65 |
| 17 | `hantaan-gc-a5-rfdiffusion-4_design0_n1` | 0.881 | 0.841 | 0.834 | 0.727 | 0.528 | 0.068825 | 47.41 | -1.384 | 5.72 |
| 18 | `hantaan-gc-a5-rfdiffusion-0_design0_n1` | 0.846 | 0.672 | 0.726 | 0.736 | 0.511 | 0.100504 | 28.52 | 0.067 | 5.66 |
| 19 | `hantaan-gc-a5-rfdiffusion-1_design0_n0` | 0.881 | 0.816 | 0.841 | 0.744 | 0.600 | 0.077856 | 44.05 | -1.710 | 9.01 |
| 20 | `hantaan-gc-a5-rfdiffusion-9_design0_n0` | 0.832 | 0.696 | 0.750 | 0.703 | 0.358 | 0.005304 | 17.75 | -0.464 | 5.72 |

The one available-data candidate has instability **39.23**, just below the strict `<40` boundary, plus one polybasic flag. That borderline result and the motif flag require human review; they are not converted into a clean experimental-suitability claim.

## 5. Expanded liability scan

The review applied the current main/reference motifs, including deamidation `NG/NS/NT/NN/NH/NA/NQ`, isomerization `DG/DS/DT/DD/DH/DN`, N-linked `NxS/T`, polybasic/polyacidic runs, homopolymers, aromatic clusters, fragmentation motifs, terminal flags, high A/G/S content, hydrophobic runs, and 19-aa TM-like-window screening.

| Flag | Designs with at least one occurrence |
|---|---:|
| Polybasic `[KR]{3,}` | 12 |
| Fragmentation `DP/TS/NP` | 8 |
| Homopolymer run ≥4 | 7 |
| Hydrophobic run `[AILMFWVY]{6,}` | 6 |
| Deamidation motifs | 5 |
| C-terminal K/R | 5 |
| TM-like 19-aa window >70% hydrophobic | 5 |
| Isomerization motifs | 4 |
| Polyacidic `[DE]{4,}` | 4 |
| Oxidation sequence candidate M≥3 or W≥2 | 3 |
| N-linked `NxS/T` | 1 |
| N-terminal Met retention review | 1 |
| N-terminal E | 1 |
| Odd cysteines / high A/G/S content / N-terminal Q / N-terminal N | 0 |

These are **sequence-level flags**, not confirmed solvent-exposure or experimental failures. Oxidation remains conditional on exposure. Terminal hydrophobic runs were counted. The TM screen used the main `AILMFWVY` set and >70% in a 19-aa window.

The earlier limited LOW/MODERATE/HIGH severity totals were not reused as a complete benchmark assessment. The references do not unambiguously specify all overlap/severity aggregation and SASA-gating rules, so no new composite severity level was invented.

## 6. Missing-evidence register

| Missing input | Consequence |
|---|---|
| `PAE_interaction` | Standard composite and sequential binding filter cannot be completed; source `i_pae` was not silently substituted |
| Shape complementarity and ESM2 PLL | Standard composite cannot be calculated for any design |
| scRMSD and binder-alone RMSD/pLDDT | Self-consistency and independent binder fold remain unresolved; the source `rmsd` column was not assumed to be scRMSD |
| `interface_dG`, BUNS, dSASA, H-bonds, interface residue counts, PackStat, ContactMolecularSurface | Physics/interface QC incomplete |
| Folding ΔG (SaProt) | Absolute folding-stability assessment unavailable |
| Solvent-exposure-resolved oxidation/SASA and complete interface-geometry definitions | Liability and design-level structural interpretation incomplete |

Therefore **0/20 can receive a complete sequential-filter or full-benchmark determination**. This is an evidence-coverage result, not 20 failures.

## 7. Submission-order conclusion and required next evidence

The existing `submission_audit.json` correctly labels the CSV as **fallback-ranked by Tamarind `i_pAE`**. That fallback order is internally correct, but it is not the current official composite method and is not the completed `ipSAE_min` order.

Before a defensible final ranking can be produced, the team must supply or authorize computation of the missing metrics—at minimum `PAE_interaction`, shape complementarity, ESM2 PLL, and scRMSD—under an approved protocol, then apply hard filters, composite ranking, diversity selection, and human scientific review. The one available-data candidate must not be presented as a complete-benchmark pass or experimentally validated binder.
