"""Parallel binder sequence/structure diversity analysis on Modal.

The input PDBs are binder--target complexes. Only the inferred binder chain is
used for sequence alignment, Foldseek clustering, and Foldseek TM-score search.
The default seed metric is i_pAE, an AlphaFold-derived model-confidence metric;
it is not an experimental affinity measurement. Diversity is never blended with
quality into a composite design rank.

Common execution modes (from the repository root)::

    # Local input/output, parallel remote compute.
    modal run modal_diversity.py --input-dir results/site1 \
        --output-dir results/site1/diversity

    # Real Foldseek synthetic integration test in a Modal Linux container.
    modal run modal_diversity.py::app.self_test

A truly detached mode is also provided by ``app.run_on_volume``. It uses the
private ``adaptyv-diversity-only`` Volume, never a Volume shared with an
evaluation pipeline. See the final response accompanying this file for the
exact upload/detach/download commands.

Running ``python modal_diversity.py`` directly executes the same five-input
synthetic test locally. That mode requires the scientific Python dependencies
and a local Foldseek executable; Windows users should use ``app.self_test``.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Iterable, Sequence

import modal


# Modal's Rich renderer can otherwise hit CP1252 errors in Windows terminals.
if os.name == "nt":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


# A unique app and Volume prevent namespace or output collisions with modal_eval.py.
APP_NAME = "adaptyv-diversity"
VOLUME_NAME = "adaptyv-diversity-only"
VOLUME_MOUNT = "/data"
FOLDSEEK_RELEASE = "10-941cd33"
FOLDSEEK_URL = (
    "https://github.com/steineggerlab/foldseek/releases/download/"
    f"{FOLDSEEK_RELEASE}/foldseek-linux-avx2.tar.gz"
)

# Versions are pinned for reproducible builds. No dependency floats to a new release.
image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("curl", "ca-certificates", "libgomp1")
    .run_commands(
        f"curl -fL --retry 3 {FOLDSEEK_URL} -o /tmp/foldseek.tar.gz",
        (
            "tar -xzf /tmp/foldseek.tar.gz -C /opt "
            "&& ln -s /opt/foldseek/bin/foldseek /usr/local/bin/foldseek "
            "&& rm /tmp/foldseek.tar.gz"
        ),
        "foldseek version",
    )
    .pip_install(
        "biopython==1.85",
        "numpy==2.2.6",
        "pandas==2.2.3",
        "scikit-learn==1.6.1",
    )
    # Avoid BLAS oversubscription when extraction containers run concurrently.
    .env({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"})
)

app = modal.App(APP_NAME)
volume = modal.Volume.from_name(VOLUME_NAME, create_if_missing=True, version=2)

STANDARD_AMINO_ACIDS = frozenset("ACDEFGHIKLMNPQRSTVWY")
AA1_TO3 = {
    "A": "ALA",
    "C": "CYS",
    "D": "ASP",
    "E": "GLU",
    "F": "PHE",
    "G": "GLY",
    "H": "HIS",
    "I": "ILE",
    "K": "LYS",
    "L": "LEU",
    "M": "MET",
    "N": "ASN",
    "P": "PRO",
    "Q": "GLN",
    "R": "ARG",
    "S": "SER",
    "T": "THR",
    "V": "VAL",
    "W": "TRP",
    "Y": "TYR",
}

OUTPUT_COLUMNS = [
    "design_id",
    "source_pdb",
    "input_sha256",
    "binder_chain",
    "binder_chain_candidates",
    "binder_chain_selection",
    "binder_target_ca_contacts_5A",
    "binder_length",
    "binder_sequence",
    "nonstandard_residue_count",
    "i_pAE",
    "ipTM",
    "metadata_status",
    "seq_cluster_id",
    "struct_cluster_id",
    "short_chain",
    "structural_status",
    "dist_to_nearest_selected",
    "seq_dist_to_nearest_selected",
    "struct_dist_to_nearest_selected",
    "selected_for_submission",
    "selection_order",
    "extraction_error",
]


@dataclass(frozen=True)
class DiversityConfig:
    """Serializable analysis settings; thresholds are recorded in the JSON."""

    max_designs: int = 50
    seq_identity_threshold: float = 0.40
    tmscore_threshold: float = 0.50
    structural_coverage: float = 0.80
    min_foldseek_length: int = 30
    seed_metric: str = "i_pAE"
    alignment_workers: int = 4
    foldseek_timeout_seconds: int = 1800

    def validate(self) -> None:
        if not 1 <= self.max_designs <= 50:
            raise ValueError(
                "max_designs must be between 1 and the submission limit of 50"
            )
        for name in (
            "seq_identity_threshold",
            "tmscore_threshold",
            "structural_coverage",
        ):
            value = getattr(self, name)
            if not math.isfinite(value) or not 0.0 < value <= 1.0:
                raise ValueError(f"{name} must be finite and in (0, 1]")
        if self.min_foldseek_length < 1:
            raise ValueError("min_foldseek_length must be positive")
        if self.seed_metric not in {"i_pAE", "ipTM"}:
            raise ValueError("seed_metric must be 'i_pAE' or 'ipTM'")
        if self.alignment_workers < 1:
            raise ValueError("alignment_workers must be positive")
        if self.foldseek_timeout_seconds < 1:
            raise ValueError("foldseek_timeout_seconds must be positive")


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input-dir", default="results/site1", help="Recursive complex-PDB directory"
    )
    parser.add_argument(
        "--output-dir",
        default="results/site1/diversity",
        help="Destination for diversity_assignments.csv and diversity_summary.json",
    )
    parser.add_argument(
        "--scores-csv",
        help="Optional metrics CSV; default: discover final_design_stats.csv",
    )
    parser.add_argument(
        "--target-chain", default="A", help="Gc target chain ID; default: A"
    )
    parser.add_argument(
        "--binder-chain",
        help="Optional override; default: infer the non-target polymer",
    )
    parser.add_argument(
        "--max-designs", type=int, default=50, help="Selection limit, at most 50"
    )
    parser.add_argument("--seq-identity-threshold", type=float, default=0.40)
    parser.add_argument("--tmscore-threshold", type=float, default=0.50)
    parser.add_argument("--structural-coverage", type=float, default=0.80)
    parser.add_argument("--min-foldseek-length", type=int, default=30)
    parser.add_argument("--seed-metric", choices=("i_pAE", "ipTM"), default="i_pAE")
    parser.add_argument("--alignment-workers", type=int, default=4)
    parser.add_argument("--foldseek-timeout-seconds", type=int, default=1800)
    return parser


def config_from_args(args: argparse.Namespace) -> DiversityConfig:
    config = DiversityConfig(
        max_designs=args.max_designs,
        seq_identity_threshold=args.seq_identity_threshold,
        tmscore_threshold=args.tmscore_threshold,
        structural_coverage=args.structural_coverage,
        min_foldseek_length=args.min_foldseek_length,
        seed_metric=args.seed_metric,
        alignment_workers=args.alignment_workers,
        foldseek_timeout_seconds=args.foldseek_timeout_seconds,
    )
    config.validate()
    if not args.target_chain:
        raise ValueError("target_chain cannot be empty")
    return config


def _finite_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        number = float(str(value).strip())
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _first_value(row: dict[str, Any], aliases: Iterable[str]) -> Any:
    for alias in aliases:
        value = row.get(alias)
        if value not in (None, ""):
            return value
    return None


def load_input_payloads(input_dir: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Read local/Volume files into self-contained payloads for parallel extraction."""

    warnings: list[str] = []
    if not input_dir.exists() or not input_dir.is_dir():
        return [], [
            f"Input directory does not exist or is not a directory: {input_dir}"
        ]

    paths = sorted(
        (
            path
            for path in input_dir.rglob("*")
            if path.is_file() and path.suffix.lower() == ".pdb"
        ),
        key=lambda path: path.relative_to(input_dir).as_posix(),
    )
    payloads: list[dict[str, Any]] = []
    for path in paths:
        relative = path.relative_to(input_dir).as_posix()
        payload = {
            "design_id": PurePosixPath(relative).with_suffix("").as_posix(),
            "source_pdb": relative,
            "pdb_bytes": b"",
            "read_error": "",
        }
        try:
            # A file can disappear between discovery and reading; retain an error row.
            payload["pdb_bytes"] = path.read_bytes()
        except OSError as exc:
            payload["read_error"] = f"Unable to read PDB: {exc}"
        payloads.append(payload)
    return payloads, warnings


def _discover_score_csvs(input_dir: Path) -> list[Path]:
    preferred = sorted(
        path for path in input_dir.rglob("final_design_stats.csv") if path.is_file()
    )
    if preferred:
        return preferred
    excluded = {"provenance.csv", "diversity_assignments.csv"}
    return sorted(
        path
        for path in input_dir.rglob("*.csv")
        if path.is_file() and path.name not in excluded
    )


def load_score_rows(
    input_dir: Path,
    explicit_csv: str | None,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Load only seed metrics and sequence checks; no composite quality score is made."""

    warnings: list[str] = []
    if explicit_csv:
        csv_paths = [Path(explicit_csv)]
    elif input_dir.is_dir():
        csv_paths = _discover_score_csvs(input_dir)
    else:
        csv_paths = []

    rows: list[dict[str, Any]] = []
    for csv_path in csv_paths:
        try:
            source_csv = csv_path.relative_to(input_dir).as_posix()
        except (ValueError, OSError):
            source_csv = csv_path.as_posix()
        try:
            with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
                reader = csv.DictReader(handle)
                if reader.fieldnames is None:
                    warnings.append(f"Metrics CSV has no header: {csv_path}")
                    continue
                for row in reader:
                    design = str(
                        _first_value(row, ("Design", "design", "name")) or ""
                    ).strip()
                    if not design:
                        continue
                    rows.append(
                        {
                            "design": design,
                            "sequence": str(
                                _first_value(
                                    row, ("Sequence", "sequence", "binder_sequence")
                                )
                                or ""
                            )
                            .strip()
                            .upper(),
                            "i_pAE": _finite_float(
                                _first_value(row, ("i_pAE", "Average_i_pAE"))
                            ),
                            "ipTM": _finite_float(
                                _first_value(row, ("ipTM", "i_pTM", "Average_i_pTM"))
                            ),
                            "source_csv": source_csv,
                        }
                    )
        except (OSError, csv.Error) as exc:
            warnings.append(f"Unable to parse metrics CSV {csv_path}: {exc}")
    return rows, warnings


def _polymer_residues(chain: Any) -> list[Any]:
    """Return amino-acid ATOM residues, excluding HETATM glycans and waters."""

    from Bio.PDB.Polypeptide import is_aa

    residues = []
    for residue in chain:
        if residue.id[0] != " " or "CA" not in residue:
            continue
        if not (is_aa(residue, standard=False) or residue.resname.strip() == "UNK"):
            continue
        coordinate = residue["CA"].coord
        if all(math.isfinite(float(value)) for value in coordinate):
            residues.append(residue)
    return residues


def _ca_contact_count(
    residues_a: Sequence[Any], residues_b: Sequence[Any], cutoff: float = 5.0
) -> int:
    """Count residues in A with a CA within cutoff of any CA in B."""

    import numpy as np

    if not residues_a or not residues_b:
        return 0
    coords_a = np.asarray(
        [residue["CA"].coord for residue in residues_a], dtype=np.float64
    )
    coords_b = np.asarray(
        [residue["CA"].coord for residue in residues_b], dtype=np.float64
    )
    count = 0
    # Chunking bounds memory if an unexpected input contains a very long chain.
    for start in range(0, len(coords_a), 64):
        chunk = coords_a[start : start + 64]
        delta = chunk[:, None, :] - coords_b[None, :, :]
        min_squared = np.einsum("ijk,ijk->ij", delta, delta).min(axis=1)
        count += int(np.count_nonzero(min_squared <= cutoff * cutoff))
    return count


class _BinderResidueSelect:
    """PDBIO selection protocol without altering the source structure."""

    def __init__(self, chain_id: str, residue_ids: set[tuple[Any, ...]]) -> None:
        self.chain_id = chain_id
        self.residue_ids = residue_ids

    def accept_model(self, model: Any) -> int:
        return 1

    def accept_chain(self, chain: Any) -> int:
        return int(chain.id == self.chain_id)

    def accept_residue(self, residue: Any) -> int:
        return int(residue.id in self.residue_ids)

    def accept_atom(self, atom: Any) -> int:
        return 1


def _base_record(payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "design_id": payload["design_id"],
        "source_pdb": payload["source_pdb"],
        "input_sha256": "",
        "binder_chain": "",
        "binder_chain_candidates": "",
        "binder_chain_selection": "",
        "binder_target_ca_contacts_5A": None,
        "binder_length": 0,
        "binder_sequence": "",
        "nonstandard_residue_count": 0,
        "binder_pdb": "",
        "short_chain": False,
        "i_pAE": None,
        "ipTM": None,
        "metadata_status": "not_available",
        "score_source_csv": "",
        "extraction_error": "",
    }


def _extract_binder_payload(
    payload: dict[str, Any],
    target_chain: str,
    binder_chain_override: str | None,
    min_foldseek_length: int,
) -> dict[str, Any]:
    """Stage 1: identify, sequence, and serialize exactly one binder-only chain."""

    record = _base_record(payload)
    try:
        if payload.get("read_error"):
            raise ValueError(payload["read_error"])
        pdb_bytes = payload.get("pdb_bytes") or b""
        if not pdb_bytes:
            raise ValueError("PDB is empty")
        record["input_sha256"] = hashlib.sha256(pdb_bytes).hexdigest()

        from Bio.PDB import PDBIO, PDBParser
        from Bio.SeqUtils import seq1

        text = pdb_bytes.decode("utf-8", errors="replace")
        structure = PDBParser(QUIET=True).get_structure(
            payload["design_id"], io.StringIO(text)
        )
        model = next(structure.get_models(), None)
        if model is None:
            raise ValueError("PDB contains no model")

        polymers = {
            chain.id: _polymer_residues(chain)
            for chain in model
            if _polymer_residues(chain)
        }
        if target_chain not in polymers:
            raise ValueError(
                f"Target chain {target_chain!r} is absent or has no polymer CA residues"
            )
        target_residues = polymers[target_chain]

        if binder_chain_override:
            if (
                binder_chain_override == target_chain
                or binder_chain_override not in polymers
            ):
                raise ValueError(
                    f"Requested binder chain {binder_chain_override!r} is not a non-target polymer"
                )
            binder_id = binder_chain_override
            selection_reason = "user_override"
        else:
            candidates = [chain_id for chain_id in polymers if chain_id != target_chain]
            if not candidates:
                raise ValueError("No non-target amino-acid polymer chain was found")

            # Additional Gc subunits are normally much longer than a miniprotein.
            # Restrict inference to submission-sized chains when such chains exist.
            plausible = [
                chain_id for chain_id in candidates if len(polymers[chain_id]) <= 250
            ]
            candidates = plausible or candidates
            contacts = {
                chain_id: _ca_contact_count(polymers[chain_id], target_residues)
                for chain_id in candidates
            }
            if len(candidates) == 1:
                binder_id = candidates[0]
                selection_reason = "only_non_target_polymer"
            elif any(contacts.values()):
                binder_id = sorted(
                    candidates, key=lambda c: (-contacts[c], len(polymers[c]), c)
                )[0]
                selection_reason = "max_target_CA_contacts_5A_then_shorter_chain"
            else:
                binder_id = sorted(candidates, key=lambda c: (len(polymers[c]), c))[0]
                selection_reason = "shortest_non_target_polymer_no_CA_contact"
            record["binder_chain_candidates"] = ";".join(sorted(candidates))

        binder_residues = polymers[binder_id]
        sequence = "".join(seq1(residue.resname).upper() for residue in binder_residues)
        if not sequence:
            raise ValueError("Extracted binder sequence is empty")

        # Materialize and reread a binder-only PDB so no target/glycan atom can leak
        # into the payload consumed by Foldseek.
        with tempfile.TemporaryDirectory(prefix="binder_extract_") as temp_dir:
            binder_path = Path(temp_dir) / "binder.pdb"
            pdb_io = PDBIO()
            pdb_io.set_structure(model)
            pdb_io.save(
                str(binder_path),
                select=_BinderResidueSelect(
                    binder_id, {residue.id for residue in binder_residues}
                ),
                preserve_atom_numbering=True,
            )
            binder_pdb = binder_path.read_text(encoding="utf-8")
        atom_lines = [
            line
            for line in binder_pdb.splitlines()
            if line.startswith(("ATOM  ", "HETATM"))
        ]
        serialized_chains = {line[21] for line in atom_lines if len(line) > 21}
        if not atom_lines or serialized_chains != {binder_id}:
            raise ValueError(
                "Binder-only PDB serialization failed chain isolation: "
                f"expected only {binder_id!r}, found {sorted(serialized_chains)}"
            )

        record.update(
            {
                "binder_chain": binder_id,
                "binder_chain_selection": selection_reason,
                "binder_target_ca_contacts_5A": _ca_contact_count(
                    binder_residues, target_residues
                ),
                "binder_length": len(sequence),
                "binder_sequence": sequence,
                "nonstandard_residue_count": sum(
                    aa not in STANDARD_AMINO_ACIDS for aa in sequence
                ),
                "binder_pdb": binder_pdb,
                "short_chain": len(sequence) < min_foldseek_length,
            }
        )
        if record["binder_chain_candidates"] == "":
            record["binder_chain_candidates"] = binder_id
    except Exception as exc:  # A malformed member must not abort the whole batch.
        record["extraction_error"] = f"{type(exc).__name__}: {exc}"
        record["binder_pdb"] = ""
        record["binder_sequence"] = ""
    return record


def _design_keys(value: str) -> set[str]:
    stem = Path(value).stem
    keys = {stem}
    without_model = re.sub(r"_model\d+$", "", stem, flags=re.IGNORECASE)
    keys.add(without_model)
    without_rank = re.sub(r"^\d+_", "", without_model)
    keys.add(without_rank)
    return {key for key in keys if key}


def _path_affinity(pdb_relative: str, csv_relative: str) -> int:
    pdb_parts = PurePosixPath(pdb_relative).parent.parts
    csv_parts = PurePosixPath(csv_relative).parent.parts
    score = 0
    for left, right in zip(pdb_parts, csv_parts):
        if left != right:
            break
        score += 1
    return score


def _attach_scores(
    records: list[dict[str, Any]], score_rows: list[dict[str, Any]]
) -> list[str]:
    """Join metrics by BindCraft names, then sequence and directory proximity."""

    if not score_rows:
        return []
    by_key: dict[str, list[int]] = defaultdict(list)
    for index, row in enumerate(score_rows):
        for key in _design_keys(row["design"]):
            by_key[key].append(index)

    warnings: list[str] = []
    for record in records:
        if record["extraction_error"]:
            continue
        candidate_indices: set[int] = set()
        for key in _design_keys(Path(record["source_pdb"]).stem):
            candidate_indices.update(by_key.get(key, []))
        if not candidate_indices:
            record["metadata_status"] = "name_not_matched"
            continue

        candidates = [score_rows[index] for index in sorted(candidate_indices)]
        sequence_matches = [
            row
            for row in candidates
            if row["sequence"] and row["sequence"] == record["binder_sequence"]
        ]
        if len(candidates) > 1 and sequence_matches:
            candidates = sequence_matches

        candidates.sort(
            key=lambda row: (
                -_path_affinity(record["source_pdb"], row["source_csv"]),
                row["source_csv"],
                row["design"],
            )
        )
        if len(candidates) > 1:
            first_affinity = _path_affinity(
                record["source_pdb"], candidates[0]["source_csv"]
            )
            second_affinity = _path_affinity(
                record["source_pdb"], candidates[1]["source_csv"]
            )
            same_metrics = all(
                (row["i_pAE"], row["ipTM"], row["sequence"])
                == (
                    candidates[0]["i_pAE"],
                    candidates[0]["ipTM"],
                    candidates[0]["sequence"],
                )
                for row in candidates[1:]
            )
            if first_affinity == second_affinity and not same_metrics:
                record["metadata_status"] = "ambiguous_match"
                warnings.append(
                    f"Ambiguous metrics match for {record['design_id']}; scores left missing"
                )
                continue

        selected = candidates[0]
        if selected["sequence"] and selected["sequence"] != record["binder_sequence"]:
            record["metadata_status"] = "sequence_mismatch"
            warnings.append(
                f"Metrics sequence mismatch for {record['design_id']}; scores left missing"
            )
            continue

        record["i_pAE"] = selected["i_pAE"]
        record["ipTM"] = selected["ipTM"]
        record["score_source_csv"] = selected["source_csv"]
        record["metadata_status"] = (
            "matched" if selected["i_pAE"] is not None else "matched_metric_missing"
        )
    return warnings


def _new_aligner(mode: str) -> Any:
    from Bio.Align import PairwiseAligner

    aligner = PairwiseAligner()
    aligner.mode = mode
    aligner.match_score = 2.0
    aligner.mismatch_score = -1.0
    aligner.open_gap_score = -2.0
    aligner.extend_gap_score = -0.5
    return aligner


def _alignment_identity_and_coverage(
    alignment: Any, seq_a: str, seq_b: str
) -> tuple[float, float]:
    """Identity uses all alignment columns; local coverage covers the shorter sequence."""

    columns = int(alignment.length)
    identities = int(alignment.counts().identities)
    identity = identities / columns if columns else 0.0
    blocks_a, blocks_b = alignment.aligned
    aligned_a = sum(int(end - start) for start, end in blocks_a)
    aligned_b = sum(int(end - start) for start, end in blocks_b)
    coverage = (
        max(aligned_a / len(seq_a), aligned_b / len(seq_b)) if seq_a and seq_b else 0.0
    )
    return min(1.0, max(0.0, identity)), min(1.0, max(0.0, coverage))


def _compute_sequence_matrices(
    records: list[dict[str, Any]],
    workers: int,
) -> tuple[Any, Any, Any]:
    """Stage 2: exact global/local pairwise alignment with identical-pair caching."""

    import numpy as np

    n = len(records)
    global_identity = np.eye(n, dtype=np.float64)
    local_identity = np.eye(n, dtype=np.float64)
    local_coverage = np.eye(n, dtype=np.float64)
    if n < 2:
        return global_identity, local_identity, local_coverage

    sequences = [record["binder_sequence"] for record in records]
    unique_pairs = sorted(
        {
            tuple(sorted((sequences[i], sequences[j])))
            for i in range(n)
            for j in range(i + 1, n)
            if sequences[i] != sequences[j]
        }
    )
    cache: dict[tuple[str, str], tuple[float, float, float]] = {}
    thread_state = threading.local()

    def align_pair(
        pair: tuple[str, str],
    ) -> tuple[tuple[str, str], tuple[float, float, float]]:
        seq_a, seq_b = pair
        if not hasattr(thread_state, "global_aligner"):
            thread_state.global_aligner = _new_aligner("global")
            thread_state.local_aligner = _new_aligner("local")
        global_alignment = thread_state.global_aligner.align(seq_a, seq_b)[0]
        local_alignment = thread_state.local_aligner.align(seq_a, seq_b)[0]
        global_id, _ = _alignment_identity_and_coverage(global_alignment, seq_a, seq_b)
        local_id, local_cov = _alignment_identity_and_coverage(
            local_alignment, seq_a, seq_b
        )
        return pair, (global_id, local_id, local_cov)

    if unique_pairs:
        max_workers = min(workers, len(unique_pairs))
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            for pair, values in executor.map(align_pair, unique_pairs):
                cache[pair] = values

    for i in range(n):
        for j in range(i + 1, n):
            if sequences[i] == sequences[j]:
                global_id = local_id = local_cov = 1.0
            else:
                global_id, local_id, local_cov = cache[
                    tuple(sorted((sequences[i], sequences[j])))
                ]
            global_identity[i, j] = global_identity[j, i] = global_id
            local_identity[i, j] = local_identity[j, i] = local_id
            local_coverage[i, j] = local_coverage[j, i] = local_cov
    return global_identity, local_identity, local_coverage


def _cluster_sequences(
    global_identity: Any,
    design_ids: list[str],
    identity_threshold: float,
) -> list[str]:
    """Average-linkage clustering at 1 - identity; labels are stabilized by design ID."""

    import numpy as np
    from sklearn.cluster import AgglomerativeClustering

    n = len(design_ids)
    if n == 0:
        return []
    if n == 1:
        return ["S001"]
    distances = np.clip(1.0 - global_identity, 0.0, 1.0)
    np.fill_diagonal(distances, 0.0)
    model = AgglomerativeClustering(
        n_clusters=None,
        metric="precomputed",
        linkage="average",
        distance_threshold=1.0 - identity_threshold + 1e-12,
    )
    raw_labels = model.fit_predict(distances)
    groups: dict[int, list[int]] = defaultdict(list)
    for index, label in enumerate(raw_labels):
        groups[int(label)].append(index)
    ordered_labels = sorted(
        groups, key=lambda label: min(design_ids[i] for i in groups[label])
    )
    label_to_name = {
        label: f"S{rank:03d}" for rank, label in enumerate(ordered_labels, start=1)
    }
    return [label_to_name[int(label)] for label in raw_labels]


def _run_command(executable: str, arguments: list[str], timeout_seconds: int) -> str:
    """Run Foldseek without a shell and turn malformed/failed calls into clear errors."""

    resolved = shutil.which(executable)
    if resolved is None:
        raise RuntimeError(
            "Foldseek was not found on PATH. Use the supplied Modal image or install Foldseek locally."
        )
    try:
        completed = subprocess.run(
            [resolved, *arguments],
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(
            f"Foldseek timed out after {timeout_seconds} seconds"
        ) from exc
    if completed.returncode != 0:
        diagnostic = (completed.stderr or completed.stdout)[-4000:]
        raise RuntimeError(
            f"Foldseek exited with code {completed.returncode}: {diagnostic}"
        )
    return completed.stdout


def _foldseek_accession(value: str) -> str:
    name = PurePosixPath(value.strip()).name
    if name.lower().endswith(".pdb"):
        name = name[:-4]
    return name


def _run_foldseek(
    records: list[dict[str, Any]],
    config: DiversityConfig,
    temp_root: Path,
) -> tuple[list[str], Any, list[str]]:
    """Stage 3: Foldseek easy-cluster plus all-v-all query/target TM-score search."""

    import numpy as np

    n = len(records)
    structural_similarity = np.full((n, n), np.nan, dtype=np.float64)
    cluster_ids = [
        "NA_SHORT" if record["short_chain"] else "NA_STRUCTURE" for record in records
    ]
    eligible = [
        index
        for index, record in enumerate(records)
        if not record["short_chain"]
        and record["binder_length"] >= config.min_foldseek_length
    ]
    if not eligible:
        return (
            cluster_ids,
            structural_similarity,
            ["No binders met the Foldseek length threshold"],
        )

    structure_dir = temp_root / "binder_pdbs"
    structure_dir.mkdir()
    accession_to_index: dict[str, int] = {}
    for index in eligible:
        accession = f"d{index:06d}"
        accession_to_index[accession] = index
        binder_text = records[index]["binder_pdb"]
        if not binder_text or "ATOM  " not in binder_text:
            raise ValueError(
                f"Eligible binder {records[index]['design_id']} has no usable PDB atoms"
            )
        (structure_dir / f"{accession}.pdb").write_text(binder_text, encoding="utf-8")

    warnings: list[str] = []
    if len(eligible) == 1:
        only = eligible[0]
        cluster_ids[only] = "F001"
        structural_similarity[only, only] = 1.0
        return cluster_ids, structural_similarity, warnings

    threads = str(config.alignment_workers)
    coverage = str(config.structural_coverage)
    cluster_prefix = temp_root / "foldseek_cluster"
    _run_command(
        "foldseek",
        [
            "easy-cluster",
            str(structure_dir),
            str(cluster_prefix),
            str(temp_root / "cluster_tmp"),
            "--alignment-type",
            "1",
            "--tmscore-threshold",
            str(config.tmscore_threshold),
            "-c",
            coverage,
            "--threads",
            threads,
        ],
        config.foldseek_timeout_seconds,
    )

    # Release 10 writes _cluster.tsv; older releases/documentation may use _clu.tsv.
    cluster_candidates = [
        Path(f"{cluster_prefix}_cluster.tsv"),
        Path(f"{cluster_prefix}_clu.tsv"),
    ]
    cluster_file = next((path for path in cluster_candidates if path.is_file()), None)
    if cluster_file is None:
        expected = " or ".join(path.name for path in cluster_candidates)
        raise RuntimeError(
            f"Foldseek easy-cluster did not create its expected {expected} output"
        )
    representative_members: dict[str, list[int]] = defaultdict(list)
    membership: dict[int, str] = {}
    with cluster_file.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            fields = line.rstrip("\n").split("\t")
            if len(fields) != 2:
                raise ValueError(
                    f"Malformed Foldseek cluster row {line_number}: {line[:200]!r}"
                )
            representative = _foldseek_accession(fields[0])
            member = _foldseek_accession(fields[1])
            if member not in accession_to_index:
                raise ValueError(f"Unknown Foldseek cluster member {fields[1]!r}")
            member_index = accession_to_index[member]
            if member_index in membership:
                raise ValueError(
                    f"Duplicate Foldseek membership for {records[member_index]['design_id']}"
                )
            membership[member_index] = representative
            representative_members[representative].append(member_index)

    # Foldseek normally emits self-rows for singletons. If a version omits one,
    # preserve it as an explicit singleton rather than dropping the design.
    for index in eligible:
        if index not in membership:
            accession = f"d{index:06d}"
            representative_members[accession].append(index)
            membership[index] = accession
            warnings.append(
                f"Foldseek omitted {records[index]['design_id']} from clusters; made a singleton"
            )

    ordered_groups = sorted(
        representative_members.values(),
        key=lambda members: min(records[index]["design_id"] for index in members),
    )
    for rank, members in enumerate(ordered_groups, start=1):
        for index in members:
            cluster_ids[index] = f"F{rank:03d}"

    # easy-cluster intentionally gives labels only. easy-search supplies continuous
    # structural similarities for MaxMin. qTM/tTM avoid the historical alntmscore
    # column-order bug; max(qTM,tTM) is a symmetric, shorter-length-normalized score.
    alignment_file = temp_root / "foldseek_tm.tsv"
    _run_command(
        "foldseek",
        [
            "easy-search",
            str(structure_dir),
            str(structure_dir),
            str(alignment_file),
            str(temp_root / "search_tmp"),
            "--alignment-type",
            "1",
            "--exhaustive-search",
            "-a",
            "-e",
            "1000000",
            "--max-seqs",
            str(len(eligible)),
            "-c",
            coverage,
            "--format-output",
            "query,target,qtmscore,ttmscore",
            "--threads",
            threads,
        ],
        config.foldseek_timeout_seconds,
    )
    if not alignment_file.is_file():
        raise RuntimeError("Foldseek easy-search did not create its TM-score output")

    for index in eligible:
        structural_similarity[index, index] = 1.0
    observed_rows = 0
    with alignment_file.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            fields = line.rstrip("\n").split("\t")
            if len(fields) != 4:
                raise ValueError(
                    f"Malformed Foldseek TM row {line_number}: {line[:200]!r}"
                )
            query = _foldseek_accession(fields[0])
            target = _foldseek_accession(fields[1])
            if query not in accession_to_index or target not in accession_to_index:
                raise ValueError(f"Unknown Foldseek TM accession at row {line_number}")
            qtm = _finite_float(fields[2])
            ttm = _finite_float(fields[3])
            if (
                qtm is None
                or ttm is None
                or min(qtm, ttm) < -1e-6
                or max(qtm, ttm) > 1.0 + 1e-6
            ):
                raise ValueError(
                    f"Invalid Foldseek TM-score at row {line_number}: {fields[2:]}"
                )
            similarity = min(1.0, max(0.0, max(qtm, ttm)))
            left = accession_to_index[query]
            right = accession_to_index[target]
            observed_rows += 1
            for a, b in ((left, right), (right, left)):
                current = structural_similarity[a, b]
                structural_similarity[a, b] = (
                    similarity
                    if not math.isfinite(current)
                    else max(current, similarity)
                )
    if observed_rows == 0:
        raise RuntimeError(
            "Foldseek easy-search produced no alignments, including self-alignments"
        )

    # Pairs below Foldseek's reporting thresholds have no hit. They are assigned
    # TM=0 for selection, meaning no detected structural similarity under these
    # settings, not proof that the true mathematical TM-score is exactly zero.
    for position, left in enumerate(eligible):
        for right in eligible[position + 1 :]:
            if not math.isfinite(structural_similarity[left, right]):
                structural_similarity[left, right] = structural_similarity[
                    right, left
                ] = 0.0
    return cluster_ids, structural_similarity, warnings


def _distance_components(
    candidate: int,
    selected: Sequence[int],
    global_identity: Any,
    structural_similarity: Any,
) -> dict[str, float | None]:
    """Distance to the nearest selected point in each raw metric space."""

    import numpy as np

    if not selected:
        return {"joint": None, "sequence": None, "structure": None}
    sequence_distance = 1.0 - max(
        float(global_identity[candidate, other]) for other in selected
    )
    similarities = [
        float(structural_similarity[candidate, other])
        for other in selected
        if np.isfinite(structural_similarity[candidate, other])
    ]
    structure_distance = 1.0 - max(similarities) if similarities else None
    if structure_distance is None:
        # Short/NA structures get no novelty bonus: sequence is the only available
        # distance until a structural comparison becomes available.
        joint = sequence_distance
    else:
        joint = 0.5 * sequence_distance + 0.5 * structure_distance
    return {
        "joint": max(0.0, min(1.0, joint)),
        "sequence": max(0.0, min(1.0, sequence_distance)),
        "structure": max(0.0, min(1.0, structure_distance))
        if structure_distance is not None
        else None,
    }


def _maxmin_select(
    records: list[dict[str, Any]],
    global_identity: Any,
    structural_similarity: Any,
    config: DiversityConfig,
) -> tuple[list[int], dict[int, int], dict[int, dict[str, float | None]], str]:
    """Stage 4: quality-seeded farthest-point traversal, never a composite rank."""

    n = len(records)
    if n == 0:
        return [], {}, {}, "no_valid_designs"

    scored = [
        index
        for index, record in enumerate(records)
        if record.get(config.seed_metric) is not None
    ]
    if scored:
        higher_is_better = config.seed_metric == "ipTM"
        seed = min(
            scored,
            key=lambda index: (
                -records[index][config.seed_metric]
                if higher_is_better
                else records[index][config.seed_metric],
                records[index]["design_id"],
            ),
        )
        seed_reason = (
            f"{'highest' if higher_is_better else 'lowest'}_{config.seed_metric}"
        )
    else:
        seed = 0
        seed_reason = "design_id_fallback_all_seed_metrics_missing"

    limit = min(config.max_designs, n)
    selected = [seed]
    selection_order = {seed: 1}
    remaining = set(range(n)) - {seed}
    while remaining and len(selected) < limit:
        best_index: int | None = None
        best_key: tuple[float, float, float] | None = None
        # records are design-ID sorted, so a strict > comparison is a stable tie break.
        for candidate in sorted(
            remaining, key=lambda index: records[index]["design_id"]
        ):
            distances = _distance_components(
                candidate, selected, global_identity, structural_similarity
            )
            key = (
                float(distances["joint"]),
                float(distances["sequence"]),
                float(distances["structure"])
                if distances["structure"] is not None
                else -1.0,
            )
            if best_key is None or key > best_key:
                best_index = candidate
                best_key = key
        if best_index is None:  # Defensive only; remaining is nonempty.
            break
        selected.append(best_index)
        selection_order[best_index] = len(selected)
        remaining.remove(best_index)

    # Report distances against the FINAL selected set. Selected points exclude
    # themselves, making duplicate selected designs visibly have distance zero.
    final_distances: dict[int, dict[str, float | None]] = {}
    selected_set = set(selected)
    for index in range(n):
        comparison = selected_set - {index} if index in selected_set else selected_set
        final_distances[index] = _distance_components(
            index,
            sorted(comparison),
            global_identity,
            structural_similarity,
        )
    return selected, selection_order, final_distances, seed_reason


def _entropy(cluster_ids: Sequence[str]) -> tuple[float, float]:
    if not cluster_ids:
        return 0.0, 0.0
    counts = Counter(cluster_ids)
    total = sum(counts.values())
    entropy = -sum(
        (count / total) * math.log(count / total) for count in counts.values()
    )
    normalized = entropy / math.log(len(counts)) if len(counts) > 1 else 0.0
    return entropy, normalized


def _mean_upper_triangle(matrix: Any, indices: Sequence[int]) -> float | None:
    import numpy as np

    if len(indices) < 2:
        return None
    subset = matrix[np.ix_(indices, indices)]
    return float(np.mean(subset[np.triu_indices(len(indices), k=1)]))


def _optional_round(value: float | None, digits: int = 6) -> float | None:
    return round(value, digits) if value is not None else None


def _analyze_extracted(
    records: list[dict[str, Any]],
    score_rows: list[dict[str, Any]],
    config: DiversityConfig,
    initial_warnings: list[str] | None = None,
) -> dict[str, Any]:
    """Stages 2--5: align, cluster, select, and emit primitive/CSV-safe results."""

    import pandas as pd

    started = time.perf_counter()
    config.validate()
    records = sorted(records, key=lambda record: record["design_id"])
    warnings = list(initial_warnings or [])
    warnings.extend(_attach_scores(records, score_rows))

    valid = [
        record
        for record in records
        if not record["extraction_error"] and record["binder_sequence"]
    ]
    valid_ids = {id(record) for record in valid}
    n_total = len(records)
    n_valid = len(valid)

    global_identity, local_identity, local_coverage = _compute_sequence_matrices(
        valid,
        config.alignment_workers,
    )
    sequence_clusters = _cluster_sequences(
        global_identity,
        [record["design_id"] for record in valid],
        config.seq_identity_threshold,
    )
    with tempfile.TemporaryDirectory(prefix="diversity_foldseek_") as temp_dir:
        structural_clusters, structural_similarity, foldseek_warnings = _run_foldseek(
            valid,
            config,
            Path(temp_dir),
        )
    warnings.extend(foldseek_warnings)

    selected, selection_order, final_distances, seed_reason = _maxmin_select(
        valid,
        global_identity,
        structural_similarity,
        config,
    )
    selected_set = set(selected)

    output_rows: list[dict[str, Any]] = []
    valid_positions = {id(record): index for index, record in enumerate(valid)}
    for record in records:
        row = {key: record.get(key) for key in OUTPUT_COLUMNS if key in record}
        if id(record) not in valid_ids:
            row.update(
                {
                    "seq_cluster_id": "NA",
                    "struct_cluster_id": "NA",
                    "structural_status": "EXTRACTION_FAILED",
                    "dist_to_nearest_selected": None,
                    "seq_dist_to_nearest_selected": None,
                    "struct_dist_to_nearest_selected": None,
                    "selected_for_submission": False,
                    "selection_order": "",
                }
            )
        else:
            index = valid_positions[id(record)]
            distances = final_distances[index]
            row.update(
                {
                    "seq_cluster_id": sequence_clusters[index],
                    "struct_cluster_id": structural_clusters[index],
                    "structural_status": "NA_SHORT_CHAIN"
                    if record["short_chain"]
                    else "FOLDSEEK",
                    "dist_to_nearest_selected": _optional_round(distances["joint"]),
                    "seq_dist_to_nearest_selected": _optional_round(
                        distances["sequence"]
                    ),
                    "struct_dist_to_nearest_selected": _optional_round(
                        distances["structure"]
                    ),
                    "selected_for_submission": index in selected_set,
                    "selection_order": str(selection_order[index])
                    if index in selection_order
                    else "",
                }
            )
        row.pop("binder_pdb", None)
        row.pop("score_source_csv", None)
        output_rows.append({column: row.get(column) for column in OUTPUT_COLUMNS})

    selected_sequence_clusters = [sequence_clusters[index] for index in selected]
    selected_structural_clusters = sorted(
        {
            structural_clusters[index]
            for index in selected
            if not structural_clusters[index].startswith("NA")
        }
    )
    all_structural_clusters = {
        cluster_id
        for cluster_id in structural_clusters
        if not cluster_id.startswith("NA")
    }
    sequence_entropy, normalized_entropy = _entropy(selected_sequence_clusters)
    all_sequence_entropy, all_normalized_entropy = _entropy(sequence_clusters)
    metadata_counts = Counter(record["metadata_status"] for record in valid)

    summary = {
        "n_total_inputs": n_total,
        "n_valid_designs": n_valid,
        "n_extraction_failures": n_total - n_valid,
        "n_short_chains": sum(record["short_chain"] for record in valid),
        "n_selected": len(selected),
        "selection_limit": config.max_designs,
        "sequence_diversity_score": round(sequence_entropy, 6),
        "sequence_diversity_score_definition": "Shannon entropy (natural log) of selected sequence-cluster sizes",
        "selected_sequence_cluster_entropy_nats": round(sequence_entropy, 6),
        "selected_sequence_cluster_entropy_normalized": round(normalized_entropy, 6),
        "all_valid_sequence_cluster_entropy_nats": round(all_sequence_entropy, 6),
        "all_valid_sequence_cluster_entropy_normalized": round(
            all_normalized_entropy, 6
        ),
        "selected_mean_pairwise_global_identity": _optional_round(
            _mean_upper_triangle(global_identity, selected)
        ),
        "selected_mean_pairwise_local_identity": _optional_round(
            _mean_upper_triangle(local_identity, selected)
        ),
        "selected_mean_pairwise_local_coverage": _optional_round(
            _mean_upper_triangle(local_coverage, selected)
        ),
        "all_valid_mean_pairwise_global_identity": _optional_round(
            _mean_upper_triangle(global_identity, list(range(n_valid)))
        ),
        "structural_diversity_score": len(selected_structural_clusters),
        "structural_diversity_score_definition": "Unique Foldseek clusters among selected; NA_SHORT excluded",
        "n_unique_structural_clusters_top50": len(selected_structural_clusters),
        "n_sequence_clusters_total": len(set(sequence_clusters)),
        "n_sequence_clusters_selected": len(set(selected_sequence_clusters)),
        "n_structural_clusters_total": len(all_structural_clusters),
        "n_selected_structural_na": sum(
            structural_clusters[index].startswith("NA") for index in selected
        ),
        "coverage_percent": round(100.0 * len(selected) / n_total, 6)
        if n_total
        else 0.0,
        "coverage_percent_of_valid_designs": round(100.0 * len(selected) / n_valid, 6)
        if n_valid
        else 0.0,
        "coverage_definition": "100 * n_selected / n_total_inputs; malformed inputs remain in the denominator",
        "sequence_cluster_coverage_percent": (
            round(
                100.0
                * len(set(selected_sequence_clusters))
                / len(set(sequence_clusters)),
                6,
            )
            if sequence_clusters
            else 0.0
        ),
        "structural_cluster_coverage_percent": (
            round(
                100.0
                * len(selected_structural_clusters)
                / len(all_structural_clusters),
                6,
            )
            if all_structural_clusters
            else None
        ),
        "seed_selection": seed_reason,
        "seed_metric_is_not_affinity": True,
        "metadata_status_counts": dict(sorted(metadata_counts.items())),
        "parameters": {
            "sequence_identity_threshold": config.seq_identity_threshold,
            "foldseek_tmscore_threshold": config.tmscore_threshold,
            "foldseek_coverage": config.structural_coverage,
            "min_foldseek_length": config.min_foldseek_length,
            "maxmin_sequence_weight": 0.5,
            "maxmin_structure_weight_when_available": 0.5,
            "foldseek_release": FOLDSEEK_RELEASE,
        },
        "methods": {
            "global_identity": "Needleman-Wunsch identities / all global alignment columns",
            "local_identity": "Smith-Waterman identities / local alignment columns",
            "local_coverage": "Aligned fraction of the shorter sequence; local identity is not used for MaxMin",
            "sequence_clustering": "Average-linkage agglomerative clustering on 1-global_identity",
            "structural_clustering": "Foldseek easy-cluster, TM alignment, specified TM and coverage thresholds",
            "structural_distance": "1-max(qTM,tTM); no-hit eligible pairs assigned 0 similarity for selection",
            "maxmin_distance": "0.5*sequence_distance + 0.5*structural_distance; sequence-only if structure is NA",
            "reported_distance": "Distance to nearest member of the final selected set; selected self excluded",
            "short_chain_policy": "Flagged and excluded from Foldseek; no disorder claim from a single PDB",
        },
        "warnings": warnings[:50],
        "warning_count": len(warnings),
        "analysis_wall_clock_seconds": round(time.perf_counter() - started, 6),
        # The outer local/Volume entrypoint overwrites this with end-to-end time.
        "wall_clock_seconds": 0.0,
    }

    dataframe = pd.DataFrame(output_rows, columns=OUTPUT_COLUMNS)
    return {
        "summary": summary,
        "rows": output_rows,
        "csv_text": dataframe.to_csv(
            index=False, lineterminator="\n", float_format="%.6f"
        ),
    }


# Stage 1 fans out independently; failures are values so one malformed PDB cannot
# cancel the whole map. CPU-only containers keep this inexpensive alongside eval.
@app.function(image=image, cpu=1.0, memory=1024, timeout=600, max_containers=16)
def extract_binder(
    payload: dict[str, Any],
    target_chain: str,
    binder_chain_override: str | None,
    min_foldseek_length: int,
) -> dict[str, Any]:
    return _extract_binder_payload(
        payload, target_chain, binder_chain_override, min_foldseek_length
    )


# Pairwise matrices and Foldseek temporary files stay inside one aggregation call.
@app.function(image=image, cpu=4.0, memory=8192, timeout=3600, max_containers=1)
def analyze_extracted(
    records: list[dict[str, Any]],
    score_rows: list[dict[str, Any]],
    config: DiversityConfig,
    initial_warnings: list[str] | None = None,
) -> dict[str, Any]:
    return _analyze_extracted(records, score_rows, config, initial_warnings)


def _execute_pipeline(
    args: argparse.Namespace,
    aggregate_remotely: bool,
) -> dict[str, Any]:
    started = time.perf_counter()
    config = config_from_args(args)
    input_dir = Path(args.input_dir)
    payloads, input_warnings = load_input_payloads(input_dir)
    score_rows, score_warnings = load_score_rows(input_dir, args.scores_csv)
    warnings = input_warnings + score_warnings

    if payloads:
        extracted = list(
            extract_binder.map(
                payloads,
                [args.target_chain] * len(payloads),
                [args.binder_chain] * len(payloads),
                [config.min_foldseek_length] * len(payloads),
            )
        )
    else:
        extracted = []

    if aggregate_remotely:
        result = analyze_extracted.remote(extracted, score_rows, config, warnings)
    else:
        # Already inside the remote Volume orchestrator; avoid a redundant container.
        result = _analyze_extracted(extracted, score_rows, config, warnings)
    result["summary"]["input_directory"] = str(input_dir)
    result["summary"]["wall_clock_seconds"] = round(time.perf_counter() - started, 6)
    return result


def _atomic_write_text(path: Path, text: str) -> None:
    """Prevent readers from observing a partially written pitch/CSV artifact."""

    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            newline="",
            dir=path.parent,
            prefix=f".{path.name}.",
            delete=False,
        ) as handle:
            handle.write(text)
            temporary_path = Path(handle.name)
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def write_outputs(result: dict[str, Any], output_dir: Path) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "diversity_assignments.csv"
    json_path = output_dir / "diversity_summary.json"
    _atomic_write_text(csv_path, result["csv_text"])
    _atomic_write_text(
        json_path,
        json.dumps(result["summary"], indent=2, sort_keys=True, allow_nan=False) + "\n",
    )
    return csv_path, json_path


@app.local_entrypoint()
def main(*arglist: str) -> None:
    """Default mode: local files in, local files out, remote parallel compute."""

    args = build_arg_parser().parse_args(args=list(arglist))
    result = _execute_pipeline(args, aggregate_remotely=True)
    csv_path, json_path = write_outputs(result, Path(args.output_dir))
    print(json.dumps(result["summary"], indent=2, sort_keys=True, allow_nan=False))
    print(f"Wrote {csv_path}")
    print(f"Wrote {json_path}")


@app.function(
    image=image,
    volumes={VOLUME_MOUNT: volume},
    cpu=4.0,
    memory=8192,
    timeout=3600,
    max_containers=1,
)
def run_on_volume(*arglist: str) -> dict[str, Any]:
    """Detached mode: use /data paths and persist outputs before committing."""

    args = build_arg_parser().parse_args(args=list(arglist))
    result = _execute_pipeline(args, aggregate_remotely=False)
    write_outputs(result, Path(args.output_dir))
    volume.commit()
    print(json.dumps(result["summary"], indent=2, sort_keys=True, allow_nan=False))
    return result["summary"]


# ---------------------------------------------------------------------------
# Synthetic integration fixture
# ---------------------------------------------------------------------------


def _pdb_atom(
    serial: int,
    atom_name: str,
    residue_name: str,
    chain_id: str,
    residue_number: int,
    xyz: tuple[float, float, float],
    hetero: bool = False,
) -> str:
    record = "HETATM" if hetero else "ATOM  "
    return (
        f"{record}{serial:5d} {atom_name:^4s} {residue_name:3s} {chain_id}{residue_number:4d}    "
        f"{xyz[0]:8.3f}{xyz[1]:8.3f}{xyz[2]:8.3f}  1.00 20.00           {atom_name[0]:>2s}\n"
    )


def _backbone_lines(
    sequence: str,
    chain_id: str,
    coordinates: list[tuple[float, float, float]],
    first_serial: int,
) -> tuple[list[str], int]:
    lines: list[str] = []
    serial = first_serial
    for number, (amino_acid, (x, y, z)) in enumerate(
        zip(sequence, coordinates), start=1
    ):
        residue_name = AA1_TO3[amino_acid]
        # The CA trace is the test variable; simple backbone atoms make a valid PDB.
        atoms = {
            "N": (x - 1.15, y, z - 0.35),
            "CA": (x, y, z),
            "C": (x + 1.10, y, z + 0.30),
            "O": (x + 1.35, y + 0.75, z + 0.40),
        }
        for atom_name, xyz in atoms.items():
            lines.append(
                _pdb_atom(serial, atom_name, residue_name, chain_id, number, xyz)
            )
            serial += 1
    return lines, serial


def _write_synthetic_complex(path: Path, sequence: str, fold: str) -> None:
    """Create a target chain, one binder chain, and a HETATM glycan decoy."""

    if fold == "alpha":
        coordinates = [
            (
                2.3 * math.cos(i * math.radians(100)),
                2.3 * math.sin(i * math.radians(100)),
                1.5 * i,
            )
            for i in range(len(sequence))
        ]
    elif fold == "extended":
        coordinates = [
            (3.4 * i, 1.0 if i % 2 else -1.0, 0.0) for i in range(len(sequence))
        ]
    elif fold == "coil":
        coordinates = [
            (2.8 * i, 4.0 * math.sin(i * 0.7), 3.0 * math.cos(i * 0.5))
            for i in range(len(sequence))
        ]
    else:
        raise ValueError(f"Unknown synthetic fold: {fold}")

    lines: list[str] = []
    target_coordinates = [(3.8 * i, -25.0, -25.0) for i in range(60)]
    target_lines, serial = _backbone_lines("A" * 60, "A", target_coordinates, 1)
    lines.extend(target_lines)
    lines.append("TER\n")
    binder_lines, serial = _backbone_lines(sequence, "B", coordinates, serial)
    lines.extend(binder_lines)
    lines.append("TER\n")
    # This chain must be ignored by binder inference because it is HETATM/non-AA.
    lines.append(_pdb_atom(serial, "C1", "NAG", "C", 1, (0.0, 0.0, 0.0), hetero=True))
    lines.append("END\n")
    path.write_text("".join(lines), encoding="utf-8")


def make_synthetic_inputs(root: Path) -> dict[str, str]:
    """Generate five complexes: an identical pair, distinct folds, and a short chain."""

    root.mkdir(parents=True, exist_ok=True)
    alpha_sequence = "ACDEFGHIKLMNPQRSTVWY" * 2
    beta_sequence = ("WYVTSQPNMLKIHGFEDCA" * 3)[:40]
    gamma_sequence = ("GGSSNNQQTTDDAAKKRRHHMMFFYYWWPPVVII" * 2)[:44]
    short_sequence = "ACDEFGHIKLMNPQRSTVWY"
    designs = [
        ("alpha", alpha_sequence, "alpha", 5.0, 0.70),
        ("alpha_copy", alpha_sequence, "alpha", 4.5, 0.72),
        ("beta", beta_sequence, "extended", 6.0, 0.68),
        ("gamma", gamma_sequence, "coil", 7.0, 0.65),
        ("short", short_sequence, "coil", 8.0, 0.60),
    ]
    with (root / "final_design_stats.csv").open(
        "w", encoding="utf-8", newline=""
    ) as handle:
        writer = csv.writer(handle)
        writer.writerow(["Design", "Sequence", "Average_i_pAE", "Average_i_pTM"])
        for name, sequence, fold, i_pae, iptm in designs:
            _write_synthetic_complex(root / f"{name}_model1.pdb", sequence, fold)
            writer.writerow([name, sequence, i_pae, iptm])
    return {name: f"{name}_model1" for name, *_ in designs}


def _run_synthetic_test(use_modal_map: bool) -> dict[str, Any]:
    """Run extraction, real clustering/TM search, selection, and zero-input checks."""

    started = time.perf_counter()
    config = DiversityConfig(alignment_workers=2)
    with tempfile.TemporaryDirectory(prefix="modal_diversity_test_") as temp_dir:
        root = Path(temp_dir) / "inputs"
        design_ids = make_synthetic_inputs(root)
        payloads, warnings = load_input_payloads(root)
        score_rows, score_warnings = load_score_rows(root, None)
        assert len(payloads) == 5
        if use_modal_map:
            records = list(
                extract_binder.map(
                    payloads,
                    ["A"] * len(payloads),
                    [None] * len(payloads),
                    [30] * len(payloads),
                )
            )
        else:
            with ThreadPoolExecutor(max_workers=2) as executor:
                records = list(
                    executor.map(
                        lambda payload: _extract_binder_payload(payload, "A", None, 30),
                        payloads,
                    )
                )

        result = _analyze_extracted(
            records, score_rows, config, warnings + score_warnings
        )
        json.dumps(result["summary"], allow_nan=False)
        rows = {row["design_id"]: row for row in result["rows"]}
        alpha = rows[design_ids["alpha"]]
        alpha_copy = rows[design_ids["alpha_copy"]]
        beta = rows[design_ids["beta"]]
        short = rows[design_ids["short"]]

        assert result["summary"]["n_total_inputs"] == 5
        assert result["summary"]["n_valid_designs"] == 5
        assert (
            result["summary"]["n_selected"] == 5
        )  # Fewer than 50 => all valid inputs.
        assert alpha["seq_cluster_id"] == alpha_copy["seq_cluster_id"]
        assert alpha["struct_cluster_id"] == alpha_copy["struct_cluster_id"]
        assert alpha["struct_cluster_id"].startswith("F")
        assert beta["seq_cluster_id"] != alpha["seq_cluster_id"]
        assert short["short_chain"] is True
        assert short["struct_cluster_id"] == "NA_SHORT"
        assert alpha_copy["selection_order"] == "1"  # Its i_pAE is the lowest.
        assert all(row["binder_chain"] == "B" for row in rows.values())

        # Reuse the same real matrices/toolchain with a limit of three to prove that
        # the algorithm can select a subset rather than merely returning everything.
        subset_config = DiversityConfig(max_designs=3, alignment_workers=2)
        subset = _analyze_extracted(records, score_rows, subset_config)
        json.dumps(subset["summary"], allow_nan=False)
        assert subset["summary"]["n_selected"] == 3
        assert sum(row["selected_for_submission"] for row in subset["rows"]) == 3

        empty = _analyze_extracted([], [], config)
        json.dumps(empty["summary"], allow_nan=False)
        assert empty["summary"]["n_total_inputs"] == 0
        assert empty["summary"]["n_selected"] == 0
        assert "design_id" in empty["csv_text"].splitlines()[0]

    return {
        "status": "passed",
        "n_synthetic_complexes": 5,
        "identical_pair_clustered_together": True,
        "short_chain_marked_na": True,
        "subset_selection_size": 3,
        "zero_input_check": "passed",
        "wall_clock_seconds": round(time.perf_counter() - started, 6),
    }


@app.function(image=image, cpu=4.0, memory=4096, timeout=1800, max_containers=1)
def self_test() -> dict[str, Any]:
    """Modal entrypoint for the real Linux Foldseek end-to-end integration test."""

    result = _run_synthetic_test(use_modal_map=True)
    print(json.dumps(result, indent=2, sort_keys=True))
    return result


if __name__ == "__main__":
    # This guarded block intentionally runs locally only under direct Python use.
    # `modal run ...::app.self_test` is preferred on machines without Foldseek.
    print(
        json.dumps(_run_synthetic_test(use_modal_map=False), indent=2, sort_keys=True)
    )
