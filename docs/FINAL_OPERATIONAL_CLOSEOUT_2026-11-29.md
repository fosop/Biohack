# ForgeFold Labs — Final operational closeout and scientific handover

**Date:** 29 November 2026  
**Closeout scope:** read-only execution accounting, evidence preservation, repository provenance, and team handover. No biological computation, candidate re-ranking, threshold changes, submission preparation, or FalsifyLab work was performed after this closeout began.

## 1. Executive status

All planned computational workflows reached a terminal state. At the final `modal app list` check, every recorded app had **zero active tasks**. No computation remains interrupted or running.

Completed report states:

- Additional RFdiffusion cohort: **60/60** four-metric summaries complete.
- Existing HTNV comparator cohort: **50/50** consistent Boltz-2/interface summaries complete.
- ESM2 pseudo-log-likelihood: **130/130** normalized scores complete.
- Official standard composite: **130/130** scores complete, including a 50-row composite table.

The composite T50 contains **29 local candidates**—6 original A5, 9 A5-short, 11 SITE1, and 3 SITE3—plus 21 candidates retained from the existing HTNV Top50. This is a completed computational ranking, **not scientific approval, experimental validation, or a new experimental submission**.

Execution completion and scientific success remain separate. No binding, expression, specificity, experimental suitability, or wet-lab outcome has been established.

## 2. Workflow execution accounting

| Workflow | Terminal state and direct evidence | Available wall-clock record | Boundary |
|---|---|---|---|
| Original A5 cohort | 20/20 existing ipSAE summaries; this session added 20 scRMSD and 20 Rosetta shape results | Earlier final resume `ap-kbWDTfVbwAmPVt3yZDXro4`: **4m16s** | Pre-existing work, not launched by this agent. The 4m16s interval is only the observed final resume, not total campaign time |
| Additional 60 RFdiffusion candidates | `qc_report.json`: `status=complete`, `completed_designs=60`, no missing names | Initial full run **17m51s**; resumed run **17m21s** | Initial run was interrupted by a disabled Modal workspace; user increased the budget and the resumed run completed |
| Existing HTNV Top50 comparator | `benchmark_report.json`: `status=complete`, `completed_designs=50`, no missing names | Pilot **3m52s**; full run **43m42s** | New consistent Boltz-2 predictions, not recovery of native HTNV metrics |
| ESM2 normalized PLL | `esm2_pll_report.json`: `status=complete`, `completed=130`, no missing names | Full run **8m51s**; earlier failed/retry intervals 7m20s and 2m35s | Full run covers all 130 unique sequences; earlier pilot computations are not additional unique candidates |
| Official standard composite | `BENCHMARK_COMPOSITE_T50_SUMMARY_2026-11-29.json`: `status=complete`, 130 rows, T50 size 50 | Local export completed after upstream apps terminated | Standard composite only; other sequential/full-QC inputs remain unresolved |
| Source recovery and validation | 60 additional MPNN tables, 30 additional backbones, and 10 original backbones preserved | Administrative downloads only | Existing provider outputs were downloaded; no new Tamarind jobs were submitted |
| BindCraft SITE-1 diagnostics | Existing 55-model diagnostic artifacts and failure summary | Existing artifact latency 110.15304612s; diversity artifact latency 22.69798s | Diagnostic/unfinished models, zero accepted designs; not an accepted-candidate or scientific-success result |
| Operational closeout | This handover plus two CSV registers | Current closeout | No further work is authorized by this document |

Per-app wall times and failure states are preserved in `results/closeout_modal_app_register_2026-11-29.csv`. App intervals may overlap and **must not be added together as unique GPU time**.

### Compute accounting available

- **110 unique new Boltz-2 predictions** were performed by this agent: 60 additional candidates and 50 comparator candidates. The original 20 were pre-existing and are not counted as agent-launched predictions.
- **130 unique normalized ESM2 PLL results** were completed. Earlier pilot computations were retries, not additional unique candidates.
- **130 shape-complementarity results** were produced across the additional 60, original 20, and comparator 50, using a mixture of Modal and local Ubuntu/WSL execution.
- **80 scRMSD values** were computed locally: 60 additional and 20 original. The comparator 50 lacks approved source-backbone scRMSD inputs.
- Prediction configuration: Boltz **2.2.1**, one diffusion sample, seed **42**, MSA server, full PAE, mmCIF output; L40S GPU, 4 CPUs, 32 GiB memory, and at most 4 concurrent prediction containers.

**Unavailable accounting:** actual billed GPU-seconds, weighted compute-hours, cost, achieved utilization, and a provider-verified concurrency profile. Modal app timestamps provide wall intervals only. Tamarind's Free-tier estimate did not expose `weightedHours`. No billing export was created or inferred.

## 3. Software versions and execution environments

| Environment | Record |
|---|---|
| Windows local | Python **3.12.10**; NumPy **2.5.3**; Biopython **1.88**; Modal SDK/client **1.5.5**; Git **2.53.0.windows.1** |
| Modal images | Python **3.11**; Boltz **2.2.1**; L40S GPU; `fair-esm==2.0.0`; `esm2_t33_650M_UR50D` |
| Rosetta | PyRosetta **2026.29+releasequarterly.80a0635615**, `InterfaceAnalyzerMover(1)`; the interface-jump convention is recorded in every shape summary |
| Ubuntu/WSL | `uv` **0.12.19**; user-owned environment Python **3.12.14**; Biopython **1.88**; same quarterly PyRosetta build |
| Reference implementations | Adaptyv protein-qc commit **59dd63374314baa2fb1f9864f190775bd7466647**; Nipah ipSAE commit **80e0d569ee4838d10ae27a2ba6b8d8fdd1e1d865**; `competition_metrics` commit **70cd379b15e2eba5ebf7ba451da24f97748a96d7** |
| Scoring definitions | ipSAE 15/15; normalized PLL = masked true-token log-probability sum divided by sequence length; PAE interaction = mean of the two directional inter-chain PAE means |

PyTorch was used remotely; no local Windows torch installation was required. The original Windows environment lacked PyRosetta, and Docker Desktop was unavailable. A user-owned WSL environment was used instead of changing system packages.

## 4. Infrastructure failures and reported resolution

| Failure | Resolution and remaining limitation |
|---|---|
| Initial Rosetta container `ModuleNotFoundError: modal_ipsae` | Added the shared local Python source module; subsequent pilot completed |
| Quarterly Rosetta rejected string constructor and `set_interface('A_B')` | Used the supported `InterfaceAnalyzerMover(1)` two-chain interface-jump form and recorded it explicitly |
| Modal `ConflictError: workspace ... is disabled` | User increased the initial **$5** workspace budget; the resumed workflow completed all 60. No attempt was made to bypass the restriction |
| WSL `ensurepip` unavailable | Used an existing `uv` installation to create a fresh user-owned environment; no sudo or system modification |
| Docker API unavailable | Used Ubuntu/WSL for local Rosetta rather than relying on Docker Desktop |
| MCP batch-download returned HTTP 401 | Used the documented REST result endpoint with credentials and signed URLs confined to the process; all required inputs were recovered |
| ESM2 container `ModuleNotFoundError: modal_additional_qc` | Added both shared source modules and reran |
| Local deserialization required unavailable `torch` | Converted `TorchVersion` metadata to a plain string; subsequent result deserialized successfully |
| Aggregate CSV `dict contains fields not in fieldnames` | Filtered output rows to declared schemas; no scoring data changed |
| Transient MSA read timeout | The existing retry behavior completed; no alternative scoring or threshold change was introduced |
| Source chain mismatch during scRMSD validation | Explicitly mapped source RFdiffusion binder chain A and target chain B to Boltz target chain A and binder chain B; all 60 additional mappings validated |

A final Modal worker-heartbeat warning appeared after computation had completed; the app itself reported `App completed`. It was not treated as an execution failure.

## 5. Repository and artifact state

### Git state at closeout

- Branch/HEAD: `team-sync` at **2fa06ad06307ca7361e03d068ef1025764d7739e**.
- No commit, stage, or push was performed in this session.
- `git diff --check` passed.
- Two tracked files were already modified at the beginning of this work: `AGENTS.md` (+7 lines) and `README.md` (+109/−1 lines). They are not claimed as new work from this session.
- Git reports **1,559 untracked files**, including generated result trees and this three-file closeout set. **Do not stage all files indiscriminately.**

### Source code created or edited in this session

- `modal_additional_qc.py`
- `modal_benchmark_t50.py`
- `modal_esm2_pll.py`
- `export_local_collation.py`
- `export_benchmark_composite.py`

`external/competition_metrics/` was cloned as a reference dependency. These source files are currently uncommitted; therefore an immutable commit-to-artifact provenance link does not yet exist.

### Generated outputs from this session

Principal generated trees/files include:

- `results/additional_rfd_source/` and `results/original_a5_source/`
- `results/additional_rfd_boltz2_qc/`
- `results/benchmark_t50_boltz2/`
- `results/esm2_pll/`
- `results/LOCAL_*`
- `results/BENCHMARK_COMPOSITE_*`
- Operational handover/review documents under `docs/`

New `shape.json` and `scrmsd.json` files were added inside existing original-cohort result directories without changing their existing `ipsae_summary.json` files.

### Pre-existing or teammate-owned contributions

Do not attribute these to this session: `modal_ipsae.py`, `fallback_extract.py`, `submission_top50.csv`, `submission_audit.json`, payload JSON files, base `results/a5_ipsae_boltz2/` outputs, HTNV/Dario/Yige source tables, earlier structural analyses, and FalsifyLab documents. `FINAL_SUBMISSION_TEAM_FORGEFOLD.csv` was created only as a format-validated copy of the existing `submission_top50.csv`.

Temporary/cache material such as `__pycache__`, `.ruff_cache`, and the failed `source_inputs.zip` download was not deleted or staged. Existing execution logs, reports, and scientific artifacts were not overwritten.

## 6. Verification and evidence integrity

### Directly supported by execution records

- Modal app IDs, created/stopped timestamps, states, and final zero-task status.
- Report states of **60/60**, **50/50**, **130/130**, and **130/130** completion.
- Existing provider-reported Tamarind statuses and original operational timestamps.
- Artifact SHA-256 hashes in `results/closeout_artifact_manifest_2026-11-29.csv`.
- `python -m ruff check --no-cache` on all five session-created Python files: **All checks passed**.
- Earlier `py_compile` checks, 30 source-backbone self-alignments with maximum self-RMSD 0.0, and exporter checks for formulas, ranks, required fields, and cohort counts.

### Agent-reported derived records

- Unique prediction/shape/scRMSD counts and workflow classifications.
- Failure-resolution narrative and source/output/temporary-file categorization.
- Identity/hash/provenance checks and source-chain mappings.
- Computed pass/fail tables and the composite T50. These are derived from preserved artifacts but are not independent scientific review.

### Remaining unverified or unresolved

- Exact GPU-hours, billed cost, achieved utilization, and provider-verified concurrency.
- Independent third-party reproduction and an immutable source-commit-to-artifact linkage.
- Official acceptance of the new Boltz-2 protocol as equivalent to Adaptyv's production scoring protocol.
- Comparator scRMSD and other full-sequential-QC inputs, including all required physics/stability fields.
- Teammate pipeline/source provenance where repositories and job-level mappings remain unavailable.
- Experimental binding, expression, specificity, assay suitability, or any wet-lab outcome.

**Missing measurements are not passes or failures.** Conversely, observed computational failures—such as negative normalized ESM2 PLL values—must not be relabeled as missing. All metrics in this session are computational predictions or geometry/sequence-derived descriptors, not experimental measurements.

## 7. Team handover

### What was completed

- Resumable prediction, ipSAE, pTM, scRMSD, Rosetta shape, normalized PLL, and official-standard-composite pipelines.
- Source recovery, chain-aware identity checks, artifact hashes, and completion reports for all 60 additional, 50 comparator, and 130 PLL records.
- A uniform 130-candidate standard-composite table and a 50-row composite table, with 29 local candidates included.
- Operational records for the earlier archive/retrieval problems, Modal budget interruption, and recovery.

### What can legitimately be claimed about the engineering

- The workflows are resumable and preserve per-design outputs before later stages.
- All requested computational outputs were produced and validated for schema, arithmetic, identity, and aggregate consistency.
- The execution record distinguishes failed attempts, interruptions, resolutions, and terminal states.
- Static checks passed for all five session-created source files; source-backbone self-alignment checks passed.
- No scientific-success claim is needed to substantiate these software-engineering statements.

### What remains unresolved

- Full sequential-QC eligibility, including comparator scRMSD and additional physics/stability measurements.
- Official protocol equivalence and acceptance of the new Boltz-2 scoring outputs by Adaptyv's scientific specialists.
- Experimental binding, expression, specificity, and suitability of any candidate.
- Immutable source-commit provenance and independent reproduction.
- Whether the composite T50 should be used for any experimental submission. The standard-composite result alone does not answer that question.

### Specialist assessment requested

| Person | Assessment required |
|---|---|
| **Freya** | Evaluate biological significance of the expanded sequence-liability flags, conservation/PepMimic context, and any team-level interpretation of those observations. Do not treat motif flags as measured failures |
| **Dario** | Confirm HTNV/native pipeline provenance, the existing Top50's metric definitions and source structures, and whether its native `composite_score` has a defensible mapping to the official standard composite |
| **Yige** | Confirm RFdiffusion/shared-scoring lineage, source-RMSD semantics, and whether the new Boltz-2 prediction settings are appropriate for the intended comparison |
| **Tudor** | Adjudicate the official metric protocol, composite-T50 eligibility, target/epitope/assay interpretation, and whether any candidate pool is scientifically eligible for experimental submission |

No further computation, alternative candidate-selection method, additional ranking, or experimental submission preparation is authorized by this closeout. FalsifyLab was not reopened.
