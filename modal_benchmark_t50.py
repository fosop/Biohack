"""Generate consistent Boltz-2/interface metrics for the existing HTNV Top50 cohort."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

import numpy as np
import modal

import modal_additional_qc
import modal_ipsae

APP_NAME = "forgefold-benchmark-t50"
INPUT_CSV = Path(r"C:\Users\Don\biohack\Biohack\HTNV_top50_designs.csv")
OUTPUT_ROOT = Path("results/benchmark_t50_boltz2")
app = modal.App(APP_NAME)
app.include(modal_additional_qc.app)


def target_sequence() -> str:
    source = Path("results/additional_rfd_source/hantaan-gc-rfd-a5-short-0/designability/design0/mpnn_results.csv")
    row = modal_ipsae.read_csv(source)[0]
    target = row["seq"].split("/")[0].strip().upper()
    if len(target) != 374 or modal_ipsae.sha256_bytes(target.encode("ascii")) != "9fadce74aa6b026b681ce72498dd3fd57d70d5f21db1b5eec346b0ce27be7b62":
        raise ValueError("Unexpected target sequence or provenance")
    return target


def load_designs() -> list[dict[str, Any]]:
    target = target_sequence()
    designs = []
    for row in modal_ipsae.read_csv(INPUT_CSV):
        sequence = row["sequence"].strip().upper()
        if not modal_ipsae.AA_PATTERN.fullmatch(sequence):
            raise ValueError(f"Invalid binder sequence for {row['unique_id']}")
        name = f"htnv_top50/{row['unique_id']}"
        design_id = f"htnv_{row['job']}_{row['design_id']}"
        designs.append(
            {
                "name": name,
                "batch": "HTNV_top50_designs",
                "design_id": design_id,
                "target_chain": "A",
                "binder_chain": "B",
                "target_sequence": target,
                "binder_sequence": sequence,
                "source_i_pae": float(row["min_design_to_target_pae"]),
                "source_i_ptm": float(row["b2_iptm"]),
                "source_mpnn_csv": str(INPUT_CSV.resolve()),
                "source_mpnn_sha256": modal_ipsae.sha256_file(INPUT_CSV),
                "target_sequence_sha256": modal_ipsae.sha256_bytes(target.encode("ascii")),
                "binder_sequence_sha256": modal_ipsae.sha256_bytes(sequence.encode("ascii")),
                "native_composite_score": float(row["composite_score"]),
                "native_rank": int(row["rank"]),
                "site": row["site"],
                "job": row["job"],
            }
        )
    if len(designs) != 50 or len({row["name"] for row in designs}) != 50:
        raise ValueError("Expected 50 unique current-Top50 designs")
    if len({row["binder_sequence"] for row in designs}) != 50:
        raise ValueError("Current Top50 sequences are not unique")
    return designs


def pae_interaction(design: dict[str, Any], summary: dict[str, Any], directory: Path) -> float:
    with np.load(directory / summary["files"]["pae"]["path"]) as archive:
        pae = np.asarray(archive["pae"], dtype=float)
    binder_length = len(design["binder_sequence"])
    target_length = len(design["target_sequence"])
    if pae.shape != (target_length + binder_length, target_length + binder_length):
        raise RuntimeError(f"PAE shape mismatch for {design['name']}")
    return float((pae[:binder_length, binder_length:].mean() + pae[binder_length:, :binder_length].mean()) / 2)


def finalize(design: dict[str, Any], output_root: Path) -> None:
    directory = output_root / design["design_id"]
    summary = json.loads((directory / "ipsae_summary.json").read_text(encoding="utf-8"))
    shape = json.loads((directory / "shape.json").read_text(encoding="utf-8"))
    confidence = json.loads((directory / summary["files"]["confidence"]["path"]).read_text(encoding="utf-8"))
    with np.load(directory / summary["files"]["plddt"]["path"]) as archive:
        plddt = np.asarray(archive["plddt"], dtype=float)
    result = {
        "status": "ok",
        "name": design["name"],
        "batch": design["batch"],
        "design_id": design["design_id"],
        "site": design["site"],
        "job": design["job"],
        "native_composite_score": design["native_composite_score"],
        "native_rank": design["native_rank"],
        "model": summary["model"],
        "model_package": summary["model_package"],
        "binder_sequence_sha256": summary["binder_sequence_sha256"],
        "binder_length": summary["binder_length"],
        "ipSAE_min": summary["ipSAE_min"],
        "ipSAE_A_B": summary["ipSAE_A_B"],
        "ipSAE_B_A": summary["ipSAE_B_A"],
        "pTM": float(confidence["ptm"]),
        "ipTM": float(confidence["iptm"]),
        "pLDDT": float(plddt.mean()),
        "binder_pLDDT_within_complex": float(plddt[-summary["binder_length"]:].mean()),
        "interface_pLDDT_model": float(confidence["complex_iplddt"]),
        "PAE_interaction": pae_interaction(design, summary, directory),
        "shape_complementarity": shape["shape_complementarity"],
        "rosetta": shape,
        "files": summary["files"],
        "input_provenance": {
            "source_mpnn_csv": design["source_mpnn_csv"],
            "source_mpnn_sha256": design["source_mpnn_sha256"],
            "target_sequence_sha256": design["target_sequence_sha256"],
            "native_composite_score": design["native_composite_score"],
            "native_rank": design["native_rank"],
        },
    }
    modal_additional_qc.write_json(directory / "benchmark_summary.json", result)


def write_aggregate(designs: list[dict[str, Any]], output_root: Path) -> None:
    rows = []
    for design in designs:
        path = output_root / design["design_id"] / "benchmark_summary.json"
        if path.is_file():
            rows.append(json.loads(path.read_text(encoding="utf-8")))
    rows.sort(key=lambda row: row["native_rank"])
    fields = [
        "name", "batch", "design_id", "site", "job", "native_composite_score", "native_rank",
        "model", "model_package", "binder_sequence_sha256", "binder_length", "ipSAE_min",
        "ipSAE_A_B", "ipSAE_B_A", "pTM", "ipTM", "pLDDT", "binder_pLDDT_within_complex",
        "interface_pLDDT_model", "PAE_interaction", "shape_complementarity",
    ]
    output_root.mkdir(parents=True, exist_ok=True)
    with (output_root / "benchmark_metrics.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows([{key: row.get(key) for key in fields} for row in rows])
    modal_additional_qc.write_json(
        output_root / "benchmark_report.json",
        {
            "status": "complete" if len(rows) == len(designs) else "partial",
            "cohort_size": len(designs),
            "completed_designs": len(rows),
            "missing_designs": [design["name"] for design in designs if not (output_root / design["design_id"] / "benchmark_summary.json").is_file()],
            "interpretation": "New Boltz2 predictions using the same settings as the local 80-candidate cohort; not recovery of native HTNV scores",
        },
    )


def local_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_ROOT)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--only", default="")
    parser.add_argument("--skip-cache-preparation", action="store_true")
    args = parser.parse_args(argv)
    designs = load_designs()
    selected = [row for row in designs if not args.only or args.only in row["design_id"]]
    if args.limit:
        selected = selected[: args.limit]
    if not selected:
        parser.error("No designs selected")
    pending = [row for row in selected if not (args.output_dir / row["design_id"] / "benchmark_summary.json").is_file()]
    pending_predictions = [row for row in pending if not (args.output_dir / row["design_id"] / "ipsae_summary.json").is_file()]
    if pending_predictions and not args.skip_cache_preparation:
        print(modal_ipsae.prepare_cache.remote(), flush=True)
    if pending_predictions:
        for result in modal_ipsae.predict_design.map(pending_predictions):
            modal_ipsae.score_prediction(result, args.output_dir)
    shape_inputs = []
    for design in pending:
        shape_path = args.output_dir / design["design_id"] / "shape.json"
        if shape_path.is_file():
            continue
        summary_path = args.output_dir / design["design_id"] / "ipsae_summary.json"
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        structure_path = summary_path.parent / summary["files"]["structure"]["path"]
        shape_inputs.append({"design_id": design["design_id"], "structure": structure_path.read_bytes(), "structure_sha256": summary["files"]["structure"]["sha256"]})
    for shape in modal_additional_qc.score_shape.map(shape_inputs):
        modal_additional_qc.write_json(args.output_dir / shape["design_id"] / "shape.json", shape)
    for design in pending:
        finalize(design, args.output_dir)
    write_aggregate(designs, args.output_dir)
    print(f"Completed {len(selected)} selected designs", flush=True)
    return 0


@app.local_entrypoint()
def main(output_dir: str = str(OUTPUT_ROOT), limit: int = 0, only: str = "", skip_cache_preparation: bool = False) -> None:
    argv = ["--output-dir", output_dir, "--limit", str(limit)]
    if only:
        argv.extend(["--only", only])
    if skip_cache_preparation:
        argv.append("--skip-cache-preparation")
    local_main(argv)


if __name__ == "__main__":
    raise SystemExit(local_main())
