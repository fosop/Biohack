# A5 campaign rationale

## Epistemic Status

**[Level 1 — syntactic validation]** **This campaign represents a staged hypothesis (Level 1 validation). No biological or translational validation exists.**

**[Level 2 — software verification]** Targeted local assertion checks passed for payload consistency, hotspot transcription, residue presence, set overlap, and coordinate calculations. These checks establish only that the specified inputs and analysis code behave as intended; they are not experimental results.

**[Level 3 — not attained]** No A5 BindCraft design campaign has been executed and no A5-generated designs exist. There are therefore no campaign output metrics, structures, or accepted designs to evaluate.

**[Levels 4–6 — not attained]** No novel A5 design has undergone scientific validation, generalisability assessment, or translational validation. References to the deposited 5LJY antibody complex are external source context and do not raise the evidence level of this campaign.

## Source footprint and intended input

**[Level 1 — source identification and input specification]** A5 is a **known antibody footprint**, citing the deposited **5LJY** Gc–scFv-A5 complex. The project analysis in `docs/target_selection.md` identifies chain-A residues with any atom within 4.5 Å of antibody chain H or L. This source structure supports the existence of the deposited antibody footprint; it is not evidence that a new BindCraft binder binds the same site.

**[Level 1 — input specification]** `structures/patch_definitions.json` transcribes that source-derived footprint into 24 intended hotspot residues. These numbers are campaign inputs, not measurements or achievements from generated designs:

```text
78, 82, 83, 84, 85, 86, 93, 94, 95, 96, 97, 98, 100, 101, 102,
135, 136, 137, 138, 139, 141, 232, 234, 235
```

**[Levels 4–6 — not established]** Targeting this footprint with novel BindCraft designs does **not** guarantee that they will mimic the antibody's binding mode. No novel design has yet been generated, so no design-level epitope engagement, binding pose, affinity, specificity, or functional effect has been demonstrated.

## Geometric reality

**[Level 2 — software verification of input geometry]** Deterministic assertions compared the intended residue sets in `structures/patch_definitions.json` and Cα coordinates in `structures/target_5ljy_chainA.pdb`. The results describe only the input definitions:

| Intended-site comparison | Shared input residues | Input-set Jaccard overlap | Minimum inter-patch Cα–Cα distance |
|---|---:|---:|---:|
| A5 vs. SITE-1 (271, 272, 274, 275) | 0 | 0.000 | **15.18 Å** (A5 78–SITE-1 271) |
| A5 vs. SITE-3 (339, 387, 391) | 0 | 0.000 | 82.98 Å (A5 232–SITE-3 387) |

**[Levels 4–5 — not established]** *Spatial separation of intended sites does not establish diversity among generated designs, nor does it prove distinct binding behavior.* Zero hotspot overlap is likewise only an input-level distinction. Design diversity must be assessed from actual generated sequences and structures, and distinct binding behavior requires appropriate scientific evidence.

## Missing coordinates and structural-inference limits

**[Level 1 — structural-input limitation]** The requested target, `target_5ljy_chainA.pdb`, retains the unmodelled **87–89** and **108–128** segments. A5 residue 86 directly flanks the 87–89 gap, and the project analysis places the 108–128 gap within 3.0 Å of epitope atoms. **Missing coordinates limit structural inference:** interactions or clashes involving those real but unmodelled residues cannot be evaluated reliably from this input file.

**[Levels 3–6 — not attained]** No A5 design structure has been processed against gapless coordinates or modelled loops, and no resulting binding compatibility has been tested. The source analysis recommends gapless 5LJZ or prior loop modelling for A5; this staged payload does not silently make that scientific substitution.

## Scope of the backup hypothesis

**[Level 1 — staged configuration]** A5 is an alternative **intended-input hypothesis**, not a validated backup campaign. The payload specifies `target_5ljy_chainA.pdb`, chain A, the 24 hotspots above, `filterType: "default"`, `maxRunTime: 4`, `numDesigns: 10`, `binderLengthRange: "70,120"`, and `omitAAs: "C"`. These are configuration choices, not output-level achievements.

**[Levels 4–6 — not established]** If SITE-1 or SITE-3 yields no accepted designs, submitting A5 would test a different input hypothesis; it would not establish that A5 designs will be accepted, bind differently, mimic scFv A5, generalise across conformations, or provide real-world value.

## Payload checks and operational boundary

**[Level 1 — syntactic validation]** Tamarind MCP `validateJob` returned `valid: true` with no `mutatedFields` warning for `payloads/bindcraft_hantaan_gc_a5_scout.json`. This establishes schema acceptance only.

**[Level 2 — software verification]** Local assertions confirmed that the staged settings match SITE-1 except for the job name and hotspots, that all 24 specified hotspots occur in the target chain, and that the recorded hashes match the file:

- Exact JSON-file SHA-256: `c7069e0850064ab52de348683f6a8882accc67d36b40e7b71eee74fe9f13c6cc`
- Canonical payload SHA-256 from `tamarind_bindcraft.payload_hash`: `35972e8d95cc2689fdebdd573be8092d17043b7428987b3e490ae432b3b13415`

**[Level 1 — staged-campaign status]** The payload remains unsubmitted. Do not submit until `hantaan-gc-site1-scout` has reached a terminal state, and then confirm available capacity, including the SITE-3 batch. Submission is manual only; this operational gate is not scientific evidence.
