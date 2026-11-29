#!/usr/bin/env python3
"""Export the benchmark T50 with all located QC metrics and a submission CSV."""

from __future__ import annotations

import ast
import csv
import hashlib
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from Bio.SeqUtils.ProtParam import ProteinAnalysis

from external.audit_qc import scan_liabilities, sha256_file
from prepare_experimental_submission import validate_sequence

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "results" / "BENCHMARK_COMPOSITE_T50_2026-11-29.csv"
DESTINATION = Path(r"C:\Users\Don\biohack\Biohack")
QC_FILENAME = "FINAL_SUBMISSION_TEAM_FORGEFOLD_QC.csv"
SUBMISSION_FILENAME = "FINAL_SUBMISSION_TEAM_FORGEFOLD.csv"
AUDIT_FILENAME = "FINAL_SUBMISSION_TEAM_FORGEFOLD_QC_AUDIT.json"
AA_PATTERN = re.compile(r"^[ACDEFGHIKLMNPQRSTVWY]+$")
SAFE_NAME = re.compile(r"^[A-Za-z0-9_.-]+$")

FIELDS = [
    "benchmark_rank",
    "in_benchmark_T50",
    "current_T50_retained",
    "cohort",
    "batch",
    "design_id",
    "name",
    "native_rank",
    "sequence",
    "sequence_sha256",
    "model",
    "model_package",
    "composite_score",
    "pLDDT",
    "pTM",
    "scRMSD",
    "binder_pLDDT_within_complex",
    "interface_pLDDT_model",
    "complex_iplddt",
    "complex_pde",
    "complex_ipde",
    "confidence_score",
    "ipSAE_min",
    "ipSAE_A_B",
    "ipSAE_B_A",
    "ipSAE_max",
    "ipTM",
    "PAE_interaction",
    "shape_complementarity",
    "interface_dG",
    "interface_dSASA",
    "interface_packstat",
    "interface_hbonds",
    "interface_BUNS",
    "contact_molecular_surface",
    "pDockQ_A_B",
    "pDockQ_B_A",
    "pDockQ2_A_B",
    "pDockQ2_B_A",
    "LIS_A_B",
    "LIS_B_A",
    "ipTM_model_A_B",
    "ipTM_model_B_A",
    "ipSAE_d0chn_A_B",
    "ipSAE_d0chn_B_A",
    "ipSAE_d0dom_A_B",
    "ipSAE_d0dom_B_A",
    "instability_index",
    "gravy",
    "pI",
    "esm2_pll_normalized",
    "folding_deltaG",
    "cysteine_count",
    "even_cysteines",
    "unpaired_cysteine",
    "deamidation_count",
    "isomerization_count",
    "n_glycosylation_count",
    "polybasic_count",
    "hydrophobic_run_count",
    "max_hydrophobic_run_length",
    "liability_severity_score",
    "liability_severity_level",
    "liability_acceptable_low_severity",
    "liability_hits",
    "rosetta_status",
    "rosetta_package",
    "source_backbone_sha256",
    "structure_sha256",
    "artifact_summary_path",
    "full_sequential_filter_evaluable",
    "complete_protein_qc_all_metrics_available",
    "available_hard_checks",
    "coverage_note",
]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows([{field: row.get(field, "NA") for field in fields} for row in rows])


def value(mapping: dict[str, Any], key: str) -> Any:
    result = mapping.get(key)
    return "NA" if result is None or result == "" else result


def motif_count(sequence: str, pattern: str) -> int:
    return sum(1 for _ in re.finditer(pattern, sequence))


def load_summary(path: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    primary = json.loads(path.read_text(encoding="utf-8"))
    scoring = primary
    if not primary.get("reference_rows"):
        detail_path = path.parent / "ipsae_summary.json"
        if detail_path.is_file():
            scoring = json.loads(detail_path.read_text(encoding="utf-8"))
    return primary, scoring


def enrich(row: dict[str, str]) -> dict[str, Any]:
    sequence = row["sequence"].strip().upper()
    if not AA_PATTERN.fullmatch(sequence):
        raise ValueError(f"Invalid sequence for {row['design_id']}")
    if not SAFE_NAME.fullmatch(row["design_id"]):
        raise ValueError(f"Unsafe submission name: {row['design_id']}")
    errors = validate_sequence(sequence)
    if errors:
        raise ValueError(f"Sequence validation failed for {row['design_id']}: {errors}")
    digest = hashlib.sha256(sequence.encode("ascii")).hexdigest()
    if digest != row["sequence_sha256"]:
        raise ValueError(f"Sequence hash mismatch for {row['design_id']}")
    summary_path = ROOT / row["artifact_summary_path"].replace("\\", "/")
    primary, scoring = load_summary(summary_path)
    if not math.isclose(float(row["ipSAE_min"]), float(scoring["ipSAE_min"]), abs_tol=1e-9):
        raise ValueError(f"ipSAE provenance mismatch for {row['design_id']}")
    confidence_path = summary_path.parent / primary["files"]["confidence"]["path"]
    confidence = json.loads(confidence_path.read_text(encoding="utf-8"))
    rosetta = primary.get("rosetta") or {}
    reference_rows = scoring.get("reference_rows") or []
    asymmetric = {
        (item["Chn1"], item["Chn2"]): item
        for item in reference_rows
        if item["Type"] == "asym"
    }
    maximum = [item for item in reference_rows if item["Type"] == "max"]
    a_b = asymmetric.get(("A", "B"), {})
    b_a = asymmetric.get(("B", "A"), {})
    liabilities = scan_liabilities(sequence)
    analysis = ProteinAnalysis(sequence)
    hydrophobic_runs = re.findall(r"[AILMFWVY]+", sequence)
    checks = ast.literal_eval(row["available_hard_checks"])
    enriched = dict(row)
    enriched.update(
        {
            "scRMSD": value(row, "scRMSD"),
            "binder_pLDDT_within_complex": value(primary, "binder_pLDDT_within_complex"),
            "interface_pLDDT_model": value(primary, "interface_pLDDT_model"),
            "complex_iplddt": value(confidence, "complex_iplddt"),
            "complex_pde": value(confidence, "complex_pde"),
            "complex_ipde": value(confidence, "complex_ipde"),
            "confidence_score": value(confidence, "confidence_score"),
            "ipSAE_A_B": a_b.get("ipSAE", value(scoring, "ipSAE_A_B")),
            "ipSAE_B_A": b_a.get("ipSAE", value(scoring, "ipSAE_B_A")),
            "ipSAE_max": maximum[0]["ipSAE"] if maximum else value(scoring, "ipSAE_max"),
            "interface_dG": value(rosetta, "interface_dG"),
            "interface_dSASA": value(rosetta, "interface_dSASA"),
            "interface_packstat": value(rosetta, "interface_packstat"),
            "interface_hbonds": value(rosetta, "interface_hbonds"),
            "interface_BUNS": value(rosetta, "interface_BUNS"),
            "contact_molecular_surface": value(rosetta, "ContactMolecularSurface"),
            "pDockQ_A_B": a_b.get("pDockQ", "NA"),
            "pDockQ_B_A": b_a.get("pDockQ", "NA"),
            "pDockQ2_A_B": a_b.get("pDockQ2", "NA"),
            "pDockQ2_B_A": b_a.get("pDockQ2", "NA"),
            "LIS_A_B": a_b.get("LIS", "NA"),
            "LIS_B_A": b_a.get("LIS", "NA"),
            "ipTM_model_A_B": a_b.get("ipTM_af", "NA"),
            "ipTM_model_B_A": b_a.get("ipTM_af", "NA"),
            "ipSAE_d0chn_A_B": a_b.get("ipSAE_d0chn", "NA"),
            "ipSAE_d0chn_B_A": b_a.get("ipSAE_d0chn", "NA"),
            "ipSAE_d0dom_A_B": a_b.get("ipSAE_d0dom", "NA"),
            "ipSAE_d0dom_B_A": b_a.get("ipSAE_d0dom", "NA"),
            "pI": analysis.isoelectric_point(),
            "folding_deltaG": value(primary, "folding_deltaG"),
            "cysteine_count": sequence.count("C"),
            "unpaired_cysteine": sequence.count("C") % 2 == 1,
            "deamidation_count": motif_count(sequence, r"N[GSNTH]"),
            "isomerization_count": motif_count(sequence, r"D[GSTDH]"),
            "n_glycosylation_count": motif_count(sequence, r"N[^P][ST]"),
            "polybasic_count": motif_count(sequence, r"[KR]{3,}"),
            "hydrophobic_run_count": motif_count(sequence, r"[AILMFWVY]{6,}"),
            "max_hydrophobic_run_length": max(map(len, hydrophobic_runs), default=0),
            "liability_severity_score": liabilities["severity_score"],
            "liability_severity_level": liabilities["severity_level"],
            "liability_acceptable_low_severity": liabilities["acceptable_low_severity"],
            "liability_hits": json.dumps(liabilities["hits"], separators=(",", ":")),
            "rosetta_status": rosetta.get("status", "not_computed"),
            "rosetta_package": value(rosetta, "rosetta_package"),
            "complete_protein_qc_all_metrics_available": False,
            "available_hard_checks": json.dumps(checks, separators=(",", ":")),
            "coverage_note": (
                "Official standard composite plus all located ipSAE, confidence, and Rosetta "
                "metrics. NA means not computed. Full experimental binding/expression and all "
                "protein-QC metrics are not established."
            ),
        }
    )
    return enriched


def main() -> None:
    rows = read_csv(SOURCE)
    if len(rows) != 50 or [int(row["benchmark_rank"]) for row in rows] != list(range(1, 51)):
        raise ValueError("Source must contain exactly ranks 1-50")
    if len({row["design_id"] for row in rows}) != 50:
        raise ValueError("Design identifiers are not unique")
    if len({row["sequence_sha256"] for row in rows}) != 50:
        raise ValueError("Sequences are not unique")
    enriched = [enrich(row) for row in rows]
    DESTINATION.mkdir(parents=True, exist_ok=True)
    qc_path = DESTINATION / QC_FILENAME
    submission_path = DESTINATION / SUBMISSION_FILENAME
    write_csv(qc_path, enriched, FIELDS)
    write_csv(
        submission_path,
        [{"name": row["design_id"], "sequence": row["sequence"]} for row in enriched],
        ["name", "sequence"],
    )
    audit = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source_csv": str(SOURCE),
        "source_sha256": sha256_file(SOURCE),
        "rows": len(enriched),
        "qc_csv": {"path": str(qc_path), "sha256": sha256_file(qc_path)},
        "submission_csv": {
            "path": str(submission_path),
            "sha256": sha256_file(submission_path),
            "schema": ["name", "sequence"],
        },
        "strict_ipSAE_min_passes": [
            row["design_id"] for row in enriched if float(row["ipSAE_min"]) > 0.61
        ],
        "metric_availability": {
            metric: sum(row[metric] != "NA" for row in enriched)
            for metric in (
                "scRMSD",
                "interface_dG",
                "interface_dSASA",
                "interface_BUNS",
                "contact_molecular_surface",
                "folding_deltaG",
            )
        },
        "interpretation": (
            "Predicted pre-screening metrics only. NA means not computed. This audit does "
            "not establish complete protein-QC coverage, experimental binding, expression, or affinity."
        ),
    }
    (DESTINATION / AUDIT_FILENAME).write_text(
        json.dumps(audit, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    main()
