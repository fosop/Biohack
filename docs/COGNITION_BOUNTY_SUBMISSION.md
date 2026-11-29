# Cognition Bounty Submission: Evidence-Bounded Engineering Contribution

**Project:** ForgeFold Labs — Hantaan virus Gc binder-design workstream

**Evaluation frame:** Autonomy, Correctness, Error Recovery, Engineering Quality, Human Oversight, Efficiency, and Traceability

**Revision basis:** Thread 9 independent engineering contribution audit

**Scope:** Sponsor documentation, attribution, and general software-engineering evidence

This revision does not introduce a new run, benchmark, provider query, independent reproduction, or scientific validation. It corrects the earlier submission's claims to match the available evidence. See the [material-corrections changelog](COGNITION_BOUNTY_SUBMISSION_CHANGELOG.md).

## Executive position

The submission now supports a narrower claim: the repository contains inspectable engineering source code and preserved computational output artifacts, and a human-directed secondary AI review corrected unsupported claims about those artifacts. It does **not** establish from-scratch authorship, autonomous end-to-end execution, independent reproduction, measured speedup, or scientific validation.

**Corrected scale:** preserved artifacts document **55 structural inputs** in the SITE-1 evaluation and a separate **100-row tabular QC audit** of teammate-provided data. The 100 tabular rows were not processed as structures on Modal. No claim that 155 structural complexes were processed on Modal is made.

## Evidence standard

The labels below are used throughout this document. They are not interchangeable.

| Evidence category | What is available here | What it does not establish |
|---|---|---|
| **Agent self-reports** | Team/agent accounts attribute drafting and recovery work to Devin. Thread 9's findings are also preserved here as reported audit outcomes; its session transcript is unavailable. | Self-reports do not independently prove authorship, autonomy, execution, or verification. |
| **Source-code evidence** | `modal_eval.py`, `modal_diversity.py`, `modal_orchestrator.py`, and `external/audit_qc.py` can be inspected directly. | Source shows implemented behavior and design intent, not who wrote it, whether a particular run occurred, or whether tests passed. |
| **Artifact-corroborated execution** | Preserved JSON/CSV outputs document 55 structural inputs, associated geometry/Foldseek results, diversity outputs, and a separate 100-row QC result. | Local artifacts do not independently confirm the actor, provider-side execution, exact source revision, or reproducibility. |
| **Provider-corroborated execution** | No exported Modal app/function/task logs or provider usage records are linked for the 55-input evaluation. `results/provenance.jsonl` locally records Tamarind MCP **validation responses**, not proof of Modal execution. BindCraft output summaries are preserved artifacts, not a fresh provider audit. | No provider confirmation is claimed for the Modal structural run, the tabular audit, or Devin's session activity. |
| **Independent reproduction** | No clean-checkout rebuild and rerun by a separate investigator is linked. Thread 9 was an independent contribution review, not a reproduction. A separate QC recalculation is reported in `external/README_INTEGRATION.md`, but its raw transcript is unavailable. | Neither secondary review nor a reported recalculation is presented as independent reproduction. |
| **Scientific validation** | Computational descriptors and QC comparisons are available. | No experimental binding, affinity, specificity, expression, epitope engagement, wet-lab success, or validated design is established. |

## Evaluation summary

| Dimension | Evidence-bounded conclusion |
|---|---|
| **Autonomy** | End-to-end autonomous execution is **not established**. Devin attribution is self-reported; source and outputs are inspectable, but complete session records and provider-side execution evidence are unavailable. |
| **Correctness** | Source and preserved artifacts support bounded computational claims for **55 structural inputs** and **100 tabular rows**. These claims are not independent reproduction or scientific validation. |
| **Error Recovery** | Preserved outputs document zero accepted BindCraft designs and a 55-model diagnostic failure analysis with explicit non-acceptance labels. The exact human/AI recovery sequence is not independently reconstructed. |
| **Engineering Quality** | Source contains pinned dependencies, cache validation, failure-state handling, deterministic merging, and test code. Test transcripts and independent reruns are unavailable, so reproducibility remains a design goal rather than a demonstrated result. |
| **Human Oversight** | Thread 9's criticism originated from **another AI assistant under human direction**. Humans directed the review and correction process; this was neither human-only criticism nor independent reproduction by the AI reviewer. |
| **Efficiency** | Preserved artifacts contain latency fields. No appropriate comparative baseline was benchmarked, so no measured speedup or cost-efficiency claim is made. |
| **Traceability** | Source, input hashes, configurations, and output artifacts are linked. Missing Devin sessions, usage telemetry, provider logs, immutable source revisions, and raw test transcripts are explicitly inventoried in §7. |

## 1. Autonomy and attribution

### Self-reported contribution

The team's process account attributes the initial drafting of the Modal pipelines and recovery work to Devin. The current evidence does not independently prove from-scratch authorship or autonomous execution: the reviewed files are uncommitted/untracked, and complete Devin session records are unavailable. Accordingly, “Devin built” is retained only as an attribution in the team's account, not as a Git- or telemetry-verified fact.

### Source-code evidence

The current source implements the following inspectable capabilities:

- [`modal_eval.py`](../modal_eval.py): recursive PDB ingestion, binder/target preparation, configurable patch-geometry evaluation, exact C-terminal-tag handling, pinned Foldseek database configuration, persistent-cache logic, mapped evaluation, deterministic result merging, and per-design error fields.
- [`modal_diversity.py`](../modal_diversity.py): binder-only extraction, sequence alignment/clustering, Foldseek structural clustering/search, diversity selection, short-chain handling, and synthetic test code.
- [`modal_orchestrator.py`](../modal_orchestrator.py): an attach-only path for existing jobs, validation/submission code paths with explicit guardrails, accepted-design checks, downstream artifact checks, and separate software/scientific status fields.

These are source-code facts. They do not prove that every path ran, that the current working-tree revision produced every preserved artifact, or that an agent completed the work without human intervention.

## 2. Correctness and numerical scope

### Structural computation: 55 inputs

The preserved [`modal_eval_summary.json`](../results/site1_trajectories_eval/modal_eval_summary.json) reports `synthetic_data=false`, **55 input PDBs**, 55 geometry-OK results, 51 Foldseek `OK` results, four `NO_HITS` results, and zero recorded Foldseek execution errors. This is artifact-corroborated structural computation, not provider-confirmed execution or independent reproduction.

The preserved failure outputs separate **30 `Trajectory/Clashing`** and **25 `Trajectory/LowConfidence`** models and set `bindcraft_accepted_design=false` for all 55. They are rejected/unfinished diagnostic inputs, not accepted or experimentally validated designs. Foldseek `NO_HITS` is not treated as proof of novelty or disorder.

### Tabular auditing: a separate 100-row dataset

[`external/audit_qc.py`](../external/audit_qc.py) and [`external/audit_results.json`](../external/audit_results.json) document a **local tabular audit of 100 teammate-provided designs from Dario**. This dataset is distinct from the 55 structural inputs; it was not run through the Modal structural pipeline, and Dario's generating repository/pipeline was not reproduced.

The audit artifact records the input SHA-256, an Adaptyv source commit, resolved columns, thresholds, and the following bounded checks:

- Exact `ipSAE_min`: **0 pass, 60 fail, 40 missing**. The 40 missing exact-field values are not counted as exact-column failures.
- Two rows report `pass_filters=True` with `gate_ipSAE_std=False`; `design_spec_28` has exact `ipSAE_min=0.0` despite `pass_filters=True`.
- Dario's free text annotates 44 designs with `UnpairedCys`, while the audit's sequence rescan reports zero odd-cysteine-count failures. This falsifies an odd-count interpretation of those annotations; it does not determine physical disulfide bonding from sequence alone.
- The standard/requested profiles report 0 confirmed passes, 71 observed failures, and 29 not evaluable because required numeric fields are missing.

These are computational checks against teammate-provided CSV data, not independent verification of Dario's pipeline and not scientific validation of the designs.

## 3. Error Recovery

### Artifact-supported recovery sequence

The following sequence is supported by preserved outputs:

1. Per-child BindCraft run summaries report `status="no_design_accepted"` and `stopped_at_runtime_cap=true`; the aggregate failure summary reports zero accepted rows and all ten children stopped at the cap.
2. [`download_manifest.json`](../results/site1_trajectories/download_manifest.json) lists retrieved files with paths, sizes, and SHA-256 hashes.
3. [`site1_trajectory_failure_modes.csv`](../results/site1_trajectory_failure_modes.csv) preserves 55 per-model records with non-acceptance labels, source categories, and diagnostic descriptors.
4. The evaluation and diversity summaries document outputs for those 55 inputs. Missing seed metrics trigger a labelled `design_id` fallback, not an acceptance or submission recommendation.
5. [`site1_trajectory_failure_summary.json`](../results/site1_trajectory_failure_summary.json) records `software_success=true` alongside `scientific_success="UNVERIFIED_MANUAL_REVIEW_REQUIRED"`. These are pipeline status labels, not independent scientific findings.

The artifacts therefore support the existence of a failure-aware diagnostic work product that avoids counting raw PDBs as accepted designs. They do not independently prove that Devin autonomously diagnosed the failure, performed every recovery step, or chose the exact recovery sequence without human involvement.

## 4. Engineering Quality and reproducibility

### What the source demonstrates

- Python/dependency and Foldseek release pins are present in the Modal images.
- `modal_eval.py` defines versioned persistent database paths, essential-file validation, and a `READY.json` completion sentinel.
- Evaluation and diversity source use mapped execution and per-record error handling; `max_containers=16` is a configured limit, not evidence of actual achieved concurrency.
- Aggregation uses stable design IDs and duplicate/one-to-one checks rather than relying only on row order.
- Atomic-output and serialization/reparse checks are implemented in the relevant paths.
- `modal_diversity.py` contains a five-input synthetic integration test that invokes real Foldseek when run.

These choices support inspection and are intended to reduce avoidable failures. They do not, by themselves, demonstrate reproducibility, correctness on every input, or successful test completion.

### Available test-related evidence

A two-input synthetic evaluation summary is preserved in [`results/modal_eval_synthetic/`](../results/modal_eval_synthetic/), alongside the 55-input non-synthetic outputs and diversity/QC artifacts. [`external/README_INTEGRATION.md`](../external/README_INTEGRATION.md) reports static checks, synthetic QC tests, and a separate standard-library recalculation.

Those summaries and narrative reports are not raw test transcripts. The unavailable stdout/stderr, exit-code, provider-log, and independent-rerun records are listed in §7; no claim of independently reproduced tests is made.

## 5. Human Oversight and Epistemic Correction

### Thread 9: human-directed secondary AI contribution audit

Thread 9 was an **independent engineering contribution review performed by another AI assistant under human direction**. It reviewed Devin-attributed artifacts and the submission's claims. Humans directed the audit and the decision to correct the submission; the technical criticism did not originate solely from a human, and the AI review was not an independent reproduction.

| Audit finding | Material correction now applied |
|---|---|
| **Scale overclaim: 155 vs. 55** | The 155-structural-complex claim is withdrawn. The submission distinguishes **55 structural inputs** from a separate **100-row tabular audit**; the two are not summed into a Modal structural scale. |
| **“Absence of evidence” error** | Devin's earlier inference treated missing teammate repositories/artifacts as evidence that teammate pipelines had failed or did not exist. Missing URLs are now described only as integration blockers. The criticism is attributed accurately to another AI assistant acting under human direction, not to human-only review. |
| **Authorship and autonomy** | From-scratch authorship and autonomous end-to-end execution are not treated as established. Uncommitted files and absent session records prevent independent attribution and reconstruction. |
| **Independent verification and reproducibility** | Secondary AI review, source inspection, output artifacts, and a reported recalculation are no longer described as independent reproduction or scientific validation. |
| **Efficiency** | Artifact-recorded timings are reported only as latencies. No measured speedup is claimed without an appropriate baseline. |

### Why the correction loop matters

The sponsor-relevant process is **build → secondary review → correction → bounded claim**. Devin-attributed work was challenged by another AI under human direction, and unsupported claims were changed rather than defended. This is a concrete instance of the proposed ForgeFold **Falsification Engine** applied to the submission itself.

It is not evidence that multi-agent review is statistically independent, generally reliable, or a substitute for provider records, independent reproduction, or scientific validation. Its demonstrated value here is limited to identifying and correcting specific documentation and attribution failures.

## 6. Efficiency

The preserved artifacts contain the following timing fields:

| Workstream | Artifact-recorded latency | Evidence boundary |
|---|---:|---|
| 55-input structural evaluation | `pipeline_wall_seconds=110.15304612`; `design_map_wall_seconds=105.69715832` | Reported remote-run latency in the preserved summary; not independently re-measured for this revision. |
| Foldseek database handling for that evaluation | `database_prepare_wall_seconds=0.555994269`, with `cache_hit=true` | Cache-hit handling latency only; not a fresh-install comparison. |
| Diversity analysis of the same 55 inputs | `wall_clock_seconds=22.69798` | Preserved end-to-end artifact latency, not a comparative benchmark. |
| 100-row tabular QC audit | `wall_seconds=0.027739` | Local tabular-audit latency; unrelated to structural Modal throughput. |

No serial, uncached, alternative-implementation, or other appropriate comparison was benchmarked for these claims. Therefore these figures establish only **artifact-recorded latency**, not measured speedup. They also do not establish actual container utilization, cost efficiency, or provider-side resource consumption; Modal/Devin usage and billing telemetry are unavailable.

## 7. Traceability and unavailable records

### Available reviewer evidence

| Evidence | Linked artifact | Classification |
|---|---|---|
| Evaluation/diversity/orchestration implementation | [`modal_eval.py`](../modal_eval.py), [`modal_diversity.py`](../modal_diversity.py), [`modal_orchestrator.py`](../modal_orchestrator.py) | Source-code evidence; untracked attribution |
| 55-input structural outputs | [`modal_eval_summary.json`](../results/site1_trajectories_eval/modal_eval_summary.json) | Artifact-corroborated execution; no linked Modal provider log |
| Raw-file inventory and hashes | [`download_manifest.json`](../results/site1_trajectories/download_manifest.json) | Artifact provenance |
| Failure labels and aggregate scope | [`site1_trajectory_failure_modes.csv`](../results/site1_trajectory_failure_modes.csv), [`site1_trajectory_failure_summary.json`](../results/site1_trajectory_failure_summary.json) | Diagnostic output artifacts |
| Diversity outputs | [`diversity_summary.json`](../results/site1_trajectories_diversity/diversity_summary.json) | Diagnostic output artifact |
| Teammate-provided tabular audit | [`external/audit_qc.py`](../external/audit_qc.py), [`external/audit_results.json`](../external/audit_results.json) | Source plus local tabular output; not pipeline reproduction |
| Tamarind validation responses | [`results/provenance.jsonl`](../results/provenance.jsonl) | Locally preserved provider-response records for validation only |
| Thread 9 corrections | [§5](#5-human-oversight-and-epistemic-correction) | Reported independent contribution review; transcript unavailable |

### Records that remain unavailable

| Missing record class | Specific unavailable evidence |
|---|---|
| **Devin session records** | Complete session exports for implementation, execution/recovery, QC auditing, submission drafting, and revisions; session IDs, prompts, model/routing details, tool-call history, ordered file edits, and human approval events. |
| **Thread 9 session record** | Full reviewer prompt/model details, session ID, tool calls, and raw audit transcript. Only the reported findings and this corrected document are available here. |
| **Devin usage telemetry** | Token/model usage, ACU or billing records, session-level runtime, and platform cost/usage exports. |
| **Modal/provider execution telemetry** | Modal app/function/task identifiers, exported invocation and container logs, actual concurrency, billing/usage exports, and provider confirmation linking the preserved 55-input summary to a specific immutable source checkout. No fresh Tamarind job-status export is linked either; the preserved BindCraft summaries remain output artifacts. |
| **Immutable implementation provenance** | A committed source revision tying each artifact to the exact code that generated it. Untracked working-tree files and subsequent edits cannot supply that link. |
| **Raw test transcripts** | Stdout/stderr and exit-code logs for Ruff/`py_compile`; the two-input `modal_eval.py` synthetic run; the five-input `modal_diversity.py` real-Foldseek Docker/Modal self-test; the five-design QC boundary tests and reported separate recalculation; and orchestrator static/help checks. Existing JSON summaries and narrative reports are not substitutes for these transcripts. |
| **Independent reproduction records** | A separate investigator's clean-checkout build, environment record, execution logs, and regenerated outputs. None is linked for either the 55-input structural evaluation or the 100-row tabular audit. |

## Scientific boundary

The run artifacts report **zero accepted BindCraft designs**. The 55 structural models are diagnostic rejected/unfinished trajectories, not rescued candidates. The 100-row dataset is teammate-provided tabular evidence, not 100 additional structural computations. QC metrics, interface geometry, model-confidence scores, and Foldseek results are computational descriptors, not experimental affinity or scientific validation.

## Concise reviewer evidence path

1. Read the [evidence standard](#evidence-standard) and [unavailable-records inventory](#records-that-remain-unavailable) before interpreting autonomy, verification, or reproducibility claims.
2. Open [`modal_eval_summary.json`](../results/site1_trajectories_eval/modal_eval_summary.json) to check the **55 structural inputs**, outcome counts, configuration, and artifact-recorded latencies.
3. Open [`site1_trajectory_failure_summary.json`](../results/site1_trajectory_failure_summary.json) to check zero accepted rows, the 30 Clashing + 25 LowConfidence split, and unresolved scientific status.
4. Open [`external/audit_results.json`](../external/audit_results.json) to inspect the separate **100-row tabular audit** and its hash, thresholds, counts, and caveats.
5. Inspect [`modal_eval.py`](../modal_eval.py), [`modal_diversity.py`](../modal_diversity.py), and [`external/audit_qc.py`](../external/audit_qc.py) as source-code evidence only.
6. Read [§5](#5-human-oversight-and-epistemic-correction) for the human-directed Thread 9 corrections and the [changelog](COGNITION_BOUNTY_SUBMISSION_CHANGELOG.md) for the complete material revision list.
