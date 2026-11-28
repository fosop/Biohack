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

## Independent physics-geometric interface metrics

These columns are computed independently from atomic geometry. They are not learned-model confidence values and are **never blended with ipSAE, ipTM, pLDDT, or each other into a composite score**. Keep their interpretation separate from Chai-1/Boltz confidence metrics.

### Cutoffs

- Patch contacts and terminal-tag geometry retain the existing inclusive **4.5 A** `--contact-cutoff` default.
- New `n_interface_residues_*` columns use a separate inclusive **5.0 A** `--interface-cutoff` default, recorded as `interface_cutoff_A`. The earlier claim that the file already used 5 A for patch contacts was incorrect; the two cutoffs are deliberately distinct so existing `patch_fraction` results remain comparable.
- Interface counts use any heavy atom on a CA-bearing polymer residue. `n_interface_residues_binder` and `n_interface_residues_target` count the two sides independently.

### Buried surface area

Shrake–Rupley uses a **1.40 A probe and 960 points per atom**, matching `analyze_surface_scan.py`. Binder-only, target-only, and complex models contain the same CA-bearing polymer residues, with other chains, waters, heteroatoms, and non-polymer residues excluded.

```text
dsasa_binder_side_A2 = SASA(binder alone) - SASA(binder in complex)
dsasa_target_side_A2 = SASA(target alone) - SASA(target in complex)
dsasa_total_A2       = SASA(binder alone) + SASA(target alone) - SASA(complex)
                     = dsasa_binder_side_A2 + dsasa_target_side_A2
```

`dsasa_total_A2` is the **total buried area across both partners, not a per-side average**. Values are not energies and are not clamped to produce a preferred sign.

### Binder surface hydrophobicity

```text
frac_hydrophobic_sasa = exposed SASA from A/I/L/M/F/W/V/Y on the isolated binder / total exposed SASA of the isolated binder
```

This is a fraction from 0 to 1, not a percentage. Unknown/non-standard polymer residues contribute to total area but are not assigned to the AILMFWVY numerator.

### Interface hydrogen bonds and audit CSV

A passing pair has donor–acceptor heavy-atom distance **< 3.5 A** and D–H···A angle **> 120 degrees**. Donors are N atoms except proline backbone N, plus the hydroxyl oxygens OG/OG1/OH. Acceptors are O atoms and histidine ND1/NE2. Only target–binder cross-chain pairs count.

If an explicit hydrogen is present, the angle uses its coordinates and is labelled `explicit_H`. Otherwise the scorer infers a 1 A hydrogen direction from the donor's covalent heavy-atom neighbours and labels it `inferred_H`. Inferred positions are geometric surrogates, not protonation assignments or energy-minimised hydrogen models; multi-hydrogen donors have no unique inferred geometry. Treat these counts as auditable geometric evidence, not Rosetta energies or experimental bond measurements.

Every accepted atom pair is written in long format with design/path/hash, chain and residue identifiers, atom names, distance, angle, and `angle_method`. `n_interface_hbonds` equals the number of rows for that design. A zero count still produces the audit CSV header.

By default, `--output scores.csv` also creates `scores_hbonds.csv`. Use `--hbond-output` to override the path. If the main table goes to stdout, the default audit file is `hbond_pairs.csv`.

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

The 14 synthetic-PDB tests cover contact cutoffs, unknown binder residue names, missing target residues, denominator behavior, chain validation, recursive discovery, CSV schema, repository patch lists, SASA closure and hydrophobic fractions, the independent 5 A interface, positive/negative inferred-H geometry, and the long-format H-bond audit. A separate full-atom 5LJY chain-A/scFv-H integration check and a CLI output/audit-file smoke test also pass.

## Assay construct and orientation check

Submit binder sequences **without tags**. Adaptyv normally appends a C-terminal split-GFP11/Twin-Strep construct for expression quantification, purification, and BLI/SPR capture; the exact sequence and N-terminal-placement option are recorded in `docs/assay_and_structure_guidance.md` and `SUBMISSION_CHECKLIST.md`.

The Gc target has a C-terminal His-tag but is **not immobilized**. The tagged binder is immobilized and soluble Gc is flowed as the analyte, so the sensor does not block a Gc face. Separately, Adaptyv guidance says to avoid C-terminal Gc epitopes. `score_patch_contacts.py` does not model either tag or apply a C-terminal-epitope filter; keep that team review explicit rather than treating the geometric score as an assay-compatibility verdict.

The default append is **64 aa**, not 63 aa, and is not cleaved. A 12-aa peptide therefore becomes a 76-aa construct that is 84.21% tag by residue count. Predictions on a free peptide are insufficient validation of that chimera, but are not automatically useless. Split-GFP fluorescence reports expression through complementation; it does not independently establish solubility, folding, or binding-face accessibility.

### Terminal-tag geometry columns

The scorer identifies interface binder residues using the same recorded contact cutoff, then reports:

| Column | Meaning |
|---|---|
| `cterm_interface_min_CA_distance_A` | Minimum CA-CA distance from the C-terminal binder residue to any interface binder residue |
| `nterm_interface_min_CA_distance_A` | Corresponding N-terminal measurement for orientation comparison |
| `cterm_interface_sequence_distance` | Minimum sequence-position separation between the C-terminus and an interface residue; positions are ordinal within the parsed binder chain, not author residue numbers |
| `cterminal_residue_in_interface` | `TRUE` when the C-terminal residue itself contacts Gc |
| `terminal_tag_review` | `DIRECT_C_TERMINAL_CONTACT`, `MEASURE_ONLY`, or `NO_INTERFACE_MEASURED` when no interface exists at the selected cutoff |

A direct terminal contact is an objective steric-risk flag. It is not proof of occlusion or an automatic rejection: the GGGS linkers are flexible and the tag and sensor geometries are unknown. There is deliberately no universal distance cutoff. Use the continuous metrics and N/C-terminal comparison to request N-terminal placement or remodel the tagged construct where appropriate. Empty distances and `NO_INTERFACE_MEASURED` must not be interpreted as a safe result.

These measurements describe the input PDB, not the actual appended tag conformation. To add the fields to a BindCraft table, join the geometry CSV back to `parse_results.py` output by a verified design identifier; `parse_results.py` itself has no coordinates and cannot calculate them.

## What this does not establish

`patch_fraction` is geometric coverage, not affinity, specificity, epitope engagement, expression, or binding. A contact can be physically implausible or energetically unfavorable. The score does not evaluate sequence quality, side-chain packing, backbone clashes, model confidence, or refold success.

Buried area, hydrophobic area fraction, interface counts, and geometric H-bonds are likewise descriptors rather than free energies, affinity predictions, or independent binding evidence. Larger buried area or more inferred H-bonds is not automatically better, and no threshold or weighted combination is supplied here.

Chai-1 confidence metrics must come from the Chai-1 outputs themselves. Recomputing contacts on a predicted complex is not an independent validation of that model, and agreement between backbone and refold contact fractions is not independent experimental evidence. Shared target coordinates and correlated model biases remain in both measurements.

When the backbones arrive, the mechanical next steps are to verify chain IDs and author numbering, run this scorer, preserve the CSV and hashes, and then apply Yige's sequence-design/refold pipeline. Target selection and any job submission remain with the authorised team.
