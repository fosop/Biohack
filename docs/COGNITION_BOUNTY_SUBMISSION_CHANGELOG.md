# Cognition Bounty Submission — Material Corrections Changelog

**Basis:** Thread 9 independent engineering contribution audit

**Scope:** Documentation-only correction of `COGNITION_BOUNTY_SUBMISSION.md`

No new pipeline execution, benchmark, provider query, independent reproduction, or scientific validation was performed for this revision.

| Area | Material correction |
|---|---|
| Evidence classification | Added explicit distinctions among **agent self-reports, source-code evidence, artifact-corroborated execution, provider-corroborated execution, independent reproduction, and scientific validation**. Claims now use the appropriate evidence tier. |
| Structural scale | Withdrew the unsupported **155-structural-complex** Modal claim. The preserved structural evaluation documents **55 inputs**. |
| Tabular scale | Separated the **100-row QC audit of teammate-provided data** from the 55 structural inputs. The 100 CSV rows were not processed as structures on Modal and are not added to the structural count. |
| Authorship | Removed treatment of “Devin built from scratch” as independently established fact. Devin attribution is now labelled as a team/agent self-report limited by uncommitted/untracked files and missing session records. |
| Autonomous execution | Removed claims of demonstrated autonomous end-to-end implementation and recovery. Source and output artifacts remain inspectable, but the exact human/AI action sequence is not independently reconstructed. |
| Provider corroboration | Removed any implication that local output summaries are exported Modal provider confirmation. Scoped `results/provenance.jsonl` to locally preserved Tamarind validation responses; it does not prove Modal execution or Devin session activity. |
| Independent verification | Stopped describing secondary AI review, source inspection, output artifacts, or the reported QC recalculation as independent verification/reproduction. Thread 9 is an independent contribution review, not a clean rerun. |
| Reproducibility and tests | Recast reproducibility as a design goal supported by source pins and checks, not a demonstrated independent result. Distinguished test code, output summaries, and narrative test reports from raw test transcripts and independent reruns. |
| Human oversight | Corrected the origin of criticism: Thread 9 was **another AI assistant acting under human direction**, not human-only criticism. Human direction and correction decisions are distinguished from AI-generated review. |
| Epistemic correction | Retained the “absence of evidence” correction but changed its attribution. Missing teammate repositories/URLs are integration blockers, not evidence that teammate pipelines failed or did not exist. |
| Efficiency | Reframed all timings as **artifact-recorded latencies**. Removed comparative-speedup implications because no appropriate baseline was benchmarked; added that actual concurrency, cost efficiency, and provider resource consumption are unestablished. |
| Unavailable telemetry | Added a specific inventory of missing Devin session exports, session IDs/prompts/tool/edit/approval history, Devin token/ACU/billing telemetry, Thread 9's raw session, and Modal app/function/task logs, concurrency, and usage exports. |
| Test and reproduction gaps | Identified missing raw stdout/stderr and exit codes for static checks, synthetic Modal evaluations, real-Foldseek diversity tests, QC tests/recalculation, and orchestrator checks. Added the absence of immutable source-to-run provenance and clean-checkout independent reproduction records. |
| Teammate terminology | Replaced competitor framing with **teammate-provided data from Dario**. The tabular audit does not reproduce Dario's pipeline. |
| Falsification-engine claim | Bounded the ForgeFold Falsification Engine narrative to the observed build → secondary review → correction loop. It is not presented as proof of statistical independence, general reliability, reproduction, or scientific validation. |
| Scientific boundary | Reaffirmed zero accepted BindCraft designs, diagnostic-only status for the 55 trajectories, and no experimental binding/affinity/specificity/expression/epitope or wet-lab validation. |
| Reviewer path | Retained a concise evidence path while adding the evidence standard, unavailable-records inventory, and this changelog as required reading for interpreting the claims. |
