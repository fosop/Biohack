# Top-50 submission provenance discrepancy

**Status:** candidate processing stopped for human scientific review. No ranking script, candidate submission, replacement scores, or jobs were generated.

## Located sources

| Source | Relevant contents | Exact `ipSAE_min` availability |
|---|---|---|
| `C:\Users\Don\biohack\Biohack\all_designs_metrics.csv` | 100 designs with `design_ipsae_min`, `design_to_target_ipsae`, `ipSAE_AB`, `ipSAE_BA`, `ipSAE_AB_min`, and `ipSAE_AB_max` columns | **Absent** |
| `C:\Users\Don\biohack\Biohack\HTNV_TOP100_protein_qc.csv` | A separate 100-design cohort; 60 `GPU_benchmarked` and 40 `CPU_only` rows | **60 numeric, 40 blank** |
| `results/site1_trajectories/` and `results/site3_trajectories/` BindCraft CSVs | BindCraft trajectory/MPNN/final-design tables, including `i_pAE` and `i_pTM` | **Absent** |
| `external/audit_results.json` and `external/README_INTEGRATION.md` | Prior tabular audit of `HTNV_TOP100_protein_qc.csv`, with input hash and pinned Adaptyv reference commit | Audit scope is HTNV Top100 only |

The HTNV audit records SHA-256 `7dbb4a9ebe1aa69377db1d5eb2cb5b46f239ee47f9b4ff984fa282584abc8409` for its input. It does not establish provenance for `all_designs_metrics.csv` or the BindCraft outputs.

## Dataset incompatibility

`all_designs_metrics.csv` and `HTNV_TOP100_protein_qc.csv` are not interchangeable versions of one design table. Checked rows with the same `design_spec_*` identifier have different sequences, and HTNV identifiers are only unique in combination with `job`. `all_designs_metrics.csv` lacks that job context. Joining on `id`, `file_name`, row position, or `final_rank` would therefore risk attaching a score to an unrelated design. No such join was made.

## Documented metric boundaries

- The pinned audit defines the required `ipSAE_min` as the minimum of the two asymmetric ipSAE directions and applies the strict threshold `ipSAE_min > 0.61`. A generic ipSAE column is not automatically equivalent.
- The prior audit's `design_ipsae_min` fallback is explicitly a **mixed-evidence sensitivity analysis**, not an exact-`ipSAE_min` result.
- No located documentation establishes `design_ipsae_min`, `design_to_target_ipsae`, `ipSAE_AB_min`, BindCraft `i_pAE`, or `i_pTM` as substitutes for the required exact `ipSAE_min` in this submission pool.
- The prior audit also documents that `pass_filters` is not a canonical Adaptyv aggregate and is inconsistent with the exact ipSAE gate. It cannot repair missing metric provenance.

## Unavailable measurements versus observed negatives

- **Observed negative:** in HTNV Top100, 60 numeric exact-`ipSAE_min` measurements were evaluated; 0 passed and 60 failed `> 0.61`, with maximum 0.382947.
- **Unavailable:** the exact field is blank for the other 40 HTNV rows. These are not observed exact-field failures.
- **Unavailable:** no exact `ipSAE_min` measurements are present in the located `all_designs_metrics.csv` or BindCraft tables. Their pass/fail status under that exact metric is therefore unknown, not negative.

The earlier audit's exact **0/60** result remains valid for its named HTNV input. Contradicted are any extrapolations that (1) its **0/100** mixed-metric sensitivity result means 100 observed exact failures, (2) its scores can be transferred to `all_designs_metrics.csv` by ID or rank, or (3) “none pass” can be asserted for candidates whose exact measurements are unavailable.

## Review required before resuming

The scientific team must identify the authoritative candidate pool and supply design-specific exact `ipSAE_min` provenance, using an unambiguous identity such as job plus design ID and sequence hash. Until then, a strict ipSAE-ranked combined Top 50 and the proposed blanket diagnostic statement are not supported by the located data.
