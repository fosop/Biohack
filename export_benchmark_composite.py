#!/usr/bin/env python3
"""Apply the official protein-qc standard composite consistently to 130 candidates."""

from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

import numpy as np
from Bio.SeqUtils.ProtParam import ProteinAnalysis

ROOT = Path(__file__).resolve().parent
LOCAL_INPUT = ROOT / "results/LOCAL_CANDIDATE_METRICS_2026-11-29.csv"
HTNV_INPUT = ROOT / "results/benchmark_t50_boltz2/benchmark_metrics.csv"
PLL_INPUT = ROOT / "results/esm2_pll/esm2_pll.csv"
ALL_OUTPUT = ROOT / "results/BENCHMARK_COMPOSITE_ALL_2026-11-29.csv"
T50_OUTPUT = ROOT / "results/BENCHMARK_COMPOSITE_T50_2026-11-29.csv"
SUMMARY_OUTPUT = ROOT / "results/BENCHMARK_COMPOSITE_T50_SUMMARY_2026-11-29.json"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def pae_interaction(summary_path: Path, binder_length: int, target_length: int) -> float:
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    with np.load(summary_path.parent / summary["files"]["pae"]["path"]) as archive:
        pae = np.asarray(archive["pae"], dtype=float)
    if pae.shape != (target_length + binder_length, target_length + binder_length):
        raise RuntimeError(f"PAE shape mismatch for {summary_path.parent.name}")
    return float((pae[:binder_length, binder_length:].mean() + pae[binder_length:, :binder_length].mean()) / 2)


def local_rows() -> list[dict]:
    rows = []
    for row in read_csv(LOCAL_INPUT):
        design_id = row["design_id"]
        if row["cohort"] == "original_a5_20":
            directory = ROOT / "results/a5_ipsae_boltz2" / design_id
            summary_path = directory / "ipsae_summary.json"
            shape_path = directory / "shape.json"
            scrmsd_path = directory / "scrmsd.json"
        else:
            directory = ROOT / "results/additional_rfd_boltz2_qc" / design_id
            summary_path = directory / "qc_summary.json"
            shape_path = directory / "shape.json"
            scrmsd_path = None
        shape = json.loads(shape_path.read_text(encoding="utf-8"))["shape_complementarity"]
        scrmsd = json.loads(scrmsd_path.read_text(encoding="utf-8"))["scRMSD"] if scrmsd_path else row["scRMSD"]
        rows.append(
            {
                "cohort": row["cohort"],
                "batch": row["batch"],
                "design_id": design_id,
                "name": row["name"],
                "native_rank": "",
                "sequence": row["sequence"],
                "sequence_sha256": row["sequence_sha256"],
                "model": row["model"],
                "model_package": row["model_package"],
                "ipSAE_min": float(row["ipSAE_min"]),
                "pTM": float(row["pTM"]),
                "scRMSD": float(scrmsd),
                "shape_complementarity": float(shape),
                "pLDDT": float(row["complex_pLDDT"]),
                "ipTM": float(row["ipTM"]),
                "PAE_interaction": pae_interaction(summary_path, int(row["binder_length"]), 374),
                "source_backbone_sha256": row["source_backbone_sha256"],
                "structure_sha256": row["structure_sha256"],
                "artifact_summary_path": row["artifact_summary_path"],
            }
        )
    if len(rows) != 80:
        raise RuntimeError(f"Expected 80 local rows, found {len(rows)}")
    return rows


def htnv_rows() -> list[dict]:
    source_path = Path(r"C:\Users\Don\biohack\Biohack\HTNV_top50_designs.csv")
    sequences = {f"htnv_top50/{row['unique_id']}": row["sequence"].strip().upper() for row in read_csv(source_path)}
    rows = []
    for row in read_csv(HTNV_INPUT):
        sequence_sha256 = row["binder_sequence_sha256"]
        sequence = sequences[row["name"]]
        if hashlib.sha256(sequence.encode("ascii")).hexdigest() != sequence_sha256:
            raise RuntimeError(f"Comparator sequence hash mismatch for {row['name']}")
        rows.append(
            {
                "cohort": "HTNV_top50_designs",
                "batch": row["job"],
                "design_id": row["design_id"],
                "name": row["name"],
                "native_rank": int(row["native_rank"]),
                "sequence": sequence,
                "sequence_sha256": sequence_sha256,
                "model": row["model"],
                "model_package": row["model_package"],
                "ipSAE_min": float(row["ipSAE_min"]),
                "pTM": float(row["pTM"]),
                "scRMSD": "",
                "shape_complementarity": float(row["shape_complementarity"]),
                "pLDDT": float(row["pLDDT"]),
                "ipTM": float(row["ipTM"]),
                "PAE_interaction": float(row["PAE_interaction"]),
                "source_backbone_sha256": "",
                "structure_sha256": "",
                "artifact_summary_path": f"results/benchmark_t50_boltz2/{row['design_id']}/benchmark_summary.json",
                "native_composite_score": float(row["native_composite_score"]),
            }
        )
    if len(rows) != 50:
        raise RuntimeError(f"Expected 50 HTNV rows, found {len(rows)}")
    return rows


def pll_map() -> dict[str, dict]:
    rows = read_csv(PLL_INPUT)
    if len(rows) != 130:
        raise RuntimeError(f"Expected 130 PLL rows, found {len(rows)}")
    return {row["sequence_sha256"]: row for row in rows}


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows([{key: row.get(key) for key in fields} for row in rows])


def main() -> None:
    rows = [*local_rows(), *htnv_rows()]
    pll = pll_map()
    current_names = {row["name"] for row in htnv_rows()}
    for row in rows:
        score = pll[row["sequence_sha256"]]
        row["esm2_pll_normalized"] = float(score["pll_normalized"])
        row["pLDDT_ipTM_PAE_SC_PLL_complete"] = True
        row["composite_score"] = (
            0.30 * row["pLDDT"]
            + 0.20 * row["ipTM"]
            + 0.20 * (1 - row["PAE_interaction"] / 20)
            + 0.15 * row["shape_complementarity"]
            + 0.15 * row["esm2_pll_normalized"]
        )
        if not math.isfinite(row["composite_score"]):
            raise RuntimeError(f"Non-finite composite for {row['name']}")
        analysis = ProteinAnalysis(row["sequence"])
        row["instability_index"] = float(analysis.instability_index())
        row["gravy"] = float(analysis.gravy())
        row["even_cysteines"] = row["sequence"].count("C") % 2 == 0
        row["available_hard_checks"] = {
            "pLDDT>0.85": row["pLDDT"] > 0.85,
            "pTM>0.70": row["pTM"] > 0.70,
            "scRMSD<2.0": row["scRMSD"] < 2.0 if row["scRMSD"] != "" else None,
            "ipSAE_min>0.61": row["ipSAE_min"] > 0.61,
            "ipTM>0.50": row["ipTM"] > 0.50,
            "PAE_interaction<10": row["PAE_interaction"] < 10,
            "shape_complementarity>0.50": row["shape_complementarity"] > 0.50,
            "esm2_pll_normalized>0.0": row["esm2_pll_normalized"] > 0.0,
            "instability_index<40": row["instability_index"] < 40,
            "gravy<0.4": row["gravy"] < 0.4,
            "even_cysteines": row["even_cysteines"],
        }
        row["full_sequential_filter_evaluable"] = all(value is not None for value in row["available_hard_checks"].values())
        row["coverage_note"] = "Official standard composite computed; other sequential/full-QC inputs remain unassessed"
    rows.sort(key=lambda row: (-row["composite_score"], row["name"]))
    for rank, row in enumerate(rows, 1):
        row["benchmark_rank"] = rank
        row["in_benchmark_T50"] = rank <= 50
        row["current_T50_retained"] = row["name"] in current_names
    fields = [
        "benchmark_rank", "in_benchmark_T50", "current_T50_retained", "cohort", "batch", "design_id", "name",
        "native_rank", "sequence", "sequence_sha256", "model", "model_package", "composite_score",
        "pLDDT", "ipTM", "PAE_interaction", "shape_complementarity", "esm2_pll_normalized", "ipSAE_min",
        "pTM", "scRMSD", "instability_index", "gravy", "even_cysteines", "source_backbone_sha256",
        "structure_sha256", "artifact_summary_path", "full_sequential_filter_evaluable", "coverage_note",
        "available_hard_checks",
    ]
    write_csv(ALL_OUTPUT, rows, fields)
    top50 = rows[:50]
    write_csv(T50_OUTPUT, top50, fields)
    summary = {
        "status": "complete",
        "formula": "0.30*pLDDT + 0.20*ipTM + 0.20*(1-PAE_interaction/20) + 0.15*shape_complementarity + 0.15*esm2_pll_normalized",
        "cohort_size": len(rows),
        "t50_size": len(top50),
        "t50_composite_threshold": top50[-1]["composite_score"],
        "t50_by_cohort": dict(Counter(row["cohort"] for row in top50)),
        "local_original_a5_in_t50": sum(row["cohort"] == "original_a5_20" for row in top50),
        "local_additional_rfd_in_t50": sum(row["cohort"] == "additional_rfd_60" for row in top50),
        "current_top50_retained": sum(row["current_T50_retained"] for row in top50),
        "strict_ipSAE_passes_all_130": sum(row["ipSAE_min"] > 0.61 for row in rows),
        "full_sequential_filter_evaluable": sum(row["full_sequential_filter_evaluable"] for row in rows),
        "limitation": "This is the official standard composite ranking, not a complete sequential-filter or experimental validation. Current-Top50 scRMSD and other full-QC inputs remain unassessed.",
    }
    SUMMARY_OUTPUT.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
