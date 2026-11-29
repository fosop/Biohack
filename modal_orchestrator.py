"""Computationally automated Tamarind -> evaluation -> diversity orchestration.

Run from the repository root with TAMARIND_API_KEY set in the environment:

    modal run --detach modal_orchestrator.py

The default invocation validates and submits payloads/bindcraft_hantaan_gc_a5_scout.json.
To attach to an existing parent batch without submitting anything:

    modal run --detach modal_orchestrator.py --job-name hantaan-gc-a5-scout

Outputs persist in the forgefold-overnight-results Modal Volume under /results.
Completion timing is contingent on upstream jobs and infrastructure and is never
inferred from detached execution. SOFTWARE_SUCCESS records execution only.
SCIENTIFIC_SUCCESS remains unverified pending manual inspection, including when
artifacts are populated. Automation scales execution; it does not improve or
establish the truth of the methodology.
"""

from __future__ import annotations

import csv
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

import modal

import modal_diversity
import modal_eval
import tamarind_bindcraft as tamarind


if os.name == "nt":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

APP_NAME = "forgefold-overnight-orchestrator"
RESULTS_VOLUME_NAME = "forgefold-overnight-results"
VOLUME_ROOT = Path("/data")
RESULTS_ROOT = VOLUME_ROOT / "results"
INPUT_DIR = RESULTS_ROOT / "site1"
EVAL_OUTPUT_DIR = RESULTS_ROOT / "site1_eval"
DIVERSITY_OUTPUT_DIR = INPUT_DIR / "diversity"
SUMMARY_PATH = RESULTS_ROOT / "orchestrator_summary.json"
PROVENANCE_PATH = RESULTS_ROOT / "provenance.jsonl"
DEFAULT_PAYLOAD_PATH = "payloads/bindcraft_hantaan_gc_a5_scout.json"
COMPLETE_STATUSES = {"complete", "completed"}
FAILED_STATUSES = {
    "failed",
    "failure",
    "stopped",
    "deleted",
    "cancelled",
    "canceled",
    "error",
}
MAX_CONSECUTIVE_POLL_ERRORS = 3
ZERO_VALID_INPUTS_WARNING = (
    "WARNING: Execution succeeded but yielded zero valid scientific inputs. "
    "This is not evidence of failure or success."
)


class ZeroAcceptedDesignsError(RuntimeError):
    def __init__(self, audit: dict[str, Any]) -> None:
        super().__init__(
            "All downloaded final_design_stats.csv manifests contain zero accepted "
            "design rows; downstream execution was refused"
        )
        self.audit = audit


class NoValidScientificInputsError(RuntimeError):
    pass


app = modal.App(APP_NAME)
app.include(modal_eval.app)
app.include(modal_diversity.app)
results_volume = modal.Volume.from_name(
    RESULTS_VOLUME_NAME,
    create_if_missing=True,
    version=2,
)
tamarind_secret = (
    modal.Secret.from_local_environ([tamarind.API_KEY_ENV])
    if os.environ.get(tamarind.API_KEY_ENV)
    else modal.Secret.from_dict({})
)
orchestrator_image = (
    modal.Image.debian_slim(python_version="3.11")
    .add_local_python_source(
        "tamarind_bindcraft",
        "modal_eval",
        "modal_diversity",
        copy=True,
    )
    .add_local_file(
        Path(__file__).with_name("score_patch_contacts.py"),
        "/root/score_patch_contacts.py",
        copy=True,
    )
    .add_local_file(
        Path(__file__).parent / "structures" / "patch_definitions.json",
        "/root/structures/patch_definitions.json",
        copy=True,
    )
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _log(message: str) -> None:
    print(f"{_utc_now()} {message}", flush=True)


def _status(row: Mapping[str, Any]) -> str:
    return str(row.get("JobStatus", "")).strip().casefold()


def _job_name(row: Mapping[str, Any]) -> str:
    return str(row.get("JobName") or row.get("jobName") or "<unnamed>")


def _display_path(path: Path) -> str:
    try:
        return path.relative_to(VOLUME_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _write_json(path: Path, value: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(f"{path.suffix}.{os.getpid()}.tmp")
    temporary.write_text(
        json.dumps(value, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary, path)


def _batch_snapshot(job_name: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    parent = tamarind.get_job(job_name)
    rows = tamarind.list_jobs_sequentially(
        batch=job_name,
        include_subjobs=True,
        limit=1000,
    )
    children = sorted(
        (
            row
            for row in rows
            if _job_name(row) != job_name
            and (
                row.get("Batch") == job_name
                or _job_name(row).startswith(f"{job_name}-")
            )
        ),
        key=_job_name,
    )
    return parent, children


def _failure_description(row: Mapping[str, Any]) -> str:
    detail = next(
        (
            row.get(key)
            for key in ("Error", "StopReason", "Message", "Detail")
            if row.get(key)
        ),
        "Tamarind returned no additional error detail",
    )
    return f"{_job_name(row)}: JobStatus={row.get('JobStatus')!r}; {detail}"


def wait_for_completion(
    job_name: str,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    previous_statuses: dict[str, str] = {}
    consecutive_errors = 0

    while True:
        try:
            parent, children = _batch_snapshot(job_name)
            consecutive_errors = 0
        except tamarind.TamarindError as exc:
            consecutive_errors += 1
            _log(
                f"Poll error {consecutive_errors}/{MAX_CONSECUTIVE_POLL_ERRORS} "
                f"for {job_name}: {type(exc).__name__}: {exc}"
            )
            if consecutive_errors >= MAX_CONSECUTIVE_POLL_ERRORS:
                raise RuntimeError(
                    f"TAMARIND_POLLING_FAILURE: {job_name!r} failed "
                    f"{consecutive_errors} times consecutively; last error="
                    f"{type(exc).__name__}: {exc}; no completion or scientific success is claimed"
                ) from exc
            time.sleep(300)
            continue

        rows = [parent, *children]
        for row in rows:
            name = _job_name(row)
            status = str(row.get("JobStatus", "UNKNOWN"))
            if previous_statuses.get(name) != status:
                _log(f"Status change: {name} -> {status}")
                previous_statuses[name] = status

        failures = [row for row in rows if _status(row) in FAILED_STATUSES]
        if failures:
            details = "; ".join(_failure_description(row) for row in failures)
            _log(f"Terminal Tamarind failure: {details}")
            raise RuntimeError(details)

        parent_complete = _status(parent) in COMPLETE_STATUSES
        children_complete = all(_status(row) in COMPLETE_STATUSES for row in children)
        if parent_complete and children_complete:
            _log(
                f"Tamarind batch complete: parent={job_name}, "
                f"completed_children={len(children)}"
            )
            return parent, children

        _log(
            f"Batch not complete: parent={parent.get('JobStatus', 'UNKNOWN')}, "
            f"children={len(children)}, next poll in 300 seconds"
        )
        time.sleep(300)


def _submit_payload(payload: Mapping[str, Any]) -> str:
    job_name = str(payload.get("jobName") or "").strip()
    if not job_name:
        raise ValueError("Submission payload requires a non-empty jobName")

    settings = payload.get("settings")
    if not isinstance(settings, Mapping):
        raise ValueError("Submission payload requires a settings object")
    hotspots = settings.get("hotspotResidues")
    if not hotspots:
        raise ValueError("hotspotResidues is missing or empty; refusing submission")
    hotspot_values = hotspots.values() if isinstance(hotspots, Mapping) else [hotspots]
    if any(
        value is None or str(value).strip().casefold() in {"", "auto", "automatic"}
        for value in hotspot_values
    ):
        raise ValueError("hotspotResidues contains empty/automatic values; refusing submission")
    if settings.get("filterType") == "relaxed":
        raise ValueError("filterType='relaxed' is forbidden; refusing submission")

    _log(f"Validating payload for {job_name}; no job has been submitted yet")
    validation = tamarind.validate(payload, provenance_path=PROVENANCE_PATH)
    results_volume.commit()
    if not validation.valid:
        raise RuntimeError(
            "Tamarind validation rejected the exact payload: "
            f"error={validation.raw_response.get('error')!r}, "
            f"mutatedFields={list(validation.mutated_fields)!r}, "
            f"diff={validation.diff!r}"
        )

    _log(
        f"Validation clean for {job_name}: payload_sha256={validation.payload_hash}; "
        f"numDesigns={settings.get('numDesigns')!r} parallel child jobs"
    )
    submitted = tamarind.submit(
        payload,
        confirm=True,
        provenance_path=PROVENANCE_PATH,
    )
    _log(
        "Tamarind submission accepted: "
        f"jobName={job_name}, HTTP={submitted.get('status_code')}"
    )
    return job_name


def _accepted_design_audit(job_name: str, paths: list[Path]) -> tuple[int, int]:
    manifests = [path for path in paths if path.name.casefold() == "final_design_stats.csv"]
    if not manifests:
        raise RuntimeError(
            f"UNRESOLVED_ACCEPTED_DESIGNS for {job_name}: no final_design_stats.csv "
            "manifest was extracted; refusing to infer accepted designs from file presence"
        )

    accepted_rows = 0
    for path in manifests:
        try:
            with path.open("r", encoding="utf-8-sig", newline="") as handle:
                reader = csv.DictReader(handle)
                if reader.fieldnames is None:
                    raise RuntimeError(f"Accepted-design manifest has no header: {path}")
                accepted_rows += sum(
                    any(str(value or "").strip() for value in row.values()) for row in reader
                )
        except (OSError, UnicodeError, csv.Error) as exc:
            raise RuntimeError(f"Could not validate accepted-design manifest {path}: {exc}") from exc
    return accepted_rows, len(manifests)


def _download_results(
    parent: Mapping[str, Any],
    children: list[dict[str, Any]],
) -> dict[str, Any]:
    completed_jobs = children or [dict(parent)]
    downloaded: dict[str, list[str]] = {}
    failures: dict[str, str] = {}
    pdb_count = 0
    accepted_design_rows = 0
    manifest_count = 0

    for row in completed_jobs:
        name = _job_name(row)
        try:
            paths = tamarind.fetch_results(name, output_root=INPUT_DIR)
            if not paths:
                raise RuntimeError(
                    f"EMPTY_INPUT_DIRECTORY: {name} yielded no extracted CSV/PDB files"
                )
            accepted, manifests = _accepted_design_audit(name, paths)
            accepted_design_rows += accepted
            manifest_count += manifests
            downloaded[name] = [_display_path(path) for path in paths]
            pdb_count += sum(path.suffix.lower() == ".pdb" for path in paths)
            _log(
                f"Downloaded {name}: {len(paths)} CSV/PDB files, "
                f"accepted_design_rows={accepted}; file presence is not scientific validation"
            )
        except Exception as exc:
            failures[name] = f"{type(exc).__name__}: {exc}"
            _log(f"Result retrieval or artifact audit failed for {name}: {failures[name]}")

    if failures:
        raise RuntimeError(
            "Tamarind result retrieval/preparation or accepted-design validation failed; "
            f"downstream stages were not started and no success is claimed: {failures!r}"
        )

    audit: dict[str, Any] = {
        "files_by_job": downloaded,
        "accepted_design_rows": accepted_design_rows,
        "pdb_file_count": pdb_count,
        "final_design_stats_files": manifest_count,
        "interpretation": (
            "Accepted rows are BindCraft manifest records, not experimentally validated "
            "designs; PDB files are candidate model inputs, not scientific results"
        ),
    }
    if accepted_design_rows == 0:
        _log(ZERO_VALID_INPUTS_WARNING)
        raise ZeroAcceptedDesignsError(audit)
    if pdb_count == 0:
        raise RuntimeError(
            f"EMPTY_INPUT_DIRECTORY: no PDB files were extracted under "
            f"{_display_path(INPUT_DIR)} despite accepted-design manifest rows; "
            "downstream stages were not started and no success is claimed"
        )

    _log(
        f"Extraction audit: accepted_design_rows={accepted_design_rows}, "
        f"pdb_files={pdb_count}, manifests={manifest_count}; manual inspection remains required"
    )
    results_volume.commit()
    return audit


def _csv_artifact_row_count(path: Path) -> int:
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None:
                raise RuntimeError(f"SOFTWARE_ARTIFACT_FAILURE: CSV has no header: {path}")
            return sum(1 for _ in reader)
    except (OSError, UnicodeError, csv.Error) as exc:
        raise RuntimeError(f"SOFTWARE_ARTIFACT_FAILURE: cannot parse {path}: {exc}") from exc


def _validate_json_artifact(path: Path) -> None:
    try:
        with path.open("r", encoding="utf-8") as handle:
            value = json.load(handle)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"SOFTWARE_ARTIFACT_FAILURE: cannot parse {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise RuntimeError(f"SOFTWARE_ARTIFACT_FAILURE: JSON summary is not an object: {path}")


def _run_downstream() -> dict[str, Any]:
    _log("Starting detached in-app equivalent of: modal run modal_eval.py --input-dir results/site1")
    evaluation = modal_eval._run_from_local(
        INPUT_DIR,
        EVAL_OUTPUT_DIR,
        {"synthetic_data": False},
    )
    results_volume.commit()
    eval_scale = evaluation["summary"]["scale"]
    _log(
        "Evaluation software execution returned: "
        f"inputs={eval_scale['input_count']}, "
        f"geometry_ok={eval_scale['geometry_ok_count']}, "
        f"foldseek_ok={eval_scale['foldseek_ok_count']}; this is not scientific validation"
    )

    _log(
        "Starting detached in-app equivalent of: modal run modal_diversity.py "
        "--input-dir results/site1 --output-dir results/site1/diversity"
    )
    args = modal_diversity.build_arg_parser().parse_args(
        [
            "--input-dir",
            str(INPUT_DIR),
            "--output-dir",
            str(DIVERSITY_OUTPUT_DIR),
        ]
    )
    diversity = modal_diversity._execute_pipeline(args, aggregate_remotely=True)
    modal_diversity.write_outputs(diversity, DIVERSITY_OUTPUT_DIR)
    results_volume.commit()
    diversity_summary = diversity["summary"]
    _log(
        "Diversity software execution returned: "
        f"inputs={diversity_summary['n_total_inputs']}, "
        f"parse_valid_inputs={diversity_summary['n_valid_designs']}, "
        f"selected={diversity_summary['n_selected']}; selection is not scientific validation"
    )

    output_files = [
        EVAL_OUTPUT_DIR / "geometry_site1.csv",
        EVAL_OUTPUT_DIR / "foldseek_novelty.csv",
        EVAL_OUTPUT_DIR / "modal_eval_merged.csv",
        EVAL_OUTPUT_DIR / "hbond_pairs.csv",
        EVAL_OUTPUT_DIR / "modal_eval_summary.json",
        DIVERSITY_OUTPUT_DIR / "diversity_assignments.csv",
        DIVERSITY_OUTPUT_DIR / "diversity_summary.json",
    ]
    missing_or_empty = [
        str(path) for path in output_files if not path.is_file() or path.stat().st_size == 0
    ]
    if missing_or_empty:
        raise RuntimeError(
            "SOFTWARE_ARTIFACT_FAILURE: downstream stages did not produce nonempty "
            f"expected files: {missing_or_empty}"
        )

    csv_rows = {path.name: _csv_artifact_row_count(path) for path in output_files if path.suffix == ".csv"}
    for path in output_files:
        if path.suffix == ".json":
            _validate_json_artifact(path)

    input_count = int(eval_scale["input_count"])
    diversity_input_count = int(diversity_summary["n_total_inputs"])
    if csv_rows["modal_eval_merged.csv"] != input_count:
        raise RuntimeError(
            "SOFTWARE_ARTIFACT_FAILURE: modal_eval_merged.csv row count does not match "
            f"the evaluation input count ({csv_rows['modal_eval_merged.csv']} != {input_count})"
        )
    if csv_rows["diversity_assignments.csv"] != diversity_input_count:
        raise RuntimeError(
            "SOFTWARE_ARTIFACT_FAILURE: diversity_assignments.csv row count does not match "
            "the diversity input count "
            f"({csv_rows['diversity_assignments.csv']} != {diversity_input_count})"
        )

    return {
        "outputs": {path.name: _display_path(path) for path in output_files},
        "evaluation": {
            "input_count": input_count,
            "geometry_ok_count": int(eval_scale["geometry_ok_count"]),
            "foldseek_ok_count": int(eval_scale["foldseek_ok_count"]),
            "merged_csv_rows": csv_rows["modal_eval_merged.csv"],
        },
        "diversity": {
            "input_count": diversity_input_count,
            "parse_valid_input_count": int(diversity_summary["n_valid_designs"]),
            "selected_count": int(diversity_summary["n_selected"]),
            "assignment_csv_rows": csv_rows["diversity_assignments.csv"],
        },
        "artifact_validation": (
            "Expected files exist, CSV/JSON syntax parses, and selected row counts agree; "
            "these checks establish software artifact integrity only"
        ),
    }


def _print_wake_up(summary: Mapping[str, Any]) -> None:
    software_success = summary.get("software_success") is True
    scientific_success = summary.get("scientific_success")
    scientific_label = (
        "UNVERIFIED" if scientific_success is None else str(scientific_success).lower()
    )
    _log("================ WAKE UP ================")
    _log(f"Orchestrator status: {summary.get('status')}")
    _log(f"Tamarind job: {summary.get('job_name')}")
    _log(f"SOFTWARE_SUCCESS: {str(software_success).lower()}")
    _log(
        f"SCIENTIFIC_SUCCESS: {scientific_label}; "
        f"{summary.get('scientific_status', 'manual inspection is required')}"
    )
    if summary.get("error"):
        _log(f"Error: {summary['error']}")
    _log(f"Configured artifact root (not evidence of extraction): {_display_path(INPUT_DIR)}")

    outputs = summary.get("outputs") or {}
    if outputs:
        _log("Artifacts for manual inspection only; downloaded/generated files are not scientific results:")
        for name, path in outputs.items():
            _log(f"Artifact {name}: {path}")
        _log(
            "Retrieve artifacts for manual inspection, not as proof of success: "
            f"modal volume get {RESULTS_VOLUME_NAME} /results results"
        )
    else:
        _log("No successful artifact set or scientific result is claimed")
    _log(f"Orchestrator diagnostic summary: {_display_path(SUMMARY_PATH)}")
    _log("Automation scales execution only; it does not establish methodological truth")
    _log("=======================================")


@app.function(
    image=orchestrator_image,
    secrets=[tamarind_secret],
    volumes={str(VOLUME_ROOT): results_volume},
    cpu=1.0,
    memory=1024,
    timeout=21600,
    max_containers=1,
)
def orchestrate(
    job_name: str = "",
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if not os.environ.get(tamarind.API_KEY_ENV):
        raise tamarind.MissingApiKeyError(
            f"{tamarind.API_KEY_ENV} is absent from the Modal function environment"
        )

    summary: dict[str, Any] = {
        "status": "RUNNING",
        "software_success": False,
        "scientific_success": None,
        "scientific_status": "NOT_EVALUATED",
        "job_name": job_name or (payload or {}).get("jobName"),
        "started_at_utc": _utc_now(),
        "input_dir": _display_path(INPUT_DIR),
        "outputs": {},
    }
    _log(
        f"Orchestrator started for {summary['job_name']}: computationally automated "
        "execution only; no completion-time or scientific-validity guarantee"
    )

    try:
        if not job_name:
            if payload is None:
                raise ValueError("Provide a payload or an existing job_name")
            job_name = _submit_payload(payload)
            summary["job_name"] = job_name
            summary["submission"] = "validated_and_submitted"
        else:
            summary["submission"] = "attached_to_existing_job"
            _log(f"Attaching to existing Tamarind job {job_name}; submission skipped")

        parent, children = wait_for_completion(job_name)
        summary["parent_status"] = parent.get("JobStatus")
        summary["child_statuses"] = {
            _job_name(row): row.get("JobStatus") for row in children
        }
        download_audit = _download_results(parent, children)
        summary["download_audit"] = download_audit
        summary["downloaded_files"] = download_audit["files_by_job"]

        downstream_audit = _run_downstream()
        summary["downstream_audit"] = downstream_audit
        summary["outputs"] = downstream_audit["outputs"]
        summary["software_success"] = True
        summary["status"] = "SOFTWARE_SUCCESS"

        if (
            downstream_audit["evaluation"]["input_count"] == 0
            or downstream_audit["diversity"]["parse_valid_input_count"] == 0
        ):
            summary["status"] = "SOFTWARE_SUCCESS_NO_VALID_SCIENTIFIC_INPUTS"
            summary["scientific_success"] = False
            summary["scientific_status"] = "ZERO_VALID_SCIENTIFIC_INPUTS"
            _log(ZERO_VALID_INPUTS_WARNING)
            raise NoValidScientificInputsError(
                "Evaluation/diversity software ran, but no parse-valid candidate inputs "
                "remained; generated artifacts are diagnostic only"
            )

        summary["scientific_status"] = (
            "POPULATED_CANDIDATE_ARTIFACTS_UNVERIFIED_MANUAL_REVIEW_REQUIRED"
        )
        _log(
            "Populated candidate artifacts passed software integrity checks; "
            "SCIENTIFIC_SUCCESS remains UNVERIFIED pending manual inspection"
        )
    except ZeroAcceptedDesignsError as exc:
        summary["status"] = "SOFTWARE_FAILURE_DOWNSTREAM_NOT_RUN_ZERO_ACCEPTED_DESIGNS"
        summary["scientific_success"] = False
        summary["scientific_status"] = "ZERO_ACCEPTED_DESIGN_ROWS"
        summary["download_audit"] = exc.audit
        summary["downloaded_files"] = exc.audit["files_by_job"]
        summary["error"] = f"{type(exc).__name__}: {exc}"
        _log(f"Orchestrator refused empty scientific input: {summary['error']}")
        raise
    except Exception as exc:
        summary["error"] = f"{type(exc).__name__}: {exc}"
        if isinstance(exc, NoValidScientificInputsError):
            pass
        elif summary["software_success"]:
            summary["status"] = "SOFTWARE_SUCCESS_WITH_POSTPROCESSING_FAILURE"
            summary["scientific_status"] = "UNVERIFIED_MANUAL_REVIEW_REQUIRED"
        else:
            summary["status"] = "SOFTWARE_FAILURE"
            summary["scientific_status"] = "NOT_EVALUATED"
        _log(f"Orchestrator failed loudly: {summary['error']}; no false-positive summary is allowed")
        raise
    finally:
        summary["finished_at_utc"] = _utc_now()
        try:
            _write_json(SUMMARY_PATH, summary)
            results_volume.commit()
        except Exception as exc:
            _log(f"SUMMARY_PERSISTENCE_FAILURE: {type(exc).__name__}: {exc}; no success is claimed")
            raise
        _print_wake_up(summary)

    return summary


@app.local_entrypoint()
def main(
    job_name: str = "",
    payload_path: str = DEFAULT_PAYLOAD_PATH,
) -> None:
    if not os.environ.get(tamarind.API_KEY_ENV):
        raise RuntimeError(
            f"Set {tamarind.API_KEY_ENV} in the environment before running the orchestrator"
        )

    payload: dict[str, Any] | None = None
    if not job_name:
        source = Path(payload_path)
        with source.open("r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        if not isinstance(loaded, dict):
            raise ValueError(f"Payload must be a JSON object: {source}")
        payload = loaded
        _log(f"Payload for manual CLI submission from {source}:")
        print(json.dumps(payload, indent=2, sort_keys=True), flush=True)
        settings = payload.get("settings") or {}
        _log(
            "Submission fan-out warning: "
            f"numDesigns={settings.get('numDesigns')!r} creates that many child jobs"
        )

    orchestrate.remote(job_name=job_name, payload=payload)
