#!/usr/bin/env python3
"""Rank verified RFdiffusion outputs using only Tamarind-provided metrics."""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from external.audit_qc import sha256_file
from prepare_experimental_submission import (
    SubmissionError,
    extract_chain_b_sequence,
    sequence_sha256,
    validate_sequence,
)

RANKING_STATEMENT = (
    "Ranked by AlphaFold i_pAE (ascending). Note: ipSAE was not computed by the "
    "Tamarind RFdiffusion pipeline for this cohort."
)
FALLBACK_DISCLAIMER = (
    "This fallback ordering uses Tamarind-provided metrics only. It does not evaluate "
    "ipSAE > 0.61, establish QC passage or binding, or establish experimental suitability."
)
REQUIRED_COLUMNS = frozenset({"name", "design", "n", "seq", "i_pae", "i_ptm"})


class FallbackError(Exception):
    """Raised when the fallback inputs or PDB identities are invalid."""


def read_scores(path: Path) -> list[tuple[int, dict[str, str]]]:
    if not path.is_file():
        raise FallbackError(f"Metrics CSV does not exist or is not a file: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise FallbackError(f"Metrics CSV has no header: {path}")
        headers = [header.strip() for header in reader.fieldnames]
        if headers.count("") > 1:
            raise FallbackError("Metrics CSV contains multiple blank column names")
        duplicates = [
            name for name, count in Counter(headers).items() if name and count > 1
        ]
        if duplicates:
            raise FallbackError(f"Metrics CSV contains duplicate columns: {duplicates}")
        missing = sorted(REQUIRED_COLUMNS - set(headers))
        if missing:
            raise FallbackError(f"Metrics CSV is missing required columns: {missing}")
        reader.fieldnames = headers
        rows = []
        for row_number, row in enumerate(reader, start=2):
            if None in row:
                raise FallbackError(f"CSV row {row_number} has more fields than the header")
            row.pop("", None)
            if any(value is not None and value.strip() for value in row.values()):
                rows.append((row_number, row))
    if not rows:
        raise FallbackError("Metrics CSV contains no design rows")
    return rows


def parse_float(value: str, column: str, row_number: int) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise FallbackError(
            f"CSV row {row_number} has a non-numeric {column} value: {value!r}"
        ) from exc
    if not math.isfinite(number):
        raise FallbackError(
            f"CSV row {row_number} has a non-finite {column} value: {value!r}"
        )
    return number


def parse_index(value: str, column: str, row_number: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise FallbackError(
            f"CSV row {row_number} has an invalid {column} index: {value!r}"
        ) from exc
    if number < 0:
        raise FallbackError(
            f"CSV row {row_number} has a negative {column} index: {value!r}"
        )
    return number


def prepare_candidates(
    rows: list[tuple[int, dict[str, str]]], pdb_dir: Path
) -> list[dict[str, Any]]:
    if not pdb_dir.is_dir():
        raise FallbackError(f"PDB directory does not exist or is not a directory: {pdb_dir}")
    candidates = []
    seen_pdbs = set()
    for row_number, row in rows:
        name = row["name"].strip()
        if not name:
            raise FallbackError(f"CSV row {row_number} has no design name")
        design = parse_index(row["design"], "design", row_number)
        sequence_index = parse_index(row["n"], "n", row_number)
        pdb_name = (
            f"hantaan-gc-a5-rfdiffusion_design_{design}_sequence_{sequence_index}.pdb"
        )
        if pdb_name in seen_pdbs:
            raise FallbackError(f"Multiple CSV rows reference the same PDB: {pdb_name}")
        seen_pdbs.add(pdb_name)
        pdb_path = pdb_dir / pdb_name
        if not pdb_path.is_file():
            raise FallbackError(f"CSV row {row_number} has no matching PDB: {pdb_path}")
        sequence = extract_chain_b_sequence(pdb_path)
        formatting_errors = validate_sequence(sequence)
        if formatting_errors:
            raise FallbackError(f"{pdb_path}: {'; '.join(formatting_errors)}")
        expected_sequence = re.sub(r"\s+", "", row["seq"]).upper()
        if sequence != expected_sequence:
            raise FallbackError(
                f"Chain B sequence in {pdb_path} does not match CSV row {row_number}"
            )
        candidates.append(
            {
                "name": name,
                "sequence": sequence,
                "i_pae": parse_float(row["i_pae"], "i_pae", row_number),
                "i_ptm": parse_float(row["i_ptm"], "i_ptm", row_number),
                "design": design,
                "sequence_index": sequence_index,
                "pdb_file": pdb_name,
                "pdb_sha256": sha256_file(pdb_path),
                "sequence_sha256": sequence_sha256(sequence),
                "source_csv_row": row_number,
            }
        )
    duplicate_names = [
        name
        for name, count in Counter(candidate["name"] for candidate in candidates).items()
        if count > 1
    ]
    if duplicate_names:
        raise FallbackError(f"Duplicate design names: {duplicate_names}")
    return sorted(candidates, key=lambda candidate: (candidate["i_pae"], -candidate["i_ptm"]))


def write_outputs(
    output_dir: Path,
    ranked: list[dict[str, Any]],
    metrics_csv: Path,
    pdb_dir: Path,
) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "submission_top50.csv"
    audit_path = output_dir / "submission_audit.json"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["name", "sequence"], lineterminator="\n")
        writer.writeheader()
        for candidate in ranked:
            writer.writerow(
                {"name": candidate["name"], "sequence": candidate["sequence"]}
            )
    audit = {
        "status": "fallback_ranked_not_submitted",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "ranking_statement": RANKING_STATEMENT,
        "disclaimer": FALLBACK_DISCLAIMER,
        "ranking": {
            "primary": {"column": "i_pae", "order": "ascending"},
            "tiebreaker": {"column": "i_ptm", "order": "descending"},
            "exact_ties": "input CSV order preserved",
        },
        "ipSAE": {
            "status": "unavailable",
            "threshold": "> 0.61",
            "evaluated": False,
            "pass_count": None,
        },
        "inputs": {
            "metrics_csv": str(metrics_csv.resolve()),
            "metrics_csv_sha256": sha256_file(metrics_csv),
            "pdb_directory": str(pdb_dir.resolve()),
            "source_rows": len(ranked),
        },
        "outputs": {
            "submission_csv": csv_path.name,
            "audit_json": audit_path.name,
            "rows_written": len(ranked),
        },
        "designs": [
            {
                "rank": rank,
                **{
                    key: value
                    for key, value in candidate.items()
                    if key != "sequence"
                },
                "sequence_matches_source_csv": True,
            }
            for rank, candidate in enumerate(ranked, start=1)
        ],
    }
    with audit_path.open("w", encoding="utf-8") as handle:
        json.dump(audit, handle, indent=2, allow_nan=False)
        handle.write("\n")
    return csv_path, audit_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Rank RFdiffusion designs by i_pae ascending and i_ptm descending, extract "
            "verified Chain B sequences, and write fallback outputs without submitting."
        )
    )
    parser.add_argument("metrics_csv", type=Path, help="Verified RFdiffusion scores CSV")
    parser.add_argument(
        "--pdb-dir",
        type=Path,
        help="Directory containing renamed sequence PDBs (default: metrics CSV directory)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("."),
        help="Directory for submission_top50.csv and submission_audit.json",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    pdb_dir = args.pdb_dir or args.metrics_csv.parent
    try:
        rows = read_scores(args.metrics_csv)
        ranked = prepare_candidates(rows, pdb_dir)
        csv_path, audit_path = write_outputs(
            args.output_dir, ranked, args.metrics_csv, pdb_dir
        )
    except (FallbackError, SubmissionError, OSError, UnicodeError, csv.Error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(
        f"Wrote {len(ranked)} fallback-ranked designs to {csv_path}; audit: {audit_path}\n"
        f"{RANKING_STATEMENT}\n"
        "ipSAE and QC pass status were not evaluated. No submission was performed."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
