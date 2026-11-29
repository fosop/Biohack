# RFdiffusion A5 — computational consistency review

**Snapshot:** 2026-11-29T08:59:09Z  
**Reviewed CSV:** `FINAL_SUBMISSION_TEAM_FORGEFOLD.csv`  
**CSV SHA-256:** `f361a3b573cd2d805253587a08f1e006185556e3c7fdb46cf3cf10af9034fe39`

## Verdict

**INCOMPLETE COHORT + RANKING-POLICY MISMATCH. Not cleared as a scientifically reviewed final submission.**

The CSV is internally consistent with its source designs and exactly matches its declared **fallback Tamarind `i_pAE` ascending / `i_ptm` descending** ordering. It is **not** an exact-`ipSAE_min` ranking and does not implement the repository's ipSAE-priority submission policy.

At snapshot time, only **13/20** designs had local Boltz-2/ipSAE summaries. One of those 13 meets the strict ipSAE gate and the repository's local priority-liability rule, but seven designs remain unknown. No complete-cohort reranking is justified from this snapshot.

No files were modified, no jobs or new predictions were launched, the submission-preparation script was not executed, and nothing was uploaded.

## 1. Checks that passed

| Scope | Result |
|---|---|
| CSV identity | All 20 names and sequences match `submission_top50.csv` and `submission_audit.json` |
| Source-score identity | All 20 sequences match `hantaan-gc-a5-rfdiffusion-scores.csv`; source CSV SHA-256 matches the audit: `74dba55b6ada7bca65bcc95d1982048f08a68138327429f06b8df01e4082b00a` |
| Structure identity | All 20 source PDB hashes match the audit; independent Chain-B extraction matches every submitted sequence |
| MPNN identity | Every submitted sequence matches the binder portion of its unique MPNN source row |
| Fallback ordering | Exact match to source `i_pae` ascending, `i_ptm` descending, stable exact ties |
| Scored-artifact identity | All 13 available summaries match the submitted name, sequence hash, target/binder chains, MPNN hash, source metrics, lengths, and PAE dimensions |
| Artifact integrity | All referenced PAE, pLDDT, confidence, structure, and reference-table files exist and match their recorded hashes |
| ipSAE arithmetic | For all 13, `ipSAE_min = min(A→B, B→A)`, `ipSAE_max = max(A→B, B→A)`, and the strict `>0.61` flag is correct |
| Reference-table agreement | All 13 summaries agree with their independent asymmetric/max reference-table rows |
| Confidence cross-check | For all 13, reference `ipTM_af` agrees with Boltz confidence `iptm` at the reported three-decimal precision |

No identity, hash, arithmetic, or chain-assignment errors were found in these checks.

## 2. Scorer provenance and limits

- The reference repository is `https://github.com/adaptyvbio/nipah_ipsae_pipeline.git`, with actual `HEAD = 80e0d569ee4838d10ae27a2ba6b8d8fdd1e1d865` and no tracked source modifications.
- All 13 summaries use reference-script SHA-256 `3eefd1ebc74e46aacbc221c04b6e94eaea8fd7748cd266cd266c09e976f0b246`, matching the pinned local `ipsae.py`.
- The **15/15 PAE/distance cutoffs match the reference notebook**. The code computes the minimum of both asymmetric directions, addressing the earlier generic-ipSAE ambiguity.
- These are **new Boltz 2.2.1 predictions**, not recovered Tamarind AlphaFold metrics.
- The prediction protocol is **not an exact reference-notebook reproduction**: local inputs use MSA-server generation and a pinned Boltz package, while the notebook supplies a precomputed target MSA, an empty binder MSA, and does not pin the same installation. The ipSAE arithmetic is consistent for these local predictions, but equivalence to official competition scoring remains a scientific approval question.

## 3. Current ipSAE snapshot

| Current CSV row | Design | `ipSAE_min` | Strict `>0.61` |
|---:|---|---:|---|
| 1 | `hantaan-gc-a5-rfdiffusion-6_design0_n1` | 0.005074 | Fail |
| 2 | `hantaan-gc-a5-rfdiffusion-3_design0_n1` | 0.000000 | Fail |
| 3 | `hantaan-gc-a5-rfdiffusion-8_design0_n0` | 0.167639 | Fail |
| 4 | `hantaan-gc-a5-rfdiffusion-8_design0_n1` | 0.005182 | Fail |
| 5 | `hantaan-gc-a5-rfdiffusion-2_design0_n1` | 0.000000 | Fail |
| 6 | `hantaan-gc-a5-rfdiffusion-3_design0_n0` | 0.000000 | Fail |
| 7 | **`hantaan-gc-a5-rfdiffusion-7_design0_n1`** | **0.640370** | **Pass** |
| 8 | `hantaan-gc-a5-rfdiffusion-6_design0_n0` | 0.000000 | Fail |
| 9 | `hantaan-gc-a5-rfdiffusion-7_design0_n0` | 0.273081 | Fail |
| 10 | `hantaan-gc-a5-rfdiffusion-5_design0_n0` | 0.000000 | Fail |
| 11 | `hantaan-gc-a5-rfdiffusion-2_design0_n0` | 0.000000 | Fail |
| 12 | `hantaan-gc-a5-rfdiffusion-4_design0_n0` | 0.115489 | Fail |
| 13 | `hantaan-gc-a5-rfdiffusion-5_design0_n1` | 0.320707 | Fail |

The passing design has `A→B = 0.650447`, `B→A = 0.640370`, and `min = 0.640370`. Its current CSV position reflects the earlier fallback metric, not ipSAE.

**Seven unscored designs — status unknown, not failures:**

- `hantaan-gc-a5-rfdiffusion-9_design0_n1`
- `hantaan-gc-a5-rfdiffusion-0_design0_n0`
- `hantaan-gc-a5-rfdiffusion-1_design0_n1`
- `hantaan-gc-a5-rfdiffusion-4_design0_n1`
- `hantaan-gc-a5-rfdiffusion-0_design0_n1`
- `hantaan-gc-a5-rfdiffusion-1_design0_n0`
- `hantaan-gc-a5-rfdiffusion-9_design0_n0`

### Aggregate-file inconsistency

At 08:59:09Z there were 13 valid per-design summaries, but `ipsae_report.json` still said `status=partial`, `completed_designs=1`, created at 08:45:20Z, and `ipsae_scores.csv` contained only one data row. The aggregate files are therefore **stale and must not be used for cohort conclusions or reranking**. This review used the per-design summaries directly.

## 4. Local priority/QC consistency

The existing sequence-only scanner covers odd cysteines, NG/NS, `[KR]{3,}`, and `[AILMFWVY]{6,}` runs. Across all 20 sequences it gives **10 LOW, 9 MODERATE, 1 HIGH, 0 CRITICAL**. The HIGH case is `hantaan-gc-a5-rfdiffusion-1_design0_n1` at current row 16. This limited scan is not a complete expression or experimental-liability assessment.

The current ipSAE-passing design has:

- liability **LOW**, score 12, with one polybasic hit (`clean=false`); it is outside the repository's HIGH/CRITICAL exclusion bands;
- Boltz `complex_plddt = 0.919234`, passing the descriptive `>0.85` threshold;
- Boltz `iptm = 0.884786`, passing the descriptive `>0.50` threshold.

Thus it is the **only currently observed design meeting the repository's local ipSAE-plus-liability priority rule**. That is a computational status, not scientific approval or evidence of binding/expression.

For all 13 scored designs, confidence/reference agreement passed; 7/13 have `complex_plddt >0.85` and 5/13 have `iptm >0.50`. These counts are descriptive only.

A complete Adaptyv standard-profile assessment remains impossible from the reviewed artifacts: scRMSD, shape complementarity, interface dG, instability, GRAVY, and a consistently sourced current-model PAE-interaction metric were not all available. Tamarind fallback `i_pae`/`i_ptm` values must not be silently substituted for Boltz-2 confidence fields.

## 5. Required disposition

1. **Do not replace or rerank the CSV from this incomplete snapshot.** Seven scores are missing and the aggregate files are stale.
2. **Preserve the current audit's fallback label.** The CSV ordering is valid only as the declared `i_pae` fallback; the filename alone does not establish ipSAE ranking or scientific finality.
3. **Complete/reconcile all 20 scoring summaries and regenerate aggregate outputs before another ranking review.** Missing values must remain unknown, not failures.
4. **Obtain team/Tudor approval for the Boltz-2 prediction protocol and exact-metric interpretation.** The pinned scorer resolves the arithmetic definition, but not official-protocol equivalence or experimental suitability.
5. **Run a complete authorized QC review before submission.** In particular, the one current ipSAE-passing design is computationally priority-qualified only; the remaining designs and missing standard metrics cannot be decided by this review.
