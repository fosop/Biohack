# Biohack computational orchestration

`modal_orchestrator.py` is a **computationally automated** Tamarind → Modal evaluation → Modal diversity workflow. It coordinates execution and artifact integrity checks; it does not validate the scientific methodology or its conclusions.

## Completion and scientific boundaries

*If upstream jobs complete and infrastructure remains available, the pipeline will attempt to extract and evaluate artifacts. Completion is contingent and unverified until manual inspection.*

No completion time is guaranteed. API limits, upstream job failures, result-preparation delays, Modal availability, and downstream infrastructure can prevent or interrupt execution.

The pipeline does not improve the truth of the methodology; it only scales its execution. Repeating an incorrect scientific assumption at greater scale does not make it correct. A submitted job, a completed container, a downloaded PDB, or a generated CSV is not evidence of binding, specificity, expression, epitope engagement, or experimental success.

## Status semantics

The logs and `results/orchestrator_summary.json` deliberately separate execution from scientific interpretation:

| State | Meaning |
| --- | --- |
| `SOFTWARE_SUCCESS: true` | The computational stages ran and the expected artifacts passed syntax and row-count checks. This is not a scientific result. |
| `SOFTWARE_SUCCESS: false` | Submission, polling, retrieval, extraction, downstream execution, artifact validation, or summary persistence failed or was deliberately refused. |
| `SCIENTIFIC_SUCCESS: UNVERIFIED` | Candidate artifacts may be populated, but manual scientific inspection is still required. In JSON this is `scientific_success: null`. |
| `SCIENTIFIC_SUCCESS: false` | The downloaded manifests contain zero accepted design rows, or downstream processing leaves zero parse-valid candidate inputs. This is not evidence for or against the underlying scientific hypothesis. |

The orchestrator does not set `scientific_success: true`. Software cannot establish scientific validity merely by producing populated artifacts.

### Accepted designs versus files

Accepted-design counts come from data rows in each extracted `final_design_stats.csv`. These are BindCraft manifest records, not experimentally validated designs. The orchestrator refuses to infer an accepted-design count from the presence of PDBs or other CSVs.

A header-only CSV, an empty diversity selection, a valid JSON summary, or a directory of model files must not be presented as a successful design campaign. If zero accepted designs are found, the exact warning is:

```text
WARNING: Execution succeeded but yielded zero valid scientific inputs. This is not evidence of failure or success.
```

Zero accepted manifest rows stop the workflow before downstream execution. If the computational stages run but zero parse-valid candidates remain, `SOFTWARE_SUCCESS` and `SCIENTIFIC_SUCCESS` are reported separately and the orchestrator exits with an exception. Any resulting files are diagnostic artifacts only.

## Loud failure behavior

The orchestrator raises an exception rather than converting unresolved execution into a positive result when it encounters:

- Repeated Tamarind polling errors or API/request timeouts.
- Failed, stopped, deleted, cancelled, or otherwise unsuccessful parent/child jobs.
- Result-preparation timeouts, failed archive downloads, or invalid ZIP contents.
- Empty extraction directories or a nonzero accepted-design manifest with no PDB inputs.
- Missing `final_design_stats.csv` manifests, making the accepted-design count unresolved.
- Zero accepted design rows or zero downstream parse-valid scientific inputs.
- Missing, empty, malformed, or row-count-inconsistent downstream artifacts.
- Failure to persist the final diagnostic summary.

Failure summaries are diagnostic records, not positive result summaries. They retain explicit software/scientific states and suppress claims of a successful artifact set when execution did not complete.

## Run manually

Set `TAMARIND_API_KEY` in the environment; never place it in source or documentation.

The default command validates and submits `payloads/bindcraft_hantaan_gc_a5_scout.json`. Its `numDesigns: 10` setting creates ten child jobs:

```bash
modal run --detach modal_orchestrator.py
```

To attach to an existing parent batch without submitting a job:

```bash
modal run --detach modal_orchestrator.py --job-name hantaan-gc-a5-scout
```

Detachment keeps the computational workflow independent of the local client. It says nothing about upstream completion, artifact validity, or scientific validity.

The downstream stages are invoked directly inside the same Modal App, using the same functions as:

```bash
modal run modal_eval.py --input-dir results/site1
modal run modal_diversity.py --input-dir results/site1 --output-dir results/site1/diversity
```

Direct function invocation avoids nested Modal CLI authentication and does not change the scientific assumptions of either pipeline.

## Artifacts and manual inspection

Artifacts persist in the `forgefold-overnight-results` Modal Volume. Retrieve them for inspection, not as proof of success:

```bash
modal volume get forgefold-overnight-results /results results
```

Important paths include:

```text
results/orchestrator_summary.json
results/site1_eval/modal_eval_merged.csv
results/site1_eval/modal_eval_summary.json
results/site1/diversity/diversity_assignments.csv
results/site1/diversity/diversity_summary.json
```

Before making any scientific claim, manually inspect the accepted-design manifests and candidate models; reconcile PDB and CSV identities; review target/binder chain assignments and per-design errors; and evaluate the methodological assumptions. Model-confidence scores, geometric descriptors, clustering, and selection counts are not experimental validation.

## Static verification

```bash
python -m ruff check modal_orchestrator.py
python -m py_compile modal_orchestrator.py
modal run modal_orchestrator.py --help
```

These checks test software structure only. They do not falsify or validate a scientific hypothesis.
