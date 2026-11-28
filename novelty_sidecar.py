import argparse
import csv
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Iterable, Mapping, TextIO

SOURCE_METHODS = {"BindCraft", "RFdiffusion", "BoltzGen", "PepMimic/interface-derived"}
SEQUENCE_BLOCKS = ("known_binder", "natural")
BLOCK_FIELDS = (
    "max_global_identity",
    "max_local_identity",
    "query_coverage",
    "aligned_length",
    "evalue",
    "bitscore",
    "database_name",
    "database_version",
    "search_date",
)
STRUCTURE_FIELDS = (
    "foldseek_best_tm_score",
    "foldseek_coverage",
    "foldseek_evalue",
    "foldseek_best_hit_id",
    "foldseek_pdb_database_name",
    "foldseek_pdb_database_version",
    "foldseek_search_date",
)
BASE_FIELDS = ("design_id", "source_method", "sequence", "short_peptide_flag", "unstructured_na_flag", "notes")
OUTPUT_COLUMNS = list(BASE_FIELDS)
for block in SEQUENCE_BLOCKS:
    OUTPUT_COLUMNS.extend(f"{block}_{field}" for field in BLOCK_FIELDS)
OUTPUT_COLUMNS.extend(STRUCTURE_FIELDS)
AA_PATTERN = re.compile(r"^[ACDEFGHIKLMNPQRSTVWY]+$")


def number(value, field: str, minimum: float, maximum: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be numeric")
    if value < minimum or (maximum is not None and value > maximum):
        raise ValueError(f"{field} is outside its allowed range")
    return float(value)


def required_text(evidence: Mapping, field: str) -> str:
    value = evidence.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} is required when evidence is supplied")
    return value


def iso_date(value: str, field: str) -> str:
    required_text({field: value}, field)
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{field} must be YYYY-MM-DD") from exc
    return value


def empty_row(record: Mapping) -> dict[str, str]:
    design_id = required_text(record, "design_id")
    source_method = required_text(record, "source_method")
    if source_method not in SOURCE_METHODS:
        raise ValueError(f"Unsupported source_method: {source_method}")
    sequence = required_text(record, "sequence").upper()
    if not AA_PATTERN.fullmatch(sequence):
        raise ValueError(f"{design_id}: sequence must contain only the 20 standard amino acids and no tag")
    unstructured = record.get("unstructured_na_flag", False)
    if not isinstance(unstructured, bool):
        raise ValueError(f"{design_id}: unstructured_na_flag must be boolean")
    row = {column: "" for column in OUTPUT_COLUMNS}
    row.update({
        "design_id": design_id,
        "source_method": source_method,
        "sequence": sequence,
        "short_peptide_flag": "true" if len(sequence) < 30 else "false",
        "unstructured_na_flag": "true" if unstructured else "false",
        "notes": str(record.get("notes", "")),
    })
    for block in SEQUENCE_BLOCKS:
        for field in BLOCK_FIELDS:
            row[f"{block}_{field}"] = "UNRESOLVED"
    for field in STRUCTURE_FIELDS:
        row[field] = "NA" if unstructured else "UNRESOLVED"
    return row


def apply_sequence_evidence(row: dict[str, str], block: str, evidence: Mapping) -> None:
    prefix = f"{block}_"
    for field in ("max_global_identity", "max_local_identity", "query_coverage"):
        value = number(evidence.get(field), prefix + field, 0.0, 100.0)
        row[prefix + field] = f"{value:.6g}"
    aligned_length = evidence.get("aligned_length")
    if isinstance(aligned_length, bool) or not isinstance(aligned_length, int) or aligned_length < 0:
        raise ValueError(f"{prefix}aligned_length must be a non-negative integer")
    row[prefix + "aligned_length"] = str(aligned_length)
    for field in ("evalue", "bitscore"):
        value = evidence.get(field, "NA")
        if value == "NA":
            row[prefix + field] = "NA"
        else:
            row[prefix + field] = f"{number(value, prefix + field, 0.0):.6g}"
    row[prefix + "database_name"] = required_text(evidence, "database_name")
    row[prefix + "database_version"] = required_text(evidence, "database_version")
    row[prefix + "search_date"] = iso_date(required_text(evidence, "search_date"), prefix + "search_date")


def apply_foldseek_evidence(row: dict[str, str], evidence: Mapping) -> None:
    if row["unstructured_na_flag"] == "true":
        raise ValueError("Foldseek evidence cannot be supplied when unstructured_na_flag is true")
    for field, maximum in (("foldseek_best_tm_score", 1.0), ("foldseek_coverage", 100.0)):
        value = number(evidence.get(field), field, 0.0, maximum)
        row[field] = f"{value:.6g}"
    row["foldseek_evalue"] = f"{number(evidence.get('foldseek_evalue'), 'foldseek_evalue', 0.0):.6g}"
    row["foldseek_best_hit_id"] = required_text(evidence, "foldseek_best_hit_id")
    row["foldseek_pdb_database_name"] = required_text(evidence, "foldseek_pdb_database_name")
    row["foldseek_pdb_database_version"] = required_text(evidence, "foldseek_pdb_database_version")
    row["foldseek_search_date"] = iso_date(required_text(evidence, "foldseek_search_date"), "foldseek_search_date")


def normalise_record(record: Mapping) -> dict[str, str]:
    row = empty_row(record)
    for block in SEQUENCE_BLOCKS:
        if block in record:
            apply_sequence_evidence(row, block, record[block])
    if "foldseek" in record:
        apply_foldseek_evidence(row, record["foldseek"])
    unresolved = any(value == "UNRESOLVED" for value in row.values())
    not_applicable = any(value == "NA" for value in row.values())
    notes = [part.strip() for part in row["notes"].split(";") if part.strip()]
    if unresolved and not notes:
        notes.append("One or more novelty searches have not been run")
    if row["unstructured_na_flag"] == "true" and not any("foldseek" in note.lower() for note in notes):
        notes.append("Foldseek is not meaningful for the supplied structure")
    if not_applicable and not notes:
        raise ValueError("notes must explain NA values")
    row["notes"] = "; ".join(notes)
    return row


def normalise_records(records: Iterable[Mapping]) -> list[dict[str, str]]:
    rows = []
    seen = set()
    for record in records:
        row = normalise_record(record)
        if row["design_id"] in seen:
            raise ValueError(f"Duplicate design_id: {row['design_id']}")
        seen.add(row["design_id"])
        rows.append(row)
    return rows


def write_novelty_csv(rows: Iterable[Mapping[str, str]], handle: TextIO) -> None:
    writer = csv.DictWriter(handle, fieldnames=OUTPUT_COLUMNS, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate and serialise per-design novelty evidence without filtering or ranking")
    parser.add_argument("--manifest", type=Path, help="JSON list of candidate evidence records; omit for schema-only output")
    parser.add_argument("--output", type=Path, help="Write the novelty sidecar CSV here instead of stdout")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    if args.manifest:
        with args.manifest.open("r", encoding="utf-8") as handle:
            records = json.load(handle)
        if not isinstance(records, list):
            raise ValueError("Manifest must be a JSON list")
        rows = normalise_records(records)
    else:
        rows = []
        print("No candidate manifest supplied; emitting schema only", file=sys.stderr)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("w", encoding="utf-8", newline="") as handle:
            write_novelty_csv(rows, handle)
    else:
        write_novelty_csv(rows, sys.stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
