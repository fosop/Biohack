#!/usr/bin/env python3
"""Export local ForgeFold work and candidate metrics as CSV without cross-team comparisons."""

from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
ORIGINAL = ROOT / "results" / "a5_ipsae_boltz2"
ADDITIONAL = ROOT / "results" / "additional_rfd_boltz2_qc"
INVENTORY_PATH = ROOT / "results" / "LOCAL_WORK_INVENTORY_2026-11-29.csv"
METRICS_PATH = ROOT / "results" / "LOCAL_CANDIDATE_METRICS_2026-11-29.csv"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sequence_map() -> dict[str, str]:
    mapping = {}
    with (ROOT / "FINAL_SUBMISSION_TEAM_FORGEFOLD.csv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            mapping[row["name"]] = row["sequence"]
    other = Path(r"C:\Users\Don\biohack\Biohack")
    for batch in ("hantaan-gc-rfd-a5-short", "hantaan-gc-rfd-site1", "hantaan-gc-rfd-site3"):
        with (other / f"{batch}-scores.csv").open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                mapping[row["name"]] = row["seq"]
    if len(mapping) != 80:
        raise RuntimeError(f"Expected 80 source sequences, found {len(mapping)}")
    return mapping


def confidence_values(directory: Path, summary: dict) -> tuple[float, float, float, float, float]:
    confidence = json.loads((directory / summary["files"]["confidence"]["path"]).read_text(encoding="utf-8"))
    with np.load(directory / summary["files"]["plddt"]["path"]) as archive:
        plddt = np.asarray(archive["plddt"], dtype=float)
    return (
        float(confidence["ptm"]),
        float(plddt.mean()),
        float(plddt[-summary["binder_length"]:].mean()),
        float(confidence["complex_iplddt"]),
        float(confidence["iptm"]),
    )


def original_rows(sequences: dict[str, str]) -> list[dict]:
    rows = []
    for path in sorted(ORIGINAL.glob("a5_d*_n*/ipsae_summary.json")):
        summary = json.loads(path.read_text(encoding="utf-8"))
        ptm, complex_plddt, binder_plddt, interface_plddt, iptm = confidence_values(path.parent, summary)
        sequence = sequences[summary["name"]]
        if hashlib.sha256(sequence.encode("ascii")).hexdigest() != summary["binder_sequence_sha256"]:
            raise RuntimeError(f"Sequence identity mismatch for {summary['name']}")
        rows.append(
            {
                "cohort": "original_a5_20",
                "batch": "hantaan-gc-a5-rfdiffusion",
                "design_id": summary["design_id"],
                "name": summary["name"],
                "binder_length": summary["binder_length"],
                "sequence": sequence,
                "sequence_sha256": summary["binder_sequence_sha256"],
                "model": summary["model"],
                "model_package": summary["model_package"],
                "ipSAE_min": summary["ipSAE_min"],
                "ipSAE_A_B": summary["ipSAE_A_B"],
                "ipSAE_B_A": summary["ipSAE_B_A"],
                "pTM": ptm,
                "scRMSD": "",
                "shape_complementarity": "",
                "complex_pLDDT": complex_plddt,
                "binder_pLDDT_within_complex": binder_plddt,
                "interface_pLDDT_model": interface_plddt,
                "ipTM": iptm,
                "interface_dG": "",
                "interface_dSASA": "",
                "interface_packstat": "",
                "interface_hbonds": "",
                "source_i_pae": summary["source_i_pae"],
                "source_i_ptm": summary["source_i_ptm"],
                "source_backbone_sha256": "",
                "structure_sha256": summary["files"]["structure"]["sha256"],
                "artifact_summary_path": str(path.relative_to(ROOT)),
                "coverage_note": "ipSAE and Boltz confidence; scRMSD and Rosetta interface fields not computed",
            }
        )
    if len(rows) != 20:
        raise RuntimeError(f"Expected 20 original summaries, found {len(rows)}")
    return rows


def additional_rows(sequences: dict[str, str]) -> list[dict]:
    rows = []
    for path in sorted(ADDITIONAL.glob("*/qc_summary.json")):
        summary = json.loads(path.read_text(encoding="utf-8"))
        for key in ("ipSAE_min", "pTM", "scRMSD", "shape_complementarity"):
            if not math.isfinite(summary[key]):
                raise RuntimeError(f"Invalid {key} in {path}")
        if summary["ipSAE_min"] != min(summary["ipSAE_A_B"], summary["ipSAE_B_A"]):
            raise RuntimeError(f"ipSAE arithmetic mismatch in {path}")
        for info in summary["files"].values():
            artifact = path.parent / info["path"]
            if not artifact.is_file() or sha256(artifact) != info["sha256"]:
                raise RuntimeError(f"Artifact hash mismatch: {artifact}")
        if summary["rosetta"]["structure_sha256"] != summary["files"]["structure"]["sha256"]:
            raise RuntimeError(f"Rosetta structure mismatch in {path}")
        sequence = sequences[summary["name"]]
        if hashlib.sha256(sequence.encode("ascii")).hexdigest() != summary["binder_sequence_sha256"]:
            raise RuntimeError(f"Sequence identity mismatch for {summary['name']}")
        rows.append(
            {
                "cohort": "additional_rfd_60",
                "batch": summary["batch"],
                "design_id": summary["design_id"],
                "name": summary["name"],
                "binder_length": summary["binder_length"],
                "sequence": sequence,
                "sequence_sha256": summary["binder_sequence_sha256"],
                "model": summary["model"],
                "model_package": summary["model_package"],
                "ipSAE_min": summary["ipSAE_min"],
                "ipSAE_A_B": summary["ipSAE_A_B"],
                "ipSAE_B_A": summary["ipSAE_B_A"],
                "pTM": summary["pTM"],
                "scRMSD": summary["scRMSD"],
                "shape_complementarity": summary["shape_complementarity"],
                "complex_pLDDT": summary["complex_pLDDT"],
                "binder_pLDDT_within_complex": summary["binder_pLDDT_within_complex"],
                "interface_pLDDT_model": summary["interface_pLDDT_model"],
                "ipTM": summary["ipTM"],
                "interface_dG": summary["rosetta"]["interface_dG"],
                "interface_dSASA": summary["rosetta"]["interface_dSASA"],
                "interface_packstat": summary["rosetta"]["interface_packstat"],
                "interface_hbonds": summary["rosetta"]["interface_hbonds"],
                "source_i_pae": summary["source_i_pae"],
                "source_i_ptm": summary["source_i_ptm"],
                "source_backbone_sha256": summary["source_backbone_sha256"],
                "structure_sha256": summary["files"]["structure"]["sha256"],
                "artifact_summary_path": str(path.relative_to(ROOT)),
                "coverage_note": "All four requested metrics complete; other full-benchmark inputs remain unassessed",
            }
        )
    if len(rows) != 60:
        raise RuntimeError(f"Expected 60 additional summaries, found {len(rows)}")
    return rows


def write_metrics(rows: list[dict]) -> None:
    rows.sort(key=lambda row: (row["cohort"], row["batch"], row["design_id"]))
    if len({row["name"] for row in rows}) != 80:
        raise RuntimeError("Candidate names are not unique across all 80 rows")
    with METRICS_PATH.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_inventory() -> None:
    records = [
        ("Original A5 Boltz-2/ipSAE", "complete", "20 candidates", "results/a5_ipsae_boltz2/ipsae_scores.csv", "results/a5_ipsae_boltz2/ipsae_report.json", "One strict ipSAE_min > 0.61 result; other full-benchmark inputs unavailable"),
        ("Additional RFdiffusion four-metric scoring", "complete", "60 candidates: 20 A5-short, 20 SITE1, 20 SITE3", "results/additional_rfd_boltz2_qc/qc_metrics.csv", "results/additional_rfd_boltz2_qc/qc_report.json", "ipSAE_min, pTM, scRMSD, and shape complementarity complete for all 60"),
        ("Additional source recovery", "complete", "60 MPNN tables and 30 original backbones", "results/additional_rfd_source", "modal_additional_qc.py", "Source binder chain A and target chain B validated; Boltz convention is target A and binder B"),
        ("Submission CSV formatting", "complete", "20 rows", "FINAL_SUBMISSION_TEAM_FORGEFOLD.csv", "submission_audit.json", "Format-valid fallback i_pAE order; not a full composite-scored submission"),
        ("Original A5 full QC review", "complete with missing inputs", "20 candidates", "docs/A5_FULL_COMPUTATIONAL_QC_REVIEW_2026-11-29.md", "results/a5_ipsae_boltz2/ipsae_scores.csv", "Composite score unavailable because PAE_interaction, shape complementarity, and ESM2 PLL are missing"),
        ("Additional source-field QC review", "complete with missing inputs", "60 candidates", "docs/ADDITIONAL_RFD_PROTEIN_QC_REVIEW_2026-11-29.md", "results/additional_rfd_boltz2_qc/qc_metrics.csv", "Source-field and BioPython review; final four-metric outputs supersede earlier unavailable status"),
        ("Additional metrics completion status", "superseded by final completion", "60 candidates now complete", "docs/ADDITIONAL_RFD_METRICS_COMPLETION_STATUS_2026-11-29.md", "results/additional_rfd_boltz2_qc/qc_metrics.csv", "Earlier 32/60 partial status is superseded by the resumed 60/60 run"),
        ("BindCraft SITE1 diagnostics", "complete", "55 failed or unfinished models; zero accepted designs", "results/site1_trajectory_failure_summary.json", "results/site1_trajectory_failure_modes.csv", "Diagnostic artifacts only; not scientific validation or accepted candidates"),
        ("SITE1 structural evaluation", "complete", "55 inputs; 110.15304612 seconds artifact latency", "results/site1_trajectories_eval/modal_eval_summary.json", "results/site1_trajectories_eval/modal_eval_merged.csv", "51 Foldseek OK and 4 NO_HITS; latency is not a comparative speedup"),
        ("SITE1 diversity analysis", "complete", "55 inputs; 22.69798 seconds artifact latency", "results/site1_trajectories_diversity/diversity_summary.json", "results/site1_trajectories_diversity/diversity_assignments.csv", "Diversity selection is not scientific acceptance"),
        ("Target structural verification", "complete", "169 surface patches; one geometric survivor", "docs/target_selection.md", "docs/surface_scan.md", "Target and epitope decisions remain with the scientific team"),
        ("Post-fusion trimer construction", "complete", "Protein chains A/B/C plus deposited glycan chains D/E/F", "structures/target_5ljz_trimer.pdb", "docs/target_selection.md", "Structural preparation artifact; not an experimental model validation"),
        ("Operational RFdiffusion reconciliation", "complete", "Parent and 10 children provider-reported Complete", "docs/MORNING_RFDIFFUSION_HANDOVER_2026-11-29.md", "results/rfdiffusion_a5_operational_reconciliation_2026-11-29.json", "Parent execution 24m08s; local archive/preservation gaps recorded"),
        ("Provenance discrepancy review", "human review required", "No combined ranking authorized", "docs/submission_provenance_discrepancy.md", "docs/MORNING_RFDIFFUSION_HANDOVER_2026-11-29.md", "No score transfer by ID, filename, row position, or rank"),
        ("Additional scoring pipeline", "complete", "60/60 final summaries", "modal_additional_qc.py", "results/additional_rfd_boltz2_qc/qc_metrics.csv", "Resumable pipeline; static checks and 30 source-backbone self-alignment checks passed"),
        ("Original ipSAE pipeline", "complete", "20/20 final summaries", "modal_ipsae.py", "results/a5_ipsae_boltz2/ipsae_scores.csv", "Boltz 2.2.1 with pinned 15/15 ipSAE reference scorer"),
        ("Local collation export", "complete", "80 candidate rows plus work inventory", "export_local_collation.py", "results/LOCAL_CANDIDATE_METRICS_2026-11-29.csv", "CSV-only local artifact index; no cross-team comparison"),
    ]
    with INVENTORY_PATH.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["workstream", "status", "scope", "primary_artifact", "secondary_artifact", "notes"])
        for workstream, status, scope, primary, secondary, notes in records:
            if not (ROOT / primary).exists():
                raise RuntimeError(f"Missing inventory artifact: {primary}")
            if not (ROOT / secondary).exists():
                raise RuntimeError(f"Missing inventory artifact: {secondary}")
            writer.writerow([workstream, status, scope, primary, secondary, notes])


def main() -> None:
    sequences = sequence_map()
    rows = [*original_rows(sequences), *additional_rows(sequences)]
    write_metrics(rows)
    write_inventory()
    for path in (INVENTORY_PATH, METRICS_PATH):
        print(f"{path.relative_to(ROOT)}: {sha256(path)}")


if __name__ == "__main__":
    main()
