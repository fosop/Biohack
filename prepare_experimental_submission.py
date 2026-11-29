#!/usr/bin/env python3
"""Build a ranked Adaptyv Top-50 CSV from Chain B PDB sequences and exact QC metrics."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from external.audit_qc import (
    ADAPTYV_COMMIT,
    ALIASES,
    PROFILE_RULES,
    VALUE_RANGES,
    AuditError,
    determine_plddt_scale,
    normalize_name,
    parse_number,
    scan_liabilities,
    sha256_file,
)

TOP_N = 50
MAX_SEQUENCE_LENGTH = 250
STANDARD_AAS = frozenset("ACDEFGHIKLMNPQRSTVWY")
SEVERE_LIABILITY_LEVELS = frozenset({"HIGH", "CRITICAL"})
HIS_TAG_PATTERN = re.compile(r"H{6,}")
AA3_TO_1 = {
    "ALA": "A",
    "ARG": "R",
    "ASN": "N",
    "ASP": "D",
    "CYS": "C",
    "GLN": "Q",
    "GLU": "E",
    "GLY": "G",
    "HIS": "H",
    "ILE": "I",
    "LEU": "L",
    "LYS": "K",
    "MET": "M",
    "PHE": "F",
    "PRO": "P",
    "SER": "S",
    "THR": "T",
    "TRP": "W",
    "TYR": "Y",
    "VAL": "V",
}
MODIFIED_AA_RESNAMES = frozenset({"MSE", "SEC", "PYL", "ASX", "GLX", "UNK"})
PDB_FILE_ALIASES = (
    "filename",
    "pdbfilename",
    "pdbfile",
    "pdbpath",
    "structurefilename",
    "structurefile",
    "structurepath",
)
PREFERRED_SEQUENCE_ALIAS_GROUPS = (
    ("designedchainsequence", "bindersequence", "chainbsequence"),
    ALIASES["sequence"],
)
STANDARD_TAMARIND_ALIASES = {
    "ipTM": ("Average_i_pTM", "i_pTM"),
    "PAE_interaction": ("Average_i_pAE", "i_pAE"),
    "shape_complementarity": ("Average_ShapeComplementarity",),
    "interface_dG": ("Average_dG",),
}
SUBMISSION_ALIASES = {
    metric: (
        ("ipSAE_min",)
        if metric == "ipSAE_min"
        else tuple(
            dict.fromkeys((*aliases, *STANDARD_TAMARIND_ALIASES.get(metric, ())))
        )
    )
    for metric, aliases in ALIASES.items()
}
MAPPING_DISCLAIMER = (
    "Ranking is based strictly on the mapped metric. The scientific validity of this "
    "mapping must be approved by authorized team members."
)
DRY_RUN_PREVIEW_COLUMNS = [
    "rank",
    "name",
    "sequence",
    "sequence_sha256",
    "ipSAE_min",
    "ipSAE_status",
    "ipSAE_source_column",
    "priority_qc_pass",
    "qc_failure_reasons",
    "liability_severity",
    "pdb_file",
    "csv_row",
]


class SubmissionError(Exception):
    """Raised when inputs cannot support a scientifically valid submission."""


def resolve_submission_columns(
    headers: list[str], overrides: list[str]
) -> tuple[dict[str, str], dict[str, dict[str, str]]]:
    canonical = {normalize_name(name): name for name in SUBMISSION_ALIASES}
    mapping: dict[str, str] = {}
    resolution: dict[str, dict[str, str]] = {}
    for override in overrides:
        if "=" not in override:
            raise AuditError(
                f"Invalid --column override {override!r}; expected METRIC=CSV_COLUMN"
            )
        metric, header = (part.strip() for part in override.split("=", 1))
        name = canonical.get(normalize_name(metric))
        if name is None:
            raise AuditError(f"Unknown metric in --column override: {metric!r}")
        if header not in headers:
            raise AuditError(f"Override column {header!r} is not present in the CSV")
        if name in mapping:
            raise AuditError(
                f"Multiple --column overrides for {name}; provide exactly one mapping"
            )
        mapping[name] = header
        resolution[name] = {
            "column": header,
            "method": "explicit_operator_override",
            "override": override,
        }

    normalized_headers: dict[str, list[str]] = defaultdict(list)
    for header in headers:
        normalized_headers[normalize_name(header)].append(header)
    for metric, aliases in SUBMISSION_ALIASES.items():
        if metric in mapping:
            continue
        matches = list(
            dict.fromkeys(
                header
                for alias in aliases
                for header in normalized_headers.get(normalize_name(alias), [])
            )
        )
        if len(matches) > 1:
            raise AuditError(
                f"Ambiguous columns for {metric}: {matches}. Use --column {metric}=CSV_COLUMN"
            )
        if matches:
            mapping[metric] = matches[0]
            resolution[metric] = {
                "column": matches[0],
                "method": (
                    "exact_canonical_column"
                    if normalize_name(matches[0]) == normalize_name(metric)
                    else "recognized_standard_alias"
                ),
            }
    return mapping, resolution


def missing_ipSAE_message(headers: list[str]) -> str:
    available = "\n".join(f"  - {header}" for header in headers)
    related = [header for header in headers if "ipsae" in normalize_name(header)]
    related_text = ", ".join(related) if related else "none"
    return (
        "The metrics CSV has no exact ipSAE_min column. Ranking is blocked; no scores "
        "were inferred or substituted.\n"
        f"Available columns ({len(headers)}):\n{available}\n"
        f"ipSAE-related columns requiring scientific review: {related_text}\n"
        "A generic ipSAE, design_ipsae_min, design_to_target_ipsae, ipSAE_AB/BA, "
        "i_pAE, or i_pTM column is not automatically equivalent to the minimum of "
        "the two asymmetric ipSAE directions.\n"
        "After checking the generating code and obtaining authorized scientific approval, "
        "provide the reviewed source explicitly:\n"
        "  --column ipSAE_min=AVAILABLE_COLUMN\n"
        "Syntax example only, not scientific validation:\n"
        "  --column ipSAE_min=design_to_target_ipsae\n"
        "Combine the approved mapping with --dry-run and inspect dry_run_preview.csv "
        "and dry_run_report.json before any final run."
    )


def resolve_optional_column(
    headers: list[str], aliases: tuple[str, ...], override: str | None, label: str
) -> str | None:
    if override:
        if override not in headers:
            raise SubmissionError(
                f"{label} override {override!r} is not present in the metrics CSV"
            )
        return override
    normalized_headers: dict[str, list[str]] = defaultdict(list)
    for header in headers:
        normalized_headers[normalize_name(header)].append(header)
    matches = [
        header
        for alias in aliases
        for header in normalized_headers.get(normalize_name(alias), [])
    ]
    if len(matches) > 1:
        raise SubmissionError(
            f"Ambiguous {label} columns: {matches}; provide an explicit override"
        )
    return matches[0] if matches else None


def resolve_sequence_column(headers: list[str], override: str | None) -> str | None:
    if override:
        return resolve_optional_column(headers, (), override, "sequence")
    for aliases in PREFERRED_SEQUENCE_ALIAS_GROUPS:
        column = resolve_optional_column(headers, aliases, None, "sequence")
        if column:
            return column
    return None


def read_metrics_csv(path: Path) -> tuple[list[str], list[tuple[int, dict[str, str]]]]:
    if not path.is_file():
        raise SubmissionError(f"Metrics CSV does not exist or is not a file: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise SubmissionError(f"Metrics CSV has no header: {path}")
        headers = [header.strip() for header in reader.fieldnames]
        if any(not header for header in headers):
            raise SubmissionError("Metrics CSV contains a blank column name")
        duplicates = [name for name, count in Counter(headers).items() if count > 1]
        if duplicates:
            raise SubmissionError(
                f"Metrics CSV contains duplicate columns: {duplicates}"
            )
        reader.fieldnames = headers
        numbered_rows = []
        for row_number, row in enumerate(reader, start=2):
            if None in row:
                raise SubmissionError(
                    f"CSV row {row_number} has more fields than the header"
                )
            if any(value is not None and value.strip() for value in row.values()):
                numbered_rows.append((row_number, row))
    if not numbered_rows:
        raise SubmissionError("Metrics CSV contains no design rows")
    return headers, numbered_rows


def discover_pdbs(pdb_dir: Path) -> list[Path]:
    if not pdb_dir.is_dir():
        raise SubmissionError(
            f"PDB directory does not exist or is not a directory: {pdb_dir}"
        )
    paths = sorted(
        (
            path
            for path in pdb_dir.rglob("*")
            if path.is_file() and path.suffix.lower() == ".pdb"
        ),
        key=lambda path: path.relative_to(pdb_dir).as_posix().casefold(),
    )
    if not paths:
        raise SubmissionError(f"No PDB files found under: {pdb_dir}")
    return paths


def build_pdb_index(
    pdb_dir: Path, paths: list[Path]
) -> dict[str, dict[str, list[Path]]]:
    index: dict[str, dict[str, list[Path]]] = {
        "name": defaultdict(list),
        "stem": defaultdict(list),
        "relative": defaultdict(list),
    }
    for path in paths:
        index["name"][path.name.casefold()].append(path)
        index["stem"][path.stem.casefold()].append(path)
        relative = path.relative_to(pdb_dir).as_posix().casefold()
        index["relative"][relative].append(path)
    return index


def match_pdb(
    row: dict[str, str],
    pdb_header: str | None,
    id_header: str | None,
    index: dict[str, dict[str, list[Path]]],
) -> tuple[Path | None, str | None]:
    file_reference = row.get(pdb_header, "").strip() if pdb_header else ""
    design_id = row.get(id_header, "").strip() if id_header else ""
    if file_reference:
        normalized = file_reference.replace("\\", "/")
        if Path(normalized).is_absolute() or ".." in Path(normalized).parts:
            return (
                None,
                f"PDB reference must stay inside the input directory: {file_reference!r}",
            )
        matches = index["relative"].get(normalized.casefold(), [])
        if not matches and "/" not in normalized:
            matches = index["name"].get(Path(normalized).name.casefold(), [])
    elif design_id:
        matches = index["stem"].get(Path(design_id).stem.casefold(), [])
    else:
        return None, "No PDB filename or design identifier is available for matching"
    if not matches:
        reference = file_reference or design_id
        return None, f"No unique PDB match for {reference!r}"
    if len(matches) > 1:
        choices = [path.name for path in matches]
        return (
            None,
            f"Ambiguous PDB match for {file_reference or design_id!r}: {choices}",
        )
    return matches[0], None


def extract_chain_b_sequence(path: Path) -> str:
    residues: dict[tuple[str, str], str] = {}
    residue_names: dict[tuple[str, str], str] = {}
    last_key: tuple[str, str] | None = None
    model_count = 0
    in_first_model = True
    with path.open("r", encoding="utf-8", errors="strict") as handle:
        for line_number, line in enumerate(handle, start=1):
            record = line[:6].strip()
            if record == "MODEL":
                model_count += 1
                in_first_model = model_count == 1
                continue
            if not in_first_model or record not in {"ATOM", "HETATM"}:
                continue
            if len(line) < 27 or line[21:22] != "B":
                continue
            resname = line[17:20].strip().upper()
            if record == "HETATM":
                if resname in MODIFIED_AA_RESNAMES:
                    raise SubmissionError(
                        f"{path}: nonstandard Chain B residue {resname} on line {line_number}"
                    )
                if resname not in AA3_TO_1:
                    continue
            key = (line[22:26].strip(), line[26:27].strip())
            if not key[0]:
                raise SubmissionError(
                    f"{path}: Chain B residue has no sequence number on line {line_number}"
                )
            if resname not in AA3_TO_1:
                raise SubmissionError(
                    f"{path}: nonstandard/unknown Chain B residue {resname or '<blank>'} "
                    f"at residue {key[0]}{key[1]}"
                )
            if key in residues and key != last_key:
                raise SubmissionError(
                    f"{path}: Chain B residue {key[0]}{key[1]} is noncontiguous"
                )
            previous_name = residue_names.setdefault(key, resname)
            if previous_name != resname:
                raise SubmissionError(
                    f"{path}: conflicting residue names for Chain B {key[0]}{key[1]}"
                )
            if key not in residues:
                residues[key] = AA3_TO_1[resname]
            last_key = key
    if model_count > 1:
        raise SubmissionError(
            f"{path}: expected one structural model, found {model_count}"
        )
    sequence = "".join(residues.values())
    if not sequence:
        raise SubmissionError(f"{path}: no Chain B amino-acid ATOM records found")
    return sequence


def validate_sequence(sequence: str) -> list[str]:
    errors = []
    if len(sequence) > MAX_SEQUENCE_LENGTH:
        errors.append(
            f"Chain B length {len(sequence)} exceeds {MAX_SEQUENCE_LENGTH} aa"
        )
    nonstandard = sorted(set(sequence) - STANDARD_AAS)
    if nonstandard:
        errors.append(f"Nonstandard amino acids in Chain B: {nonstandard}")
    his_tags = [match.group() for match in HIS_TAG_PATTERN.finditer(sequence)]
    if his_tags:
        errors.append(
            f"Possible polyhistidine tag(s) in Chain B: {his_tags}; remove them before submission"
        )
    return errors


def evaluate_metrics(
    row: dict[str, str], mapping: dict[str, str], plddt_scale: str
) -> dict[str, dict[str, Any]]:
    results = {}
    for metric, rule in PROFILE_RULES["standard"].items():
        header = mapping.get(metric)
        value, status = parse_number(row.get(header)) if header else (None, "missing")
        if value is not None and metric == "pLDDT" and plddt_scale == "percent":
            value /= 100.0
        if value is not None and metric in VALUE_RANGES:
            lower, upper = VALUE_RANGES[metric]
            if not lower <= value <= upper:
                value, status = None, "invalid"
        metric_status = status
        if status == "available":
            metric_status = "pass" if rule.passes(value) else "fail"
        results[metric] = {
            "value": value,
            "status": metric_status,
            "criterion": rule.expression(),
            "source_column": header,
        }
    return results


def sequence_sha256(sequence: str) -> str:
    return hashlib.sha256(sequence.encode("ascii")).hexdigest()


def prepare_candidates(
    numbered_rows: list[tuple[int, dict[str, str]]],
    pdb_dir: Path,
    pdb_paths: list[Path],
    mapping: dict[str, str],
    pdb_header: str | None,
    sequence_header: str | None,
    plddt_scale: str,
) -> tuple[list[dict[str, Any]], set[Path]]:
    index = build_pdb_index(pdb_dir, pdb_paths)
    id_header = mapping.get("design_id")
    candidates = []
    referenced_pdbs = set()
    for row_number, row in numbered_rows:
        pdb_path, match_error = match_pdb(row, pdb_header, id_header, index)
        design_id = row.get(id_header, "").strip() if id_header else ""
        name = design_id or (pdb_path.stem if pdb_path else f"csv_row_{row_number}")
        if pdb_path:
            referenced_pdbs.add(pdb_path)
        candidates.append(
            {
                "csv_row": row_number,
                "row": row,
                "name": name,
                "pdb_path": pdb_path,
                "formatting_errors": [match_error] if match_error else [],
            }
        )

    claims: dict[Path, list[int]] = defaultdict(list)
    for index_in_list, candidate in enumerate(candidates):
        if candidate["pdb_path"]:
            claims[candidate["pdb_path"]].append(index_in_list)
    for path, claimant_indexes in claims.items():
        if len(claimant_indexes) > 1:
            rows = [candidates[index]["csv_row"] for index in claimant_indexes]
            for index_in_list in claimant_indexes:
                candidates[index_in_list]["formatting_errors"].append(
                    f"PDB is claimed by multiple metrics rows {rows}: {path.name}"
                )

    names: dict[str, list[int]] = defaultdict(list)
    for index_in_list, candidate in enumerate(candidates):
        names[candidate["name"].casefold()].append(index_in_list)
    for duplicate_indexes in names.values():
        if len(duplicate_indexes) > 1:
            for index_in_list in duplicate_indexes:
                candidates[index_in_list]["formatting_errors"].append(
                    f"Duplicate output name: {candidates[index_in_list]['name']!r}"
                )

    for candidate in candidates:
        path = candidate["pdb_path"]
        if path and not candidate["formatting_errors"]:
            try:
                candidate["sequence"] = extract_chain_b_sequence(path)
            except (OSError, UnicodeError, SubmissionError) as exc:
                candidate["formatting_errors"].append(str(exc))
        sequence = candidate.get("sequence", "")
        if sequence:
            candidate["formatting_errors"].extend(validate_sequence(sequence))
            expected = (
                re.sub(r"\s+", "", candidate["row"].get(sequence_header, "")).upper()
                if sequence_header
                else ""
            )
            if expected and expected != sequence:
                candidate["formatting_errors"].append(
                    f"Chain B sequence does not match metrics column {sequence_header!r}"
                )
        candidate["pdb_file"] = path.relative_to(pdb_dir).as_posix() if path else None
        if candidate["formatting_errors"]:
            candidate.update(
                {
                    "qc_pass": None,
                    "qc_failure_reasons": [],
                    "metrics": {},
                    "liabilities": None,
                    "ipSAE_min": None,
                    "ipSAE_status": "not_evaluated",
                }
            )
            continue

        metrics = evaluate_metrics(candidate["row"], mapping, plddt_scale)
        liabilities = scan_liabilities(sequence)
        ipsae = metrics["ipSAE_min"]
        severe = liabilities["severity_level"] in SEVERE_LIABILITY_LEVELS
        failure_reasons = []
        if ipsae["status"] == "fail":
            failure_reasons.append("ipSAE_min does not satisfy > 0.61")
        if severe:
            failure_reasons.append(
                f"liability severity is {liabilities['severity_level']}"
            )
        if failure_reasons:
            qc_pass: bool | None = False
        elif ipsae["status"] == "pass":
            qc_pass = True
        else:
            qc_pass = None
        candidate.update(
            {
                "qc_pass": qc_pass,
                "qc_failure_reasons": failure_reasons,
                "metrics": metrics,
                "liabilities": liabilities,
                "severe_liabilities": severe,
                "ipSAE_min": ipsae["value"],
                "ipSAE_status": ipsae["status"],
            }
        )
    return candidates, referenced_pdbs


def rank_candidates(
    candidates: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], str]:
    valid = [
        candidate for candidate in candidates if not candidate["formatting_errors"]
    ]
    if not any(
        candidate["ipSAE_status"] == "pass" or candidate["ipSAE_status"] == "fail"
        for candidate in valid
    ):
        raise SubmissionError(
            "No formatting-valid design has a finite ipSAE_min in [0, 1]; "
            "a ranked submission cannot be produced from missing or invalid scores"
        )
    qualified_count = sum(candidate["qc_pass"] is True for candidate in valid)
    mode = (
        "qualified_first_then_ipSAE_min_descending"
        if qualified_count
        else "ipSAE_min_descending_fallback"
    )

    def sort_key(candidate: dict[str, Any]) -> tuple[Any, ...]:
        value = candidate["ipSAE_min"]
        available = isinstance(value, (int, float)) and math.isfinite(value)
        return (
            0 if candidate["qc_pass"] is True else 1,
            0 if available else 1,
            -value if available else 0.0,
            candidate["name"].casefold(),
            candidate["csv_row"],
        )

    return sorted(valid, key=sort_key), mode


def metric_summary(candidates: list[dict[str, Any]]) -> dict[str, Any]:
    valid = [
        candidate for candidate in candidates if not candidate["formatting_errors"]
    ]
    summary = {}
    for metric, rule in PROFILE_RULES["standard"].items():
        statuses = [candidate["metrics"][metric]["status"] for candidate in valid]
        summary[metric] = {
            "criterion": rule.expression(),
            "passed": statuses.count("pass"),
            "failed": statuses.count("fail"),
            "missing": statuses.count("missing"),
            "invalid": statuses.count("invalid"),
        }
    return summary


def public_candidate(candidate: dict[str, Any]) -> dict[str, Any]:
    result = {
        "name": candidate["name"],
        "csv_row": candidate["csv_row"],
        "pdb_file": candidate["pdb_file"],
        "formatting_passed": not candidate["formatting_errors"],
        "formatting_errors": candidate["formatting_errors"],
        "sequence_length": len(candidate.get("sequence", "")) or None,
        "sequence_sha256": sequence_sha256(candidate["sequence"])
        if candidate.get("sequence")
        else None,
        "chain_id": "B",
        "ipSAE_min": candidate["ipSAE_min"],
        "ipSAE_status": candidate["ipSAE_status"],
        "priority_qc_pass": candidate["qc_pass"],
        "qc_failure_reasons": candidate["qc_failure_reasons"],
        "selected_rank": candidate.get("selected_rank"),
    }
    if candidate["liabilities"] is not None:
        result["liabilities"] = candidate["liabilities"]
        result["severe_liabilities"] = candidate["severe_liabilities"]
        result["standard_metric_filters"] = candidate["metrics"]
    return result


def write_outputs(
    output_dir: Path,
    selected: list[dict[str, Any]],
    candidates: list[dict[str, Any]],
    ranked: list[dict[str, Any]],
    ranking_mode: str,
    pdb_dir: Path,
    pdb_paths: list[Path],
    referenced_pdbs: set[Path],
    metrics_csv: Path,
    mapping: dict[str, str],
    mapping_resolution: dict[str, dict[str, str]],
    pdb_header: str | None,
    sequence_header: str | None,
    plddt_scale: str,
    dry_run: bool,
) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / ("dry_run_preview.csv" if dry_run else "submission_top50.csv")
    audit_path = output_dir / ("dry_run_report.json" if dry_run else "submission_audit.json")
    for rank, candidate in enumerate(selected, start=1):
        candidate["selected_rank"] = rank
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=DRY_RUN_PREVIEW_COLUMNS if dry_run else ["name", "sequence"],
            lineterminator="\n",
        )
        writer.writeheader()
        for candidate in selected:
            if not dry_run:
                writer.writerow(
                    {"name": candidate["name"], "sequence": candidate["sequence"]}
                )
                continue
            writer.writerow(
                {
                    "rank": candidate["selected_rank"],
                    "name": candidate["name"],
                    "sequence": candidate["sequence"],
                    "sequence_sha256": sequence_sha256(candidate["sequence"]),
                    "ipSAE_min": candidate["ipSAE_min"],
                    "ipSAE_status": candidate["ipSAE_status"],
                    "ipSAE_source_column": mapping["ipSAE_min"],
                    "priority_qc_pass": candidate["qc_pass"],
                    "qc_failure_reasons": json.dumps(
                        candidate["qc_failure_reasons"], separators=(",", ":")
                    ),
                    "liability_severity": candidate["liabilities"]["severity_level"],
                    "pdb_file": candidate["pdb_file"],
                    "csv_row": candidate["csv_row"],
                }
            )

    valid = [
        candidate for candidate in candidates if not candidate["formatting_errors"]
    ]
    excluded = [candidate for candidate in candidates if candidate["formatting_errors"]]
    qc_passed = sum(candidate["qc_pass"] is True for candidate in valid)
    qc_failed = sum(candidate["qc_pass"] is False for candidate in valid)
    qc_not_evaluable = sum(candidate["qc_pass"] is None for candidate in valid)
    metrics_hash = sha256_file(metrics_csv)
    pdb_hashes = [
        {
            "path": str(path.resolve()),
            "relative_path": path.relative_to(pdb_dir).as_posix(),
            "sha256": sha256_file(path),
            "referenced": path in referenced_pdbs,
        }
        for path in pdb_paths
    ]
    audit = {
        "status": "dry_run" if dry_run else "ok",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "disclaimer": MAPPING_DISCLAIMER,
        "inputs": {
            "pdb_directory": str(pdb_dir.resolve()),
            "pdb_files_discovered": len(pdb_paths),
            "metrics_csv": str(metrics_csv.resolve()),
            "metrics_csv_sha256": metrics_hash,
            "metrics_rows": len(candidates),
        },
        "input_file_hashes": {
            "algorithm": "SHA-256",
            "metrics_csv": {
                "path": str(metrics_csv.resolve()),
                "sha256": metrics_hash,
            },
            "pdb_files": pdb_hashes,
        },
        "outputs": {
            "submission_csv": None if dry_run else csv_path.name,
            "preview_csv": csv_path.name if dry_run else None,
            "audit_json": audit_path.name,
            "requested_maximum": TOP_N,
            "rows_written": len(selected),
        },
        "counts": {
            "formatting_passed": len(valid),
            "formatting_failed_or_unmatched": len(excluded),
            "qc_passed": qc_passed,
            "qc_failed": qc_failed,
            "qc_not_evaluable": qc_not_evaluable,
            "selected_qc_passed": sum(
                candidate["qc_pass"] is True for candidate in selected
            ),
            "selected_qc_failed": sum(
                candidate["qc_pass"] is False for candidate in selected
            ),
            "selected_qc_not_evaluable": sum(
                candidate["qc_pass"] is None for candidate in selected
            ),
        },
        "ranking": {
            "mode": ranking_mode,
            "qualified_designs": qc_passed,
            "fallback_used": qc_passed == 0,
            "rule": (
                "Formatting-valid designs with mapped ipSAE_min > 0.61 and liability severity "
                "outside HIGH/CRITICAL rank first; all groups are ordered by ipSAE_min "
                "descending, missing/invalid scores last, then name and CSV row for ties. "
                "If none qualify, the same score ordering is the fallback."
            ),
            "eligible_designs": len(ranked),
            "not_selected_after_top50": len(ranked) - len(selected),
        },
        "qc_policy": {
            "adaptyv_source_commit": ADAPTYV_COMMIT,
            "priority_ipSAE_rule": "ipSAE_min > 0.61 (strict)",
            "ipSAE_source_column": mapping["ipSAE_min"],
            "ipSAE_provenance": mapping_resolution["ipSAE_min"],
            "severe_liability_levels": sorted(SEVERE_LIABILITY_LEVELS),
            "liability_scan": (
                "Same sequence-only scope as external/audit_qc.py: odd cysteines, NG/NS, "
                "polybasic [KR]{3,}, and hydrophobic [AILMFWVY]{6,} runs; score capped at 100."
            ),
            "liability_caveat": (
                "HIGH/CRITICAL bands determine the requested priority rule. LOW/MODERATE "
                "flags remain visible and are not claims that a design is liability-free."
            ),
            "standard_metric_filters": metric_summary(candidates),
            "standard_metric_caveat": (
                "The remaining Adaptyv standard metrics are audited but are not additional "
                "priority gates. Missing/invalid values are not treated as passes or failures."
            ),
            "predictive_caveat": "QC metrics are pre-screening filters, not predictors of experimental binding affinity.",
        },
        "column_mapping": {
            "metrics": mapping,
            "metric_resolution": mapping_resolution,
            "pdb_file": pdb_header,
            "sequence_verification": sequence_header,
            "plddt_scale": plddt_scale,
            "scientific_approval_required": True,
        },
        "unreferenced_pdbs": [
            path.relative_to(pdb_dir).as_posix()
            for path in pdb_paths
            if path not in referenced_pdbs
        ],
        "designs": [public_candidate(candidate) for candidate in candidates],
    }
    if len(selected) < TOP_N:
        audit["warnings"] = [
            f"Only {len(selected)} formatting-valid designs were available; the CSV contains fewer than {TOP_N} rows."
        ]
    with audit_path.open("w", encoding="utf-8") as handle:
        json.dump(audit, handle, indent=2, allow_nan=False)
        handle.write("\n")
    return csv_path, audit_path


def run(args: argparse.Namespace) -> tuple[Path, Path, dict[str, int]]:
    headers, numbered_rows = read_metrics_csv(args.metrics_csv)
    try:
        mapping, mapping_resolution = resolve_submission_columns(headers, args.column)
        plddt_scale = determine_plddt_scale(
            [row for _, row in numbered_rows], mapping, args.plddt_scale
        )
    except AuditError as exc:
        available = "\n".join(f"  - {header}" for header in headers)
        raise SubmissionError(
            f"{exc}\nAvailable columns ({len(headers)}):\n{available}"
        ) from exc
    if "ipSAE_min" not in mapping:
        raise SubmissionError(missing_ipSAE_message(headers))
    pdb_header = resolve_optional_column(
        headers, PDB_FILE_ALIASES, args.pdb_column, "PDB file"
    )
    sequence_override = next(
        (
            mapping["sequence"]
            for override in args.column
            if "=" in override
            and normalize_name(override.split("=", 1)[0]) in ALIASES["sequence"]
        ),
        None,
    )
    sequence_header = resolve_sequence_column(headers, sequence_override)
    if sequence_header:
        mapping["sequence"] = sequence_header
        sequence_resolution = mapping_resolution.setdefault(
            "sequence",
            {"column": sequence_header, "method": "recognized_standard_alias"},
        )
        sequence_resolution["column"] = sequence_header
    pdb_paths = discover_pdbs(args.pdb_dir)
    candidates, referenced_pdbs = prepare_candidates(
        numbered_rows,
        args.pdb_dir,
        pdb_paths,
        mapping,
        pdb_header,
        sequence_header,
        plddt_scale,
    )
    ranked, ranking_mode = rank_candidates(candidates)
    selected = ranked[:TOP_N]
    csv_path, audit_path = write_outputs(
        args.output_dir,
        selected,
        candidates,
        ranked,
        ranking_mode,
        args.pdb_dir,
        pdb_paths,
        referenced_pdbs,
        args.metrics_csv,
        mapping,
        mapping_resolution,
        pdb_header,
        sequence_header,
        plddt_scale,
        args.dry_run,
    )
    valid = [
        candidate for candidate in candidates if not candidate["formatting_errors"]
    ]
    counts = {
        "selected": len(selected),
        "qc_passed": sum(candidate["qc_pass"] is True for candidate in valid),
        "qc_failed": sum(candidate["qc_pass"] is False for candidate in valid),
        "qc_not_evaluable": sum(candidate["qc_pass"] is None for candidate in valid),
        "formatting_failed": len(candidates) - len(valid),
    }
    return csv_path, audit_path, counts


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Extract bare Chain B sequences, audit Adaptyv standard QC metrics, and write "
            "final or dry-run submission files locally. Nothing is submitted."
        )
    )
    parser.add_argument(
        "pdb_dir",
        type=Path,
        help="Directory containing design PDBs (searched recursively)",
    )
    parser.add_argument(
        "metrics_csv",
        type=Path,
        help=(
            "CSV containing design identities and ipSAE metrics; exact ipSAE_min or "
            "an explicit --column mapping is required"
        ),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("."),
        help="Directory for the two output files (default: current directory)",
    )
    parser.add_argument(
        "--column",
        action="append",
        default=[],
        metavar="METRIC=CSV_COLUMN",
        help="Explicit metric/name/sequence column mapping; repeatable and required for nonstandard ipSAE schemas",
    )
    parser.add_argument(
        "--pdb-column",
        help="Explicit metrics column containing PDB filenames or relative paths",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help=(
            "Write dry_run_preview.csv and dry_run_report.json without writing or "
            "overwriting submission_top50.csv or submission_audit.json"
        ),
    )
    parser.add_argument(
        "--plddt-scale",
        choices=("auto", "unit", "percent"),
        default="auto",
        help="pLDDT input scale (default: auto)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        csv_path, audit_path, counts = run(args)
    except (SubmissionError, OSError, UnicodeError, csv.Error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.dry_run:
        summary = (
            f"Dry run wrote {counts['selected']} ranked designs to {csv_path}; "
            f"report: {audit_path}\n"
            "submission_top50.csv and submission_audit.json were not written or modified."
        )
    else:
        summary = (
            f"Wrote {counts['selected']} designs to {csv_path}; audit: {audit_path}"
        )
    print(
        f"{summary}\n"
        f"QC: {counts['qc_passed']} passed, {counts['qc_failed']} failed, "
        f"{counts['qc_not_evaluable']} not evaluable; "
        f"{counts['formatting_failed']} excluded before QC.\n"
        f"{MAPPING_DISCLAIMER}\n"
        "No submission was performed."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
