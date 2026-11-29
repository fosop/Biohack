"""Compute normalized ESM2 pseudo-log-likelihood for all 130 benchmark candidates."""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any

import modal

import modal_additional_qc
import modal_ipsae

APP_NAME = "forgefold-esm2-pll"
MODEL_NAME = "esm2_t33_650M_UR50D"
OUTPUT_ROOT = Path("results/esm2_pll")
CACHE_PATH = Path("/root/.cache/torch")
cache_volume = modal.Volume.from_name("forgefold-esm-cache-v1", create_if_missing=True, version=2)
CACHE_MOUNTS = {str(CACHE_PATH): cache_volume}
esm_image = modal_ipsae.boltz_image.pip_install("fair-esm==2.0.0").add_local_python_source(
    "modal_additional_qc", "modal_ipsae"
)
app = modal.App(APP_NAME)


def load_records() -> list[dict[str, str]]:
    records = []
    with (Path("results/LOCAL_CANDIDATE_METRICS_2026-11-29.csv")).open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            records.append({"name": row["name"], "cohort": row["cohort"], "batch": row["batch"], "sequence": row["sequence"], "sequence_sha256": row["sequence_sha256"]})
    other = Path(r"C:\Users\Don\biohack\Biohack\HTNV_top50_designs.csv")
    with other.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            sequence = row["sequence"].strip().upper()
            records.append({"name": f"htnv_top50/{row['unique_id']}", "cohort": "HTNV_top50_designs", "batch": row["job"], "sequence": sequence, "sequence_sha256": modal_ipsae.sha256_bytes(sequence.encode("ascii"))})
    if len(records) != 130 or len({row["name"] for row in records}) != 130:
        raise ValueError("Expected 130 unique candidate names")
    if len({row["sequence_sha256"] for row in records}) != 130:
        raise ValueError("Expected 130 unique sequence hashes")
    for row in records:
        if not modal_ipsae.AA_PATTERN.fullmatch(row["sequence"]):
            raise ValueError(f"Invalid sequence for {row['name']}")
        if modal_ipsae.sha256_bytes(row["sequence"].encode("ascii")) != row["sequence_sha256"]:
            raise ValueError(f"Sequence hash mismatch for {row['name']}")
    return records


@app.function(image=esm_image, volumes=CACHE_MOUNTS, cpu=2, memory=8192, timeout=60 * 60, max_containers=1)
def prepare_cache() -> dict[str, Any]:
    import esm

    cache_volume.reload()
    esm.pretrained.esm2_t33_650M_UR50D()
    files = {str(path.relative_to(CACHE_PATH)): path.stat().st_size for path in CACHE_PATH.rglob("*") if path.is_file()}
    cache_volume.commit()
    return {"model": MODEL_NAME, "files": files}


@app.function(image=esm_image, volumes=CACHE_MOUNTS, gpu="L40S", cpu=4, memory=32768, timeout=2 * 60 * 60, max_containers=4)
def compute_pll(record: dict[str, str]) -> dict[str, Any]:
    import esm
    import torch

    cache_volume.reload()
    model, alphabet = esm.pretrained.esm2_t33_650M_UR50D()
    model = model.eval().cuda()
    sequence = record["sequence"]
    batch_converter = alphabet.get_batch_converter()
    _, _, tokens = batch_converter([(record["name"], sequence)])
    length = len(sequence)
    log_probabilities = []
    with torch.no_grad():
        for start in range(0, length, 8):
            stop = min(start + 8, length)
            masked = tokens.repeat(stop - start, 1)
            for offset, position in enumerate(range(start, stop)):
                masked[offset, position + 1] = alphabet.mask_idx
            masked = masked.cuda()
            probabilities = torch.log_softmax(model(masked)["logits"], dim=-1).cpu()
            for offset, position in enumerate(range(start, stop)):
                token_id = tokens[0, position + 1].item()
                log_probabilities.append(float(probabilities[offset, position + 1, token_id]))
    total = math.fsum(log_probabilities)
    return {
        "status": "ok",
        "name": record["name"],
        "cohort": record["cohort"],
        "batch": record["batch"],
        "sequence_sha256": record["sequence_sha256"],
        "length": length,
        "pll_sum": total,
        "pll_normalized": total / length,
        "model": MODEL_NAME,
        "definition": "Mean true-token log probability after independently masking each residue",
        "torch_version": str(torch.__version__),
    }


def write_aggregate(records: list[dict[str, str]], output_root: Path) -> None:
    rows = []
    for record in records:
        path = output_root / f"{record['sequence_sha256']}.json"
        if path.is_file():
            rows.append(json.loads(path.read_text(encoding="utf-8")))
    rows.sort(key=lambda row: (-row["pll_normalized"], row["name"]))
    output_root.mkdir(parents=True, exist_ok=True)
    fields = ["name", "cohort", "batch", "sequence_sha256", "length", "pll_sum", "pll_normalized", "model", "definition", "torch_version"]
    with (output_root / "esm2_pll.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows([{key: row.get(key) for key in fields} for row in rows])
    modal_additional_qc.write_json(
        output_root / "esm2_pll_report.json",
        {
            "status": "complete" if len(rows) == len(records) else "partial",
            "cohort_size": len(records),
            "completed": len(rows),
            "missing": [record["name"] for record in records if not (output_root / f"{record['sequence_sha256']}.json").is_file()],
            "model": MODEL_NAME,
            "normalized": "pll_sum / sequence_length",
        },
    )


def local_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_ROOT)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--only", default="")
    parser.add_argument("--skip-cache-preparation", action="store_true")
    args = parser.parse_args(argv)
    records = load_records()
    selected = [row for row in records if not args.only or args.only in row["name"]]
    if args.limit:
        selected = selected[: args.limit]
    if not selected:
        parser.error("No records selected")
    pending = [row for row in selected if not (args.output_dir / f"{row['sequence_sha256']}.json").is_file()]
    if pending and not args.skip_cache_preparation:
        print(prepare_cache.remote(), flush=True)
    for result in compute_pll.map(pending):
        modal_additional_qc.write_json(args.output_dir / f"{result['sequence_sha256']}.json", result)
    write_aggregate(records, args.output_dir)
    print(f"Completed {len(selected)} selected sequences", flush=True)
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
