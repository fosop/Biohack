# ForgeFold — RFdiffusion morning execution handover

**29 November 2026, 08:11 UTC · operational reconciliation only**

## Bottom line

The Tamarind parent `hantaan-gc-a5-rfdiffusion` and all **10 child jobs are provider-reported `Complete`**. This establishes completed software execution, not binding, expression, experimental suitability, or scientific validation.

Local preservation is **not complete**: the main local ZIP is a readable but empty 22-byte ZIP, while the provider archive is 3,094,307 bytes. The local extraction tree contains 120 of 160 provider-listed paths; all 120 match remote size, and 40 are absent. Do not feed these files into downstream evaluation or experimental submission preparation.

No biological job was launched during this reconciliation. No biological output contents, sequences, structures, or candidate-level scores were inspected or evaluated. Existing execution artifacts were not overwritten.

## 1. Overnight operational record

Provider timestamps below are reproduced verbatim; the job rows omit an explicit timezone offset. Related S3 metadata is explicitly GMT/+00:00. Elapsed calculations use timestamp differences only.

| Item | Provider record / derived accounting |
|---|---|
| Parent status | `JobStatus=Complete`; `batchStatus=Complete` |
| Created | `2026-11-29 02:52:37` |
| Parent started | `2026-11-29 03:00:18` |
| Parent completed | `2026-11-29 03:24:26` |
| Parent execution interval | **1,448 s = 24m08s** |
| Created-to-completed | **1,909 s = 31m49s**, including **7m41s** before parent start |
| Children | **10/10 Complete**; zero reported Running or Stopped |
| Child execution intervals | **65–108 s each; mean 78 s; sum 780 s = 13 child-minutes** |
| Child activity span | First child start `03:17:52`; last child completion `03:24:26` |

The parent started **17m34s** before the earliest child start, so parent batch time and child execution time are not interchangeable.

### Estimate and compute-accounting discrepancy

- A fresh, read-only `estimateTime` call against the current local payload returned **10 jobs × 600 s/job** and `tier=Free`.
- Actual child status intervals averaged **78 s**, **522 s (87%) below** the 600 s per-child reference estimate. The summed estimate was **100 child-minutes**, versus **13 child-minutes** of actual status intervals.
- **Evidence caveat:** no immutable pre-submission RFdiffusion estimate was located in the repository. The 600 s figure is a same-payload morning reference, not proof of what the team was told overnight. Do not compare the per-child estimate directly with the 24m08s parent batch interval.
- Actual weighted compute-hours, billed cost, GPU type/utilization, and achieved concurrency are **unavailable**. The estimator says `weightedHours` is Premium-only. The 780 s sum is elapsed status-interval accounting, **not GPU-hours or billing**. The fresh `Free` response does not resolve the previously reported account-tier/credit mismatch.

## 2. Download and preservation evidence

| Check | Result |
|---|---|
| Provider output inventory | **160 files**, 234,193,632 uncompressed bytes listed; metadata only |
| Provider main archive | **3,094,307 bytes**; last modified `2026-11-29 03:24:53 GMT`; one-byte range request returned HTTP 206 and object metadata |
| Local `result-hantaan-gc-a5-rfdiffusion.zip` | Exists; **22 bytes, zero entries**; opens as an empty ZIP; SHA-256 `8739c76e681f900923b900c9df0ef75cf421d39cabb54650c4b9ad19b6a76d85` |
| Local `result-hantaan-gc-a5-rfdiffusion-pdbs.zip` | Also **22 bytes, zero entries**, with the same empty-ZIP SHA-256; its remote counterpart was not checked |
| Existing extraction tree | **120/160** provider-listed paths present, all 120 size-consistent; **40 absent** (30 `.pdb`, 10 `.trb`); no size mismatches among present paths |
| Local archive timestamps | PDB ZIP `08:05:09 UTC`; main ZIP `08:05:21 UTC` on 29 November |

**Conclusion:** the main local ZIP is not an unchanged copy of the provider archive. The empty ZIPs are not populated result archives. Path/size consistency for 120 extracted files is useful evidence but is not byte-level provenance or scientific validation. The local files remained unchanged during repeated reconciliation hashes; earlier chain of custody is not established. Result retrieval/preservation therefore remains open.

## 3. Scientifically unresolved / carried-forward provenance blockers

The previous [provenance discrepancy report](submission_provenance_discrepancy.md) remains controlling:

1. **Authoritative candidate pool is unresolved.** `all_designs_metrics.csv`, `HTNV_TOP100_protein_qc.csv`, BindCraft outputs, and the new RFdiffusion outputs must not be merged by row position, ID, filename, or rank without design-specific provenance.
2. **Exact `ipSAE_min` provenance is unresolved.** No located evidence establishes `design_ipsae_min`, `design_to_target_ipsae`, asymmetric ipSAE fields, BindCraft `i_pAE`, or `i_pTM` as interchangeable substitutes.
3. **Unavailable is not negative.** The earlier exact-field result is **0/60 passing** for the named HTNV input only; 40 blank values are unavailable, not observed failures. No “none pass” conclusion transfers to the other pools.
4. **`pass_filters` cannot repair lineage.** It is not a canonical Adaptyv aggregate and is inconsistent with the exact ipSAE gate in the prior audit.
5. **A strict combined Top 50 and blanket diagnostic statement remain unsupported.** Required identity is job + design ID + sequence hash, with exact metric provenance.
6. Existing target/epitope, structural-state, missing-coordinate, assay-conformation, expression, and experimental-suitability questions remain human scientific questions. Provider completion does not answer them.

## 4. Decisions requiring named human judgement

| Owner | Decision / evidence required before any resume |
|---|---|
| **Dario** | Confirm whether the HTNV Top100 cohort belongs in the authoritative pool; supply its generating repository/job lineage and design-specific exact `ipSAE_min` provenance, including the 40 blanks. Do not transfer scores by ID or rank. |
| **Yige** | Confirm the RFdiffusion/shared-scoring lineage, including whether `all_designs_metrics.csv` belongs to that pipeline; supply the repository, job + design ID + sequence-hash mapping, and exact metric definitions/source. Confirm output identity before scientific review. |
| **Freya** | Decide whether PepMimic/interface-derived candidates are in scope and provide stable IDs and source-interface/binder provenance; confirm which epitope/conservation inputs the team should use. No candidate inclusion is inferred from the completed RFdiffusion run. |
| **Tudor** | Adjudicate the required exact `ipSAE_min` interpretation and any proposed mapping, the intended target/epitope/assay interpretation, and whether any pool is scientifically eligible for experimental submission. Missing measurements must remain unknown unless valid evidence is supplied. |
| **Joint team** | Authorize the authoritative candidate pool and any resumption of submission preparation. The agent remains stopped; no ranking, design-improvement recommendation, new biological evaluation, or new campaign is authorized here. |

## 5. Engineering workstream disposition

**Can now be closed:**

- **Overnight RFdiffusion provider monitoring:** complete; parent and ten child statuses/timestamps reconciled.
- **Morning estimate/status and archive audit:** complete as an audit, with the discrepancies preserved in the administrative snapshot. This does **not** close retrieval remediation.
- **Previously recorded target verification, systematic surface scan, and trimer construction:** close as completed engineering/analysis tasks, not as biological validation.
- **Standalone HTNV CSV audit and provenance discrepancy investigation:** close the audit; keep its human decisions open.
- **Earlier Modal evaluation/diversity diagnostic implementations:** close only as implementation/diagnostic-artifact scopes; do not convert this into provider-verified reproduction or scientific acceptance.

**Must remain open or blocked:**

- Faithful archive retrieval and chain-of-custody reconciliation: empty local ZIPs and 40 missing provider-listed paths.
- Yige/Dario repository integration where repository URLs and generating lineage remain unavailable.
- Candidate-pool adjudication, exact-metric provenance, scientific review, and any experimental submission preparation.
- All downstream biological evaluation of the RFdiffusion outputs, pending explicit human authorization.

FalsifyLab remains closed and was not reopened. The full redacted operational evidence is in [the administrative snapshot](../results/rfdiffusion_a5_operational_reconciliation_2026-11-29.json).
