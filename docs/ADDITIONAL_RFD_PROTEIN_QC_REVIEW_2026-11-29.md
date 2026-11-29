# Additional RFdiffusion batches — protein-QC computational review

**Snapshot:** 2026-11-29T09:36:01Z  
**Benchmark:** Adaptyv `protein-design-skills/skills/protein-qc`, commit `59dd63374314baa2fb1f9864f190775bd7466647` (current `main` when resolved)  
**Batches:** `hantaan-gc-rfd-a5-short`, `hantaan-gc-rfd-site1`, `hantaan-gc-rfd-site3`

## Verdict

**SOURCE-METRIC BINDING CHECKS FAIL FOR ALL 60 CANDIDATES; FULL BENCHMARK REMAINS UNEVALUABLE.**

- Provider records report **10/10 children Complete for each batch** (30 completed child jobs total).
- Each scores CSV contains 20 unique designs: **60 unique names and 60 unique sequences across the three batches**.
- Every candidate fails the available source `i_ptm >0.50` check and the descriptive source `i_pae <12` check. These are observed **source-model** failures, not complete-benchmark determinations.
- Exact `ipSAE_min`, pTM, scRMSD, shape complementarity, ESM2 PLL, folding ΔG, and other required inputs are unavailable. Consequently **0/60 valid composite scores** and **0/60 full-benchmark evaluations** can be produced from existing artifacts.
- No defensible composite or final scientific ranking can be produced yet.

No jobs, new predictions, uploads, or submission-preparation runs were performed. The source CSVs were not modified.

## 1. Evidence and integrity

| Batch | Provider status | Local candidate rows | Sequence length | Scores CSV SHA-256 |
|---|---|---:|---:|---|
| `hantaan-gc-rfd-a5-short` | 10/10 Complete | 20 | 50–69 aa | `178a20336eb43fd7d61dc7bd7e0816de211f4879e1e0e5c31e1cc3b74a34df29` |
| `hantaan-gc-rfd-site1` | 10/10 Complete | 20 | 71–94 aa | `6ed04d518dc82c3eda78fa7dddea098fa0906e67cdadd4f582084f099d104843` |
| `hantaan-gc-rfd-site3` | 10/10 Complete | 20 | 72–99 aa | `98401d14f59ab880bcd083158b28acf493bfa9afe6def5f44e81c9188a9d5010` |

All rows have standard-amino-acid sequences of at most 250 aa, unique names/sequences within each batch, complete child-job/copy and internal-design/copy coverage, and finite source metrics. Root and `result-<batch>/` score copies are byte-identical.

The internal `design` index was validated independently of the child-job suffix; the two are not required to be equal. No cross-batch duplicate names or sequences were found.

The three local result ZIPs are each **22-byte empty ZIPs**, not populated archives. Provider file searches found **no NPZ or Boltz confidence arrays** for these batches. Therefore no exact ipSAE or new-model confidence matrix can be recovered from the reviewed outputs. Structure/PDB identity validation was not possible from the local score tables alone.

## 2. Available metric results

Counts are designs passing each stated check out of 20. Source `i_pae` is reported as a source-field check only; it is not independently asserted to reproduce the official `PAE_interaction` definition.

| Check | A5 short | SITE1 | SITE3 |
|---|---:|---:|---:|
| Source pLDDT `>0.85` | **2/20** | **12/20** | **3/20** |
| Source `i_ptm >0.50` | **0/20** | **0/20** | **0/20** |
| Source `i_pae <12` | **0/20** | **0/20** | **0/20** |
| BioPython instability `<40` | **6/20** | **7/20** | **12/20** |
| BioPython GRAVY `<0.4` | **20/20** | **19/20** | **12/20** |
| Even cysteine count | **20/20** | **20/20** | **20/20** |
| Neutral-pI risk flag, pI 6.5–7.5 | **0 flagged** | **1 flagged** | **1 flagged** |
| Exact `ipSAE_min` available | **0/20** | **0/20** | **0/20** |
| pTM available | **0/20** | **0/20** | **0/20** |
| Standard composite score computable | **0/20** | **0/20** | **0/20** |
| Full benchmark evaluable | **0/20** | **0/20** | **0/20** |

### Observed ranges

| Batch | pLDDT | `i_ptm` | `i_pae` | Instability | GRAVY |
|---|---|---|---|---|---|
| A5 short | 0.557–0.864 | 0.124–0.161 | 27.448–28.883 | 11.85–100.91 | −1.848–0.358 |
| SITE1 | 0.588–0.886 | 0.135–0.160 | 27.838–28.388 | 19.21–186.29 | −3.587–0.510 |
| SITE3 | 0.470–0.894 | 0.139–0.181 | 27.654–28.414 | 12.50–77.04 | −0.886–1.707 |

The source `i_pae` threshold was not loosened. GRAVY was evaluated strictly as `<0.4`; a value equal to 0.4 does not pass.

## 3. Expanded sequence-liability review

The current main/reference motifs were applied, including deamidation, isomerization, N-linked `NxS/T`, polybasic/polyacidic runs, homopolymers, aromatic clusters, fragmentation motifs, terminal flags, high A/G/S content, hydrophobic runs, and 19-aa TM-like-window screening.

Counts below are designs with at least one occurrence. **Every candidate in every batch has at least one sequence-level flag; this does not mean every candidate experimentally fails.**

| Flag | A5 short | SITE1 | SITE3 |
|---|---:|---:|---:|
| Polybasic `[KR]{3,}` | 9 | 16 | 6 |
| Polyacidic `[DE]{4,}` | 3 | 7 | 3 |
| Homopolymer run ≥4 | 7 | 13 | 18 |
| Hydrophobic run `[AILMFWVY]{6,}` | 4 | 6 | 18 |
| TM-like 19-aa window >70% hydrophobic | 3 | 6 | 17 |
| High A/G/S content >50% | 2 | 0 | 5 |
| Deamidation motifs | 5 | 2 | 3 |
| Isomerization motifs | 5 | 9 | 2 |
| Fragmentation `DP/TS/NP` | 2 | 6 | 5 |
| C-terminal K/R | 8 | 7 | 4 |
| N-terminal E | 2 | 4 | 5 |
| N-terminal Met retention review | 6 | 3 | 2 |
| Oxidation sequence candidate M≥3 or W≥2 | 4 | 0 | 2 |
| N-linked `NxS/T` / aromatic clusters / N-terminal Q / N-terminal N / odd cysteines | 0 | 0 | 0 |
| Candidates with no expanded flags | **0** | **0** | **0** |

These are sequence-level warnings, not confirmed solvent-exposure or experimental failures. Oxidation requires exposure assessment. Terminal hydrophobic runs were counted; the TM screen used `AILMFWVY` and >70% in a 19-aa window. No unsupported aggregate severity level was invented.

## 4. What remains required before ranking

| Missing evidence | Consequence |
|---|---|
| Exact asymmetric `ipSAE_min` | The benchmark-backed binding filter cannot be evaluated for any new candidate |
| pTM and scRMSD | Structural/global-fold and self-consistency filters remain unresolved; source `rmsd` was not assumed to be scRMSD |
| `PAE_interaction` definition validation | Source `i_pae` remains a descriptive source field, not a confirmed official-protocol equivalent |
| Shape complementarity and ESM2 PLL | The required standard composite cannot be computed |
| `interface_dG`, BUNS, dSASA, H-bonds, PackStat, ContactMolecularSurface | Physics/interface QC remains incomplete |
| Folding ΔG and binder-alone pLDDT/RMSD | Stability and independent binder-fold assessment remain incomplete |
| Structure-validated candidate identities and exposure-resolved liabilities | Sequence-table identity is not a substitute for PDB/structure verification |

The team would need separately authorized scoring work under an approved protocol to supply these inputs, followed by hard filters, composite ranking, diversity selection, and human scientific review. Until then, no candidate from these batches should be described as passing the complete Adaptyv benchmark or as experimentally suitable.
