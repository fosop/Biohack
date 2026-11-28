# RFdiffusion downstream patch-contact evaluation

`score_patch_contacts.py` is a local PDB scorer for Yige's RFdiffusion backbones and for later refolded complexes. It does not generate backbones, assign sequences, run Chai-1, submit jobs, or select a target.

## Patch definitions

`structures/patch_definitions.json` uses 5LJY/5LJZ author numbering and records the source of every definition.

| Patch | Target chain | Residues |
|---|---|---|
| SITE-1 | A | 271, 272, 274, 275 |
| SITE-3 | A | 339, 387, 391 |
| A5-EPITOPE | A | 78, 82, 83, 84, 85, 86, 93, 94, 95, 96, 97, 98, 100, 101, 102, 135, 136, 137, 138, 139, 141, 232, 234, 235 |
| SCAN-K233 | A | 102, 229, 230, 231, 232, 233, 234, 235 |

These are inputs to comparative scoring, not a recommendation about which site to pursue.

## Metric

For each PDB and patch:

```text
patch_fraction = number of defined patch residues with any heavy atom within the cutoff of any binder heavy atom / total number of defined patch residues
```

The default cutoff is 4.5 A, inclusive, matching the existing A5-contact analysis. It is recorded in every output row and can be changed explicitly with `--contact-cutoff`.

Missing patch residues remain in the denominator. They are listed in `missing_residues` and produce a warning. `--fail-on-missing` turns the warning into an error. Residue presence alone does not prove correct numbering: if Yige's PDBs renumber the target, remap and verify the numbering before scoring rather than guessing a correspondence.

The CSV also records the exact patch and contacted residues, minimum patch-to-binder distance, interface-residue counts, binder length, chain IDs, input path, and SHA-256 of the input PDB.

## Run after Yige supplies the PDBs

From the repository root:

```bash
python score_patch_contacts.py results/gc-site1-rfdiff-50 \
  --binder-chain B \
  --fail-on-missing \
  --output results/gc-site1-rfdiff-50_patch_scores.csv
```

The input can be one PDB, multiple PDBs, or directories searched recursively. The default target chain comes from the patch JSON; the default binder chain is B. Inspect the actual files first and override chain IDs explicitly if needed:

```bash
python score_patch_contacts.py /path/to/complex.pdb \
  --target-chain A \
  --binder-chain B \
  --patches SITE-1 SITE-3 SCAN-K233
```

The same scorer can be applied to Chai-1 refolded complexes once those PDBs exist. For paired backbone/refold comparisons, join rows by a verified design identifier and patch name, then calculate `refold patch_fraction - backbone patch_fraction`. Do not infer pairing from row order.

## Tests

```bash
python -m unittest -v test_score_patch_contacts.py
python -m py_compile score_patch_contacts.py test_score_patch_contacts.py
```

The synthetic-PDB tests cover contact cutoffs, unknown binder residue names, missing target residues, denominator behavior, chain validation, recursive discovery, CSV schema, and the repository patch lists.

## What this does not establish

`patch_fraction` is geometric coverage, not affinity, specificity, epitope engagement, expression, or binding. A contact can be physically implausible or energetically unfavorable. The score does not evaluate sequence quality, side-chain packing, backbone clashes, model confidence, or refold success.

Chai-1 confidence metrics must come from the Chai-1 outputs themselves. Recomputing contacts on a predicted complex is not an independent validation of that model, and agreement between backbone and refold contact fractions is not independent experimental evidence. Shared target coordinates and correlated model biases remain in both measurements.

When the backbones arrive, the mechanical next steps are to verify chain IDs and author numbering, run this scorer, preserve the CSV and hashes, and then apply Yige's sequence-design/refold pipeline. Target selection and any job submission remain with the authorised team.
