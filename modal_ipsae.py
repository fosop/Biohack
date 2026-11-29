"""Generate Boltz2 PAE matrices for the verified A5 cohort and compute ipSAE.

Pilot:
    modal run modal_ipsae.py --limit 1

Full cohort:
    modal run modal_ipsae.py

This is a new Boltz2 prediction, not recovery of Tamarind's original AlphaFold
metrics. The pinned Adaptyv/Nipah reference scorer is run locally at 15/15.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from importlib import metadata as importlib_metadata
from pathlib import Path
from typing import Any

import modal

APP_NAME = "forgefold-a5-boltz-ipsae"
MODEL_NAME = "boltz2"
BOLTZ_PACKAGE = "boltz==2.2.1"
REFERENCE_COMMIT = "80e0d569ee4838d10ae27a2ba6b8d8fdd1e1d865"
PAE_CUTOFF = 15
DIST_CUTOFF = 15
CACHE_PATH = Path("/root/.boltz")
REFERENCE_SCRIPT = (
    Path(__file__).parent / "external" / "nipah_ipsae_pipeline" / "ipsae.py"
)
PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_SCORES_CSV = (
    PROJECT_ROOT.parents[1]
    / "biohack"
    / "Biohack"
    / "hantaan-gc-a5-rfdiffusion-scores.csv"
    if len(PROJECT_ROOT.parents) > 1
    else PROJECT_ROOT / "hantaan-gc-a5-rfdiffusion-scores.csv"
)
AA_PATTERN = re.compile(r"^[ACDEFGHIKLMNPQRSTVWY]+$")

if os.name == "nt":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

boltz_image = modal.Image.debian_slim(python_version="3.11").pip_install(
    BOLTZ_PACKAGE
)
app = modal.App(APP_NAME)
cache_volume = modal.Volume.from_name(
    "forgefold-boltz-cache-v1", create_if_missing=True, version=2
)
CACHE_MOUNTS = {str(CACHE_PATH): cache_volume}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_csv(path: Path, delimiter: str = ",") -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle, delimiter=delimiter))


def load_designs(scores_csv: Path) -> list[dict[str, Any]]:
    if not scores_csv.is_file():
        raise ValueError(f"Scores CSV does not exist: {scores_csv}")
    rows = read_csv(scores_csv)
    if len(rows) != 20:
        raise ValueError(f"Expected 20 verified A5 rows, found {len(rows)}")
    designs = []
    target_sequences = set()
    for row in rows:
        name = row["name"].strip()
        design_index = int(row["design"])
        sequence_index = int(row["n"])
        job_name = name.split("_design", 1)[0]
        mpnn_path = (
            scores_csv.parent
            / job_name
            / "designability"
            / "design0"
            / "mpnn_results.csv"
        )
        mpnn_rows = read_csv(mpnn_path)
        matching = [
            candidate
            for candidate in mpnn_rows
            if int(candidate["design"]) == 0
            and int(candidate["n"]) == sequence_index
        ]
        if len(matching) != 1:
            raise ValueError(f"Expected one MPNN source row for {name}: {mpnn_path}")
        chains = matching[0]["seq"].split("/")
        if len(chains) != 2:
            raise ValueError(f"Expected target/binder sequences for {name}")
        target_sequence, binder_sequence = (value.strip().upper() for value in chains)
        if binder_sequence != row["seq"].strip().upper():
            raise ValueError(f"Combined/MPNN binder mismatch for {name}")
        for label, sequence in (("target", target_sequence), ("binder", binder_sequence)):
            if not AA_PATTERN.fullmatch(sequence):
                raise ValueError(f"Invalid {label} sequence for {name}")
        target_sequences.add(target_sequence)
        designs.append(
            {
                "name": name,
                "design_id": f"a5_d{design_index:02d}_n{sequence_index}",
                "design_index": design_index,
                "sequence_index": sequence_index,
                "target_chain": "A",
                "binder_chain": "B",
                "target_sequence": target_sequence,
                "binder_sequence": binder_sequence,
                "source_i_pae": float(row["i_pae"]),
                "source_i_ptm": float(row["i_ptm"]),
                "source_mpnn_csv": str(mpnn_path.resolve()),
                "source_mpnn_sha256": sha256_file(mpnn_path),
                "target_sequence_sha256": sha256_bytes(target_sequence.encode("ascii")),
                "binder_sequence_sha256": sha256_bytes(binder_sequence.encode("ascii")),
            }
        )
    if len(target_sequences) != 1:
        raise ValueError(f"Expected one shared target sequence, found {len(target_sequences)}")
    if len({design["name"] for design in designs}) != 20:
        raise ValueError("A5 design names are not unique")
    if len({design["design_id"] for design in designs}) != 20:
        raise ValueError("A5 design identifiers are not unique")
    return sorted(designs, key=lambda design: (design["source_i_pae"], -design["source_i_ptm"]))


def prediction_yaml(design: dict[str, Any]) -> str:
    return (
        "sequences:\n"
        "  - protein:\n"
        "      id: A\n"
        f"      sequence: {design['target_sequence']}\n"
        "  - protein:\n"
        "      id: B\n"
        f"      sequence: {design['binder_sequence']}\n"
    )


def single_file(directory: Path, pattern: str) -> Path:
    matches = sorted(directory.glob(pattern))
    if len(matches) != 1:
        available = sorted(path.name for path in directory.rglob("*") if path.is_file())
        raise RuntimeError(
            f"Expected one {pattern} in {directory}, found {len(matches)}; "
            f"available files: {available}"
        )
    return matches[0]


def run_process(command: list[str], cwd: Path | None = None) -> str:
    completed = subprocess.run(
        command,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    output = completed.stdout
    print(output, flush=True)
    if completed.returncode != 0:
        raise RuntimeError(
            f"Command failed with exit code {completed.returncode}: {command}\n"
            f"{output[-6000:]}"
        )
    return output


@app.function(
    image=boltz_image,
    volumes=CACHE_MOUNTS,
    cpu=2,
    memory=8192,
    timeout=60 * 60,
    max_containers=1,
)
def prepare_cache() -> dict[str, Any]:
    from boltz.main import download_boltz2

    cache_volume.reload()
    CACHE_PATH.mkdir(parents=True, exist_ok=True)
    download_boltz2(CACHE_PATH)
    files = {
        path.name: path.stat().st_size
        for path in sorted(CACHE_PATH.iterdir())
        if path.is_file()
    }
    cache_volume.commit()
    return {
        "package_version": importlib_metadata.version("boltz"),
        "model": MODEL_NAME,
        "cache_files": files,
    }


@app.function(
    image=boltz_image,
    volumes=CACHE_MOUNTS,
    gpu="L40S",
    cpu=4,
    memory=32768,
    timeout=2 * 60 * 60,
    max_containers=4,
)
def predict_design(design: dict[str, Any]) -> dict[str, Any]:
    import numpy as np

    cache_volume.reload()
    work = Path("/tmp") / design["design_id"]
    output = work / "output"
    work.mkdir(parents=True, exist_ok=True)
    input_path = work / f"{design['design_id']}.yaml"
    input_path.write_text(prediction_yaml(design), encoding="utf-8")
    command = [
        "boltz",
        "predict",
        str(input_path),
        "--out_dir",
        str(output),
        "--cache",
        str(CACHE_PATH),
        "--model",
        MODEL_NAME,
        "--no_kernels",
        "--use_msa_server",
        "--write_full_pae",
        "--output_format",
        "mmcif",
        "--diffusion_samples",
        "1",
        "--seed",
        "42",
        "--override",
    ]
    log = run_process(command, cwd=work)
    prediction_dir = (
        output
        / f"boltz_results_{input_path.stem}"
        / "predictions"
        / design["design_id"]
    )
    selected = {
        "pae": single_file(prediction_dir, "pae_*_model_0.npz"),
        "plddt": single_file(prediction_dir, "plddt_*_model_0.npz"),
        "confidence": single_file(prediction_dir, "confidence_*_model_0.json"),
        "structure": single_file(prediction_dir, "*_model_0.cif"),
    }
    with np.load(selected["pae"]) as archive:
        if "pae" not in archive:
            raise RuntimeError(f"PAE archive has no 'pae' array: {selected['pae']}")
        pae = np.asarray(archive["pae"])
    expected_tokens = len(design["target_sequence"]) + len(design["binder_sequence"])
    if pae.shape != (expected_tokens, expected_tokens):
        raise RuntimeError(
            f"PAE shape {pae.shape} does not match {expected_tokens} protein tokens"
        )
    if not np.isfinite(pae).all():
        raise RuntimeError("PAE matrix contains non-finite values")
    files = {kind: path.read_bytes() for kind, path in selected.items()}
    return {
        "status": "ok",
        "design": design,
        "files": files,
        "metadata": {
            "package_version": importlib_metadata.version("boltz"),
            "model": MODEL_NAME,
            "command": command,
            "pae_shape": list(pae.shape),
            "pae_dtype": str(pae.dtype),
            "pae_min": float(pae.min()),
            "pae_max": float(pae.max()),
            "file_sha256": {kind: sha256_bytes(data) for kind, data in files.items()},
            "input_yaml_sha256": sha256_bytes(input_path.read_bytes()),
            "log_tail": log[-4000:],
        },
    }


def parse_ipsae_table(path: Path) -> list[dict[str, str]]:
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return list(csv.DictReader(lines))


def score_prediction(result: dict[str, Any], output_root: Path) -> dict[str, Any]:
    design = result["design"]
    design_dir = output_root / design["design_id"]
    design_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    for kind, data in result["files"].items():
        suffix = {"pae": ".npz", "plddt": ".npz", "confidence": ".json", "structure": ".cif"}[kind]
        prefix = {"pae": "pae_", "plddt": "plddt_", "confidence": "confidence_", "structure": ""}[kind]
        filename = f"{prefix}{design['design_id']}_model_0{suffix}"
        path = design_dir / filename
        path.write_bytes(data)
        if sha256_file(path) != result["metadata"]["file_sha256"][kind]:
            raise RuntimeError(f"Downloaded file hash mismatch for {design['name']}: {kind}")
        paths[kind] = path
    command = [
        sys.executable,
        str(REFERENCE_SCRIPT.resolve()),
        str(paths["pae"].resolve()),
        str(paths["structure"].resolve()),
        str(PAE_CUTOFF),
        str(DIST_CUTOFF),
    ]
    scorer_log = run_process(command, cwd=design_dir)
    table_path = paths["structure"].with_name(
        f"{paths['structure'].stem}_{PAE_CUTOFF}_{DIST_CUTOFF}.txt"
    )
    rows = parse_ipsae_table(table_path)
    asymmetric = {
        (row["Chn1"], row["Chn2"]): row for row in rows if row["Type"] == "asym"
    }
    maximum = [row for row in rows if row["Type"] == "max"]
    if set(asymmetric) != {("A", "B"), ("B", "A")} or len(maximum) != 1:
        raise RuntimeError(f"Unexpected ipSAE chain rows for {design['name']}: {rows}")
    ipsae_a_b = float(asymmetric[("A", "B")]["ipSAE"])
    ipsae_b_a = float(asymmetric[("B", "A")]["ipSAE"])
    ipsae_min = min(ipsae_a_b, ipsae_b_a)
    summary = {
        "status": "ok",
        "name": design["name"],
        "design_id": design["design_id"],
        "created_at": utc_now(),
        "model": MODEL_NAME,
        "model_package": result["metadata"]["package_version"],
        "source_i_pae": design["source_i_pae"],
        "source_i_ptm": design["source_i_ptm"],
        "target_chain": "A",
        "binder_chain": "B",
        "target_length": len(design["target_sequence"]),
        "binder_length": len(design["binder_sequence"]),
        "target_sequence_sha256": design["target_sequence_sha256"],
        "binder_sequence_sha256": design["binder_sequence_sha256"],
        "source_mpnn_csv": design["source_mpnn_csv"],
        "source_mpnn_sha256": design["source_mpnn_sha256"],
        "pae_cutoff": PAE_CUTOFF,
        "distance_cutoff": DIST_CUTOFF,
        "ipSAE_A_B": ipsae_a_b,
        "ipSAE_B_A": ipsae_b_a,
        "ipSAE_min": ipsae_min,
        "ipSAE_max": float(maximum[0]["ipSAE"]),
        "ipSAE_min_passes_strict_0_61": ipsae_min > 0.61,
        "files": {
            kind: {
                "path": str(path.relative_to(design_dir).as_posix()),
                "sha256": sha256_file(path),
            }
            for kind, path in paths.items()
        },
        "pae_shape": result["metadata"]["pae_shape"],
        "pae_dtype": result["metadata"]["pae_dtype"],
        "input_yaml_sha256": result["metadata"]["input_yaml_sha256"],
        "prediction_command": result["metadata"]["command"],
        "reference_script": str(REFERENCE_SCRIPT.resolve()),
        "reference_commit": REFERENCE_COMMIT,
        "reference_script_sha256": sha256_file(REFERENCE_SCRIPT),
        "reference_output": table_path.name,
        "reference_rows": rows,
        "scorer_log_tail": scorer_log[-2000:],
        "interpretation": (
            "New Boltz2 model confidence only; not Tamarind AlphaFold ipSAE, binding, "
            "expression, or experimental validation."
        ),
    }
    (design_dir / "ipsae_summary.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    return summary


def write_aggregate(
    output_root: Path,
    designs: list[dict[str, Any]],
    summaries: list[dict[str, Any]],
    scores_csv: Path,
) -> None:
    summaries = sorted(summaries, key=lambda row: (-row["ipSAE_min"], row["name"]))
    csv_path = output_root / "ipsae_scores.csv"
    fieldnames = [
        "rank",
        "name",
        "design_id",
        "ipSAE_min",
        "ipSAE_A_B",
        "ipSAE_B_A",
        "ipSAE_max",
        "ipSAE_min_passes_strict_0_61",
        "source_i_pae",
        "source_i_ptm",
        "model",
        "model_package",
        "pae_cutoff",
        "distance_cutoff",
    ]
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for rank, summary in enumerate(summaries, start=1):
            writer.writerow({"rank": rank, **{key: summary[key] for key in fieldnames[1:]}})
    completed_ids = {summary["design_id"] for summary in summaries}
    report = {
        "status": "partial" if len(summaries) != len(designs) else "complete",
        "created_at": utc_now(),
        "source_scores_csv": str(scores_csv.resolve()),
        "source_scores_sha256": sha256_file(scores_csv),
        "cohort_size": len(designs),
        "completed_designs": len(summaries),
        "missing_designs": [design["name"] for design in designs if design["design_id"] not in completed_ids],
        "ipSAE_min_pass_count_strict_0_61": sum(
            summary["ipSAE_min_passes_strict_0_61"] for summary in summaries
        ),
        "model": MODEL_NAME,
        "model_package_version": BOLTZ_PACKAGE.split("==", 1)[1],
        "msa_server": "https://api.colabfold.com",
        "diffusion_samples": 1,
        "seed": 42,
        "pae_cutoff": PAE_CUTOFF,
        "distance_cutoff": DIST_CUTOFF,
        "reference_commit": REFERENCE_COMMIT,
        "reference_script_sha256": sha256_file(REFERENCE_SCRIPT),
        "interpretation_limits": [
            "These are new Boltz2 predictions, not recovered Tamarind AlphaFold metrics.",
            "ipSAE_min is the minimum of the A->B and B->A reference ipSAE values.",
            "Model confidence does not establish binding, expression, tissue penetration, or experimental suitability.",
        ],
    }
    (output_root / "ipsae_report.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


def local_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scores-csv", type=Path, default=DEFAULT_SCORES_CSV)
    parser.add_argument("--output-dir", type=Path, default=Path("results/a5_ipsae_boltz2"))
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--only", default="")
    parser.add_argument("--skip-cache-preparation", action="store_true")
    args = parser.parse_args(argv)
    if args.limit < 0:
        parser.error("--limit must be nonnegative")
    designs = load_designs(args.scores_csv)
    selected = [design for design in designs if args.only in design["name"]] if args.only else designs
    if not selected:
        parser.error(f"No designs match --only {args.only!r}")
    if args.limit:
        selected = selected[: args.limit]
    if not REFERENCE_SCRIPT.is_file():
        parser.error(f"Reference scorer is missing: {REFERENCE_SCRIPT}")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if not args.skip_cache_preparation:
        cache = prepare_cache.remote()
        print(f"Boltz cache ready: {cache}", flush=True)
    completed = {}
    pending = []
    for design in selected:
        summary_path = args.output_dir / design["design_id"] / "ipsae_summary.json"
        if summary_path.is_file():
            completed[design["design_id"]] = json.loads(summary_path.read_text(encoding="utf-8"))
            print(f"Reusing {design['name']}", flush=True)
        else:
            pending.append(design)
    for result in predict_design.map(pending):
        if result["status"] != "ok":
            raise RuntimeError(f"Prediction failed: {result}")
        summary = score_prediction(result, args.output_dir)
        completed[summary["design_id"]] = summary
        print(
            f"{summary['name']}: ipSAE_min={summary['ipSAE_min']:.6f}; "
            f"A->B={summary['ipSAE_A_B']:.6f}; B->A={summary['ipSAE_B_A']:.6f}",
            flush=True,
        )
    all_summaries = []
    for design in designs:
        summary_path = args.output_dir / design["design_id"] / "ipsae_summary.json"
        if summary_path.is_file():
            all_summaries.append(json.loads(summary_path.read_text(encoding="utf-8")))
    write_aggregate(args.output_dir, designs, all_summaries, args.scores_csv)
    print(
        f"Wrote {len(all_summaries)}/{len(designs)} scored designs to "
        f"{args.output_dir / 'ipsae_scores.csv'}",
        flush=True,
    )
    return 0


@app.local_entrypoint()
def main(
    scores_csv: str = str(DEFAULT_SCORES_CSV),
    output_dir: str = "results/a5_ipsae_boltz2",
    limit: int = 0,
    only: str = "",
    skip_cache_preparation: bool = False,
) -> None:
    argv = ["--scores-csv", scores_csv, "--output-dir", output_dir, "--limit", str(limit)]
    if only:
        argv.extend(["--only", only])
    if skip_cache_preparation:
        argv.append("--skip-cache-preparation")
    local_main(argv)


if __name__ == "__main__":
    raise SystemExit(local_main())
