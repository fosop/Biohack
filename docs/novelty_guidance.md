# Novelty guidance after Tudor's Q2 answer

**Evidence: [Tudor].** This records direct guidance from Tudor @adaptyv quoted by Don on 28 November 2026. It is not labelled **[Official]** and is not an independent reproduction of event rules.

## Correction to earlier interpretation

There is **no novelty gate**. Novelty is a metric to compute and report in the pitch, not a threshold a candidate must clear.

- Previously bound epitopes are acceptable: “I wouldn't include epitope novelty, it's fine to target previously bound epitopes.” A5 is therefore allowed **in principle**. This retracts any earlier suggestion that A5 is disqualified by epitope crowdedness. It does not authorise a new A5 campaign; campaign selection remains with Tudor and the team.
- Interface scaffolding and PepMimic are permitted: “It's also ok to scaffold a known binding site.” This retracts any earlier suggestion that PepMimic/interface-derived work is self-penalising. Provenance must still be reported accurately.
- Pure de novo is more interesting to at least one judge, but is **not required and not inherently better**. Lead with it only if real de novo candidates exist. Do not fabricate candidates or claim superiority.

No payload changed because of this answer. Novelty is not a filter, cutoff, or component of a composite rank.

## What to report in the pitch

Use two independent axes where applicable: **sequence novelty** and **structure novelty**.

- For an A5-targeting candidate with evidence of novelty: say **“known epitope, novel binder”**, not “novel epitope”.
- For PepMimic: say **“permitted interface-scaffolded approach”**, as a comparator or complementary method, with explicit provenance.
- For actual de novo candidates: pure de novo may lead because Tudor finds it more interesting, while stating that it is not mandatory or proof of better binding.
- If no real candidates exist by recording time: say the metric pipeline is defined and show only actual structural/methods evidence. **Do not invent novelty numbers.**

Novelty remains separate from patch coverage, refold confidence, geometric/energetic descriptors, and binding evidence. A database miss is not proof of absolute novelty.

## Sidecar inputs and prerequisites

Compute only on the **bare binder sequence** and **binder-only structure**. Exclude Gc, other chains, and Adaptyv's appended 64-residue tag. Join the sidecar to geometric results by `design_id`, not row order.

Prerequisites, currently unresolved:

1. Curated known-binder FASTA with provenance.
2. Versioned natural-sequence database.
3. Versioned Foldseek PDB database and a verified Foldseek executable.

Do not delay backbone/refold evaluation while these references are prepared.

## Sidecar schema

CSV represents every field as text; the types below describe validation before serialisation. Identity and coverage are percentages in the range 0–100. TM-score is in the range 0–1. Dates use ISO `YYYY-MM-DD`.

| Field | Type | NA rule |
|---|---|---|
| `design_id` | string, required, non-empty | Never NA |
| `source_method` | enum: `BindCraft`, `RFdiffusion`, `BoltzGen`, `PepMimic/interface-derived` | Never NA |
| `sequence` | string, required, bare binder sequence | Never NA |
| `short_peptide_flag` | boolean | Required; default operational convention is sequence length < 30 aa, not an eligibility threshold |
| `unstructured_na_flag` | boolean | Required; true only when Foldseek is not meaningful, with the reason in `notes` |
| `notes` | string | Required when any NA/UNRESOLVED value or short/unstructured flag is present |

For each of the `known_binder` and `natural` sequence-search blocks:

| Field | Type | NA rule |
|---|---|---|
| `<block>_max_global_identity` | number, 0–100 | `NA` only if alignment is not applicable; `UNRESOLVED` if the search was not run |
| `<block>_max_local_identity` | number, 0–100 | Same rule; local identity always accompanies query coverage |
| `<block>_query_coverage` | number, 0–100 | Required whenever identity is reported |
| `<block>_aligned_length` | integer ≥ 0 | Required whenever an alignment is reported |
| `<block>_evalue` | non-negative number or `NA` | `NA` only if the search engine does not supply it |
| `<block>_bitscore` | non-negative number or `NA` | `NA` only if the search engine does not supply it |
| `<block>_database_name` | string | Required whenever a result is reported |
| `<block>_database_version` | string | Required whenever a result is reported |
| `<block>_search_date` | ISO date | Required whenever a result is reported |

Structure fields:

| Field | Type | NA rule |
|---|---|---|
| `foldseek_best_tm_score` | number, 0–1 | `NA` when `unstructured_na_flag=true`; `UNRESOLVED` if Foldseek was not run |
| `foldseek_coverage` | number, 0–100 | Same NA/UNRESOLVED rule |
| `foldseek_evalue` | non-negative number | Same NA/UNRESOLVED rule unless the engine does not supply E-values, then `NA` |
| `foldseek_best_hit_id` | string | Same NA/UNRESOLVED rule |
| `foldseek_pdb_database_name` | string | Required when Foldseek ran; `NA` only when unstructured |
| `foldseek_pdb_database_version` | string | Required when Foldseek ran; `NA` only when unstructured |
| `foldseek_search_date` | ISO date | Required when Foldseek ran; `NA` only when unstructured |

`NA` means genuinely not applicable, such as Foldseek on an unstructured peptide. `UNRESOLVED` means evidence has not been obtained, such as a missing database or an unrun search. Neither may be converted to zero, 100% novelty, or a filter decision.

## Scaffold and schema-only run

- `novelty_sidecar.schema.json` defines the candidate/evidence manifest.
- `novelty_sidecar.py` validates real evidence, enforces coverage/provenance and NA rules, and joins by `design_id`.
- With no manifest it emits only the CSV header, which is the correct behaviour while no candidates exist:

```bash
python novelty_sidecar.py --output results/novelty_sidecar.csv
```

- `test_novelty_sidecar.py` uses synthetic fixtures solely to test validation, not to supply candidate results.

## Interpretation limits

Sequence identity without query coverage is misleading for short peptides. Report global and best-local identity, query coverage, aligned length, and E-value/bitscore together. Foldseek is not meaningful for an unstructured peptide, so emit `NA` with `unstructured_na_flag=true` and an explanatory note. Novelty comparisons across BindCraft, RFdiffusion, BoltzGen, and PepMimic must use identical databases, versions, search dates, and alignment rules.
