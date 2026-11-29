# Devin Primary Engineering Evidence Recovery

**Recovery snapshot:** 2026-11-29T01:20:23Z  
**Workspace:** `<workspace>` (`team-sync` branch)  
**Devin Desktop:** 3.15.14; embedded Devin CLI: 3000.15.14 (`cfa79668e1a5`)  
**Scope:** administrative session metadata, engineering provenance, verification records, and usage-evidence availability for the Cognition bounty submission.

This is an evidence-recovery report, not a new scientific analysis, pipeline run, implementation review, or reproduction. No molecular sequences, structure contents, candidate-level result rows, credentials, authentication stores, application-database exports, or unrestricted conversation histories are included. `sessions.db` was not inspected. No job was submitted.

## 1. Executive finding

The recoverable local evidence establishes that multiple Devin Desktop/CLI sessions existed in this workspace on 2026-11-28 and 2026-11-29, their display titles, local working directory, creation timestamps, and last-activity timestamps. It also establishes that source files and aggregate result artifacts existed at particular times and that five commits are present on `team-sync`, with the remote branch currently matching local `HEAD` (`2fa06ad06307ca7361e03d068ef1025764d7739e`).

The recovered evidence does **not** close the primary-evidence gaps identified by the audit:

- Historical per-session model identity, reasoning effort, token/credit/ACU consumption, and completion timestamps were not present in the non-interactive local session list.
- No ATIF conversation exports or raw test transcripts were found.
- No OpenTelemetry endpoint is configured in the current user configuration, so no historical local OTLP metrics/events are available from that mechanism.
- Commit/authorship attribution remains self-reported: the engineering commits are unsigned, are authored and committed by the user account, and use text subject/trailers rather than cryptographic or provider-verified Devin attribution.
- Temporal overlap between sessions, files, artifacts, and commits is corroborating context only; it is not proof that a particular session produced a particular file or commit.

## 2. Methods and access paths investigated

### Methods used here

| Method | What was recovered | Boundary |
|---|---|---|
| Embedded official CLI: `devin list --format json` | Session IDs, display titles, workspace path, last-activity Unix timestamps for sessions in the current directory | No creation time, model, reasoning effort, token/ACU usage, completion state, or full title where the CLI display truncates it |
| Official Devin CLI/Desktop documentation | Documented recovery paths for `/session-stats`, `/usage`, `--export`, OpenTelemetry, Desktop usage pages, Agent Command Center, Session Insights, Analytics API v2, and Cloud v3 session APIs | Documentation shows what can be recovered; it does not itself supply historical records |
| Read-only scan of documented CLI log files | Only lines matching `Created new session: <id>` and `Saved <n> message nodes for session <id>` were used to derive creation and last-save timestamps | Log schema is not a stable export format. Prompts, tool inputs, file contents, and conversation content were not exported or inventoryed |
| Non-secret user-config check | `agent.model` absent; `agent.pinned_models` absent; no `otel` block or OTLP endpoint present | Current config only; it cannot prove what configuration existed during earlier sessions |
| Git object inspection and remote-ref check | Commit hashes, timestamps, subjects/trailers, author/committer role, signature status, branch state, and remote `team-sync` hash | Git metadata does not prove which human or agent typed the changes; unsigned commits cannot cryptographically establish authorship |
| Aggregate artifact metadata extraction | Aggregate counts, start/finish timestamps, artifact latencies, file sizes, modification times, and SHA-256 hashes | Aggregate metadata only; no sequence, structure, or candidate-level rows exported |
| Pytest/Ruff cache inspection | Test node IDs, cache timestamps, absence/presence of cache files | Cache files are not test transcripts and do not preserve stdout/stderr, exit codes, or a complete pass/fail record |

### Documented official recovery paths

| Evidence need | Official path | Recovery status in this workspace |
|---|---|---|
| Local session list | `devin list --format json` in the project directory; or `/ls` / `/resume` inside an interactive session | Used successfully. Output is metadata-only but sparse |
| Per-session model and usage | Resume or open the session and run `/session-stats` (alias `/stats`); `/usage` gives the thinner credit/ACU summary | Not recovered non-interactively. Manual steps are given in §6 |
| Devin Desktop session navigation | Open the Agent Command Center; use the agent sidebar to filter, sort, group, rename, or select workspace sessions | Manual UI interaction required; no automated UI capture was available in this recovery session |
| Aggregate account usage | Desktop status-bar widget → settings panel → **Plan Info**; or `Settings > Usage & limits` / plan page. Enterprise admins: `Settings > Consumption`; organization admins: `Settings > Consumption Analytics` | Not accessed because account authentication and authorization are user-controlled |
| Session Insights for completed supported sessions | Open session menu (`⋯` at the right end of the session top bar) → **Session insights**; enterprise UI may also show a session-size chip | Potentially useful for supported/cloud sessions, but no `devin-…` cloud session IDs were recovered for these local sessions |
| Desktop Analytics API v2 | `GET https://server.codeium.com/api/v2beta/analytics/consumption`, `output`, or `tools` with bearer authentication; supports grouping by session/model/IDE/OS according to the documentation | Not called. Requires a service key or service-user API key; credentials were not inspected or exported |
| Cloud v3 session metadata and consumption | `GET /v3/enterprise/sessions/{devin_id}`, `GET /v3/enterprise/sessions/insights`, and `GET /v3/enterprise/consumption/daily/sessions/{session_id}` | Not applicable/verified for the recovered adjective-noun local session IDs; these endpoints expect `devin-…` IDs and enterprise permissions |
| Future OTLP telemetry | Configure `otel.endpoint` in the user config, preferably with `disable_user_prompt_logging=true` and `disable_tool_logging=true` | Prospective only; current config has no OTLP endpoint, so it cannot recover historical telemetry |
| Conversation export | Start future CLI sessions with `--export [PATH]` to write ATIF after each turn | Prospective only; no ATIF/export files were found, and unrestricted transcript export is outside this report's scope |

Official documentation consulted:

- [Devin CLI Commands & Flags](https://docs.devin.ai/cli/reference/commands) — `devin list`, `--export`, `/usage`, `/session-stats`, resume semantics, and session-statistics behavior.
- [Devin CLI Essential Commands](https://docs.devin.ai/cli/essential-commands) — session history, `/resume`, `/ls`, and local/cloud session commands.
- [Devin Cloud in the Devin CLI](https://docs.devin.ai/cli/cloud) — cloud-session IDs/URLs, resume behavior, and `/open desktop` distinction.
- [Devin CLI OpenTelemetry monitoring](https://docs.devin.ai/cli/reference/otel) — opt-in session metrics/events, `session.id`, token metrics, model attributes, and privacy controls.
- [Devin CLI Troubleshooting](https://docs.devin.ai/cli/troubleshooting) — documented per-run CLI log locations and sensitivity warning.
- [Agent Command Center](https://docs.devin.ai/desktop/agent-command-center) — local/cloud agent sidebar and workspace-session navigation in Devin Desktop.
- [Plans and Usage](https://docs.devin.ai/desktop/accounts/usage) — Desktop Plan Info, Settings usage pages, and enterprise consumption pages.
- [Session Insights](https://docs.devin.ai/product-guides/session-insights) — session-menu navigation, ACU/on-demand usage, message counts, session size, and category metrics.
- [Analytics API v2](https://docs.devin.ai/desktop/accounts/api-reference/analytics-v2-introduction), [Get Consumption](https://docs.devin.ai/desktop/accounts/api-reference/get-consumption), [Get Output](https://docs.devin.ai/desktop/accounts/api-reference/get-output), and [Get Tools](https://docs.devin.ai/desktop/accounts/api-reference/get-tools) — authenticated local-agent analytics and grouping dimensions.
- [Get session details](https://docs.devin.ai/api-reference/v3/sessions/get-enterprise-session), [List sessions with insights](https://docs.devin.ai/api-reference/v3/sessions/enterprise-sessions-insights), and [Get Session Daily Consumption](https://docs.devin.ai/api-reference/v3/consumption/consumption-daily-sessions) — enterprise cloud-session metadata and consumption APIs.

## 3. Evidence classification key

| Label | Meaning here |
|---|---|
| **primary** | Directly observed output of an official application command, application-generated log line, Git object/remote check, or platform-generated artifact. “Primary” is limited to the fact directly recorded; it does not imply independent verification of attribution or correctness |
| **self-reported** | A statement in a commit message, documentation narrative, runtime context, user/team account, or generated title that asserts authorship, task content, model, or outcome without independent proof |
| **artifact-corroborated** | A file, hash, timestamp, cache, or aggregate artifact consistent with an event but insufficient to identify the actor or reproduce the event |
| **independently verified** | Checked against an external or independent source during this recovery. In this report, that status is limited to narrow facts such as the remote Git ref matching local `HEAD`; it does not extend to Devin attribution, pipeline execution, or scientific validity |

## 4. Evidence inventory

### 4.1 Environment evidence

| Observation | Value | Source | Classification |
|---|---|---|---|
| Devin Desktop product version | 3.15.14 | `Devin.exe` version metadata | primary |
| Embedded Devin CLI version | 3000.15.14 (`cfa79668e1a5`) | `devin.exe version` | primary |
| Session execution surface | Local Devin Desktop/CLI sessions on Windows in `<workspace>`; no cloud `devin-…` session IDs recovered | `devin list --format json`; current runtime metadata | primary for local session records; not evidence that compute workloads ran locally |
| Current recovery-session model | Runtime context reports `SWE-2.1 High` | current runtime context only; no `/session-stats` export | self-reported / platform-reported, not independently verified |
| OTLP telemetry configuration | No `otel` endpoint configured; prompt/tool logging settings not applicable because export is inactive | non-secret config key check | primary for current config; missing for historical telemetry |

### 4.2 Verification-record key used below

| Key | Existing record | Boundary |
|---|---|---|
| V0 | No verification record identified in the recovered administrative evidence | Does not mean no verification occurred; only that no record was recovered |
| V1 | `.pytest_cache/v/cache/nodeids`, modified 2026-11-28T21:11:38Z, lists 22 test node IDs for `test_novelty_sidecar.py` and `test_score_patch_contacts.py`; no `lastfailed` file exists | Collection/cache metadata only; no stdout/stderr, exit code, duration, actor, or definitive pass/fail transcript |
| V2 | `results/modal_eval_synthetic/modal_eval_summary.json`: synthetic run, 2 inputs, started 2026-11-28T21:11:02Z, finished 2026-11-28T21:11:26Z, status `PROCESSED`, zero error entries | Artifact-corroborated execution summary; no raw terminal transcript or provider log |
| V3 | `results/site1_trajectories_eval/modal_eval_summary.json`: non-synthetic 55 inputs, started 2026-11-29T00:19:57Z, finished 2026-11-29T00:21:47Z, `pipeline_wall_seconds=110.15304612`, status `PROCESSED`, zero error entries | Aggregate artifact only; not provider telemetry, not independent reproduction, not scientific validation |
| V4 | `results/site1_trajectories_diversity/diversity_summary.json`, modified 2026-11-29T00:22:24Z, wall-clock field 22.69798 seconds | Aggregate artifact only; no raw transcript/provider log |
| V5 | `results/site1_trajectory_failure_summary.json`, generated 2026-11-29T00:23:56Z; high-level labels include `software_success=true` and scientific status requiring manual review | Diagnostic aggregate only; contains no proof of actor or scientific success |
| V6 | `external/audit_results.json`, created 2026-11-29T00:21:59Z, status `ok`, wall time 0.027739 seconds; `external/README_INTEGRATION.md` reports static checks, synthetic checks, and recalculation outputs | README is narrative evidence, not raw stdout/stderr or independent transcript |
| V7 | `results/site1_trajectories/download_manifest.json` created 2026-11-29T00:19:16Z with 115 file entries; `results/site3_trajectories/download_manifest.json` created 2026-11-29T00:57:30Z with 93 file entries | File inventory/hash artifacts only |
| V8 | `results/provenance.jsonl` contains 9 validation records dated 2026-11-28T17:45:12Z through 2026-11-28T18:01:20Z | Tamarind validation-response provenance only; no job submission or execution evidence |
| V9 | Ruff cache entries modified 2026-11-29T00:22:42Z and 2026-11-29T00:58:22Z | Cache existence only; no command line, stdout/stderr, exit code, or actor |

### 4.3 Git evidence key used below

| Key | Commit | Commit time (UTC) | Attribution text in commit object | Signature/remote status |
|---|---|---:|---|---|
| G1 | `aefb39967ec95e87b4b79b8a0836c2602ed9437c` | 2026-11-28T18:35:57Z | No Devin trailer in commit body | Unsigned (`N`); ancestor of remote `team-sync` HEAD |
| G2 | `1cbe00c213d0e65947fc86e1bb28661fcaab5bec` | 2026-11-28T19:46:02Z | `Generated with [Devin]` and `Co-Authored-By: Devin` trailer | Unsigned (`N`); ancestor of remote `team-sync` HEAD |
| G3 | `2261965a6aca7dfa8ed00938a4c75a59eab48d24` | 2026-11-28T19:58:00Z | `Generated with [Devin]` and `Co-Authored-By: Devin` trailer | Unsigned (`N`); ancestor of remote `team-sync` HEAD |
| G4 | `d8387b5870107f13c099e92d0de3f5f2832cca0d` | 2026-11-28T20:34:56Z | `Generated with [Devin]` and `Co-Authored-By: Devin` trailer | Unsigned (`N`); ancestor of remote `team-sync` HEAD |
| G5 | `2fa06ad06307ca7361e03d068ef1025764d7739e` | 2026-11-29T01:01:36Z | Subject says “generated by Devin”; no `Generated with` or `Co-Authored-By` trailer in body | Unsigned (`N`); remote `team-sync` exactly matches this hash |

For G1–G5, Git author and committer are the user account (email redacted here). The remote check was `origin/team-sync = 2fa06ad06307ca7361e03d068ef1025764d7739e`, matching local `HEAD`. This independently corroborates the current remote branch state, not commit authorship, push time, or Devin session linkage.

### 4.4 Local Devin session inventory

Timestamp source: creation is the first application-log `Created new session` line; completion is not recorded, so the table shows the official CLI `last_activity_at` value as a proxy. Session titles are application display titles; titles ending in `...` were already truncated in the CLI output. Task categories are administrative labels inferred from titles, not official Session Insights classifications. Verification and Git references are time/task correlations only.

| Session ID and title | Created UTC | Completion/last activity UTC | Environment | Model / reasoning effort | High-level task category | Verification records | Git correlations | Usage / consumption | Source and classification |
|---|---|---|---|---|---|---|---|---|---|
| `gray-figure` — Recover Devin Session Metadata and Prepare a Redacted Evidence Inventory | 2026-11-29T01:10:59Z | active at snapshot; last activity 2026-11-29T01:18:48Z | Local Desktop/CLI, Windows | `SWE-2.1 High` reported by current runtime only | Evidence recovery / documentation | V0 | none | Not recovered | primary for ID/title/timestamps; model self-reported |
| `evanescent-scale` — Compile a Redacted Register of Existing Provider-Side Usage Evidence | 2026-11-29T01:13:43Z | active at snapshot; last activity 2026-11-29T01:18:46Z | Local Desktop/CLI, Windows | not recovered | Evidence recovery / usage documentation | V0 | none | Not recovered | primary for ID/title/timestamps; concurrent session scope not independently established |
| `fancy-flute` — Update Cognition Bounty Submission with Seven-Dimension Evaluation and Evidence | 2026-11-29T00:38:25Z | no completion timestamp; last activity 2026-11-29T01:02:44Z | Local Desktop/CLI, Windows | not recovered | Documentation revision / evidence correction | V0 | G5 time-overlap | Not recovered | primary for session metadata; commit correlation artifact-corroborated only |
| `deciduous-animal` — Build a detached Modal orchestrator for Tamarind jobs and downstream evaluations | 2026-11-28T21:31:13Z | no completion timestamp; last activity 2026-11-29T00:58:30Z | Local Desktop/CLI, Windows | not recovered | Pipeline orchestration implementation | V3,V4,V5,V7,V9 time-correlated | none | Not recovered | primary session metadata; artifact links are temporal corroboration only |
| `purrfect-verbena` — Audit Devin’s Engineering Contributions and Verification Evidence | 2026-11-29T00:40:14Z | no completion timestamp; last activity 2026-11-29T00:50:16Z | Local Desktop/CLI, Windows | not recovered | Engineering audit / evidence review | V0 | none | Not recovered | primary session metadata; not proven to be the external “Thread 9” reviewer |
| `tinted-culotte` — Isolated Integration and Benchmarking of Yige and Dario Pipelines | 2026-11-28T22:26:56Z | no completion timestamp; last activity 2026-11-29T00:22:52Z | Local Desktop/CLI, Windows | not recovered | External integration / benchmarking attempt | V3,V4,V6,V9 time-correlated | none | Not recovered | primary session metadata; artifact links are temporal corroboration only |
| `butternut-battery` — Scientific Claims and Methodology Audit for ForgeFold Labs Presentation | 2026-11-28T22:33:18Z | no completion timestamp; last activity 2026-11-29T00:21:14Z | Local Desktop/CLI, Windows | not recovered | Documentation/methodology audit | V0 | none | Not recovered | primary session metadata; no session-aligned verification record recovered |
| `ionized-cucumber` — Stage and Validate Hantaan GC A5 Epitope Campaign Payload (Do Not Submit) | 2026-11-28T21:29:52Z | no completion timestamp; last activity 2026-11-28T21:55:52Z | Local Desktop/CLI, Windows | not recovered | Validation preparation / no-submit guardrail | V0 | none | Not recovered | primary session metadata |
| `branch-sherbet` — Build Modal Pipeline for Miniprotein Sequence and Structural Diversity Selection | 2026-11-28T21:02:26Z | no completion timestamp; last activity 2026-11-28T21:22:43Z | Local Desktop/CLI, Windows | not recovered | Diversity pipeline implementation | V1,V2 time-correlated | none | Not recovered | primary session metadata; artifact links are temporal corroboration only |
| `impartial-foxtrot` — Design a Modal-based end-to-end miniprotein binder evaluation pipeline with Fold... | 2026-11-28T20:59:09Z | no completion timestamp; last activity 2026-11-28T21:21:42Z | Local Desktop/CLI, Windows | not recovered | Evaluation pipeline design/implementation | V1,V2 time-correlated | none | Not recovered | primary session metadata; full title not recovered from CLI output |
| `electric-billboard` — ForgeFold Labs Spinout Potential Pitch Narrative for Adaptyv Bio Hackathon | 2026-11-28T21:06:25Z | no completion timestamp; last activity 2026-11-28T21:18:40Z | Local Desktop/CLI, Windows | not recovered | Pitch/documentation drafting | V0 | none | Not recovered | primary session metadata |
| `legend-kryptops` — Refresh Tamarind API setup, upload structure, and validate payloads | 2026-11-28T18:44:50Z | no completion timestamp; last activity 2026-11-28T20:35:56Z | Local Desktop/CLI, Windows | not recovered | API setup / validation support | V0 | G2,G3,G4 time-overlap | Not recovered | primary session metadata; commit correlation artifact-corroborated only |
| `almond-creature` — Determine Which Chain Contains the GC Antigen | 2026-11-28T19:42:53Z | no completion timestamp; last activity 2026-11-28T20:19:58Z | Local Desktop/CLI, Windows | not recovered | Target-analysis support | V0 | G2,G3 time-overlap | Not recovered | primary session metadata; scientific content not inventoryed |
| `equinox-kettledrum` — Inventory Team CSV, FASTA, and PDB Files and Build Unified Sequence Table | 2026-11-28T18:28:29Z | no completion timestamp; last activity 2026-11-28T18:36:07Z | Local Desktop/CLI, Windows | not recovered | Data inventory / table construction | V0 | G1 time-overlap | Not recovered | primary session metadata; sequence contents not inventoryed |
| `seen-algebra` — Prepare Tamarind structure uploads and validate updated payloads without submitt... | 2026-11-28T18:33:04Z | no completion timestamp; last activity 2026-11-28T18:35:14Z | Local Desktop/CLI, Windows | not recovered | Validation preparation / no-submit guardrail | V0 | none | Not recovered | primary session metadata; full title not recovered from CLI output |
| `valley-insect` — Analyze Hantaan Gc Structures and Candidate Epitope Sites | 2026-11-28T18:12:37Z | no completion timestamp; last activity 2026-11-28T18:28:11Z | Local Desktop/CLI, Windows | not recovered | Structural-analysis support | V0 | none | Not recovered | primary session metadata; scientific content not inventoryed |
| `equable-rhubarb` — Local Structural Analysis of Hantaan Gc Targets 5LJY and 5LJZ | 2026-11-28T18:11:43Z | no completion timestamp; last activity 2026-11-28T18:12:28Z | Local Desktop/CLI, Windows | not recovered | Structural-analysis support | V0 | none | Not recovered | primary session metadata; scientific content not inventoryed |
| `onyx-thrill` — Prepare and compare Hantaan Gc structures 5LJY and 5LJZ for target selection | 2026-11-28T18:09:29Z | no completion timestamp; last activity 2026-11-28T18:11:34Z | Local Desktop/CLI, Windows | not recovered | Target preparation/comparison support | V0 | none | Not recovered | primary session metadata; scientific content not inventoryed |
| `brook-crime` — Build Tamarind Validation, Estimation, and Result-Parsing Tools—No Submission | 2026-11-28T17:35:23Z | no completion timestamp; last activity 2026-11-28T18:02:24Z | Local Desktop/CLI, Windows | not recovered | Validation/estimation tooling | V8 time-correlated | none | Not recovered | primary session metadata; validation provenance is artifact-corroborated |
| `pickle-foundation` — Connect to Tamarind Bio MCP Server and Verify the Test Tool | 2026-11-28T17:10:43Z | no completion timestamp; last activity 2026-11-28T17:34:13Z | Local Desktop/CLI, Windows | not recovered | Integration/connectivity verification | V0 | none | Not recovered | primary session metadata |
| `hyper-arithmetic` — Reproducible Modal Monte Carlo Benchmark for Pi Estimation | 2026-11-28T15:56:19Z | no completion timestamp; last activity 2026-11-28T16:51:21Z | Local Desktop/CLI, Windows; workload may have used Modal but provider telemetry is absent | not recovered | Cloud-compute benchmark / reproducibility test | V0 | none | Not recovered | primary session metadata; no Modal usage export |
| `discovered-fountain` — Create ForgeFold Labs Hackathon Video Plan and Recording Checklist | 2026-11-28T16:48:37Z | no completion timestamp; last activity 2026-11-28T16:49:50Z | Local Desktop/CLI, Windows | not recovered | Documentation/presentation planning | V0 | none | Not recovered | primary session metadata |
| `wooden-twister` — Extract hackathon submission requirements and create a referenced checklist | 2026-11-28T16:08:43Z | no completion timestamp; last activity 2026-11-28T16:30:59Z | Local Desktop/CLI, Windows | not recovered | Requirements/documentation extraction | V0 | none | Not recovered | primary session metadata |
| `eight-jacket` — Run independent acceptance tests against the citation verifier and document comp... | 2026-11-28T14:11:29Z | no completion timestamp; last activity 2026-11-28T14:22:42Z | Local Desktop/CLI, Windows | not recovered | Acceptance testing / documentation | V0 | none | Not recovered | primary session metadata; full title and test transcript not recovered |
| `spectacled-naranja` — Develop Independent Tests for a Scientific Citation Verification Utility | 2026-11-28T12:49:25Z | no completion timestamp; last activity 2026-11-28T14:06:06Z | Local Desktop/CLI, Windows | not recovered | Test development | V0 | none | Not recovered | primary session metadata; test transcript not recovered |

### 4.5 File and artifact timing correlations

These file modification times are consistent with work occurring near the listed sessions, but they do not identify the actor and are not immutable provenance.

| File/artifact | Modified or embedded time UTC | Time-correlated session(s) | Classification |
|---|---:|---|---|
| `modal_diversity.py` | modified 2026-11-28T21:13:39Z | `branch-sherbet`, `impartial-foxtrot`, `electric-billboard` overlap; semantic correlation strongest with diversity-pipeline title | artifact-corroborated |
| `modal_orchestrator.py` | modified 2026-11-28T21:57:36Z | `deciduous-animal` active | artifact-corroborated |
| `modal_eval.py` | modified 2026-11-29T00:58:11Z | `deciduous-animal` near end | artifact-corroborated |
| `external/audit_qc.py` | modified 2026-11-29T00:21:56Z | `tinted-culotte`, `butternut-battery`, `deciduous-animal` overlap | artifact-corroborated |
| `docs/COGNITION_BOUNTY_SUBMISSION.md` | modified 2026-11-29T01:02:33Z | `fancy-flute` near end | artifact-corroborated |
| `docs/COGNITION_BOUNTY_SUBMISSION_CHANGELOG.md` | modified 2026-11-29T01:02:35Z | `fancy-flute` near end | artifact-corroborated |

### 4.6 Hash manifest

A non-content hash manifest was created at [`docs/devin_evidence_sha256_manifest.json`](devin_evidence_sha256_manifest.json). It contains SHA-256 hashes, byte sizes, and modification times for source files, documentation, tests, aggregate summaries, validation-provenance records, manifests, and the pytest node-ID cache. It intentionally contains no molecular sequences, structure contents, candidate rows, credentials, or transcript text.

## 5. Missing-evidence register

| Missing evidence | Current status | Why it matters | Documented recovery route |
|---|---|---|---|
| Full session titles where CLI truncates them | `impartial-foxtrot`, `seen-algebra`, and `eight-jacket` titles are truncated in `devin list` output | Prevents exact administrative titling | Open each session in Agent Command Center and record the full title without opening/copying transcript content |
| Completion timestamps | Not present in `devin list`; last activity is only a proxy | Cannot compute exact session duration or prove completion | `/session-stats`, Session Insights, or server-side analytics/API where supported |
| Historical model identity and reasoning effort | Absent for all sessions except current runtime's unsupported `SWE-2.1 High` report | Required for attribution and reproducibility | Resume/open each session and run `/session-stats`; record the server-reported `Model` row and by-model chart |
| Token/credit/ACU consumption per session | No local export or screenshot found; OTLP not configured; Analytics API not queried | Required for efficiency/resource-consumption claims | `/session-stats` per session; Desktop usage pages; Analytics API v2 grouped by `session` and `model_uid` |
| Cloud session identifiers | No `devin-…` cloud IDs recovered; all recovered IDs are local adjective-noun IDs | Prevents use of cloud v3 session/consumption endpoints for these records | If cloud sessions exist, record URLs/IDs from Agent Command Center or the web app, then use v3 APIs with proper permissions |
| Raw test transcripts | Not found. Pytest node IDs and Ruff cache files exist but lack stdout/stderr and exit codes | Cannot prove tests passed or exactly what ran | Preserve future terminal output with command, exit code, start/finish time, environment, and immutable source revision |
| ATIF conversation exports | None found; `--export` is prospective | Cannot reconstruct ordered edits, approvals, or prompts | Use `--export` for future evidence-approved sessions; redact or avoid sensitive content |
| Human approval/edit events | Not available in recovered metadata | Required to assess autonomy and oversight | Future OTel events with content logging disabled, `/session-stats`, controlled exports, or platform audit logs if available |
| Thread 9 reviewer session | No session ID, model, prompt, tool calls, or raw transcript linked | The reviewer remains a reported secondary AI audit, not independently reconstructed evidence | Recover from the reviewer platform using that platform's official export/metadata mechanism |
| Modal provider execution telemetry | No app/function/task IDs, exported logs, actual concurrency, cost, or billing records found | Local summaries cannot be provider-corroborated | Export Modal dashboard/app/function logs and usage/billing records manually, redacting inputs and candidate data |
| Tamarind job-status/execution records | Only validation-response provenance was recovered; no job submission or execution export | Validation does not establish job execution | Export job status/history manually where permitted; do not submit jobs for evidence creation |
| Immutable artifact-to-source linkage | Several relevant files were untracked/uncommitted during the audit; current working tree still has uncommitted/untracked documentation | Cannot tie every artifact to an exact source revision | Commit or hash source and artifacts at run time; record commit hash, dirty-tree state, and input/output hashes in run metadata |
| Cryptographic authorship evidence | Engineering commits are unsigned; author/committer are the user account; Devin trailers are text | Commit trailers are self-reported attribution, not independent proof | Use signed commits plus provider-side session/action logs in future |
| Statistical independence of multi-agent review | No evidence that reviewer models/sessions were independent | Multi-agent review cannot be treated as independent replication | Use distinct providers/accounts, clean environments, documented prompts/models, and independent reruns if this claim is needed |

## 6. Exact manual recovery steps for the user

### 6.1 Preserve the current sparse session list before resuming anything

From the repository root in PowerShell:

```powershell
$devin = "C:\Users\Don\AppData\Local\Programs\Devin\resources\app\extensions\windsurf\devin\bin\devin.exe"
& $devin list --format json | Out-File -Encoding utf8 devin-session-list-raw.json
```

Redact `working_directory` and any personal path components before sharing. Do not edit session IDs, timestamps, or titles.

### 6.2 Recover per-session model and usage without opening transcript content

Option A — Devin Desktop:

1. Open Devin Desktop.
2. Switch to the **Agent Command Center**.
3. In the agent sidebar, select the session by title/ID. If it is greyed out or locked, wait until the agent finishes.
4. In the session input, type `/session-stats` and send it. If only a summary is needed, type `/usage`.
5. Record only these administrative fields: session ID/title, server-reported `Model`, reasoning/mode label if shown, credits/ACUs, token rows, agent messages, turn continuations, and per-model totals.
6. Do not copy prompt text, assistant responses, file diffs, molecular data, or tool outputs.
7. Repeat for each session. Record the date/time and CLI/Desktop version used for the collection.

Option B — terminal CLI:

```powershell
& $devin -r "SESSION_ID_HERE"
# inside the interactive session, type:
/session-stats
```

Important: resuming a session may update its last-activity metadata. Preserve `devin list --format json` first.

### 6.3 Recover aggregate account usage

1. In Devin Desktop, click the Devin Desktop widget on the status bar.
2. Open the settings panel and select **Plan Info**.
3. Alternatively open `Settings > Usage & limits` or the plan page after authentication.
4. Enterprise admins can open `Settings > Consumption`; organization admins can open `Settings > Consumption Analytics`.
5. Export or screenshot only aggregate administrative usage. Redact names/emails and do not include project prompts or content.

### 6.4 Recover Analytics API evidence manually

Only a user/administrator should create or use credentials. Do not place keys in the repository or evidence package.

Documented endpoints:

```text
GET https://server.codeium.com/api/v2beta/analytics/consumption
GET https://server.codeium.com/api/v2beta/analytics/output?metric=loc_inserted,loc_deleted
GET https://server.codeium.com/api/v2beta/analytics/tools?metric=calls
```

Recommended redacted query dimensions for the bounty window:

- `start_date=2026-11-28`, `end_date=2026-11-29`, `product=agent`
- consumption: `granularity=daily`, `group_by=session` and, where supported, `model_uid`
- output: `group_by=session,source`
- tools: `group_by=tool,model_uid,ide,os`

Use a Devin service-user API key with **Use Local Analytics API** or a Windsurf service key with **Analytics Read**. Redact `user_email`, authorization headers, and key material. Note that the API is hourly aggregated and rate-limited; it is not real-time telemetry.

### 6.5 Recover Cloud/Session Insights evidence if cloud sessions exist

1. Open the cloud session in the web app or Devin Desktop.
2. Click the session menu (`⋯`) at the right end of the session top bar.
3. Select **Session insights**.
4. Record ACU/on-demand usage, user-message count, session size, category, status, created/updated timestamps, and URL/session ID.
5. For enterprise API recovery, use only sessions with `devin-…` IDs and the documented v3 endpoints with appropriate `ViewAccountSessions`/`ViewAccountConsumption` permissions.

## 7. Proposed redacted sponsor-evidence package

The package should contain administrative evidence and hashes, not unrestricted project content.

### Include

1. `docs/DEVIN_PRIMARY_EVIDENCE_RECOVERY.md` — this inventory and missing-evidence register.
2. `docs/devin_evidence_sha256_manifest.json` — hashes and metadata for non-sensitive evidence files.
3. `devin-session-list-redacted.json` — manual export from step 6.1 with local paths redacted.
4. `devin-session-stats-redacted.md` or screenshots — manually collected `/session-stats` results limited to model, reasoning/mode, token/credit/ACU rows, message counts, and timestamps.
5. `git-evidence-redacted.txt` — commit hashes, timestamps, subjects/trailers, unsigned status, branch comparison, and remote-ref output with emails redacted.
6. `aggregate-artifact-evidence-redacted.json` — aggregate counts, start/finish timestamps, latencies, status labels, artifact hashes, and input manifest hashes only.
7. Official-method appendix — the exact navigation/API steps in §6 plus access date and Devin/Desktop versions.
8. A chain-of-custody note — who collected each item, when, on which machine/account, and what redactions were applied.

### Exclude

- Molecular sequences, PDB/CIF/mmCIF contents, candidate-level CSV rows, structure images, epitope/residue-level scientific details, or workflow payloads.
- Full chat transcripts, prompts, assistant responses, unrestricted tool logs, or ATIF exports.
- API keys, service keys, bearer tokens, cookies, authentication stores, `sessions.db`, SQLite WAL/SHM files, or database dumps.
- Personal email addresses, account identifiers beyond what is strictly necessary, local usernames/paths, and organization identifiers unless the sponsor requires them and the user approves.
- Claims that commit trailers, timestamps, or artifact proximity independently prove Devin authorship or autonomous execution.

### Suggested evidence statement

> The sponsor package contains contemporaneous local session metadata, repository/object evidence, aggregate artifact metadata, and manually recovered usage statistics where available. Session IDs, timestamps, and resource metrics are presented as platform records for the limited facts they directly record. Git trailers and narrative labels are identified as self-reported attribution. Temporal correlations are not represented as proof of authorship, autonomy, execution, reproducibility, or scientific validity.

## 8. Bottom line

The strongest newly recovered primary administrative facts are the local session inventory, creation timestamps, versioned environment, unsigned commit/remote state, and aggregate artifact timing/hash records. The primary evidentiary gaps remain exactly where the audit predicted: model/usage telemetry, completion state, raw verification transcripts, provider-side execution records, immutable source-to-artifact linkage, and independent attribution. These gaps should be disclosed rather than filled by inference.
