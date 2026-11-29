# Competitor integration and Adaptyv QC audit

Log date: 2026-11-28  
Workspace: `C:\Users\Don\ForgeFold Labs\Biohack`

## Current status

| Item | Observed state | Consequence |
|---|---|---|
| Yige repository | Input remains `[INSERT YIGE GIT URL HERE]`; no repository URL was found in the workspace | Clone, dependency review, execution, and technical-debt assessment are blocked |
| Dario repository | Input remains `[INSERT DARIO GIT URL HERE]`; no repository URL was found in the workspace | Clone, dependency review, execution, and technical-debt assessment are blocked |
| Original competitor CSV | `results/competitor_benchmark_freya_dario.csv` is absent | The earlier 85-design dataset remains unavailable |
| HTNV CSV supplied by Dario | `C:\Users\Don\biohack\Biohack\HTNV_TOP100_protein_qc.csv`; an identically named WhatsApp copy has the same SHA-256 | The exact 100-row file was ingested successfully |
| Target structure | `structures/target_5ljy_chainA.pdb` exists | It was not needed for this precomputed-metric audit |
| Adaptyv reference | Retrieved successfully from the supplied GitHub repository | Thresholds and source conflicts are pinned below |

Missing repository URLs are integration blockers, **not** Level 1 software failures by Dario or Yige. No competitor repository was cloned, no competitor package was installed, no model was run, and no CUDA/PyRosetta/model-weight failure has been observed. The standalone CSV audit did run successfully.

## Artifacts

- `external/audit_qc.py`: standard-library-only CSV and sequence-liability auditor.
- `external/audit_results.json`: `status="ok"`, exactly 100 designs, input SHA-256 `7dbb4a9ebe1aa69377db1d5eb2cb5b46f239ee47f9b4ff984fa282584abc8409`, with exact counts and three verified pitch examples.
- `external/README_INTEGRATION.md`: this setup and execution log.

The project `.gitignore` now excludes future competitor clones and isolated environments:

```text
/external/env_*/
/external/yige/
/external/dario/
```

The audit artifacts themselves remain visible to the main project. No commit was created.

## Source-pinned Adaptyv reference

Repository: `https://github.com/adaptyvbio/protein-design-skills`  
Pinned `main` commit: `59dd63374314baa2fb1f9864f190775bd7466647`

Files reviewed at that commit:

- `skills/protein-qc/SKILL.md`
- `skills/protein-qc/references/binding-qc.md`
- `skills/protein-qc/references/expression-qc.md`
- `skills/protein-qc/references/structural-qc.md`

The commit was resolved with:

```text
$ git ls-remote https://github.com/adaptyvbio/protein-design-skills.git refs/heads/main
59dd63374314baa2fb1f9864f190775bd7466647	refs/heads/main
```

## HTNV_TOP100 exact audit result

Two supplied copies were compared before analysis:

- `C:\Users\Don\biohack\Biohack\HTNV_TOP100_protein_qc.csv`
- `C:\Users\Don\AppData\Local\Packages\5319275A.WhatsAppDesktop_cv1g1gvanyjgm\LocalState\sessions\6321BDACF762C715389D79758ADBD6AF74FE9D37\transfers\2026-48\HTNV_TOP100_protein_qc.csv`

They are byte-identical: SHA-256 `7dbb4a9ebe1aa69377db1d5eb2cb5b46f239ee47f9b4ff984fa282584abc8409`. The audit used the first path. The file contains exactly 100 rows, 100 unique `(job, id)` pairs, and 100 unique sequences. Evidence is split into 60 `GPU_benchmarked` and 40 `CPU_only` rows.

### Pass-rate answer

- **Exact `ipSAE_min` column:** 0 pass, 60 fail, 40 missing. The evaluated-subset pass rate is **0/60 = 0%**; the 40 CPU-only blanks are not counted as exact-column failures.
- **Best-available sensitivity analysis:** use exact `ipSAE_min` for 60 rows and `design_ipsae_min` only for the 40 rows where the exact field is blank. This gives **0/100 passing = 0%**, with maximum selected value 0.382947. This is explicitly a mixed-evidence sensitivity analysis, not a claim that the two columns are equivalent.
- Dario's own `gate_ipSAE_std` is false for all 100 rows, corroborating that none passed the dataset's own standard ipSAE gate.
- Requested hybrid and standard combined profiles: **0 confirmed passes, 71 observed failures, 29 not evaluable**. Numeric scRMSD, interaction PAE, shape complementarity, and interface dG are absent, so those 29 rows cannot scientifically be converted into full-profile failures.
- Reported `pass_filters`: **2 true and 98 false**. Both true rows have `gate_ipSAE_std=false`; one has exact `ipSAE_min=0.0`, while the other is CPU-only and lacks the exact field.

### Failure-mode distribution

Counts below are design counts and overlap; they must not be summed to infer unique failures.

| Check | Pass | Fail/flag | Missing | Interpretation |
|---|---:|---:|---:|---|
| Exact `ipSAE_min > 0.61` | 0 | 60 | 40 | Maximum observed exact value 0.382947 |
| Best-available ipSAE sensitivity | 0 | 100 | 0 | Separate secondary-column fallback for 40 CPU-only rows |
| `b2_iptm > 0.50` | 21 | 39 | 40 | 35% pass among 60 evaluated |
| `b2_plddt > 0.85` | 60 | 0 | 40 | 100% pass among 60 evaluated |
| `b2_ptm > 0.70` | 60 | 0 | 40 | 100% pass among 60 evaluated |
| Instability `< 40` | 98 | 2 | 0 | Failures: `design_spec_93` 45.68 and `design_spec_41` 47.56 |
| GRAVY `< 0.4` | 98 | 2 | 0 | Failures: `design_spec_69` 0.744 and `design_spec_67` 0.428 |
| Odd cysteine count | 100 | 0 | 0 | Independently recalculated from sequences; structured `unpaired_cys` is also zero throughout |
| Polybasic `[KR]{3,}` | 100 | 0 | 0 | Independently recalculated from sequences |
| Hydrophobic `[AILMFWVY]{6,}` | 73 | 27 | 0 | 30 total runs across 27 designs |
| NG motif | — | 15 flagged | 0 | 17 total hits; overlaps with other liability rows |
| NS motif | — | 56 flagged | 0 | 93 total hits; overlaps with other liability rows |
| Requested-liability severity LOW | 69 | 31 above LOW | 0 | Independent bands: 69 LOW, 28 MODERATE, 3 HIGH, 0 CRITICAL |
| Dario `Polyreactive` annotation | — | 44 flagged | 0 | 207 annotation instances; not an Adaptyv-defined threshold |
| Dario `UnpairedCys` annotation | — | 44 flagged | 0 | 88 annotation instances; distinct from odd-count failure |

Dario's broader liability bands are 36 LOW, 48 MODERATE, 15 HIGH, and 1 CRITICAL. They are not numerically interchangeable with this audit's deliberately narrower requested-motif score.

Literal numeric scRMSD, PAE_interaction, shape-complementarity, and interface-dG columns are absent for all 100 rows. `gate_scRMSD` is reported false for 11 rows, but that Boolean gate is not a substitute for an independently checked numeric RMSD.

### Verified pitch examples

The following strings are also stored under `htnv_cohort_audit.pitch_examples` in `audit_results.json`. Each CSV row, job, design ID, value, and annotation was independently checked against the source file.

> design_spec_04 (job htnv-site3-s3-nano-a, CSV row 4) has ipSAE_min=0.286387, which does not satisfy Adaptyv ipSAE_min > 0.61. Dario's liability summary reports "Polyreactivex3(pos8-94,sev5)" and "UnpairedCysx2(pos22-96,sev10)". The sequence has 2 cysteines, so the UnpairedCys annotation is not an Adaptyv odd-cysteine-count failure.

> design_spec_27 (job htnv-final-sx-nano-a, CSV row 6) has ipSAE_min=0.254865, which does not satisfy Adaptyv ipSAE_min > 0.61. Dario's liability summary reports "Polyreactivex2(pos8-95,sev5)" and "UnpairedCysx2(pos22-97,sev10)". The sequence has 2 cysteines, so the UnpairedCys annotation is not an Adaptyv odd-cysteine-count failure.

> design_spec_28 (job htnv-final-sx-mini-b, CSV row 49) is marked pass_filters=True, but its exact ipSAE_min=0.0 does not satisfy Adaptyv ipSAE_min > 0.61 and gate_ipSAE_std=False.

For scientific accuracy, pitches should say **“Dario’s annotation reports polyreactivity/free cysteines”**, not “Adaptyv measured polyreactivity” or “44 designs have odd cysteine counts.”

## Threshold profiles implemented

The requested list mixes Adaptyv's standard and stringent tiers. The auditor therefore keeps it separate as `requested`, rather than calling it an official named profile.

| Metric | `requested` hybrid | Adaptyv `standard` | Adaptyv `stringent` |
|---|---:|---:|---:|
| pLDDT | > 0.85 | > 0.85 | > 0.90 |
| scRMSD | < 2.0 Å | < 2.0 Å | < 1.5 Å |
| ipSAE_min | > 0.61 | > 0.61 | > 0.70 |
| ipTM | > 0.50 | > 0.50 | > 0.60 |
| PAE_interaction | < 10 Å | < 12 Å | < 10 Å |
| Shape complementarity | > 0.62 | > 0.50 | > 0.62 |
| interface_dG | < -10 kcal/mol | < -10 kcal/mol | < -15 kcal/mol |
| Instability index | < 40 | < 40 | < 30 |
| GRAVY | < 0.4 | < 0.4 | < 0.2 |

These profiles are restricted to the nine requested numeric metrics. Adaptyv also lists pTM, interface BUNS, ESM2 PLL, folding ΔG, and further detailed-reference checks; those are not silently treated as evaluated and are not part of this script's `derived_pass`.

### Liability scope

Sequences are rescanned for:

- Odd cysteine count, severity 20.
- NG and NS motifs, severities 8 and 7 respectively.
- `[KR]{3,}` polybasic runs, severity `8 + run_length`.
- `[AILMFWVY]{6,}` hydrophobic runs, severity `8 + run_length`, following the main `SKILL.md` alphabet.

Positions in detailed output are 1-based. Scores are capped at 100 and classified as LOW (0-15), MODERATE (16-35), HIGH (36-60), or CRITICAL (61+), following `expression-qc.md`.

Two liability outputs are deliberately distinct:

- `clean`: no requested motif hit at all.
- `acceptable_low_severity`: total requested-liability score <= 15. Isolated low-severity flags can remain visible even when this is true.

### Derived pass is an audit policy, not an official Adaptyv boolean

Adaptyv does not define one canonical `pass_filters` value combining all requested metrics and liabilities. For comparison only, this script defines:

1. Any observed numeric failure or liability severity above LOW => `derived_pass=false`.
2. Otherwise, any missing/invalid numeric metric or missing sequence => `derived_pass=null` (`not_evaluable`).
3. Otherwise, every requested criterion passed => `derived_pass=true`.

Missing values are never counted as passes or scientific failures. The original competitor `pass_filters` column is parsed separately and compared in a confusion matrix; it is never overwritten.

## Reference discrepancies found

1. The requested profile mixes standard and stringent thresholds: PAE `< 10 Å` and SC `> 0.62` are stringent in the main quick-reference table, while the other requested numeric thresholds are standard.
2. Main `SKILL.md` specifies stringent SC `> 0.62`; `binding-qc.md` specifies stringent SC `> 0.60`. The auditor follows `SKILL.md` (`> 0.62`).
3. The main quick-reference standard PAE cutoff is `< 12 Å`, while the sequential pipeline and `binding-qc.md` filtering strategy use `< 10 Å`. The named `standard` profile follows the quick-reference table.
4. Main `SKILL.md` uses `[AILMFWVY]{6,}` for hydrophobic runs; `expression-qc.md` uses `VILMFYW` and omits alanine. The auditor follows the main skill and includes alanine.
5. Main `SKILL.md` scans `N[GSNTH]`; the requested audit covers only NG/NS. NT, NN, NH and the additional expression-reference motifs are outside this audit's liability score.
6. The `find_hydrophobic_runs` example in `expression-qc.md` does not flush a run that reaches the final residue. The auditor uses the main skill's regular expression, so terminal runs are counted.

These are documentation/reference inconsistencies, not evidence about the unavailable competitor repositories.

## Running the standalone audit

From the repository root:

```bash
python external/audit_qc.py
```

Explicit paths and optional per-design details:

```bash
python external/audit_qc.py \
  --input results/competitor_benchmark_freya_dario.csv \
  --output external/audit_results.json \
  --profile all \
  --include-designs
```

The default expects 85 rows and records whether the observed count matches; it does not fabricate or discard rows to force that count.

The script recognizes conservative aliases for the requested columns. Ambiguous matches stop the audit. Explicit mappings are available when the competitor schema differs:

```bash
python external/audit_qc.py \
  --column sequence=binder_seq \
  --column ipSAE_min=af3_ipsae_minimum \
  --column shape_complementarity=rosetta_sc
```

A generic `ipSAE` column is not automatically treated as `ipSAE_min`, because Adaptyv defines the latter as the minimum of two asymmetric directions. Any override must be checked against the generating code before interpreting the result.

pLDDT scale handling:

- `auto`: values all in 0-1 => unit scale; values all in (1,100] => divide by 100.
- Mixed or out-of-range scales stop the audit for manual correction.
- `--plddt-scale unit` or `--plddt-scale percent` is available for explicit control.

Exit codes: `0` means the CSV was audited (possibly with missing-metric counts); `2` means the audit was blocked and a structured error was written to the output JSON.

The script thresholds precomputed metrics and scans sequences. It does not claim to recompute PyRosetta, Boltz, ESM2, ipSAE, or scRMSD values that are absent from the CSV. No open-source substitution is silently made for those measurements.

## Verification and execution log

Environment observed:

```text
$ python --version
Python 3.12.10

$ uv --version
uv 0.12.5 (210d1f678 2026-08-14 x86_64-pc-windows-msvc)
```

The audit uses only the standard library, so installing a separate QC environment was unnecessary. Per-competitor environments will be created only after their dependency files can be inspected.

Static verification:

```text
$ python -m py_compile external/audit_qc.py
[no output; exit 0]

$ python -m ruff check external/audit_qc.py
All checks passed!
```

Synthetic verification used five temporary designs and all three profiles. It covered strict threshold boundaries, 0-100 pLDDT conversion, odd cysteines, terminal hydrophobic runs, requested-vs-standard PAE/SC behavior, reported-vs-derived comparisons, and missing-metric tri-state behavior. Final output:

```text
Synthetic CLI and boundary tests passed (5 designs, 3 profiles).
```

No synthetic result was written to `audit_results.json` or presented as competitor data.

Real HTNV invocation:

```bash
python external/audit_qc.py \
  --input "C:/Users/Don/biohack/Biohack/HTNV_TOP100_protein_qc.csv" \
  --output external/audit_results.json \
  --expected-designs 100 \
  --column pLDDT=b2_plddt \
  --column ipTM=b2_iptm
```

Exit code: `0`  
Measured wall time: `0.027739` seconds.

Final terminal summary:

```text
[requested] derived_pass: 0 true, 71 false, 29 not evaluable
[standard] derived_pass: 0 true, 71 false, 29 not evaluable
[stringent] derived_pass: 0 true, 89 false, 11 not evaluable
Acceptable LOW liability severity: 69/100; 0 missing sequences
Exact ipSAE_min: 60 fail, 0 pass, 40 missing
Best-available ipSAE sensitivity: 100 fail, 0 pass
Adaptyv odd-cysteine failures: 0/100; Dario UnpairedCys annotations: 44/100; Dario Polyreactive annotations: 44/100
Reported pass_filters: 2 true, 98 false; true with gate_ipSAE_std=false: 2
```

A separate standard-library recalculation, not importing the auditor's functions, reproduced all headline counts, the 71/29 requested-profile split, liability scores, and all three pitch examples. Final output:

```text
Independent CSV recalculation and all three source-row quote checks passed.
```

## Competitor setup and technical-debt assessment

Not started because neither clone URL was supplied. In particular, there is not yet evidence for claims about hardcoded paths, missing requirements files, PyRosetta licensing, CUDA versions, model URLs, or threshold implementations in Dario's or Yige's code.

Once the repository URLs are available, the remaining pipeline procedure is:

1. Clone into ignored `external/yige/` and `external/dario/` directories and record exact commit hashes.
2. Read each README, entry point, dependency file, and QC/filter implementation before installing anything.
3. Create separate `external/env_yige/` and `external/env_dario/` environments or repository-specific containers as dependency complexity requires.
4. Capture commands, commit-pinned dependency decisions, stdout/stderr, wall times, missing-weight URLs, and any patches separately for each repository.
5. Compare their literal threshold implementations with the source-pinned profiles above.
6. Apply the completed standalone audit to any additional competitor CSV, preserving exact-column coverage and keeping secondary-column fallbacks separate.
7. Run their minimal structural examples where feasible before attempting `target_5ljy_chainA.pdb`; a target-only PDB cannot supply missing binder/interface predictions.
8. Update this log with actual repository-specific technical debt and reproduction results.
