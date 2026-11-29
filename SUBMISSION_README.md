# RFdiffusion A5 submission operator guide

Use `prepare_experimental_submission.py` from the repository root. It reads local PDBs and metrics, writes local files only, and never submits a job or uploads a submission.

## 1. Set the A5 input paths

Use the authoritative A5 candidate pool. The PDBs must contain the submitted binder as Chain B, and the metrics rows must match those structures by PDB path or design ID.

```powershell
$PDB_DIR = "C:\path\to\A5\pdbs"
$METRICS = "C:\path\to\A5\metrics.csv"
$OUT = "C:\path\to\A5\submission_review"
```

## 2. Always inspect a dry run first

If the CSV has an exact `ipSAE_min` column, run:

```powershell
python prepare_experimental_submission.py $PDB_DIR $METRICS --output-dir $OUT --dry-run
```

This writes only:

- `dry_run_preview.csv`: selected rank, name, sequence and hash, mapped ipSAE value/status/source, QC result, liability severity, PDB path, and input CSV row.
- `dry_run_report.json`: complete QC details, ranking policy, exact column mappings and how they were resolved, SHA-256 hashes for the metrics CSV and every discovered PDB, warnings, and per-design audit records.

It does **not** write or modify `submission_top50.csv` or `submission_audit.json`.

## 3. If `ipSAE_min` is absent, stop and review the schema

The script exits with code 2, lists every available column, and writes no CSV or report. It does not infer `ipSAE_min` from generic `ipSAE`, `design_ipsae_min`, `design_to_target_ipsae`, asymmetric `ipSAE_AB`/`ipSAE_BA`, `i_pAE`, or `i_pTM` columns.

An authorized scientific reviewer must inspect the generating code and confirm that the chosen source is scientifically valid for the intended `ipSAE_min` interpretation. Then set that approved column explicitly and repeat the dry run:

```powershell
$IPSAE_SOURCE = "APPROVED_COLUMN_NAME"
python prepare_experimental_submission.py $PDB_DIR $METRICS --output-dir $OUT --dry-run --column "ipSAE_min=$IPSAE_SOURCE"
```

The requested syntax example below is **not** an approved mapping or a claim of scientific equivalence:

```text
--column ipSAE_min=design_to_target_ipsae
```

Do not use that example unless the team has independently approved it for these data. An explicit override records the operator's choice; it does not establish scientific validity.

### Automatically recognized standard columns

The resolver recognizes conservative aliases, including:

| Input column | Internal metric |
|---|---|
| `Average_pLDDT` | `pLDDT` |
| `Average_i_pAE`, `i_pAE` | `PAE_interaction` |
| `Average_i_pTM`, `i_pTM`, `ipTM` | `ipTM` |
| `Average_ShapeComplementarity` | `shape_complementarity` |
| `Average_dG` | `interface_dG` |

Ambiguous matches halt for an explicit `--column METRIC=CSV_COLUMN` choice. Generic `ipSAE` is deliberately **not** an automatic alias for `ipSAE_min`. The script never computes, imputes, or substitutes missing scores.

## 4. Review before finalizing

Inspect the preview and report together:

- Confirm the input paths and hashes identify the intended A5 cohort.
- Confirm `column_mapping.metrics.ipSAE_min` and its `metric_resolution` are exactly the approved source.
- Check ranks, QC failures, formatting exclusions, severe liabilities, missing/invalid metrics, unreferenced PDBs, and warnings.
- Confirm that the ranking rationale is scientifically acceptable. Predictive QC metrics are not experimental binding measurements.

Every report contains this required disclaimer:

> Ranking is based strictly on the mapped metric. The scientific validity of this mapping must be approved by authorized team members.

## 5. Write the final files only after approval

Repeat the **same reviewed command**, including the identical `--column` arguments, but omit `--dry-run`:

```powershell
python prepare_experimental_submission.py $PDB_DIR $METRICS --output-dir $OUT --column "ipSAE_min=$IPSAE_SOURCE"
```

For an exact `ipSAE_min` input column that required no override, omit `--column` as well. A final run writes or overwrites `submission_top50.csv` and `submission_audit.json`; it does not use the dry-run files as substitutes. The final CSV contains only `name,sequence`, ranked best first, with at most 50 rows.

Do not loosen filters or manually fill unavailable metrics to produce a submission. Any unresolved schema, provenance, or mapping question remains a human scientific-review blocker.
