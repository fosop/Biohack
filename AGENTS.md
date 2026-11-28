# Project agent guidance

## Tamarind safety rules

- Prefer Tamarind MCP tools where they exist; fall back to the REST API at `https://app.tamarind.bio/api/` only where MCP has no equivalent.
- Read the Tamarind API key from `TAMARIND_API_KEY`; never print or commit it.
- Never submit a job, even as a test. Show the payload and stop for manual user submission.
- Validate every payload first using the MCP validation tool when available, otherwise `POST /api/validate-job`.
- Never set `hotspotResidues` to empty/auto. Flag and stop if a payload lacks them.
- Never loosen filter thresholds or set `filterType` to `"relaxed"` to get designs through; push back if asked.
- Tamarind budget is tightly constrained (~200 jobs/month). BindCraft `numDesigns` spawns that many parallel jobs.

## Tamarind REST gotchas

- Paths need `/api/`: `POST /submit-job` is 404; `POST /api/submit-job` works.
- `GET /api/jobs?jobName=<name>` returns the job row directly, with no `"jobs"` wrapper.
- HTTP 403 means organization or team budget exceeded, not necessarily an authentication failure.
- `GET /tools.json?type=bindcraft` needs no authentication.
- BindCraft `binderLengthRange` must be a `"min,max"` string (for example `"70,120"`); a JSON list is rejected.
- On the current Free tier, BindCraft validation rejects `maxRunTime` above 4 hours instead of silently mutating it.

## Scientific-boundary rule

Target structure preparation and epitope selection are scientific decisions made by the user's team. Do not fill those in unless the user explicitly provides them.
