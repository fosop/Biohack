"""Guarded REST client for Tamarind BindCraft validation, estimation, polling, and results.

This module deliberately uses plain REST rather than an SDK. It never submits a job unless
``submit(..., confirm=True)`` is called, and even then only for a payload whose exact normalized
form has a clean validation record in ``results/provenance.jsonl``.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path, PurePosixPath
from typing import Any, Iterator, Mapping, Sequence

BASE_URL = "https://app.tamarind.bio/api/"
API_KEY_ENV = "TAMARIND_API_KEY"
PROVENANCE_PATH = Path("results") / "provenance.jsonl"
MAX_REQUESTS_PER_SECOND = 10.0
TERMINAL_STATUSES = {
    "complete",
    "completed",
    "failed",
    "failure",
    "stopped",
    "cancelled",
    "canceled",
    "error",
}

JsonObject = dict[str, Any]


class TamarindError(RuntimeError):
    """Base exception for Tamarind client failures."""


class MissingApiKeyError(TamarindError):
    """Raised when TAMARIND_API_KEY is required but absent."""


class TamarindAPIError(TamarindError):
    """Raised for a non-success Tamarind API response."""

    def __init__(self, message: str, *, status_code: int | None = None, response_body: str | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.response_body = response_body


class SubmissionRejectedError(TamarindError):
    """Raised when local safety checks refuse a submission."""


class ValidationRequiredError(SubmissionRejectedError):
    """Raised when submit() is given a payload without a clean exact validation record."""


@dataclass(frozen=True)
class APIResponse:
    status_code: int
    data: Any
    headers: Mapping[str, str]


@dataclass(frozen=True)
class ValidationResult:
    """Structured outcome returned by validate().

    ``normalized_payload`` is the payload to inspect and, only after the required validation
    lineage exists, potentially submit. If ``mutated_fields`` is non-empty, ``valid`` is false
    even when the remote validator otherwise accepted the payload.
    """

    valid: bool
    normalized_payload: JsonObject | None
    mutated_fields: tuple[str, ...]
    diff: JsonObject
    payload_hash: str
    normalized_hash: str | None
    requires_revalidation: bool
    raw_response: JsonObject


class RateLimiter:
    """Simple process-wide spacing limiter for the documented 10 requests/second cap."""

    def __init__(self, requests_per_second: float = MAX_REQUESTS_PER_SECOND) -> None:
        if requests_per_second <= 0:
            raise ValueError("requests_per_second must be positive")
        self._interval = 1.0 / requests_per_second
        self._lock = threading.Lock()
        self._next_allowed = 0.0

    def wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            delay = max(0.0, self._next_allowed - now)
            if delay:
                time.sleep(delay)
                now = time.monotonic()
            self._next_allowed = now + self._interval


_RATE_LIMITER = RateLimiter()
_JOBS_LOCK = threading.Lock()
_PROVENANCE_LOCK = threading.Lock()


def _api_key() -> str:
    key = os.environ.get(API_KEY_ENV)
    if not key:
        raise MissingApiKeyError(
            f"{API_KEY_ENV} is not set; live REST calls are unavailable. "
            "Use the Tamarind MCP validation/estimation tools instead."
        )
    return key


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def payload_hash(payload: Mapping[str, Any]) -> str:
    """Return the SHA-256 hash of a canonical JSON serialization of payload."""

    return hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()


def _json_headers() -> dict[str, str]:
    return {
        "x-api-key": _api_key(),
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": "forgefold-bindcraft-guarded-rest/0.1",
    }


def _decode_response_body(raw: bytes) -> Any:
    text = raw.decode("utf-8", errors="replace")
    if not text.strip():
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def _request(
    method: str,
    path: str,
    *,
    json_body: Mapping[str, Any] | None = None,
    query: Mapping[str, Any] | None = None,
    timeout_seconds: float = 60.0,
    retries_on_429: int = 3,
) -> APIResponse:
    """Make one authenticated API request, spacing requests and honoring Retry-After on 429."""

    if path.startswith("/"):
        path = path.lstrip("/")
    url = urllib.parse.urljoin(BASE_URL, path)
    if query:
        clean_query: dict[str, Any] = {}
        for key, value in query.items():
            if value is None:
                continue
            if isinstance(value, bool):
                clean_query[key] = "true" if value else "false"
            else:
                clean_query[key] = value
        encoded = urllib.parse.urlencode(clean_query, doseq=True)
        if encoded:
            url = f"{url}?{encoded}"

    body: bytes | None = None
    if json_body is not None:
        body = json.dumps(json_body, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

    last_error: TamarindAPIError | None = None
    for attempt in range(retries_on_429 + 1):
        _RATE_LIMITER.wait()
        request = urllib.request.Request(url, data=body, headers=_json_headers(), method=method.upper())
        try:
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                raw = response.read()
                return APIResponse(
                    status_code=response.status,
                    data=_decode_response_body(raw),
                    headers=dict(response.headers.items()),
                )
        except urllib.error.HTTPError as exc:
            response_body = exc.read().decode("utf-8", errors="replace")
            last_error = TamarindAPIError(
                f"Tamarind API {method.upper()} {path} failed with HTTP {exc.code}: {response_body}",
                status_code=exc.code,
                response_body=response_body,
            )
            if exc.code == 429 and attempt < retries_on_429:
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                try:
                    wait_seconds = float(retry_after) if retry_after is not None else 2.0**attempt
                except ValueError:
                    wait_seconds = 2.0**attempt
                time.sleep(max(0.1, wait_seconds))
                continue
            raise last_error from exc
        except urllib.error.URLError as exc:
            raise TamarindAPIError(f"Tamarind API {method.upper()} {path} failed: {exc.reason}") from exc

    if last_error is not None:
        raise last_error
    raise TamarindError("unreachable request retry state")


def _request_json_object(
    method: str,
    path: str,
    *,
    json_body: Mapping[str, Any] | None = None,
    query: Mapping[str, Any] | None = None,
    timeout_seconds: float = 60.0,
) -> JsonObject:
    response = _request(method, path, json_body=json_body, query=query, timeout_seconds=timeout_seconds)
    if not isinstance(response.data, dict):
        raise TamarindAPIError(
            f"Tamarind API {method.upper()} {path} returned a non-object response: {response.data!r}",
            status_code=response.status_code,
        )
    return response.data


def _diff_values(before: Any, after: Any, path: str = "") -> JsonObject:
    """Return a JSON-compatible recursive diff of two JSON-like values."""

    if before == after:
        return {}
    if isinstance(before, Mapping) and isinstance(after, Mapping):
        diff: JsonObject = {}
        for key in sorted(set(before) | set(after), key=str):
            child_path = f"{path}.{key}" if path else str(key)
            if key not in before:
                diff[child_path] = {"before": None, "after": after[key], "change": "added"}
            elif key not in after:
                diff[child_path] = {"before": before[key], "after": None, "change": "removed"}
            else:
                diff.update(_diff_values(before[key], after[key], child_path))
        return diff
    if isinstance(before, list) and isinstance(after, list):
        if before == after:
            return {}
        return {path or "$": {"before": before, "after": after, "change": "changed"}}
    return {path or "$": {"before": before, "after": after, "change": "changed"}}


def _mutated_fields(raw_response: Mapping[str, Any]) -> tuple[str, ...]:
    value = raw_response.get("mutatedFields", raw_response.get("mutated_fields", ()))
    if value in (None, ""):
        return ()
    if isinstance(value, str):
        return (value,)
    if isinstance(value, Sequence):
        return tuple(str(item) for item in value)
    return (str(value),)


def _append_provenance(record: Mapping[str, Any], provenance_path: Path = PROVENANCE_PATH) -> None:
    provenance_path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n"
    with _PROVENANCE_LOCK:
        with provenance_path.open("a", encoding="utf-8") as handle:
            handle.write(line)


def _validation_request_payload(payload: Mapping[str, Any]) -> JsonObject:
    if not isinstance(payload, Mapping):
        raise TypeError("payload must be a mapping containing type and settings")
    if "type" not in payload or "settings" not in payload:
        raise ValueError("payload must contain 'type' and 'settings'")
    if not isinstance(payload["settings"], Mapping):
        raise TypeError("payload['settings'] must be a mapping")
    request: JsonObject = {"type": payload["type"], "settings": copy.deepcopy(payload["settings"])}
    if payload.get("jobName"):
        request["jobName"] = payload["jobName"]
    return request


def validate(payload: Mapping[str, Any], *, provenance_path: Path = PROVENANCE_PATH) -> ValidationResult:
    """Validate one job payload and append its provenance record.

    A non-empty remote ``mutatedFields`` is always a local validation failure. The normalized
    payload and input/normalized diff are still returned so a human can inspect them. If mutation
    occurred, the normalized payload must itself be passed back through validate() before submit()
    can accept that exact normalized form.
    """

    request_payload = _validation_request_payload(payload)
    original_hash = payload_hash(payload)
    raw = _request_json_object("POST", "validate-job", json_body=request_payload)

    normalized_settings = raw.get("normalized")
    normalized_payload: JsonObject | None = None
    normalized_hash: str | None = None
    diff: JsonObject = {}
    if isinstance(normalized_settings, Mapping):
        normalized_payload = copy.deepcopy(dict(payload))
        normalized_payload["settings"] = copy.deepcopy(dict(normalized_settings))
        normalized_hash = payload_hash(normalized_payload)
        diff = _diff_values(payload["settings"], normalized_settings, "settings")

    mutated = _mutated_fields(raw)
    remote_valid = bool(raw.get("valid"))
    valid = remote_valid and not mutated
    requires_revalidation = bool(mutated)

    record: JsonObject = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "event": "validate",
        "type": payload.get("type"),
        "jobName": payload.get("jobName"),
        "payload_hash": original_hash,
        "normalized_hash": normalized_hash,
        "valid": valid,
        "remote_valid": remote_valid,
        "mutatedFields": list(mutated),
        "mutation_failure": bool(mutated),
        "requires_revalidation": requires_revalidation,
        "diff": diff,
        "error": raw.get("error"),
    }
    _append_provenance(record, provenance_path)

    return ValidationResult(
        valid=valid,
        normalized_payload=normalized_payload,
        mutated_fields=mutated,
        diff=diff,
        payload_hash=original_hash,
        normalized_hash=normalized_hash,
        requires_revalidation=requires_revalidation,
        raw_response=dict(raw),
    )


def estimate(payload: Mapping[str, Any]) -> JsonObject:
    """Estimate runtime and weighted compute-hours for one payload without creating a job."""

    request_payload = _validation_request_payload(payload)
    return _request_json_object("POST", "estimate-job", json_body=request_payload)


def _load_provenance(provenance_path: Path = PROVENANCE_PATH) -> Iterator[JsonObject]:
    if not provenance_path.exists():
        return
    with provenance_path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise TamarindError(f"invalid JSON in provenance file {provenance_path} line {line_number}") from exc
            if isinstance(record, dict):
                yield record


def _has_clean_exact_validation(payload: Mapping[str, Any], provenance_path: Path = PROVENANCE_PATH) -> bool:
    exact_hash = payload_hash(payload)
    for record in _load_provenance(provenance_path) or ():
        hashes = {record.get("payload_hash"), record.get("normalized_hash")}
        if (
            exact_hash in hashes
            and record.get("valid") is True
            and not record.get("mutatedFields")
            and record.get("error") in (None, "")
        ):
            return True
    return False


def _assert_local_submission_safety(payload: Mapping[str, Any]) -> None:
    settings = payload.get("settings")
    if not isinstance(settings, Mapping):
        raise SubmissionRejectedError("payload lacks a settings object")

    hotspots = settings.get("hotspotResidues")
    if not hotspots:
        raise SubmissionRejectedError("hotspotResidues is missing or empty; automatic hotspot selection is forbidden")
    if isinstance(hotspots, Mapping) and not any(str(value).strip() for value in hotspots.values()):
        raise SubmissionRejectedError("hotspotResidues contains no residues; automatic hotspot selection is forbidden")

    if settings.get("filterType") == "relaxed":
        raise SubmissionRejectedError("filterType='relaxed' is forbidden by project safety rules")

    serialized_settings = json.dumps(settings, sort_keys=True, ensure_ascii=False)
    if "TODO_" in serialized_settings:
        raise SubmissionRejectedError("payload still contains a TODO placeholder; refusing submission")


def submit(payload: Mapping[str, Any], *, confirm: bool = False, provenance_path: Path = PROVENANCE_PATH) -> JsonObject:
    """Submit one exact, clean, validated payload if and only if confirm=True.

    This function is intentionally unused in Phase 2. ``confirm=True`` is necessary but not
    sufficient: local hotspot/filter/TODO-placeholder checks must pass and the exact payload hash
    must appear in provenance as a clean validation. If validation mutated an earlier version,
    that normalized version must itself have been explicitly re-validated.
    """

    if confirm is not True:
        raise SubmissionRejectedError("submit() requires confirm=True; refusing submission")
    _validation_request_payload(payload)
    _assert_local_submission_safety(payload)
    if not _has_clean_exact_validation(payload, provenance_path):
        raise ValidationRequiredError(
            "this exact normalized payload has no clean validation record; validate it explicitly before submit()"
        )
    request_payload = {
        "jobName": payload.get("jobName"),
        "type": payload["type"],
        "settings": copy.deepcopy(payload["settings"]),
    }
    if not request_payload["jobName"]:
        raise SubmissionRejectedError("jobName is required for submission")
    response = _request("POST", "submit-job", json_body=request_payload)
    return {"status_code": response.status_code, "response": response.data}


def list_jobs_sequentially(
    *,
    limit: int = 1000,
    batch: str | None = None,
    organization: bool | None = None,
    include_subjobs: bool | None = None,
    job_email: str | None = None,
) -> list[JsonObject]:
    """Page GET /api/jobs sequentially and return all rows.

    A process-wide lock prevents overlapping list requests, which the API rejects with 429.
    """

    if not 1 <= limit <= 1000:
        raise ValueError("limit must be between 1 and 1000")
    jobs: list[JsonObject] = []
    with _JOBS_LOCK:
        start_key: str | None = None
        while True:
            query: JsonObject = {
                "limit": limit,
                "startKey": start_key,
                "batch": batch,
                "organization": organization,
                "includeSubjobs": include_subjobs,
                "jobEmail": job_email,
            }
            page = _request_json_object("GET", "jobs", query=query)
            rows = page.get("jobs", [])
            if not isinstance(rows, list):
                raise TamarindAPIError(f"GET jobs returned malformed jobs field: {rows!r}")
            jobs.extend(row for row in rows if isinstance(row, dict))
            start_key = page.get("startKey")
            if not start_key:
                break
    return jobs


def get_job(jobName: str) -> JsonObject:
    """Fetch one job by exact name."""

    if not jobName:
        raise ValueError("jobName is required")
    with _JOBS_LOCK:
        data = _request_json_object("GET", "jobs", query={"jobName": jobName})
    if isinstance(data.get("jobs"), list):
        for row in data["jobs"]:
            if isinstance(row, dict) and row.get("JobName") == jobName:
                return row
        raise TamarindAPIError(f"job {jobName!r} was not present in GET jobs response")
    if data.get("JobName"):
        return data
    raise TamarindAPIError(f"GET jobs returned an unrecognized shape for {jobName!r}: {data!r}")


def poll(
    jobName: str,
    *,
    initial_delay_seconds: float = 5.0,
    max_delay_seconds: float = 300.0,
    backoff_factor: float = 2.0,
    timeout_seconds: float | None = None,
) -> JsonObject:
    """Poll a job with exponential backoff until it reaches a terminal status."""

    if initial_delay_seconds <= 0 or max_delay_seconds <= 0:
        raise ValueError("poll delays must be positive")
    if backoff_factor < 1:
        raise ValueError("backoff_factor must be at least 1")

    started = time.monotonic()
    delay = initial_delay_seconds
    while True:
        job = get_job(jobName)
        status = str(job.get("JobStatus", "")).strip().lower()
        if status in TERMINAL_STATUSES:
            return job
        elapsed = time.monotonic() - started
        if timeout_seconds is not None and elapsed >= timeout_seconds:
            raise TimeoutError(f"job {jobName!r} did not reach a terminal status within {timeout_seconds} seconds")
        sleep_for = min(delay, max_delay_seconds)
        if timeout_seconds is not None:
            sleep_for = min(sleep_for, max(0.0, timeout_seconds - elapsed))
        time.sleep(sleep_for)
        delay = min(delay * backoff_factor, max_delay_seconds)


def _extract_result_url(data: Any) -> str:
    if isinstance(data, str):
        return data.strip().strip('"')
    if isinstance(data, Mapping):
        for key in ("url", "downloadUrl", "resultsUrl", "resultUrl"):
            value = data.get(key)
            if isinstance(value, str) and value.startswith(("http://", "https://")):
                return value
    raise TamarindAPIError(f"POST result did not return a recognizable download URL: {data!r}")


def _download_bytes(url: str, *, timeout_seconds: float = 300.0) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "forgefold-bindcraft-guarded-rest/0.1"})
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            return response.read()
    except urllib.error.URLError as exc:
        raise TamarindAPIError(f"downloading results archive failed: {exc.reason}") from exc


def _safe_archive_member(filename: str) -> PurePosixPath:
    path = PurePosixPath(filename)
    if path.is_absolute() or any(part in ("", ".", "..") for part in path.parts):
        raise TamarindError(f"unsafe path in results archive: {filename!r}")
    return path


def fetch_results(
    jobName: str,
    *,
    output_root: Path = Path("results"),
    prepare_poll_seconds: float = 15.0,
    max_prepare_attempts: int = 20,
) -> list[Path]:
    """Download a completed job archive and extract design CSVs and PDBs under results/<jobName>/.

    Returns the paths written. Unsafe archive paths cause an explicit error rather than being
    silently ignored.
    """

    if not jobName:
        raise ValueError("jobName is required")
    destination = output_root / jobName
    destination.mkdir(parents=True, exist_ok=True)

    result_response: APIResponse | None = None
    for attempt in range(max_prepare_attempts):
        result_response = _request("POST", "result", json_body={"jobName": jobName}, timeout_seconds=300.0)
        if result_response.status_code == 200:
            break
        if result_response.status_code == 202 and attempt + 1 < max_prepare_attempts:
            time.sleep(prepare_poll_seconds)
            continue
        if result_response.status_code == 202:
            raise TimeoutError(f"result archive for {jobName!r} was still preparing after {max_prepare_attempts} attempts")
        raise TamarindAPIError(
            f"POST result for {jobName!r} returned unexpected HTTP {result_response.status_code}",
            status_code=result_response.status_code,
        )
    if result_response is None:
        raise TamarindError("unreachable result preparation state")

    archive_bytes = _download_bytes(_extract_result_url(result_response.data))
    written: list[Path] = []
    try:
        archive = zipfile.ZipFile(BytesIO(archive_bytes))
    except zipfile.BadZipFile as exc:
        raise TamarindError(f"results download for {jobName!r} was not a zip archive") from exc

    with archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            member_path = _safe_archive_member(info.filename)
            if member_path.suffix.lower() not in {".csv", ".pdb"}:
                continue
            target = destination.joinpath(*member_path.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info, "r") as source, target.open("wb") as output:
                while True:
                    chunk = source.read(1024 * 1024)
                    if not chunk:
                        break
                    output.write(chunk)
            written.append(target)

    if not written:
        raise TamarindError(f"results archive for {jobName!r} contained no CSV or PDB files")
    return written


__all__ = [
    "APIResponse",
    "MissingApiKeyError",
    "PROVENANCE_PATH",
    "SubmissionRejectedError",
    "TamarindAPIError",
    "TamarindError",
    "ValidationRequiredError",
    "ValidationResult",
    "estimate",
    "fetch_results",
    "get_job",
    "list_jobs_sequentially",
    "payload_hash",
    "poll",
    "submit",
    "validate",
]
