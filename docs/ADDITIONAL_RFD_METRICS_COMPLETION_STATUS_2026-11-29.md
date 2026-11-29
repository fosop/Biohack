# Additional RFdiffusion metrics — completion status

**Status:** 2026-11-29, after the Modal workspace disabled the full run

## Current availability

`ipSAE_min`, pTM, scRMSD, and shape complementarity are now available for **32 of 60 candidates**:

- **20/20** candidates in `hantaan-gc-rfd-a5-short`;
- **12/20** candidates in `hantaan-gc-rfd-site1`;
- **0/20** candidates in `hantaan-gc-rfd-site3`.

The validated outputs are:

- `results/additional_rfd_boltz2_qc/qc_metrics.csv` — 32 candidate rows;
- `results/additional_rfd_boltz2_qc/qc_report.json` — partial coverage report and the 28 missing names;
- `results/additional_rfd_boltz2_qc/<design_id>/qc_summary.json` — per-design metrics, source hashes, prediction settings, and provenance.

All 32 summaries passed checks for finite requested values, asymmetric ipSAE arithmetic, artifact hashes, source-backbone hashes, Rosetta/structure identity, and aggregate CSV agreement.

## Available metric results

| Batch | Complete | `ipSAE_min >0.61` | pTM `>0.70` | scRMSD `<2.0 Å` | Shape comp `>0.50` | All four checks |
|---|---:|---:|---:|---:|---:|---:|
| A5 short | 20 | 0 | 20 | 8 | 15 | 0 |
| SITE1 | 12 | 0 | 6 | 3 | 7 | 0 |
| SITE3 | 0 | — | — | — | — | — |
| **Total** | **32** | **0** | **26** | **11** | **22** | **0** |

These are individual computational checks, not a complete Adaptyv protein-QC evaluation or evidence of binding/expression. Other composite/QC inputs remain unavailable.

## Methods and provenance

- **Prediction:** Boltz 2.2.1, one diffusion sample, seed 42, MSA server, full PAE, mmCIF output.
- **ipSAE:** pinned Adaptyv/Nipah reference scorer, 15/15 cutoffs; minimum of A→B and B→A.
- **scRMSD:** C-alpha RMSD after optimal superposition of original RFdiffusion binder chain A and Boltz binder chain B. The source/target chain convention was validated for all 60 candidates before scoring.
- **Shape complementarity:** PyRosetta `2026.29+releasequarterly.80a0635615`, `InterfaceAnalyzerMover(1)` on the two-chain Boltz complex, with the supported interface-jump convention recorded in each summary.
- **Inputs:** 60 MPNN tables and 30 original RFdiffusion backbones recovered from existing provider artifacts; no new Tamarind jobs were submitted.

## Why 28 candidates remain unavailable

The full Modal run stopped with:

```text
ConflictError: workspace ... is disabled
```

The stopped app was `ap-rwc1Ahb3D6W8RslD5allJj`, stopped at `2026-11-29 10:06:05` according to `modal app list`. No attempt was made to bypass the account restriction.

Before that failure, 32 candidates had downloaded Boltz/ipSAE artifacts. The Rosetta stage for 31 of those was completed locally in the existing Ubuntu/WSL environment, and all 32 final summaries were then finalized locally.

The remaining **8 SITE1 + 20 SITE3** candidates have no new Boltz PAE/confidence artifacts, so their four requested metrics remain **uncomputed, not failed**.

## Resume path

The pipeline is resumable and skips completed `qc_summary.json` files. Once the Modal workspace is re-enabled, the remaining candidates can be processed with:

```bash
modal run modal_additional_qc.py --skip-cache-preparation
```

An alternative approved GPU environment could also be used, but none was started. `modal_additional_qc.py` and its static/self-alignment checks are preserved in the repository.
