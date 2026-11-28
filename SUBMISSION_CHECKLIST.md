# Imperial BioHack x Anthropic — Submission Checklist

Administrative requirements only. No biological designs are generated, evaluated,
or ranked here. Confidence labels: **[Confirmed]** = stated in an official written
document; **[Tudor]** = direct guidance from Tudor @adaptyv quoted by the user;
**[Transcript]** = from the auto-generated opening-ceremony transcript
(ASR errors possible — verify on-site); **[Uncertain]** = transcription ambiguity,
must be confirmed by a human before relying on it.

## Sources

| ID | Document | Location |
|---|---|---|
| **B1** | Adaptyv Biosecurity Track challenge brief, "ADAPTYV – IMPERIAL BIO HACK", 3 pp. | `C:\Users\Don\biohack\Biohack\Adaptyv-biosecurity-track-brief.pdf` (outside this repo) |
| **T1** | Opening-ceremony transcript, 28 Nov 2026 10:30, 29 min | `C:\Users\Don\Downloads\imperial_biohack_x_anthropic_26-11-28-10-30.docx` (outside this repo) |
| **M1** | Modal x Imperial BioHack participant guide (sponsor doc; context only) | `C:\Users\Don\biohack\Biohack\Modal x Imperial BioHack - participant slides.pdf` (outside this repo) |
| **T2** | Tudor @adaptyv structural-state and assay clarification, direct message quoted by the user, 28 Nov 2026 | Summarised with evidence labels in `docs/assay_and_structure_guidance.md` |
| **A1** | Adaptyv official Construct & Tag Design documentation | https://docs.adaptyvbio.com/wiki/technologies/construct-tag-design |
| **E1** | Imperial BioHack x Anthropic public event page, schedule checked 28 Nov 2026 | https://luma.com/m21rdpv1 |

Event: Imperial BioHack x Anthropic, 28–29 Nov 2026, London, ~120 participants,
run by the Imperial College London Computational Biology Society. Three tracks;
this team is on the Adaptyv biosecurity track (Hantaan virus Gc binder design).

Citations below use `B1 p.N` for brief page numbers (footer labels 1/3–3/3) and
`T1 ~MM:SS` for transcript timestamps (approximate speaker-turn times).

---

## 1. Deadlines

| Item | Deadline | Confidence | Source |
|---|---|---|---|
| Hacking ends (public schedule) | Sunday 29 Nov, 12:00 London; schedule is marked tentative/subject to change | **[Confirmed]** as the public schedule, not proof of CSV upload mechanics | E1 |
| Exact track CSV submission deadline | Unresolved; transcript says "12 p.m. tomorrow" but conflates end-of-hacking with submission mechanics | **[Uncertain]** | T1 ~04:12–04:39; E1 does not specify |
| 3-minute demo video deadline/upload | Transcript reports 16:00 Sunday 29 Nov and "we're going to be strict with this"; public page lists presentations 14:00–16:00 but no video-upload deadline/platform | **[Uncertain]** | T1 ~04:12–04:39; E1 |
| Grand-final presentations | 14:00–16:00 Sunday, subject to schedule change | **[Confirmed]** as public schedule | E1; transcript T1 ~03:56–04:39 |
| Adaptyv wet-lab results | ~3 weeks after hackathon; public on Proteinbase | **[Confirmed]** | B1 p.2 |
| Modal credit redemption (non-submission, for awareness) | Redeem by 20 December 2026; one redemption per workspace | **[Confirmed]** | M1, "Get your credits" |

**Deadline-mechanics flag:** the transcript implies track submissions close ~12:00
Sunday while the demo video is due 16:00 Sunday — i.e., the video may be due
after the in-person finals, or the times may be mis-transcribed. **Confirm the
exact submission deadline, video deadline, and upload mechanics with organisers
(Discord/portal) before relying on either.**

## 1A. Novelty after Tudor's Q2 answer — correction

**[Tudor]** — direct guidance, not an independent restatement of official rules:

- There is **no novelty gate**. Novelty is computed and reported in the pitch, not used as a threshold, filter, or composite-ranking term.
- Previously bound epitopes are acceptable. A5 is allowed in principle and is not disqualified by crowdedness; this is not automatic authorisation for a new A5 run.
- Interface scaffolding/PepMimic is permitted and is not self-penalising.
- Pure de novo is more interesting to at least one judge but is not required or inherently better. Lead with it only when actual de novo candidates exist.
- Report sequence and structure novelty with coverage, database names/versions/search dates, and explicit NA handling. Use bare binder sequences and binder-only structures. No hit in a selected database does not prove absolute novelty.

Any earlier statement that A5 is ineligible because of epitope crowdedness, PepMimic is self-penalising, or pure de novo is mandatory is **retracted**. No payload changed because of Q2. Full schema and caveats: `docs/novelty_guidance.md`.

---

## 2. Mandatory requirements — Adaptyv biosecurity track

From "What teams submit", B1 p.2 — **all [Confirmed]** unless noted:

- [ ] **One CSV per team** with columns `name` and `sequence`
- [ ] Designs **ranked best first** — ranking determines which designs reach the
      lab (only top 50/30/20 tested for 1st/2nd/3rd; see §4)
- [ ] **One chain per design, ≤ 250 aa**, **20 standard residues only**
- [ ] **Submit the binder as a bare sequence; no tag is needed.** Adaptyv normally appends
      a 64-residue C-terminal split-GFP11/Twin-Strep construct through GGGS linkers for expression
      quantification, purification, and sensor capture. N-terminal placement can be
      requested if the binder C-terminus is functionally important **[Confirmed]** A1
- [ ] Any binder format permitted: miniprotein, peptide, nanobody (VHH), or
      scFv as a single chain with its linker
- [ ] **A short note on the tools used** — required as part of the submission;
      exact placement (inside CSV vs. pitch/write-up) is **[Uncertain]** (B1 p.2
      does not specify the carrier; T1 ~08:18 garbled)
- [ ] **Assay-shape caveat must be addressed**: Tudor corrected the brief's claim
      that both structures are post-fusion. 5LJY is an scFv-A5-bound extended
      intermediate with domain III displaced; 5LJZ is the W115H post-fusion trimer;
      neither is genuine pre-fusion Gc. The pH 7.4 Gc-only assay conformation is
      experimentally open. The pitch must name the designed epitopes, address the
      separate guidance to avoid C-terminal Gc epitopes, and state how they cope
      with this uncertainty. B1 p.1–2 + **T2 [Tudor]**
- [ ] Submit through the event's submission/judging platform — briefs, sponsor
      codes and judging are distributed there **[Confirmed that a platform
      exists; Uncertain which]** — T1 ~01:26–02:14 (platform name garbled by ASR)

## 3. Mandatory requirements — event level (all teams)

- [ ] **3-minute demo video** for every team, in addition to the track
      deliverable — "this is on top of the three minute demo video"
      **[Transcript]** T1 ~08:33; video spec T1 ~04:12–04:39
- [ ] Recording tools suggested: Loom, YouTube or Teams **[Transcript]**
      T1 ~04:12–04:39
- [ ] Upload target: the event submission platform **[Uncertain — name
      unconfirmed]** T1 ~01:26–02:14, ~04:12–04:39

## 4. Judging criteria — Adaptyv track

Top three chosen on four criteria, B1 p.2 — **[Confirmed]**:

| Criterion | Assessed on |
|---|---|
| Rationale | Why this site, why this format |
| Evidence in silico | Predicted complexes; ipSAE (or other) scores and why they were chosen; how the set was filtered; diversity of the designs |
| Novelty | How new the methods and approaches are |
| Pitch | Clear, and honest about what could fail |

Corroborated verbally by the Adaptyv speaker T1 ~07:03–07:58 (ASR-garbled;
PDF is authoritative). Event-level judging additionally uses the demo video and
grand-final presentation for shortlisted teams **[Transcript]** T1 ~04:12–04:39.

## 5. Experimental validation — scope and limits

- Only the **top 3 teams** receive wet-lab testing **[Confirmed]** B1 p.2–3.
- Designs tested per placement: **1st = 50, 2nd = 30, 3rd = 20**; 1st place also
  wins $1,000 **[Confirmed]** B1 p.2. (Transcript prize figures T1 ~07:41–07:58
  are ASR-garbled — do not rely on them.)
- Assay: cell-free expression; expression and binding against Gc measured;
  results ~3 weeks post-event, public on Proteinbase **[Confirmed]** B1 p.2–3.
- Assay target: soluble Gc ectodomain, UniProt P08668 residues 649–1105 (457 aa),
  **C-terminally His-tagged**, without Gn; produced in HEK293 and measured in solution
  at pH 7.4. Tudor reports clean HPLC-SEC and an expected monomer, but no experimental
  conformation assignment **[Tudor]** T2. Brief construct identifier Acro PRN-V52H4,
  52.5 kDa **[Confirmed]** B1 p.1. Binder cell-free expression remains a separate
  requirement from target production.
- Assay orientation: the **binder is immobilized** through its C-terminal
  split-GFP11/Twin-Strep construct on a Strep-Tactin BLI/SPR surface, while soluble
  Gc is flowed as the analyte. The target His-tag is not an immobilization handle,
  and no Gc face is blocked by the sensor **[Tudor]** T2 + **[Confirmed]** A1.
  Default binder append sequence:

  `GGGSGGGSRDHMVLHEYVNAAGITGGGSGGGSGGSAWSHPQFEKGGGSGGGSGGSAWSHPQFEK`

  The guidance to avoid C-terminal Gc epitopes is a separate design caution, not
  evidence of sensor occlusion **[Tudor]** T2.
- **No experimental validation before judging** — all submitted evidence is
  in silico **[Confirmed]** (implied by B1 pp.2–3; no wet-lab step precedes
  selection of top three).

## 6. Recommendations (explicitly not mandatory)

From B1 p.3 "Getting started" / workflow — advisory workflow, not requirements:

- Choose and justify a binding site; scFv A5 site in PDB 5LJY is "the safe
  choice", a new site "riskier and more interesting" **[Confirmed — B1 p.3]**
- Tudor considers 5LJY the closer assay model and domain-level epitopes present
  in both deposited structures the safer choice; this is assay-similarity guidance,
  not a genuine-pre-fusion claim or a substitute for the team's epitope decision **[Tudor]** T2
- Generate a few hundred candidates (BindCraft, BoltzGen; RFdiffusion +
  ProteinMPNN for more control; BoltzGen for nanobodies) **[Confirmed — B1 p.3]**
- Predict design–Gc complexes with Boltz-2, rank by ipSAE; filter
  expression/folding liabilities; keep the set diverse **[Confirmed — B1 p.3]**
- If GPU memory is short, crop Gc to the targeted domain — but **disclose the
  crop in the pitch** **[Confirmed — B1 p.3]**
- Suggested tooling: Adaptyv Protein Design Skills (24 skills wrapping
  BindCraft, BoltzGen, RFdiffusion, ProteinMPNN, ColabFold, Boltz); Anthropic's
  published binder-design prompts (EGFR prompt as template) **[Confirmed —
  B1 p.3]**
- Modal examples (Boltz-2, Chai-1, ESMFold2 binder design) are sponsor
  suggestions for compute scale — relevant to any Modal-themed prize, not to
  the CSV specification **[Confirmed — M1]**

## 7. Practical cautions (from brief / sponsor doc)

- LLM biosafety filters may refuse virus-related requests even for defensive
  work; keep prompts on the protein-design task, verify what the model actually
  ran, and be ready to run design tools directly **[Confirmed — B1 p.3]**
- Modal: GPU access may require a payment method on file; credits are consumed
  first; one credit redemption per workspace — teams should share one workspace
  **[Confirmed — M1]**

## 8. Items requiring human confirmation before submission

- [ ] **Exact submission deadline and upload mechanics** — platform name and
      cutoff time are ASR-garbled in T1; confirm in Discord/organiser portal
- [ ] **Video deadline (16:00 Sunday) vs. track deadline (~12:00 Sunday)** —
      apparent ordering conflict; confirm which is strict and when each is due
- [ ] **Placement of the tools note** — inside the CSV, the pitch, or both
- [ ] **Whether any written submission beyond CSV + video is required**
- [ ] **Whether prize/credit eligibility requires anything else** (T1 ~27:53
      mentions final submissions being "eligible" for grants — garbled)
- [ ] **Don's reported post-event sequence-submission allowance** — reconcile
      with the official ranked-CSV requirement and obtain exact mechanics before relying on it
- [ ] **Submission platform** — E1 is an event schedule, not an upload destination.
      Do not substitute terms from the separate Anthropic × Adaptyv Proteinbase competition
      without organiser confirmation for this Imperial track
