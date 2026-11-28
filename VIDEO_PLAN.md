# ForgeFold Labs — Hackathon Video Plan (3-minute template)

Generic production template for the mandatory ~3-minute demo video.
All project-specific scientific content is **team-supplied** — placeholders below
are intentionally blank. No results, designs, methods, or candidate assessments
are provided here.

Related: `SUBMISSION_CHECKLIST.md` (administrative requirements),
`RECORDING_CHECKLIST.md` (final quality gate before upload).

> **Q2 novelty correction, 28 Nov 2026 [Tudor]:** there is no novelty gate. Previously bound epitopes are acceptable, so A5 is allowed in principle but not automatically authorised for a new run. Interface scaffolding/PepMimic is permitted and not self-penalising. Pure de novo is judge-interest, not a requirement or proof of better binding. Any earlier contrary framing is retracted. Novelty is reported separately and is never a filter or composite-ranking term. See `docs/novelty_guidance.md`.

---

## 1. Format and constraints

| Item | Spec |
|---|---|
| Maximum runtime | **180 seconds** (hard cap; aim for 165–175 s) |
| Format | Single continuous MP4 (screen recording with narration, or slide-cam hybrid) |
| Resolution | 1080p minimum; 16:9 aspect ratio |
| Aspect fallback | Check event requirements — some platforms prefer vertical/1:1; default to 16:9 unless told otherwise |
| Upload target | Event submission platform (confirm name — see `SUBMISSION_CHECKLIST.md` §8) |
| Recording tools suggested by organisers | Loom, YouTube, Teams (verify current requirement) |

**Hard rule:** the video must not exceed 180 s. Trim narration or cut a section
rather than run over. Re-time after any content change.

---

## 2. Section template and time allocation

Total: **180 s**. Budgets include transition/lead-in time between sections.

| # | Section | Time | Content (team supplies) | Speaker |
|---|---------|------|--------------------------|---------|
| 1 | **Problem introduction** | 0:00–0:20 (20 s) | What problem the project addresses; why it matters; scope of the hackathon work | TBD |
| 2 | **Project objective** | 0:20–0:35 (15 s) | The specific objective(s) of this team's project | TBD |
| 3 | **Team contributions** | 0:35–0:50 (15 s) | Who did what — one line per member or role | TBD (all, briefly) |
| 4 | **Methodology** | 0:50–1:30 (40 s) | Approach, tools, workflow — placeholders only | TBD |
| 5 | **Results** | 1:30–2:05 (35 s) | Outcomes achieved during the hackathon — placeholders only | TBD |
| 6 | **Scientific limitations** | 2:05–2:20 (15 s) | Honest caveats: in silico only, unvalidated, assumptions made | TBD |
| 7 | **Conclusion** | 2:20–2:55 (35 s) | Summary, next steps, what would be needed to validate | TBD |
| — | Buffer / closing frame | 2:55–3:00 (5 s) | Team name, project title, contact/handle | — |

**Notes:**

- Section 6 (limitations) is a judging criterion on this track — "Pitch: clear,
  and honest about what could fail" — do not skip or compress it below ~15 s.
- If a section runs long, cut from the *previous* section's buffer first.
  Never let Results eat into Limitations.
- If the project has little to show in Results, shrink Results to 20 s and give
  the time back to Methodology or Conclusion — do not invent results to fill time.

---

## 2A. Project-specific narration evidence pack

Use this as the current draft, then refresh only time-sensitive operational facts before recording. Evidence labels: **[Local]** for repository checks, **[Don]** for reported roles/status, **[Tudor]** for direct guidance. No candidate sequences or final binding claims are supplied by this script.

| Section | Draft narration |
|---|---|
| **1. Problem, 0:00–0:20** | “Adaptyv’s assay asks for binders to Hantaan Gc. Our challenge is not just finding contacts: 5LJY is an scFv-bound extended intermediate, 5LJZ is a W115H post-fusion trimer, and the pH 7.4 HEK293 Gc-only assay conformation remains unresolved. We built a pipeline that keeps those uncertainties visible.” **[Tudor + Local]** |
| **2. Objective, 0:20–0:35** | “Our objective was to prepare verified target inputs, compare separate epitope options, and build a reproducible way to evaluate real designs across confidence, geometry, novelty, and assay-tag constraints—without treating model confidence as affinity.” **[Local]** |
| **3. Team, 0:35–0:50** | “Freya led conservation and PepMimic analysis. Yige led RFdiffusion and shared scoring. ForgeFold verified structures and built the downstream scorer. Tudor clarified structure, assay, and novelty rules. Target and campaign decisions stay with the team.” **[Don + Tudor]** |
| **4. Methodology, 0:50–1:30** | “Chain A and author numbering were checked against UniProt with the +648 offset. SITE-1 uses 271, 272, 274, 275; SITE-3 uses 339, 387, 391 and remains a separate possible campaign. The trimer was built from operators 1, 2, 3 and verified to 0.00067 Å. The scorer reports patch contacts, buried area, interface residues, hydrogen bonds, hydrophobic area, and N/C-terminal geometry independently—no composite score. Adaptyv adds a 64-residue C-terminal tag, so terminal risk is reviewed explicitly.” **[Local + Official tag documentation]** |
| **5. Results, 1:30–2:05** | “At 20:23 UTC, all ten SITE-1 children were still running. Each had `final_design_stats.csv` present, but we treated those as partial outputs and downloaded nothing. No candidate sequences were locally available, so this pitch does not claim designs or binding. The surface scan tested 169 patches; K233 alone passed six geometric filters and is for team review only. A5 is an allowed comparison, not an automatic campaign.” **[Local at 2026-11-28 20:23 UTC + Tudor]** |
| **6. Limitations, 2:05–2:20** | “All current evidence is in silico. Assay conformation, mature glycan shielding, missing loops, and tagged-construct behaviour remain open. ipTM, i_pAE, pLDDT, ΔSASA, and inferred H-bonds do not measure affinity. Predictor agreement is not independent experimental validation. Small or empty outputs may reflect the four-hour cap, not an impossible epitope.” **[Local + Tudor; runtime remains unresolved]** |
| **7. Conclusion, 2:20–2:55** | “Next, retrieve terminal SITE-1 outputs with their statuses, verify chain IDs and numbering, and run geometry and terminal-tag review. Then compute sequence and Foldseek novelty on bare binders with versioned databases. Tudor allows A5 and interface scaffolding; pure de novo leads only when real candidates exist. SITE-3 still needs a team decision and exact validation. Final ranking and wet-lab selection remain with the team.” **[Local + Tudor + Don]** |

If the status or available candidates changes before recording, replace the Results section with the new evidence and its timestamp. Do not retrofit novelty numbers, candidate claims, or binding claims into the other sections.

## 2B. Novelty slide / section outline

Title: **“Novelty: reported consistently, not used as a gate [Tudor]”**

- **Sequence axis:** maximum global and local identity to curated known binders and natural sequences, with query coverage, aligned length, E-value/bitscore, and database name/version/search date.
- **Structure axis:** Foldseek best TM-score, coverage, E-value, best hit ID, and PDB database name/version/search date. Use binder-only structures; unstructured peptides are `NA`, never a fabricated low score.
- **Method provenance:** BindCraft, RFdiffusion, BoltzGen, or PepMimic/interface-derived. All use bare binder inputs and identical database versions.
- **A5 wording:** if targeting A5 and novelty evidence exists, “known epitope, novel binder”—not “novel epitope”.
- **PepMimic wording:** “permitted interface-scaffolded approach”, presented as a comparator or complementary method with provenance.
- **De novo wording:** lead with pure de novo only if real candidates exist; say it is judge-interest, not required or inherently better.
- **If no candidates by recording:** show only the defined schema and actual evidence. State “novelty pipeline defined; no candidate novelty values yet”, not invented numbers.

Bottom-line caption: **“Novelty is separate from patch coverage, refold confidence, and binding evidence. A database miss is not proof of absolute novelty.”**

---

## 3. Recording schedule

Schedule assumes recording on-site during the hackathon. Adjust to actual event
timing; the ordering and buffers are what matter.

| When | Task | Owner | Notes |
|------|------|-------|-------|
| T-24 h | Confirm video deadline, upload mechanics, and any spec changes with organisers | TBD | See `SUBMISSION_CHECKLIST.md` §8 — deadline conflict unresolved |
| T-24 h | Draft narration script for all 7 sections | TBD | Write to word count below; placeholders marked clearly |
| T-24 h | Prepare slides/visuals for each section | TBD | One slide per section minimum; Methodology may need 2 |
| T-6 h | Script read-through aloud, timed | All | Flag sections that overrun their budget |
| T-4 h | Full dress rehearsal: record once, play back, check timing | All | Verify total ≤ 180 s; note where to trim |
| T-2 h | Final rehearsal + fix script issues | All | Silent pauses, handover cues rehearsed |
| T-1 h | Set up recording environment (see §5) | TBD | Quiet room, charged devices, notifications off |
| T-1 h | Record **take 1** (full run) | — | Even if rushed — captures a fallback |
| T-45 min | Review take 1: timing, audio, handovers | All | Mark trims needed |
| T-30 min | Record **take 2** (final candidate) | — | |
| T-20 min | Quick review of take 2 only (no full re-watch) | 1–2 people | Check start/end, audio levels, total time |
| T-15 min | Trim to ≤ 180 s if needed; export final MP4 | TBD | |
| T-10 min | Run `RECORDING_CHECKLIST.md` | All | |
| T-5 min | Upload to submission platform + confirm receipt | TBD | Screenshot confirmation |

**Fallback:** if only one take is possible, record sections individually
(see §4 handover cues) and assemble in an editor; Loom/Teams recordings support
simple trims.

---

## 4. Speaker assignments and handover cues

Assign one primary speaker per section; sections 3 may be shared.
Replace `S1`, `S2`, `S3` with actual names/roles.

| Section | Primary | Backup | Handover cue (verbal) |
|---------|---------|--------|------------------------|
| 1. Problem | S1 | S2 | "…and that brings us to what we set out to do." → S2 |
| 2. Objective | S2 | S1 | "To do that, we needed to divide the work — here's who did what." → S3 (or all) |
| 3. Contributions | All / S3 | — | "So how did we actually approach this?" → methodology speaker |
| 4. Methodology | S2 | S1 | "Which brings us to what we found." → results speaker |
| 5. Results | S3 | S1 | "Of course, we need to be honest about the limits of this." → limitations speaker |
| 6. Limitations | S1 | S2 | "So where does that leave us?" → conclusion speaker |
| 7. Conclusion | S1 | S2 | (final — hold on closing frame ~3 s before stopping) |

**Handover rules:**

- Cue line belongs to the *outgoing* speaker; incoming speaker starts within
  ~1 s of the cue — no dead air.
- Practice handovers at least twice; they are the most common source of awkward
  pauses in short videos.
- If using a single narrator for everything, delete the handover column.

---

## 5. Screen-recording requirements

### Capture setup

- [ ] **Tool:** Loom / Teams / OBS / built-in screen recorder — pick one and
      confirm it captures *both* screen and microphone
- [ ] **Resolution:** 1920×1080; check tool settings before recording
- [ ] **Frame rate:** 30 fps minimum (30 is fine; no need for 60)
- [ ] **Audio:** wired or good USB microphone preferred; test levels —
      voice peaks around −6 dB, no clipping
- [ ] **Mic check:** record 10 s of speech, playback, confirm no echo,
      background hum, or keyboard noise
- [ ] **Environment:** quiet room, door closed, "Do Not Disturb" on all devices,
      phone silenced
- [ ] **Background:** neutral — clear desktop, no personal tabs/notifications,
      close chat apps (Discord banners will appear in screen share)
- [ ] **Slides:** open in fullscreen *before* starting recording; pre-load any
      files/tools that will appear on screen (no searching during takes)

### During recording

- [ ] Record in **one continuous take** where possible — easier to keep under
      180 s and avoids audio level jumps between clips
- [ ] Leave ~1 s of silence at the very start and end (trim later)
- [ ] Speak slightly slower than rehearsal feels natural — 3 minutes is short
- [ ] If a take fails: stop, note the section/time, restart — do not try to
      "fix" mid-take
- [ ] Cursor: keep it still or move deliberately; hide cursor if the tool allows
      and slides carry the visuals

### Post-recording

- [ ] Watch once at 1× for timing and content
- [ ] Trim start/end silence; confirm total ≤ 180 s *after* trimming
- [ ] Export as MP4 (H.264); if the tool exports other formats, convert
- [ ] Filename: `ForgeFold_Biohack_3min_video_final.mp4` (or team convention)

---

## 6. Content placeholders (team to complete)

Copy this block into the team's script doc and fill in. **Do not submit with
placeholders.**

```
PROJECT TITLE: ______________________
TEAM NAME: _________________________

1. PROBLEM (20 s)
   [What problem? Why does it matter? ~50 words max]

2. OBJECTIVE (15 s)
   [What did this team set out to do? ~35 words max]

3. TEAM CONTRIBUTIONS (15 s)
   [Name/role — contribution, one line each]

4. METHODOLOGY (40 s)
   [Approach, tools used, workflow. ~90 words max]

5. RESULTS (35 s)
   [What was produced/found during the hackathon. ~80 words max.
    If results are pending (e.g. wet-lab), say so honestly.]

6. LIMITATIONS (15 s)
   [What could be wrong / unvalidated / assumed. ~35 words max.]

7. CONCLUSION (35 s)
   [Takeaway + next steps. ~80 words max]
```

---

## 7. Quick reference card

```
MAX LENGTH:  180 s  →  target 165–175 s
SECTIONS:    Problem 20 | Objective 15 | Team 15 | Methodology 40
             Results 35 | Limitations 15 | Conclusion 35 | Buffer 5
LIMITATIONS SECTION IS JUDGED — keep ≥15 s, be honest.
HANDOVERS:   ~1 s gap max; cue line from outgoing speaker.
CHECK:       RECORDING_CHECKLIST.md before upload.
```
