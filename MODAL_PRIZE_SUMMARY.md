# Modal Prize Summary

## Scientific question

**Can we filter generative hallucinations from protein design candidates before expensive wet-lab validation?**

## Scale and timing

Evaluated **55 raw structural trajectories via parallel Modal containers (110s)** and independently audited a separate **100-design CSV cohort using Adaptyv's official QC thresholds**. These are distinct evidence streams; the 100 CSV designs were not processed as structures on Modal.

`results/site1_trajectories_eval/modal_eval_summary.json` records 55 inputs processed, 55 successful geometry evaluations, zero geometry errors, and **110.15304612 seconds** in `telemetry.pipeline_wall_seconds` (approximately 110 seconds). Foldseek returned 51 `OK` results and four `NO_HITS` results.

## Separate local CSV audit

`external/audit_results.json` verifies 100 unique designs. For the primary `ipSAE_min` column, 60 designs were evaluable and all 60 failed the `> 0.61` criterion; 40 designs were missing that metric. This is not a claim that all 100 failed the primary column. The audit pins the Adaptyv source revision and distinguishes official threshold profiles from its explicit derived-pass policy.

## Honesty

Foldseek similarity, interface geometry, ipSAE, and related QC metrics are **computational predictions and structural/model-confidence descriptors, not physical affinities**. Missing values were not inferred or converted into failures. Pipeline execution and populated artifacts do not establish experimental binding, scientific success, or wet-lab performance.
