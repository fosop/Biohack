# ForgeFold Labs — BindCraft workstream handover

**28 November 2026 · @Don · Hantaan virus Gc / Adaptyv biosecurity track**

This is a standalone handover assembled from the repository's primary files. Live Tamarind status was **not** refreshed while writing it. Operational statements supplied in Don's handover are distinguished from locally reproducible evidence.

## Evidence labels

- **[Local]** — inspected in this repository or checked with a local command on 28 November.
- **[Don]** — operational status or correspondence reported in Don's handover; not independently refreshed here.
- **[Tudor]** — direct guidance from Tudor @adaptyv quoted by Don and recorded in `docs/assay_and_structure_guidance.md`; not an independent reproduction of literature or lab measurements.
- **[Official]** — official event/Adaptyv material as indexed in `SUBMISSION_CHECKLIST.md`.
- **Unresolved** — requires human confirmation or new evidence; do not silently turn it into a fact.

---

## 1. Read this first

1. **Gc is chain A in both deposited structures.** In 5LJY, H/L are the scFv A5 antibody chains. In raw 5LJZ, chain B is glycan, not a second Gc subunit. **[Local]**
2. **Author numbering is used for the PDBs and BindCraft hotspots.** `UniProt P08668 = author + 648`; `author = UniProt - 648`. **[Local]**
3. **Do not submit a duplicate SITE-1 run.** Don reports that `numDesigns: 10` was submitted at 18:50 on 28 November and fanned out to ten child jobs, with a four-hour cap and expected completion around 22:50. **[Don]**
4. **SITE-3 is not submitted.** Its current payload exists locally, but its exact current hash has no validation record in `results/provenance.jsonl`. Revalidate that exact payload before any manual submission decision. **[Local + Don]**
5. **No BindCraft result archives or de novo design sequences are present locally.** `designs_unified.csv` contains deposited/reference sequences, not designed candidates. Don reports that no other team workstream has produced design sequences yet. **[Local + Don]**
6. **Do not relax filters, leave hotspots empty/automatic, or submit any job from an agent.** Payload validation and manual user submission are separate steps.
7. **Don's priority is the demo video and pitch.** Don reports that sequences may be submitted after the event. The local official-brief checklist still lists a ranked CSV as mandatory and has unresolved deadline/upload questions, so confirm the post-event allowance before relying on it. **[Don + Official; timing unresolved]**

---

## 2. Status at handover

| Item | State | Evidence / caveat |
|---|---|---|
| SITE-1 BindCraft run | **Reported running:** 10 parallel child jobs, submitted 18:50, four-hour cap, results around 22:50 | **[Don]** No live poll was performed for this document. Do not resubmit blindly. |
| SITE-3 BindCraft run | **Payload present; reported validated; not submitted** | Payload is **[Local]**. Validation/not-submitted state is **[Don]**. Current exact file hash is absent from the local provenance log; see §7. |
| Other BindCraft submissions | **None reported** | **[Don]** |
| Design sequences | **None from any workstream reported; none found locally** | **[Don + Local]** Reference sequences in `designs_unified.csv` are not candidates. |
| Structural analysis | **Complete** | `docs/target_selection.md`; reproducible scripts and deposited inputs retained. **[Local]** |
| Systematic surface scan | **Complete** | `docs/surface_scan.md`; 1 of 169 surface-centred patches passed all six geometric filters. **[Local]** |
| Post-fusion trimer | **Built and verified** | `structures/target_5ljz_trimer.pdb`; protein chains A/B/C, deposited glycan chains D/E/F. **[Local]** |
| Tamarind client/result parser | **Written** | `tamarind_bindcraft.py`, `parse_results.py`. **[Local]** No live calls made while preparing this handover. |
| RFdiffusion/Chai downstream scorer | **Ready for input complexes; no candidate PDBs found** | `score_patch_contacts.py`, `docs/rfdiffusion_evaluation.md`; 14 synthetic tests pass locally. **[Local]** |
| Adaptyv structural-state correction | **Recorded** | Tudor corrected the brief: 5LJY is not established as genuine pre-fusion; 5LJZ is W115H post-fusion. **[Tudor]** |
| Demo/pitch assets | **Templates/checklists present; project-specific script still needs team content** | `VIDEO_PLAN.md`, `RECORDING_CHECKLIST.md`, `SUBMISSION_CHECKLIST.md`. **[Local]** |
| Repository | **Work is committed on `team-sync`, with additional modified/untracked files** | Three commits ahead of `origin/main`; `origin/team-sync` matches current HEAD. See §11. **[Local]** |

---

## 3. Structural decisions and evidence

Full derivations, tables, gaps, RSA values, distances, glycan measurements, and caveats are in [`docs/target_selection.md`](docs/target_selection.md). This section is the operational summary, not a replacement for that source.

### 3.1 Deposited structures

| Entry | What the deposit contains | Current interpretation |
|---|---|---|
| **5LJY** | 3.00 Å; Gc chain A plus scFv A5 chains H/L; crystallisation pH 7.5; Gc author residues 15–414 modelled with internal gaps | scFv-bound **extended intermediate with domain III displaced**, according to Tudor; not established as genuine pre-fusion. Tudor considers it the closer assay model because the assay uses Gc-only ectodomain near neutral pH. |
| **5LJZ** | 1.60 Å; one deposited Gc chain A; crystallisation pH 6.5; W115H; author residues 6–415 modelled with no internal gaps | **Post-fusion trimer**. The asymmetric unit has one Gc chain; assembly operators 1–3 generate the trimer. Raw chain B is the NAG–NAG–FUL glycan. |

Neither deposit supplies the physiological Gn/Gc-stem context of genuine pre-fusion Gc. The conformation of the pH 7.4 assay ectodomain remains experimentally open. **[Tudor + Local]**

### 3.2 Numbering and hotspots

| Campaign | Author numbering used in payloads | UniProt P08668 |
|---|---|---|
| **SITE-1** | 271, 272, 274, 275 | 919, 920, 922, 923 |
| **SITE-3** | 339, 387, 391 | 987, 1035, 1039 |

Every incoming residue index must be labelled **author** or **UniProt**. Do not infer the convention from magnitude or silently convert a teammate's numbering.

### 3.3 What the comparison actually shows

- **SITE-1** is compact (maximum intra-site Cα–Cα distance 9.4 Å), exposed in 5LJY, and locally conserved between the two deposited models (0.07 Å maximum internal-distance change; 0.54 Å local-neighbourhood RMSD). However, residues 272/274/275 become substantially buried in the 5LJZ trimer, and SITE-1 is close to the resolved Asn280 glycan stub. A mature glycan's actual occlusion cannot be determined from these coordinates.
- **SITE-3** is exposed and not glycan-proximal in 5LJY, but spread over 15.1 Å. Its three-residue triangle is retained while its surrounding surface is rebuilt in 5LJZ; it is therefore conformation-specific between the deposits. It is also 9.7 Å from the flank of the unmodelled 415–457 C-terminal stem.
- **A5 epitope** is an experimentally observed antibody footprint and locally conserved across the deposits. In 5LJY it abuts the unmodelled 87–89 and 108–128 segments; 5LJZ supplies gapless coordinates for those residues. It is a comparison/option, not an automatic campaign choice.
- **SITE-1 and SITE-3 are separate campaigns**, approximately 78–93 Å apart. They must never be combined into one miniprotein hotspot payload.

These are geometric observations. They do **not** establish antigenicity, neutralisation, affinity, expression, or binding to the assay construct. **Target preparation and epitope selection remain with Tudor and the team.**

---

## 4. Systematic surface scan

Source: [`docs/surface_scan.md`](docs/surface_scan.md), generated by `analyze_surface_scan.py`. **[Local]**

The scan started with 410 modelled 5LJZ chain-A Cα positions. After removing 241 centres with monomer RSA below 30%, **169 surface-centred patches** remained. Sequential filtering gave:

| Stage | Survivors |
|---|---:|
| Surface-centred patches | 169 |
| Mean RSA > 40% in both monomer and trimer | 10 |
| Local-neighbourhood RMSD < 2.0 Å | 4 |
| Maximum pairwise Cα–Cα < 20 Å | 4 |
| Minimum Asn280 distance > 20 Å | 4 |
| Minimum 5LJY gap/flank proxy distance > 12 Å | 1 |
| A5-overlap fraction ≤ 0.5 | **1** |

The sole survivor is **SCAN-K233**, centred on author **K233**, with patch membership **102, 229–235** (eight residues). Its reported mean RSA is 45.52% monomer / 45.37% trimer, local RMSD 1.13 Å, maximum pairwise Cα–Cα 13.77 Å, Asn280 distance 23.17 Å, nearest resolved-sugar distance 18.64 Å, gap/flank proxy 13.38 Å, and A5-overlap fraction 0.500 (4/8).

**This is not an authorised new campaign.** No SCAN-K233 BindCraft payload exists, and passing geometric filters is not an epitope-selection decision. The A5 cutoff is inclusive, so 0.500 passes exactly. Gap-flank distances are proxies because the missing loops have no coordinates. The scan did not add a C-terminal-epitope filter or change existing scores after the assay-orientation clarification.

The symmetry-built trimer used for the scan was independently checked during that analysis: maximum operator-to-PDB Cα discrepancy 0.00067 Å, consistent with PDB coordinate rounding.

---

## 5. Assay and submission constraints that affect interpretation

Primary records: [`docs/assay_and_structure_guidance.md`](docs/assay_and_structure_guidance.md) and [`SUBMISSION_CHECKLIST.md`](SUBMISSION_CHECKLIST.md).

### 5.1 Target and assay orientation

- Soluble Gc ectodomain, UniProt P08668 **649–1105 (457 aa)**, **C-terminally His-tagged**, without Gn; produced in HEK293 and measured at pH 7.4. Tudor reports clean HPLC-SEC and an expected monomer, but no experimental conformational assignment. **[Tudor]**
- The **binder is immobilised** through its Adaptyv-supplied Twin-Strep construct on a Strep-Tactin BLI/SPR surface; soluble Gc is flowed as the analyte. The target His-tag is not the immobilisation handle, and the sensor does not block a Gc face. **[Tudor + Official Adaptyv tag documentation]**
- Separate Adaptyv guidance says to avoid C-terminal Gc epitopes. That remains a scientific design caution, **not** evidence of sensor occlusion and not a new computational filter applied by the scan/scorer. **[Tudor]**
- Cell-free expression refers to production of submitted binders; HEK293 refers to production of the Gc validation target. **[Official + Tudor]**

### 5.2 Binder tag and sequence submission

Submit the **bare binder sequence without a tag**. Adaptyv normally appends this **64-residue** construct to the binder C-terminus through flexible linkers:

```text
GGGSGGGSRDHMVLHEYVNAAGITGGGSGGGSGGSAWSHPQFEKGGGSGGGSGGSAWSHPQFEK
```

It contains split-GFP11 for expression quantification and tandem Strep-tag II copies for purification/capture. Tags are not cleaved. N-terminal placement can be requested when the binder C-terminus is functionally important. Expression complementation does not independently establish solubility, folding, binding-face accessibility, or affinity. **[Official]**

The official track checklist requires one CSV per team with columns `name,sequence`, ranked best first; one chain per design, at most 250 aa, using only the 20 standard amino acids. A short note on tools used is also required, but its carrier/placement is unresolved. **[Official]**

Only the top three teams receive wet-lab testing: 50/30/20 designs for first/second/third. All evidence available before judging is in silico. **[Official]**

---

## 6. Prepared structural inputs

| File | Contents / intended use |
|---|---|
| `structures/target_5ljy_chainA.pdb` | **Input named by both current BindCraft payloads.** 5LJY Gc chain A only; 374 protein residues, author 15–414; gaps 87–89, 108–128, 205–206 retained as gaps. |
| `structures/target_5ljz_chainA.pdb` | Gapless 5LJZ Gc monomer chain A; 410 residues, author 6–415. Useful for monomer/gapless comparisons, **not** for designing against the trimer-occluded surface. |
| `structures/target_5ljz_trimer.pdb` | Symmetry-built post-fusion assembly; protein chains A/B/C and deposited glycan chains D/E/F; 410 protein residues per Gc subunit. Required when the biological question involves trimer occlusion/interface geometry. |
| `structures/raw/5ljy.cif`, `structures/raw/5ljz.cif` | Primary deposited mmCIF inputs. |
| `structures/raw/pdb5ljy.ent`, `structures/raw/pdb5ljz.ent` | Deposited PDB-format copies/reference sequence inventory inputs. |
| `structures/ref/P08668.fasta` | UniProt reference sequence used to verify the +648 numbering offset. |
| `structures/patch_definitions.json` | Author-numbered SITE-1, SITE-3, A5-EPITOPE, and SCAN-K233 definitions for downstream geometric scoring. |

The single-chain prepared targets have antibody chains, waters, heteroatoms, hydrogens, and non-primary alternate conformers removed; they retain author numbering. **Do not substitute `target_5ljz_chainA.pdb` for the trimer when designing against an assembly surface.**

---

## 7. BindCraft payloads and provenance

Exact files:

- `payloads/bindcraft_hantaan_gc_site1_scout.json`
- `payloads/bindcraft_hantaan_gc_site3_scout.json`

Both currently specify:

| Setting | Value |
|---|---|
| `pdbFile` | `target_5ljy_chainA.pdb` |
| `chains` | `["A"]` |
| `numDesigns` | `10` |
| `binderLengthRange` | `"70,120"` — string form is required |
| `omitAAs` | `"C"` |
| `filterType` | `"default"` |
| `maxRunTime` | `4` hours |
| `mpnnAdvancedSettings` | `true` |
| `trajectoryOnly` | `false` |
| `bindomeOptimizations` | `false` |
| `claude_inference_optimization` | `"off"` |

The only campaign-specific hotspot difference is:

```text
SITE-1: {"A": "271,272,274,275"}
SITE-3: {"A": "339,387,391"}
```

### Operational state

- **SITE-1:** reported already submitted as `hantaan-gc-site1-scout`, producing children `hantaan-gc-site1-scout-0` through `-9`. Treat these names as the expected fan-out convention from Don's report; confirm actual rows before downloading. **Do not submit it again.** **[Don]**
- **SITE-3:** `hantaan-gc-site3-scout` is **not submitted**. Any submission requires the team's scientific decision, clean validation of the exact current/normalised payload, and **manual submission by Don**. **[Don + project rule]**

### Local audit caveat — important

`results/provenance.jsonl` contains earlier failed validation records for payloads whose `maxRunTime` exceeded the four-hour free-tier ceiling, plus synthetic serialisation probes. It does **not** contain a successful validation or submission record for either current JSON file.

Local hashes calculated while writing this handover:

```text
SITE-1  1d62ef40170ddcaf785b7fe728d73a9489806503cef519e282b95beb55aaca4b
SITE-3  43bbdc319d775bd1fd6328b58f34fc87637d030a704dac5b171d4df018e88106
```

Neither exact hash appears in the current local provenance log. This does not disprove Don's report of a manual/MCP workflow outside the REST client's log; it means the local files alone cannot reconstruct it.

**Handover actions:**

1. For SITE-1, preserve the actual submitted/normalised payload and validation evidence if available; do not infer them from the current JSON and do not resubmit.
2. For SITE-3, validate the current exact payload before any manual submission. If `mutatedFields` is non-empty, inspect the normalised form and revalidate that exact form. A mutation is not a clean pass.
3. Never use empty/automatic `hotspotResidues`; never change `filterType` to `relaxed` or loosen thresholds to force designs through.

---

## 8. Tamarind infrastructure

### MCP

- Project-local config: `.devin/mcp_config.local.json`; **confirmed present locally**. It points to `https://mcp.tamarind.bio/mcp` over streamable HTTP with OAuth 2.1. **[Local path + Don configuration report]**
- Server identification as Tamarind v1.13.0 with 64 tools is **[Don]**, not refreshed here.
- Because the config is project-scoped, start the session in `C:\Users\Don\ForgeFold Labs\Biohack`; otherwise the tools may not appear. **[Don]**
- Don reports that Cloud-configured remote MCPs reach Devin Local only in private preview and only for enterprise-level servers; a personal-scope server added through web settings is not visible to Devin Local. Use the project-local configuration for this workstream. **[Don; platform behaviour not retested here]**
- Prefer MCP tools where available; use REST only where MCP lacks an equivalent.

### REST

- Base URL: `https://app.tamarind.bio/api/`. The `/api/` prefix is required.
- Authentication: `x-api-key` read from the `TAMARIND_API_KEY` environment variable. `.env` is gitignored. Never print, commit, or place the key in this document. The Python client reads the environment; load the `.env` into the process environment first rather than assuming the module auto-loads it.
- `POST /api/validate-job` validates without creating a job.
- `POST /api/submit-job` creates a job — **agents must not call it**.
- `GET /api/jobs?jobName=<name>` returns the job row directly, without a `jobs` wrapper; the client also tolerates a wrapped response.
- Paginate `/api/jobs` sequentially. Concurrent list requests can produce 429. Client limiter: 10 requests/second with retry handling.
- HTTP 403 can mean organisation/team budget exceeded or a disabled feature, not necessarily bad authentication.

### Tier/runtime discrepancy

Don reports that the account page says Professional with 200 jobs remaining, while OAuth and a freshly regenerated API key report `tier: free`. **[Don]** The local provenance independently records rejection of earlier `maxRunTime > 4` attempts with a free-tier error. **[Local]** One unresolved hypothesis is that hackathon credits were issued against a different address from the personal Gmail account currently in use; this is a question for Tamarind, not an established explanation. **[Don]**

Reported consequences:

- `maxRunTime` above four hours is rejected outright, not silently reduced.
- Runtime estimation returns 403/`featureDisabled`; weighted compute-hours are Premium-only.
- Tamarind estimated six hours per scouting job against the four-hour cap, so jobs may stop before yielding their full complement of passing designs. Treat an empty/small result set as a runtime/tier outcome to investigate, not as evidence that an epitope is impossible.

Outstanding email to `info@tamarind.bio`: resolve tier/credit account mismatch, four-hour ceiling, whether per-job runtime scales with `numDesigns`, and Rosetta licensing. **[Don]**

### Fan-out and budget

`numDesigns: 10` creates ten parallel child jobs (`<jobName>-0` … `-9`), not ten design rows inside one job. Batch size is counted after expansion. **Check fan-out before any manual submission; this is the easiest way to consume the allowance accidentally.**

### Rosetta/settings schema

`docs/tamarind_bindcraft_schema.md` records the schema fetched on 28 November. `Surface_Hydrophobicity`, `n_InterfaceResidues`, and `n_InterfaceHbonds` are gated behind both `rosetta: true` and `filterType: custom`. Rosetta enablement itself requires contacting Tamarind about a licence. Do not infer that those filters were active in the current default payloads.

---

## 9. Result retrieval and downstream evaluation

No commands below were executed against Tamarind while writing this handover. They are the intended manual/next-session workflow.

### 9.1 Check existing children without creating work

With `TAMARIND_API_KEY` already loaded:

```python
from tamarind_bindcraft import get_job

for index in range(10):
    name = f"hantaan-gc-site1-scout-{index}"
    job = get_job(name)
    print(name, job.get("JobStatus"))
```

This uses exact-name, sequential read requests. Record terminal status, actual runtime/stop reason where available, and which children genuinely produced outputs.

### 9.2 Download completed archives

For each completed child:

```python
from pathlib import Path
from tamarind_bindcraft import fetch_results

name = "hantaan-gc-site1-scout-0"  # repeat explicitly for each completed child
paths = fetch_results(name, output_root=Path("results/site1"))
print("\n".join(str(path) for path in paths))
```

`fetch_results` prepares/downloads an existing result archive; it does not submit a design job. It extracts only CSV/PDB members and rejects unsafe archive paths.

### 9.3 Parse the SITE-1 outputs

After downloading the children under `results/site1/`:

```bash
python parse_results.py results/site1 --site SITE-1 --output site1_designs.csv
```

The parser prefers `final_design_stats.csv`, handles common metric aliases, annotates site/length/cysteine presence, and sorts by ascending `i_pAE` with missing values last. **This sort is not an experimental or sufficient final ranking.** pLDDT, pTM, ipTM, i_pAE, Hotspot_RMSD, Binder_pLDDT, and Binder_RMSD are model-confidence/interface metrics, not measured affinity, specificity, expression, or epitope engagement.

### 9.4 Geometry/tag review on actual PDBs

Inspect each complex first; verify target chain, binder chain, author numbering, and design identity. Then, for example:

```powershell
python score_patch_contacts.py results/site1 `
  --binder-chain B `
  --fail-on-missing `
  --output site1_patch_scores.csv
```

On bash/macOS/Linux, replace the PowerShell backtick line continuations with backslashes or use one line. Override `--target-chain`/`--binder-chain` when the actual PDBs require it.

Important interpretation:

- Patch contacts default to inclusive 4.5 Å; independent interface-residue counts default to inclusive 5.0 Å. The cutoffs are recorded separately.
- ΔSASA, hydrophobic SASA fraction, interface counts, and geometric hydrogen bonds are descriptors, not energies or binding measurements. They are not blended into a composite score.
- Inferred-H angles are geometric surrogates, not protonation assignments. The long-format H-bond CSV is the audit trail.
- `DIRECT_C_TERMINAL_CONTACT` is a steric-risk review flag, not proof of tag occlusion or automatic rejection. Empty measurements/`NO_INTERFACE_MEASURED` are not a safe result.
- Recomputing geometry on a predicted complex is not independent validation of that prediction.

Verification available locally:

```bash
python -m unittest -v test_score_patch_contacts.py
```

**14/14 tests passed** while preparing this handover. These tests cover the downstream scorer, not live Tamarind status or result correctness.

### 9.5 Final team ranking/submission

The team must still filter expression/folding liabilities, evaluate diversity, inspect predicted complexes, join geometry to the correct design IDs, and rank candidates best first. Do not treat parser order as the final scientific ranking. Submit bare sequences in the official `name,sequence` CSV only after the deadline/mechanics and post-event allowance are confirmed.

---

## 10. File inventory

| Path | Role / state |
|---|---|
| `BINDCRAFT_HANDOVER.md` | This consolidated handover; newly written, uncommitted. |
| `docs/target_selection.md` | Full structural verification, numbering, A5 epitope, SITE-1/SITE-3 comparison, glycans, target preparation, assay relevance, and provenance. |
| `docs/surface_scan.md` | Complete six-filter systematic scan, filter accounting, SCAN-K233 membership/metrics, and limits. |
| `docs/assay_and_structure_guidance.md` | Tudor's structural/assay correction plus official binder-tag/orientation details. |
| `docs/tamarind_bindcraft_schema.md` | BindCraft settings/defaults and Rosetta-gated fields from the fetched schema. |
| `docs/rfdiffusion_evaluation.md` | RFdiffusion/Chai downstream patch, SASA, H-bond, and terminal-tag geometry workflow. |
| `payloads/bindcraft_hantaan_gc_site1_scout.json` | Current SITE-1 four-hour/default-filter payload; run reported already submitted. |
| `payloads/bindcraft_hantaan_gc_site3_scout.json` | Current SITE-3 four-hour/default-filter payload; not submitted. |
| `tamarind_bindcraft.py` | Guarded REST library: validation/provenance, estimation, sequential job listing, exact-name status, polling, safe result extraction. Contains a guarded submit function, but agent submission is forbidden. |
| `parse_results.py` | BindCraft CSV discovery/normalisation and i_pAE-sorted table output. |
| `score_patch_contacts.py` | Local geometric/interface and terminal-tag scorer for candidate PDBs. |
| `test_score_patch_contacts.py` | Fourteen synthetic-PDB tests; all pass locally. |
| `analyze_stage_a.py` … `analyze_stage_g.py` | Reproducible structural verification/comparison stages behind `target_selection.md`. |
| `analyze_surface_scan.py` | Systematic patch-scan/trimer verification and report generation. |
| `analyze_gapflanks.py`, `check_uniprot.py`, `inspect_headers.py`, `fetch_structures.py`, `write_targets.py` | Supporting structure/reference checks, download, and target preparation. |
| `results/provenance.jsonl` | Earlier failed validation and synthetic-probe audit records; no current exact clean validation record and no result archive. |
| `designs_unified.csv` | Reference/deposited sequence inventory only; **not a design submission**. |
| `structures/` | Raw deposits, UniProt reference/features, prepared monomers/trimer, and patch definitions. |
| `SUBMISSION_CHECKLIST.md` | Official requirements, judging, deadlines, evidence labels, and unresolved administrative questions. |
| `VIDEO_PLAN.md` | Three-minute production template; scientific content still must come from actual team work. |
| `RECORDING_CHECKLIST.md` | Final recording/upload quality gate. |
| `.devin/mcp_config.local.json` | Project-local Tamarind MCP configuration; keep local configuration/secrets out of commits. |
| `.env` | Gitignored API-key source; not inspected or printed for this handover. |

---

## 11. Repository state at handover

**[Local; checked before writing this file]**

- Current branch: `team-sync`.
- HEAD and `origin/team-sync`: `2261965 Improve assay-aware evaluation for RFdiffusion outputs`.
- Branch is three commits ahead of `origin/main`:
  - `2261965 Improve assay-aware evaluation for RFdiffusion outputs`
  - `1cbe00c Target prep, surface scan, Tamarind client, scouting payloads`
  - `aefb399 Target preparation, Tamarind client, and scouting payloads`
- Therefore the earlier statement “the remote holds only a README; all work is local and untracked” is **stale**. `origin/main` contains only `README.md`, but `origin/team-sync` contains the three commits above.

Modified tracked files:

```text
docs/rfdiffusion_evaluation.md
score_patch_contacts.py
test_score_patch_contacts.py
```

Untracked paths before this handover was added:

```text
.gitignore
RECORDING_CHECKLIST.md
SUBMISSION_CHECKLIST.md
VIDEO_PLAN.md
designs_unified.csv
results/
```

This handover is also new/uncommitted. No commit or push was performed while preparing it. Review the modified/untracked work as a whole before committing; do not stage `.env`, credentials, or local MCP secrets.

---

## 12. Next actions, in order

### P0 — existing run and deliverable

1. **Do not create another SITE-1 batch.** Poll the ten reported child names, save their actual statuses, and investigate stopped/failed/empty children individually.
2. **Confirm event mechanics now:** exact track deadline, video deadline, upload platform, tools-note placement, whether anything beyond CSV/video is required, and Don's reported post-event sequence-submission allowance.
3. **Finish the three-minute video/pitch using only existing evidence.** Name the actual epitope(s), structural-state correction, assay uncertainty, in-silico-only status, and what could fail. Do not invent designs or wait for results before preparing the structural/methods narrative. Use `VIDEO_PLAN.md` and `RECORDING_CHECKLIST.md`.

### P1 — results and scientific review

4. Download real outputs, preserve archives/hashes/statuses, parse SITE-1, and inspect the actual PDB chain IDs/numbering.
5. Run geometric/interface and terminal-tag review; combine these with model confidence and diversity **without claiming affinity or independent experimental validation**.
6. Have the team decide whether SITE-3 remains scientifically justified. If yes, validate its exact current payload, handle any normalisation explicitly, show the final payload to Don, and stop for **manual user submission**. If no, leave it unsubmitted.
7. Treat SCAN-K233 as analysis output for team review, not an automatic replacement for SITE-1/SITE-3 or authorisation for a third run.

### P1/P2 — infrastructure and repository

8. Send/resolve the outstanding Tamarind questions: tier/account mismatch, four-hour cap, runtime versus fan-out, and Rosetta licence.
9. Preserve the actual SITE-1 submitted payload and validation evidence so the local audit trail matches operations.
10. Review and commit/push the repository only with the user's approval; keep credentials and local configuration out of version control.

---

## 13. Explicit unresolved items and non-claims

- **Live job state:** not refreshed for this document; the running/completion state is Don's 28 November report.
- **SITE-1 audit lineage:** actual submitted/normalised payload and clean validation evidence are not present in the local log inspected here.
- **SITE-3 validation:** reported by Don, but the current exact local JSON has no matching clean provenance record.
- **Assay conformation:** unknown; 5LJY is a closer model by Tudor's assay-similarity guidance, not proof of the assay state.
- **Glycan/gaps:** resolved glycan stubs and gap-flank distances cannot establish mature-glycan occlusion or unmodelled-loop geometry.
- **Post-event sequence submission:** reported by Don; reconcile with the official CSV requirement and confirm deadline/mechanics.
- **Event admin:** platform, exact deadlines, tools-note carrier, and any additional written submission remain to be confirmed as listed in `SUBMISSION_CHECKLIST.md` §8.
- **Tamarind tier/runtime:** account-page/API mismatch unresolved; four-hour jobs may be truncated.
- **Science:** no local result establishes binding, affinity, specificity, neutralisation, expression, solubility, or success against the pH 7.4 assay construct.
- **Designs:** none are present locally at handover; reference/deposited sequences must not be submitted as de novo candidates.
