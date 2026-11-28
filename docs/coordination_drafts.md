# Coordination drafts — not sent

Prepared 28 November 2026. These are drafts for human review only. No message has been sent.

## To Yige / shared-scoring group

Subject: Shared novelty sidecar — `design_id` joins, no delay to backbone/refold work

Tudor’s Q2 answer means novelty is reported, not gated **[Tudor]**. Please include the novelty sidecar in shared scoring without delaying backbone generation or refold evaluation.

- `docs/novelty_guidance.md` defines sequence/structure fields, coverage, database versions/search dates, and NA rules.
- `novelty_sidecar.schema.json` defines the evidence manifest; `novelty_sidecar.py` validates and serialises it.
- Join by `design_id`, not row order. Existing patch definitions do not change.
- Use bare binder sequences and binder-only structures, excluding Gc and Adaptyv’s appended tag.
- Keep novelty separate from patch coverage, refold confidence, geometric metrics, and final ranking. Do not add a threshold or composite novelty score.
- For each candidate, provide `design_id`, `source_method`, bare sequence, and binder-only PDB when available. Missing searches are `UNRESOLVED`; unstructured Foldseek cases are `NA` with notes.

No candidate novelty values should be invented. Backbone/refold evaluation remains the priority when your files arrive.

## To Freya / PepMimic owner

Subject: PepMimic is in bounds — provenance and bare inputs for shared novelty

Tudor explicitly permits scaffolding a known binding site **[Tudor]**, so PepMimic/interface-derived work is not self-penalising. A5 is also allowed in principle; crowdedness is not an eligibility objection. Campaign selection still stays with the team.

For the shared novelty sidecar, please provide, when candidates exist:

1. Bare binder sequences, without Adaptyv’s appended tag.
2. Binder-only structures, without Gc.
3. `design_id` and `source_method = PepMimic/interface-derived` provenance, including the source interface/binder used for scaffolding.
4. Any curated known-binder FASTA/reference provenance you already use, so sequence novelty uses a consistent reference set.

Global/local identity will be reported with query coverage, aligned length, E-value/bitscore, and database version/date. Foldseek will be `NA` for unstructured peptides. No novelty numbers are needed until real candidates and versioned searches exist.

## To Don

Subject: Q2 integration complete; no payload changes or resubmission

- No payload changed because of Tudor’s answer, and SITE-1 was not resubmitted.
- Read-only poll at **2026-11-28 20:23 UTC**: all ten SITE-1 children were **Running**. All ten had `final_design_stats.csv` present, treated as partial output only. No archives were downloaded or parsed. See `results/site1_child_status.json` **[Local]**.
- SITE-3 remains unsubmitted. It still needs the team’s scientific decision and clean validation of the exact current/normalised payload before any manual submission by you. Current local provenance does not reconstruct that required lineage.
- A5 is allowed in principle but not automatically authorised for a new run. SCAN-K233 remains analysis output for team review.
- PepMimic is permitted. Pure de novo is judge-interest only and should lead only if real candidates exist.
- The pitch now uses existing structural/methods evidence and conditional novelty wording; no candidate or binding claims were invented.

## To event organisers

Subject: Request to confirm Imperial Adaptyv track submission mechanics

Could you please confirm the following for the Imperial BioHack Adaptyv track?

1. Exact ranked-CSV submission deadline and upload platform.
2. Exact three-minute video deadline and upload platform.
3. Whether the tools note belongs in the CSV, pitch/video, or both.
4. Whether anything beyond the ranked CSV and video is required.
5. Whether sequences may be submitted after the event, as reported by Don, and if so the exact deadline/mechanics.

The public Luma schedule says hacking ends Sunday 29 November at 12:00 and presentations are 14:00–16:00, subject to change **[Official event page]**. We have not treated that schedule as proof of upload mechanics or the transcript-reported 16:00 video deadline.

## To Tamarind support

Subject: Account tier/runtime discrepancy and BindCraft operational questions

We are investigating an existing BindCraft batch without creating a duplicate run. Could you please clarify:

1. Why the account page reportedly shows Professional with 200 jobs remaining while OAuth/API validation reports `tier: free` and rejects `maxRunTime > 4` hours?
2. Whether the four-hour limit applies per child job, and how runtime scales with `numDesigns` fan-out.
3. Why runtime estimation returns HTTP 403/`featureDisabled`, and which account feature enables it?
4. How stopped/completed child jobs should expose their actual stop reason and partial output lineage?
5. Whether Rosetta-gated BindCraft settings require a separate licence, and how that licence is enabled?
6. How to retrieve the actual submitted/normalised payload and clean validation record for an existing batch for audit purposes?

These are questions, not established answers. No credential or API key is included here.

## Explicit unresolved list

- Exact track CSV and video deadlines/upload platform, tools-note placement, additional required materials, and Don’s post-event sequence-submission allowance.
- Tamarind tier/account mismatch, four-hour cap semantics, runtime versus fan-out, runtime-estimation feature access, and Rosetta licensing.
- Actual SITE-1 submitted/normalised payload and validation lineage; current running children have no terminal stop reasons.
- SITE-3 scientific decision and exact current/normalised validation lineage; no manual submission has occurred.
- Current availability of real candidate sequences/PDBs and completed result archives.
- Curated known-binder FASTA, versioned natural-sequence database, versioned Foldseek PDB database, and verified Foldseek executable.
