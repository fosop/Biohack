"""Compute Boltz-2/ipSAE, pTM, scRMSD, and shape complementarity for added RFD batches.

Pilot:
    modal run modal_additional_qc.py --only a5short_d00_n0 --limit 1

Resume all remaining candidates:
    modal run modal_additional_qc.py --skip-cache-preparation

No Tamarind jobs are created. Existing provider artifacts are used only as inputs.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
from datetime import datetime, timezone
from importlib import metadata as importlib_metadata
from pathlib import Path
from typing import Any

import modal
import numpy as np
from Bio.PDB import MMCIFParser, PDBParser, Superimposer

import modal_ipsae


APP_NAME = "forgefold-additional-rfd-qc"
BATCHES = {
    "hantaan-gc-rfd-a5-short": "a5short",
    "hantaan-gc-rfd-site1": "site1",
    "hantaan-gc-rfd-site3": "site3",
}
SOURCE_ROOT = Path("results/additional_rfd_source")
SCORES_ROOT = Path(r"C:\Users\Don\biohack\Biohack")
OUTPUT_ROOT = Path("results/additional_rfd_boltz2_qc")
AA_PATTERN = modal_ipsae.AA_PATTERN
app = modal.App(APP_NAME)
app.include(modal_ipsae.app)

rosetta_image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install(
        "biopython==1.88",
        "pyrosetta==2026.29+releasequarterly.80a0635615",
        find_links="https://west.rosettacommons.org/pyrosetta/quarterly/release",
    )
    .add_local_python_source("modal_ipsae")
)

if os.name == "nt":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(f"{path.suffix}.{os.getpid()}.tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def load_designs(scores_root: Path = SCORES_ROOT, source_root: Path = SOURCE_ROOT) -> list[dict[str, Any]]:
    designs = []
    for batch, prefix in BATCHES.items():
        scores_csv = scores_root / f"{batch}-scores.csv"
        rows = modal_ipsae.read_csv(scores_csv)
        if len(rows) != 20:
            raise ValueError(f"Expected 20 rows for {batch}, found {len(rows)}")
        target_sequences = set()
        for row in rows:
            name = row["name"].strip()
            design_index = int(row["design"])
            sequence_index = int(row["n"])
            job_name = name.split("_design", 1)[0]
            if job_name != f"{batch}-{int(job_name.rsplit('-', 1)[1])}":
                raise ValueError(f"Invalid job/name mapping for {name}")
            mpnn_path = source_root / job_name / "designability" / "design0" / "mpnn_results.csv"
            matching = [
                candidate
                for candidate in modal_ipsae.read_csv(mpnn_path)
                if int(candidate["design"]) == 0 and int(candidate["n"]) == sequence_index
            ]
            if len(matching) != 1:
                raise ValueError(f"Expected one MPNN row for {name}")
            chains = matching[0]["seq"].split("/")
            if len(chains) != 2:
                raise ValueError(f"Expected target/binder sequences for {name}")
            target_sequence, binder_sequence = (value.strip().upper() for value in chains)
            if binder_sequence != row["seq"].strip().upper():
                raise ValueError(f"Binder mismatch for {name}")
            for label, sequence in (("target", target_sequence), ("binder", binder_sequence)):
                if not AA_PATTERN.fullmatch(sequence):
                    raise ValueError(f"Invalid {label} sequence for {name}")
            target_sequences.add(target_sequence)
            backbone_path = source_root / job_name / "rfdiffusion_output.pdb"
            designs.append(
                {
                    "name": name,
                    "batch": batch,
                    "design_id": f"{prefix}_d{design_index:02d}_n{sequence_index}",
                    "design_index": design_index,
                    "sequence_index": sequence_index,
                    "target_chain": "A",
                    "binder_chain": "B",
                    "target_sequence": target_sequence,
                    "binder_sequence": binder_sequence,
                    "source_i_pae": float(row["i_pae"]),
                    "source_i_ptm": float(row["i_ptm"]),
                    "source_mpnn_csv": str(mpnn_path.resolve()),
                    "source_mpnn_sha256": modal_ipsae.sha256_file(mpnn_path),
                    "source_backbone_pdb": str(backbone_path.resolve()),
                    "source_backbone_sha256": modal_ipsae.sha256_file(backbone_path),
                    "source_backbone_binder_chain": "A",
                    "source_backbone_target_chain": "B",
                    "target_sequence_sha256": modal_ipsae.sha256_bytes(target_sequence.encode("ascii")),
                    "binder_sequence_sha256": modal_ipsae.sha256_bytes(binder_sequence.encode("ascii")),
                }
            )
        if len(target_sequences) != 1:
            raise ValueError(f"Expected one target sequence for {batch}")
    if len(designs) != 60 or len({row["name"] for row in designs}) != 60:
        raise ValueError("Expected 60 uniquely named candidates")
    if len({row["design_id"] for row in designs}) != 60:
        raise ValueError("Design identifiers are not unique")
    return sorted(designs, key=lambda row: (row["batch"], row["design_index"], row["sequence_index"]))


def ca_atoms(path: Path, chain_id: str) -> list[Any]:
    parser = MMCIFParser(QUIET=True) if path.suffix.lower() in {".cif", ".mmcif"} else PDBParser(QUIET=True)
    structure = parser.get_structure(path.stem, str(path))
    chain = structure[0][chain_id]
    return [residue["CA"] for residue in chain if residue.id[0] == " " and "CA" in residue]


def calculate_binder_scrmsd(design: dict[str, Any], predicted_structure: Path) -> float:
    source_path = Path(design["source_backbone_pdb"])
    if modal_ipsae.sha256_file(source_path) != design["source_backbone_sha256"]:
        raise RuntimeError(f"Source backbone hash changed for {design['name']}")
    source_atoms = ca_atoms(source_path, design["source_backbone_binder_chain"])
    predicted_atoms = ca_atoms(predicted_structure, design["binder_chain"])
    expected = len(design["binder_sequence"])
    if len(source_atoms) != expected or len(predicted_atoms) != expected:
        raise RuntimeError(
            f"C-alpha count mismatch for {design['name']}: "
            f"source={len(source_atoms)}, predicted={len(predicted_atoms)}, expected={expected}"
        )
    superimposer = Superimposer()
    superimposer.set_atoms(source_atoms, predicted_atoms)
    value = float(superimposer.rms)
    if not math.isfinite(value):
        raise RuntimeError(f"Non-finite scRMSD for {design['name']}")
    return value


@app.function(image=rosetta_image, cpu=2, memory=8192, timeout=60 * 60, max_containers=4)
def score_shape(payload: dict[str, Any]) -> dict[str, Any]:
    import pyrosetta
    from Bio.PDB import MMCIFParser, PDBIO

    work = Path("/tmp") / payload["design_id"]
    work.mkdir(parents=True, exist_ok=True)
    cif_path = work / "complex.cif"
    pdb_path = work / "complex.pdb"
    cif_path.write_bytes(payload["structure"])
    if modal_ipsae.sha256_file(cif_path) != payload["structure_sha256"]:
        raise RuntimeError(f"Structure hash mismatch for {payload['design_id']}")
    structure = MMCIFParser(QUIET=True).get_structure(payload["design_id"], str(cif_path))
    if {chain.id for chain in structure[0]} != {"A", "B"}:
        raise RuntimeError(f"Unexpected chains for {payload['design_id']}")
    writer = PDBIO()
    writer.set_structure(structure)
    writer.save(str(pdb_path))
    pyrosetta.init(extra_options="-mute all")
    pose = pyrosetta.pose_from_pdb(str(pdb_path))
    analyzer = pyrosetta.rosetta.protocols.analysis.InterfaceAnalyzerMover(1)
    analyzer.set_scorefunction(pyrosetta.get_fa_scorefxn())
    analyzer.set_compute_packstat(True)
    analyzer.set_compute_interface_energy(True)
    analyzer.set_calc_dSASA(True)
    analyzer.set_calc_hbond_sasaE(True)
    analyzer.set_compute_interface_sc(True)
    analyzer.set_pack_separated(True)
    analyzer.apply(pose)
    data = analyzer.get_all_data()
    result = {
        "status": "ok",
        "design_id": payload["design_id"],
        "created_at": utc_now(),
        "shape_complementarity": float(data.sc_value),
        "interface_dG": float(analyzer.get_interface_dG()),
        "interface_dSASA": float(analyzer.get_interface_delta_sasa()),
        "interface_packstat": float(analyzer.get_interface_packstat()),
        "interface_hbonds": int(data.interface_hbonds),
        "interface": "A_B (interface_jump=1)",
        "interface_jump": 1,
        "rosetta_package": importlib_metadata.version("pyrosetta"),
        "structure_sha256": payload["structure_sha256"],
        "pdb_sha256": modal_ipsae.sha256_file(pdb_path),
        "rosetta_log": "PyRosetta InterfaceAnalyzerMover; fa_scorefxn; pack_separated=true",
    }
    if not all(math.isfinite(result[key]) for key in ("shape_complementarity", "interface_dG", "interface_dSASA", "interface_packstat")):
        raise RuntimeError(f"Non-finite Rosetta result for {payload['design_id']}")
    return result


def finalize_design(design: dict[str, Any], output_root: Path) -> dict[str, Any]:
    design_dir = output_root / design["design_id"]
    ipsae_path = design_dir / "ipsae_summary.json"
    shape_path = design_dir / "shape.json"
    final_path = design_dir / "qc_summary.json"
    summary = json.loads(ipsae_path.read_text(encoding="utf-8"))
    shape = json.loads(shape_path.read_text(encoding="utf-8"))
    confidence_path = design_dir / summary["files"]["confidence"]["path"]
    structure_path = design_dir / summary["files"]["structure"]["path"]
    confidence = json.loads(confidence_path.read_text(encoding="utf-8"))
    with np.load(design_dir / summary["files"]["plddt"]["path"]) as archive:
        plddt = np.asarray(archive["plddt"], dtype=float)
    if plddt.shape != (len(design["target_sequence"]) + len(design["binder_sequence"]),):
        raise RuntimeError(f"Unexpected pLDDT shape for {design['name']}")
    complex_plddt = float(plddt.mean())
    binder_plddt = float(plddt[-len(design["binder_sequence"]):].mean())
    if not math.isclose(complex_plddt, float(confidence["complex_plddt"]), abs_tol=1e-6):
        raise RuntimeError(f"Complex pLDDT mismatch for {design['name']}")
    summary.update(
        {
            "batch": design["batch"],
            "pTM": float(confidence["ptm"]),
            "ipTM": float(confidence["iptm"]),
            "complex_pLDDT": complex_plddt,
            "binder_pLDDT_within_complex": binder_plddt,
            "interface_pLDDT_model": float(confidence["complex_iplddt"]),
            "scRMSD": calculate_binder_scrmsd(design, structure_path),
            "scRMSD_definition": (
                "C-alpha RMSD after optimal superposition of source RFdiffusion binder chain A "
                "and Boltz binder chain B; target chains are not used for alignment"
            ),
            "source_backbone_pdb": design["source_backbone_pdb"],
            "source_backbone_sha256": design["source_backbone_sha256"],
            "shape_complementarity": shape["shape_complementarity"],
            "rosetta": shape,
        }
    )
    summary["status"] = "ok"
    summary["completed_at"] = utc_now()
    write_json(final_path, summary)
    return summary


def write_aggregate(output_root: Path, designs: list[dict[str, Any]]) -> None:
    summaries = []
    missing = []
    for design in designs:
        path = output_root / design["design_id"] / "qc_summary.json"
        if path.is_file():
            summaries.append(json.loads(path.read_text(encoding="utf-8")))
        else:
            missing.append(design["name"])
    summaries.sort(key=lambda row: (row["batch"], row["name"]))
    fields = [
        "batch", "name", "design_id", "ipSAE_min", "ipSAE_A_B", "ipSAE_B_A", "pTM",
        "scRMSD", "shape_complementarity", "complex_pLDDT", "binder_pLDDT_within_complex",
        "interface_pLDDT_model", "ipTM", "interface_dG", "interface_dSASA", "interface_packstat",
        "interface_hbonds", "source_i_pae", "source_i_ptm", "source_backbone_sha256", "structure_sha256",
    ]
    output_root.mkdir(parents=True, exist_ok=True)
    with (output_root / "qc_metrics.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for summary in summaries:
            row = {key: summary.get(key) for key in fields}
            row["interface_dG"] = summary["rosetta"]["interface_dG"]
            row["interface_dSASA"] = summary["rosetta"]["interface_dSASA"]
            row["interface_packstat"] = summary["rosetta"]["interface_packstat"]
            row["interface_hbonds"] = summary["rosetta"]["interface_hbonds"]
            row["structure_sha256"] = summary["files"]["structure"]["sha256"]
            writer.writerow(row)
    by_batch = {}
    for batch in BATCHES:
        rows = [row for row in summaries if row["batch"] == batch]
        by_batch[batch] = {
            "completed": len(rows),
            "ipSAE_min>0.61": sum(row["ipSAE_min"] > 0.61 for row in rows),
            "pTM>0.70": sum(row["pTM"] > 0.70 for row in rows),
            "scRMSD<2.0": sum(row["scRMSD"] < 2.0 for row in rows),
            "shape_complementarity>0.50": sum(row["shape_complementarity"] > 0.50 for row in rows),
        }
    write_json(
        output_root / "qc_report.json",
        {
            "status": "complete" if len(summaries) == len(designs) else "partial",
            "created_at": utc_now(),
            "cohort_size": len(designs),
            "completed_designs": len(summaries),
            "missing_designs": missing,
            "by_batch": by_batch,
            "model": "boltz2",
            "model_package_version": modal_ipsae.BOLTZ_PACKAGE.split("==", 1)[1],
            "reference_commit": modal_ipsae.REFERENCE_COMMIT,
            "reference_script_sha256": modal_ipsae.sha256_file(modal_ipsae.REFERENCE_SCRIPT),
            "interpretation_limits": [
                "These are new Boltz2 predictions, not recovered Tamarind AlphaFold metrics.",
                "scRMSD compares original RFdiffusion binder chain A with Boltz binder chain B.",
                "Shape complementarity uses PyRosetta InterfaceAnalyzerMover on the Boltz complex.",
                "Computational metrics do not establish binding, expression, or experimental suitability.",
            ],
        },
    )


def local_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_ROOT)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--only", default="")
    parser.add_argument("--batch", choices=[*BATCHES, ""], default="")
    parser.add_argument("--skip-cache-preparation", action="store_true")
    args = parser.parse_args(argv)
    if args.limit < 0:
        parser.error("--limit must be nonnegative")
    designs = load_designs()
    selected = [row for row in designs if (not args.batch or row["batch"] == args.batch) and (not args.only or args.only in row["design_id"])]
    if args.limit:
        selected = selected[: args.limit]
    if not selected:
        parser.error("No designs selected")
    pending = [row for row in selected if not (args.output_dir / row["design_id"] / "qc_summary.json").is_file()]
    pending_predictions = [row for row in pending if not (args.output_dir / row["design_id"] / "ipsae_summary.json").is_file()]
    if pending_predictions and not args.skip_cache_preparation:
        cache = modal_ipsae.prepare_cache.remote()
        print(f"Boltz cache ready: {cache}", flush=True)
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
        shape_inputs.append(
            {
                "design_id": design["design_id"],
                "structure": structure_path.read_bytes(),
                "structure_sha256": summary["files"]["structure"]["sha256"],
            }
        )
    for shape in score_shape.map(shape_inputs):
        write_json(args.output_dir / shape["design_id"] / "shape.json", shape)
    for design in pending:
        finalize_design(design, args.output_dir)
    write_aggregate(args.output_dir, designs)
    print(f"Completed {len(selected)} selected designs; aggregate: {args.output_dir}", flush=True)
    return 0


@app.local_entrypoint()
def main(output_dir: str = str(OUTPUT_ROOT), limit: int = 0, only: str = "", batch: str = "", skip_cache_preparation: bool = False) -> None:
    argv = ["--output-dir", output_dir, "--limit", str(limit)]
    if only:
        argv.extend(["--only", only])
    if batch:
        argv.extend(["--batch", batch])
    if skip_cache_preparation:
        argv.append("--skip-cache-preparation")
    local_main(argv)


if __name__ == "__main__":
    raise SystemExit(local_main())
