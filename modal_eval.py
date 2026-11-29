"""End-to-end SITE-1 binder evaluation on Modal.

Scientific question
-------------------
For each supplied BindCraft binder--Hantaan Gc complex, what interface geometry
is observed in the model coordinates, and what is the closest structural match
to the *bare, binder-only* chain in a pinned Foldseek database?

This program deliberately emits raw descriptors only. It does not rank designs,
predict affinity, or interpret a Foldseek miss as proof of novelty or disorder.

Normal use (from the repository root)::

    modal run modal_eval.py --input-dir results/site1

The local entrypoint reads PDB bytes and sends them to a remote coordinator.
The coordinator prepares a versioned Foldseek database on a persistent Modal
Volume, fans designs out with ``Function.map``, and merges results by
``design_id``. All pipeline timings are measured inside that remote coordinator,
not on the client. CSV and JSON artifacts are written locally only after the
remote result returns.

Run ``python modal_eval.py`` to execute the real cloud pipeline on two synthetic
complexes at the bottom of this file. That test uses the real pinned Foldseek
binary and database; it does not mock or invent novelty metrics.
"""

from __future__ import annotations

import copy
import csv
import hashlib
import io
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid
from datetime import datetime, timezone
from importlib import metadata as importlib_metadata
from pathlib import Path
from typing import Any, Iterable, Mapping

import modal


# Modal's Rich renderer emits a Unicode check mark. Some Windows terminals
# default to CP1252, which otherwise crashes the CLI before any Function runs.
# Reconfigure only local Windows streams; remote Linux workers are unaffected.
if os.name == "nt":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


# ---------------------------------------------------------------------------
# Reproducibility constants
# ---------------------------------------------------------------------------

APP_NAME = "forgefold-site1-modal-eval"
REMOTE_SOURCE_ROOT = "/opt/site1_eval"
PATCH_NAME = "SITE-1"
SHORT_PEPTIDE_RESIDUES = 30
FOLDSEEK_RELEASE = "10-941cd33"
FOLDSEEK_DOWNLOAD_URL = (
    "https://github.com/steineggerlab/foldseek/releases/download/"
    f"{FOLDSEEK_RELEASE}/foldseek-linux-avx2.tar.gz"
)
FOLDSEEK_THREADS = 2
MAX_DESIGN_CONTAINERS = 16
# PDB is small enough for general CPU workers. AFDB50 needs substantially more
# RAM (Foldseek documents roughly 151 GB for C-alpha-enabled searches).
DESIGN_MEMORY_MB = {"PDB": 8192, "Alphafold/UniProt50": 196608}
FOLDSEEK_SUBPROCESS_TIMEOUT_SECONDS = 60 * 60
DATABASE_DOWNLOAD_TIMEOUT_SECONDS = 6 * 60 * 60
DB_VOLUME_MOUNT = "/foldseek"
DB_VOLUME_NAME = "forgefold-foldseek-cache-v2"
UPSTREAM_DATABASE_ROOT = "https://foldseek.steineggerlab.workers.dev"

# Foldseek's downloader calls this database ``PDB`` although its upstream
# archive is named pdb100.tar.gz. PDB100 is therefore not accepted as a CLI
# database name. AlphaFold/UniProt50 is supported as an explicitly requested
# alternative, but is much larger than PDB.
DATABASE_ARTIFACTS = {
    "PDB": "pdb100",
    "Alphafold/UniProt50": "afdb50",
}
DEFAULT_DATABASE_VERSIONS = {
    # From pdb100.version: PDB_DATE=250101. Pinning prevents a silent database
    # update halfway through a scientific comparison.
    "PDB": "250101",
    # From afdb50.version. This is a month-precision upstream release label.
    "Alphafold/UniProt50": "v6 2025_03",
}

# Official Adaptyv 64-residue split-GFP11/Twin-Strep C-terminal construct.
# Only an exact suffix is removed. Fuzzy or fixed-length trimming could delete
# genuine binder residues and is intentionally not attempted.
DEFAULT_CTERMINAL_TAG = (
    "GGGSGGGSRDHMVLHEYVNAAGITGGGSGGGSGGSAWSHPQFEKGGGSGGGSGGSAWSHPQFEK"
)
AMINO_ACID_PATTERN = re.compile(r"^[ACDEFGHIKLMNPQRSTVWY]+$")

# No headers are requested from Foldseek. Parsing this fixed order avoids
# version-dependent header spelling (including a possible leading '#').
FOLDSEEK_FORMAT_FIELDS = (
    "query",
    "target",
    "qlen",
    "tlen",
    "qstart",
    "qend",
    "alnlen",
    "evalue",
    "bits",
    "qtmscore",
    "ttmscore",
    "alntmscore",
)
FOLDSEEK_OUTPUT_COLUMNS = [
    "design_id",
    "foldseek_status",
    "foldseek_error",
    "foldseek_note",
    "short_peptide_flag",
    "foldseek_no_hits_flag",
    "cterminal_tag_detected",
    "cterminal_tag_excluded_from_foldseek",
    "cterminal_tag_residues_excluded",
    "foldseek_binder_chain",
    "foldseek_query_residue_count",
    "foldseek_query_sequence",
    "foldseek_query_sha256",
    "foldseek_hit_count",
    "foldseek_best_hit_id",
    "foldseek_best_tm_score",
    "foldseek_best_qtmscore",
    "foldseek_best_ttmscore",
    "foldseek_best_alntmscore",
    "foldseek_coverage",
    "foldseek_aligned_length",
    "foldseek_reported_query_length",
    "foldseek_target_length",
    "foldseek_evalue",
    "foldseek_bitscore",
    "foldseek_pdb_database_name",
    "foldseek_pdb_database_version",
    "foldseek_pdb_database_release_date",
    "foldseek_search_date",
    "foldseek_wall_seconds",
]
GEOMETRY_EXTRA_COLUMNS = [
    "design_id",
    "geometry_status",
    "geometry_error",
    "DIRECT_C_TERMINAL_CONTACT",
    "input_model_count",
    "model_index_evaluated",
    "binder_chain_selection",
    "geometry_wall_seconds",
    "extraction_wall_seconds",
]
HBOND_EXTRA_COLUMNS = ["design_id"]

# Geometry uses only the user-provided SITE-1 definition. Other patches in the
# repository are scientific alternatives, not additional filters to apply here.
DEFAULT_CONFIG: dict[str, Any] = {
    "target_chain": "A",
    "binder_chain": None,
    "patch_name": PATCH_NAME,
    "contact_cutoff": 4.5,
    "interface_cutoff": 5.0,
    "cterminal_tag": DEFAULT_CTERMINAL_TAG,
    "short_peptide_threshold": SHORT_PEPTIDE_RESIDUES,
    "db_name": "PDB",
    "db_version": DEFAULT_DATABASE_VERSIONS["PDB"],
    "synthetic_data": False,
}


# ---------------------------------------------------------------------------
# Modal image, application, and persistent database cache
# ---------------------------------------------------------------------------

# The release URL is pinned rather than following "latest". Python packages are
# pinned to versions that support Python 3.11 and one another. The scorer and
# its patch definitions are copied into the image so their exact bytes are also
# available for hashing in the run summary.
evaluation_image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("ca-certificates", "wget")
    .pip_install(
        "biopython==1.85",
        "numpy==2.2.6",
        "pandas==2.2.3",
    )
    .run_commands(
        f"wget -q {FOLDSEEK_DOWNLOAD_URL} -O /tmp/foldseek.tar.gz "
        "&& mkdir -p /opt "
        "&& tar -xzf /tmp/foldseek.tar.gz -C /opt "
        "&& ln -sf /opt/foldseek/bin/foldseek /usr/local/bin/foldseek "
        "&& foldseek version"
    )
    .add_local_file(
        Path(__file__).with_name("score_patch_contacts.py"),
        f"{REMOTE_SOURCE_ROOT}/score_patch_contacts.py",
        copy=True,
    )
    .add_local_file(
        Path(__file__).parent / "structures" / "patch_definitions.json",
        f"{REMOTE_SOURCE_ROOT}/structures/patch_definitions.json",
        copy=True,
    )
)

app = modal.App(APP_NAME)
foldseek_volume = modal.Volume.from_name(
    DB_VOLUME_NAME,
    create_if_missing=True,
    version=2,
)
VOLUME_MOUNTS = {DB_VOLUME_MOUNT: foldseek_volume}


# ---------------------------------------------------------------------------
# General helpers (standard library only, so local ingestion stays lightweight)
# ---------------------------------------------------------------------------


def _utc_now() -> str:
    """Return an unambiguous UTC timestamp for provenance, never for timing."""
    return datetime.now(timezone.utc).isoformat()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _short_error(exc: BaseException, limit: int = 4000) -> str:
    """Keep failures actionable without returning unbounded subprocess logs."""
    text = f"{type(exc).__name__}: {exc}"
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _safe_component(value: str) -> str:
    """Make a deterministic path component without allowing path traversal."""
    component = re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("._")
    if not component:
        raise ValueError(f"Cannot make a safe cache key from {value!r}")
    return component


def _validate_config(config: Mapping[str, Any]) -> dict[str, Any]:
    """Resolve defaults and reject ambiguous scientific/runtime inputs."""
    resolved = dict(DEFAULT_CONFIG)
    resolved.update(config)

    target_chain = str(resolved["target_chain"])
    if len(target_chain) != 1:
        raise ValueError("target_chain must be exactly one PDB chain character")
    resolved["target_chain"] = target_chain

    binder_override = resolved.get("binder_chain") or None
    if binder_override is not None:
        binder_override = str(binder_override)
        if len(binder_override) != 1:
            raise ValueError("binder_chain must be exactly one chain character")
        if binder_override == target_chain:
            raise ValueError("Binder and target chains must differ")
    resolved["binder_chain"] = binder_override

    if resolved["patch_name"] != PATCH_NAME:
        raise ValueError(f"This pipeline is scoped to {PATCH_NAME} only")

    for field in ("contact_cutoff", "interface_cutoff"):
        value = float(resolved[field])
        if not 0 < value < float("inf"):
            raise ValueError(f"{field} must be a positive finite number")
        resolved[field] = value

    tag = str(resolved["cterminal_tag"]).upper()
    if not AMINO_ACID_PATTERN.fullmatch(tag):
        raise ValueError("cterminal_tag must be a non-empty standard-AA sequence")
    resolved["cterminal_tag"] = tag

    db_name = str(resolved["db_name"])
    if db_name not in DATABASE_ARTIFACTS:
        supported = ", ".join(sorted(DATABASE_ARTIFACTS))
        raise ValueError(f"Unsupported db_name {db_name!r}; choose: {supported}")
    resolved["db_name"] = db_name
    resolved["db_version"] = str(
        resolved.get("db_version") or DEFAULT_DATABASE_VERSIONS[db_name]
    ).strip()
    if not resolved["db_version"]:
        raise ValueError("A non-empty database version pin is required")

    resolved["short_peptide_threshold"] = int(resolved["short_peptide_threshold"])
    if resolved["short_peptide_threshold"] != SHORT_PEPTIDE_RESIDUES:
        raise ValueError("The declared short-peptide convention is fixed at 30 aa")
    resolved["synthetic_data"] = bool(resolved["synthetic_data"])
    return resolved


def _collect_inputs(input_dir: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Read local PDBs deterministically; missing/empty directories are valid.

    ``design_id`` is the relative path without its suffix, not merely the stem.
    Thus ``a/design.pdb`` and ``b/design.pdb`` cannot collide during the merge.
    Empty files remain in the manifest and become per-design errors remotely.
    """
    exists = input_dir.exists()
    if exists and not input_dir.is_dir():
        raise ValueError(f"Input path is not a directory: {input_dir}")

    paths: list[Path] = []
    if exists:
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
        relative = path.relative_to(input_dir)
        data = path.read_bytes()
        payloads.append(
            {
                "design_id": relative.with_suffix("").as_posix(),
                "input_path": relative.as_posix(),
                "pdb_bytes": data,
                "input_sha256": _sha256_bytes(data),
            }
        )

    ingestion = {
        "input_dir": str(input_dir),
        "input_dir_exists": exists,
        "discovered_pdb_count": len(payloads),
        "empty_input": not payloads,
    }
    return payloads, ingestion


def _import_scorer() -> Any:
    """Import the copied repository scorer inside a Modal worker."""
    source_root = str(REMOTE_SOURCE_ROOT)
    if source_root not in sys.path:
        sys.path.insert(0, source_root)
    import score_patch_contacts  # type: ignore[import-not-found]

    return score_patch_contacts


def _load_site1_definition() -> tuple[Any, str, dict[str, Any]]:
    scorer = _import_scorer()
    definitions_path = (
        Path(REMOTE_SOURCE_ROOT) / "structures" / "patch_definitions.json"
    )
    numbering, patches = scorer.load_patches(definitions_path)
    if PATCH_NAME not in patches:
        raise ValueError(f"Missing required {PATCH_NAME} patch definition")
    return scorer, numbering, {PATCH_NAME: patches[PATCH_NAME]}


# ---------------------------------------------------------------------------
# Chain selection, exact tag removal, and binder-only PDB extraction
# ---------------------------------------------------------------------------


def _polymer_residues(chain: Any) -> list[Any]:
    """Return CA-bearing ATOM residues; HETATM glycans/waters are excluded."""
    return [residue for residue in chain if residue.id[0] == " " and "CA" in residue]


def _identify_binder_chain(
    model: Any,
    target_chain: str,
    override: str | None,
) -> tuple[str, dict[str, Any]]:
    """Select the sole non-target protein chain, or validate an override.

    A complex with several non-target polymer chains is intrinsically ambiguous:
    chain B could be a second Gc copy rather than the binder. Such an input gets
    an explicit error instead of a guessed chain. A one-character override is
    available for those cases.
    """
    polymer_by_chain = {
        chain.id: _polymer_residues(chain)
        for chain in model
        if _polymer_residues(chain)
    }
    if target_chain not in model:
        raise ValueError(
            f"Target chain {target_chain!r} is absent; "
            f"available chains: {sorted(polymer_by_chain)}"
        )
    if target_chain not in polymer_by_chain:
        raise ValueError(f"Target chain {target_chain!r} has no CA-bearing residues")

    if override is not None:
        if override not in polymer_by_chain:
            raise ValueError(
                f"Binder override {override!r} is not a CA-bearing polymer chain; "
                f"candidates: {sorted(polymer_by_chain)}"
            )
        if override == target_chain:
            raise ValueError("Binder and target chains must differ")
        return override, {
            "method": "USER_OVERRIDE",
            "candidate_chains": sorted(polymer_by_chain),
        }

    candidates = sorted(set(polymer_by_chain) - {target_chain})
    if len(candidates) != 1:
        raise ValueError(
            "Expected exactly one non-target CA-bearing polymer chain; "
            f"found {candidates}. Glycan HETATM records are excluded. "
            "Use --binder-chain to resolve this ambiguity explicitly."
        )
    return candidates[0], {
        "method": "SOLE_NON_TARGET_POLYMER_CHAIN",
        "candidate_chains": candidates,
    }


def _residue_sequence(residues: Iterable[Any]) -> str:
    """Convert modelled residues to one-letter codes, retaining unknowns as X."""
    from Bio.SeqUtils import seq1

    return "".join(seq1(residue.resname).upper() for residue in residues)


def _extract_bare_binder(
    structure: Any,
    binder_chain: str,
    cterminal_tag: str,
) -> tuple[dict[str, Any], Any]:
    """Copy model zero and remove every chain/residue not used by Foldseek.

    The returned structure contains one model and one chain. All HETATM records,
    including glycans and waters, are removed. If and only if the selected chain
    ends in ``cterminal_tag``, those exact suffix residues are removed as well.
    The original complex is never mutated; geometry still uses the full model.
    """
    model = structure[0]
    binder_residues = _polymer_residues(model[binder_chain])
    if not binder_residues:
        raise ValueError(f"Binder chain {binder_chain!r} has no polymer residues")

    full_sequence = _residue_sequence(binder_residues)
    tag_count = full_sequence.count(cterminal_tag)
    if tag_count > 1 or (tag_count == 1 and not full_sequence.endswith(cterminal_tag)):
        raise ValueError(
            "The configured C-terminal tag occurs internally or more than once; "
            "refusing ambiguous trimming"
        )

    tag_detected = full_sequence.endswith(cterminal_tag)
    if tag_detected:
        bare_length = len(binder_residues) - len(cterminal_tag)
        if bare_length <= 0:
            raise ValueError("Tag removal would leave an empty Foldseek query")
        bare_residues = binder_residues[:bare_length]
    else:
        bare_residues = binder_residues

    bare_sequence = _residue_sequence(bare_residues)
    keep_residue_ids = {residue.id for residue in bare_residues}
    bare_structure = copy.deepcopy(structure)

    # score_patch_contacts.py also evaluates model zero. Remove later models so
    # the Foldseek query cannot accidentally contain alternative complexes.
    for model_id in list(bare_structure):
        if model_id.id != 0:
            bare_structure.detach_child(model_id.id)
    bare_model = bare_structure[0]
    for chain in list(bare_model):
        if chain.id != binder_chain:
            bare_model.detach_child(chain.id)
    query_chain = bare_model[binder_chain]
    for residue in list(query_chain):
        if residue.id not in keep_residue_ids:
            query_chain.detach_child(residue.id)

    metadata = {
        "cterminal_tag_detected": tag_detected,
        "cterminal_tag_excluded_from_foldseek": tag_detected,
        "cterminal_tag_residues_excluded": (len(cterminal_tag) if tag_detected else 0),
        "foldseek_binder_chain": binder_chain,
        "foldseek_query_residue_count": len(bare_residues),
        "foldseek_query_sequence": bare_sequence,
        "full_binder_modelled_residue_count": len(binder_residues),
        "short_peptide_flag": len(bare_residues) < SHORT_PEPTIDE_RESIDUES,
    }
    return metadata, bare_structure


def _write_and_verify_binder_query(
    structure: Any,
    output_path: Path,
    expected_chain: str,
    expected_residues: int,
) -> str:
    """Serialize one-chain PDB and reparse it before Foldseek can see it."""
    from Bio.PDB import PDBIO, PDBParser

    writer = PDBIO()
    writer.set_structure(structure)
    writer.save(str(output_path))

    if not output_path.is_file() or output_path.stat().st_size == 0:
        raise ValueError("Binder-only PDB serialization produced no coordinates")
    reparsed = PDBParser(QUIET=True).get_structure("query", str(output_path))
    if len(reparsed) != 1:
        raise ValueError("Binder-only PDB does not contain exactly one model")
    chains = list(reparsed[0])
    if len(chains) != 1 or chains[0].id != expected_chain:
        raise ValueError("Binder-only PDB failed the single-chain identity check")
    residue_count = len(_polymer_residues(chains[0]))
    if residue_count != expected_residues:
        raise ValueError(
            "Binder-only PDB residue count changed during serialization: "
            f"{residue_count} != {expected_residues}"
        )
    return _sha256_file(output_path)


# ---------------------------------------------------------------------------
# Foldseek database preparation and provenance
# ---------------------------------------------------------------------------


def _run_command(
    argv: list[str],
    *,
    timeout: int,
    cwd: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run a command without a shell and include bounded logs on failure."""
    try:
        completed = subprocess.run(
            argv,
            cwd=str(cwd) if cwd else None,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"Command timed out after {timeout}s: {argv[0]}") from exc
    if completed.returncode != 0:
        stdout = completed.stdout[-2000:]
        stderr = completed.stderr[-2000:]
        raise RuntimeError(
            f"Command exited {completed.returncode}: {argv[0]}\n"
            f"stdout tail: {stdout}\nstderr tail: {stderr}"
        )
    return completed


def _foldseek_version() -> str:
    return _run_command(["foldseek", "version"], timeout=30).stdout.strip()


def _database_base_path(metadata: Mapping[str, Any]) -> Path:
    return Path(str(metadata["database_path"]))


def _validate_database_files(database_base: Path) -> None:
    """Check the sequence/index and C-alpha databases needed for TM-scores."""
    required_suffixes = ("", ".dbtype", ".index", "_ca", "_ca.dbtype")
    missing = [
        str(database_base) + suffix
        for suffix in required_suffixes
        if not Path(str(database_base) + suffix).is_file()
    ]
    if missing:
        raise ValueError(f"Incomplete Foldseek database; missing: {missing}")


def _fetch_upstream_version(db_name: str, timeout: int = 60) -> dict[str, Any]:
    """Fetch the tiny upstream version file before downloading any large DB."""
    artifact = DATABASE_ARTIFACTS[db_name]
    url = f"{UPSTREAM_DATABASE_ROOT}/{artifact}.version"
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "forgefold-site1-modal-eval/1.0"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read().decode("utf-8").strip()
        last_modified = response.headers.get("Last-Modified")
    if not raw:
        raise ValueError(f"Empty upstream database version metadata: {url}")

    parsed: dict[str, Any] = {
        "database_name": db_name,
        "database_artifact": artifact,
        "database_version_url": url,
        "database_upstream_version_raw": raw,
        "database_version_metadata_last_modified": last_modified,
    }
    if db_name == "PDB":
        # Example: <md5> pdb100.tar.gz 250101 PDB_DATE
        match = re.search(
            r"\b([0-9a-f]{32})\s+pdb100\.tar\.gz\s+"
            r"(\d{6})\s+PDB_DATE\b",
            raw,
        )
        commit = re.search(r"\b([0-9a-f]{40})\s+FOLDSEEK_COMMIT\b", raw)
        if not match:
            raise ValueError(f"Unrecognised pdb100.version format: {raw!r}")
        date_code = match.group(2)
        parsed.update(
            {
                "database_version": date_code,
                "database_release_date": datetime.strptime(date_code, "%y%m%d")
                .date()
                .isoformat(),
                "database_release_date_precision": "day (PDB_DATE, YYMMDD)",
                "database_upstream_archive_md5": match.group(1),
                "database_upstream_foldseek_commit": (
                    commit.group(1) if commit else None
                ),
            }
        )
    else:
        # AFDB50 upstream currently supplies labels such as "v6 2025_03".
        # Preserve month precision instead of inventing a day.
        parsed.update(
            {
                "database_version": " ".join(raw.split()),
                "database_release_date": (
                    raw.split()[1] if len(raw.split()) > 1 else None
                ),
                "database_release_date_precision": "as supplied upstream",
            }
        )
    return parsed


def _database_cache_paths(db_name: str, db_version: str) -> tuple[Path, Path]:
    cache_dir = (
        Path(DB_VOLUME_MOUNT)
        / "databases"
        / _safe_component(db_name)
        / _safe_component(db_version)
    )
    return cache_dir, cache_dir / "database"


def _ready_metadata(
    cache_dir: Path,
    db_name: str,
    db_version: str,
) -> dict[str, Any] | None:
    """Read the completion sentinel; partial downloads are never called ready."""
    ready_path = cache_dir / "READY.json"
    if not ready_path.is_file():
        return None
    metadata = json.loads(ready_path.read_text(encoding="utf-8"))
    if (
        metadata.get("database_name") != db_name
        or metadata.get("database_version") != db_version
        or not metadata.get("database_ready")
    ):
        raise ValueError(f"Database cache identity mismatch: {ready_path}")
    _validate_database_files(_database_base_path(metadata))
    return metadata


def _prepare_database_impl(db_name: str, db_version: str) -> dict[str, Any]:
    """Download a pinned DB once, validate it, then persist a READY sentinel."""
    started = time.perf_counter()
    foldseek_volume.reload()
    cache_dir, database_base = _database_cache_paths(db_name, db_version)
    cached = _ready_metadata(cache_dir, db_name, db_version)
    if cached is not None:
        cached["cache_hit"] = True
        cached["database_prepare_wall_seconds"] = time.perf_counter() - started
        cached["foldseek_binary_version_observed"] = _foldseek_version()
        return cached

    upstream = _fetch_upstream_version(db_name)
    if upstream["database_version"] != db_version:
        raise ValueError(
            "Pinned database version does not match upstream. Refusing a silent "
            f"version change: requested {db_version!r}, upstream "
            f"{upstream['database_version']!r}. Review and update the pin explicitly."
        )

    cache_dir.mkdir(parents=True, exist_ok=True)
    temp_dir = cache_dir / f"tmp-{uuid.uuid4().hex}"
    temp_dir.mkdir()
    installed_at = _utc_now()
    try:
        _run_command(
            [
                "foldseek",
                "databases",
                db_name,
                str(database_base),
                str(temp_dir),
            ],
            timeout=DATABASE_DOWNLOAD_TIMEOUT_SECONDS,
            cwd=cache_dir,
        )
        _validate_database_files(database_base)

        essential_files: dict[str, Any] = {}
        for suffix in ("", ".dbtype", ".index", "_ca", "_ca.dbtype"):
            path = Path(str(database_base) + suffix)
            essential_files[path.name] = {
                "size_bytes": path.stat().st_size,
                "sha256": _sha256_file(path),
            }

        metadata = {
            **upstream,
            "database_ready": True,
            "database_path": str(database_base),
            "database_cache_directory": str(cache_dir),
            "database_installed_at_utc": installed_at,
            "database_metadata_checked_at_utc": _utc_now(),
            "database_essential_files": essential_files,
            "foldseek_binary_release": FOLDSEEK_RELEASE,
            "foldseek_binary_download_url": FOLDSEEK_DOWNLOAD_URL,
            "foldseek_binary_version_observed": _foldseek_version(),
            "cache_hit": False,
        }
        ready_path = cache_dir / "READY.json"
        ready_path.write_text(
            json.dumps(metadata, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        # Volume changes are durable and visible to other containers only after
        # commit. READY is written last, after all DB files and validation.
        foldseek_volume.commit()
    finally:
        # This is a uniquely named temporary directory created by this run.
        # Foldseek should clean it; explicit cleanup handles interrupted leftovers.
        if temp_dir.exists():
            import shutil

            shutil.rmtree(temp_dir)

    metadata["database_prepare_wall_seconds"] = time.perf_counter() - started
    # Include the preparation time in the durable metadata as well. This second
    # commit does not alter any scientific database file.
    ready_path.write_text(
        json.dumps(metadata, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    foldseek_volume.commit()
    return metadata


# ---------------------------------------------------------------------------
# Foldseek execution and strict TSV parsing
# ---------------------------------------------------------------------------


def _parse_foldseek_tsv(path: Path) -> list[dict[str, Any]]:
    """Parse only complete, finite rows from the fixed Foldseek output schema."""
    hits: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle, delimiter="\t")
        for line_number, fields in enumerate(reader, start=1):
            if not fields or (fields[0].startswith("#") and len(fields) == 1):
                continue
            if len(fields) != len(FOLDSEEK_FORMAT_FIELDS):
                raise ValueError(
                    f"Malformed Foldseek row {line_number}: expected "
                    f"{len(FOLDSEEK_FORMAT_FIELDS)} columns, got {len(fields)}"
                )
            hit = dict(zip(FOLDSEEK_FORMAT_FIELDS, fields))
            try:
                for field in ("qlen", "tlen", "qstart", "qend", "alnlen"):
                    hit[field] = int(hit[field])
                for field in (
                    "evalue",
                    "bits",
                    "qtmscore",
                    "ttmscore",
                    "alntmscore",
                ):
                    hit[field] = float(hit[field])
            except ValueError as exc:
                raise ValueError(
                    f"Non-numeric Foldseek value on row {line_number}"
                ) from exc

            numeric_values = [
                value for key, value in hit.items() if key not in {"query", "target"}
            ]
            if not all(
                value == value and abs(value) != float("inf")
                for value in numeric_values
            ):
                raise ValueError(f"Non-finite Foldseek value on row {line_number}")
            if hit["qlen"] <= 0 or hit["tlen"] <= 0:
                raise ValueError(f"Invalid Foldseek lengths on row {line_number}")
            if not 1 <= hit["qstart"] <= hit["qend"] <= hit["qlen"]:
                raise ValueError(f"Invalid Foldseek query bounds on row {line_number}")
            for field in ("qtmscore", "ttmscore", "alntmscore"):
                if not 0.0 <= hit[field] <= 1.0:
                    raise ValueError(
                        f"Out-of-range {field} on Foldseek row {line_number}"
                    )
            if hit["evalue"] < 0:
                raise ValueError(f"Negative E-value on Foldseek row {line_number}")

            # qstart/qend are 1-indexed inclusive. Coverage therefore measures
            # aligned query positions rather than alignment columns with gaps.
            hit["query_coverage_percent"] = (
                100.0 * (hit["qend"] - hit["qstart"] + 1) / hit["qlen"]
            )
            hits.append(hit)
    return hits


def _select_best_hit(hits: Iterable[dict[str, Any]]) -> dict[str, Any] | None:
    """Select by query-normalized TM-score, with deterministic tie-breaks.

    This selects one database hit; it is not a composite ranking of designs.
    qTM is appropriate for a binder novelty query because target proteins can be
    much longer than the designed binder. The other TM definitions are retained.
    """
    return max(
        hits,
        key=lambda hit: (
            hit["qtmscore"],
            hit["alntmscore"],
            -hit["evalue"],
            hit["bits"],
            # Negation is impossible for a string, so deterministic target-ID
            # ordering is applied separately below when exact numeric ties occur.
        ),
        default=None,
    )


def _best_hit_deterministic(hits: list[dict[str, Any]]) -> dict[str, Any] | None:
    best = _select_best_hit(hits)
    if best is None:
        return None
    numeric_key = (
        best["qtmscore"],
        best["alntmscore"],
        -best["evalue"],
        best["bits"],
    )
    tied = [
        hit
        for hit in hits
        if (
            hit["qtmscore"],
            hit["alntmscore"],
            -hit["evalue"],
            hit["bits"],
        )
        == numeric_key
    ]
    return sorted(tied, key=lambda hit: (hit["target"], hit["query"]))[0]


def _foldseek_null_row(design_id: str, database: Mapping[str, Any]) -> dict[str, Any]:
    """Create an explicit NA row; Python None becomes JSON null / CSV 'NA'."""
    row: dict[str, Any] = {column: None for column in FOLDSEEK_OUTPUT_COLUMNS}
    row.update(
        {
            "design_id": design_id,
            "foldseek_status": "NOT_RUN",
            "short_peptide_flag": None,
            "foldseek_no_hits_flag": None,
            "foldseek_pdb_database_name": database.get("database_name"),
            "foldseek_pdb_database_version": database.get("database_version"),
            "foldseek_pdb_database_release_date": database.get("database_release_date"),
            "foldseek_wall_seconds": 0.0,
        }
    )
    return row


def _run_foldseek_search(
    query_pdb: Path,
    database_base: Path,
    work_dir: Path,
) -> tuple[list[dict[str, Any]], float]:
    """Run guarded ``easy-search`` and return parsed hits plus exact CPU-side time."""
    if not query_pdb.is_file() or query_pdb.stat().st_size == 0:
        raise ValueError(f"Foldseek query is missing or empty: {query_pdb}")
    _validate_database_files(database_base)

    output_tsv = work_dir / "foldseek.tsv"
    foldseek_tmp = work_dir / "foldseek_tmp"
    foldseek_tmp.mkdir()
    argv = [
        "foldseek",
        "easy-search",
        str(query_pdb),
        str(database_base),
        str(output_tsv),
        str(foldseek_tmp),
        "--format-mode",
        "0",
        "--format-output",
        ",".join(FOLDSEEK_FORMAT_FIELDS),
        "--threads",
        str(FOLDSEEK_THREADS),
    ]
    started = time.perf_counter()
    # No shell=True: malformed filenames cannot become shell commands. Search
    # thresholds are not loosened or invented; pinned Foldseek defaults apply.
    completed = _run_command(
        argv,
        timeout=FOLDSEEK_SUBPROCESS_TIMEOUT_SECONDS,
        cwd=work_dir,
    )
    elapsed = time.perf_counter() - started
    if not output_tsv.is_file():
        raise RuntimeError(
            "Foldseek exited successfully but produced no TSV; refusing to call "
            f"this a no-hit result. stderr tail: {completed.stderr[-1000:]}"
        )
    return _parse_foldseek_tsv(output_tsv), elapsed


# ---------------------------------------------------------------------------
# Per-design remote work
# ---------------------------------------------------------------------------


def _empty_geometry_row(design_id: str) -> dict[str, Any]:
    scorer = _import_scorer()
    columns = GEOMETRY_EXTRA_COLUMNS + [
        column for column in scorer.OUTPUT_COLUMNS if column != "design"
    ]
    row = {column: None for column in columns}
    row.update({"design_id": design_id, "geometry_status": "NOT_RUN"})
    return row


def _failed_design_result(
    payload: Mapping[str, Any],
    config: Mapping[str, Any],
    database: Mapping[str, Any],
    message: str,
    wall_seconds: float | None = None,
) -> dict[str, Any]:
    geometry = _empty_geometry_row(str(payload["design_id"]))
    geometry.update(
        {
            "input_path": payload.get("input_path"),
            "input_sha256": payload.get("input_sha256"),
            "target_chain": config["target_chain"],
            "binder_chain": config.get("binder_chain"),
            "geometry_status": "ERROR",
            "geometry_error": message,
        }
    )
    foldseek = _foldseek_null_row(str(payload["design_id"]), database)
    foldseek.update(
        {
            "foldseek_status": "NOT_RUN_GEOMETRY_ERROR",
            "foldseek_error": message,
        }
    )
    return {
        "design_id": payload["design_id"],
        "geometry": geometry,
        "foldseek": foldseek,
        "hbonds": [],
        "telemetry": {
            "design_id": payload["design_id"],
            "status": "ERROR",
            "error": message,
            "design_wall_seconds": wall_seconds,
        },
    }


def _evaluate_design_impl(
    payload: Mapping[str, Any],
    config: Mapping[str, Any],
    database: Mapping[str, Any],
) -> dict[str, Any]:
    """Compute geometry first, then run or explicitly skip structural novelty."""
    from Bio.PDB import PDBParser

    design_id = str(payload["design_id"])
    started = time.perf_counter()
    design_started_at = _utc_now()
    geometry = _empty_geometry_row(design_id)
    foldseek = _foldseek_null_row(design_id, database)
    hbonds: list[dict[str, Any]] = []
    foldseek_attempt_started: float | None = None

    try:
        raw_bytes = payload["pdb_bytes"]
        if not isinstance(raw_bytes, bytes) or not raw_bytes:
            raise ValueError("Input PDB is empty or was not transported as bytes")
        if _sha256_bytes(raw_bytes) != payload["input_sha256"]:
            raise ValueError("Input SHA-256 changed during transport")

        with tempfile.TemporaryDirectory(prefix="site1_design_") as temp:
            work_dir = Path(temp)
            input_pdb = work_dir / "complex.pdb"
            input_pdb.write_bytes(raw_bytes)

            structure = PDBParser(QUIET=True).get_structure("complex", str(input_pdb))
            if len(structure) == 0 or 0 not in structure:
                raise ValueError("PDB contains no model zero")
            binder_chain, selection = _identify_binder_chain(
                structure[0],
                str(config["target_chain"]),
                config.get("binder_chain"),
            )

            scorer, numbering, patches = _load_site1_definition()
            geometry_started = time.perf_counter()
            scored_rows = scorer.score_file(
                input_pdb,
                numbering=numbering,
                patches=patches,
                target_chain_override=str(config["target_chain"]),
                binder_chain=binder_chain,
                contact_cutoff=float(config["contact_cutoff"]),
                interface_cutoff=float(config["interface_cutoff"]),
                hbond_records=hbonds,
            )
            geometry_elapsed = time.perf_counter() - geometry_started
            if len(scored_rows) != 1:
                raise ValueError(f"Expected one SITE-1 row, got {len(scored_rows)}")

            scored = scored_rows[0]
            if scored["input_sha256"] != payload["input_sha256"]:
                raise ValueError("Scorer input hash differs from the ingestion hash")
            scored.pop("design", None)
            geometry.update(scored)
            geometry.update(
                {
                    "design_id": design_id,
                    "input_path": payload["input_path"],
                    "geometry_status": "OK",
                    "geometry_error": None,
                    "DIRECT_C_TERMINAL_CONTACT": (
                        scored["terminal_tag_review"] == "DIRECT_C_TERMINAL_CONTACT"
                    ),
                    "input_model_count": len(structure),
                    "model_index_evaluated": 0,
                    "binder_chain_selection": json.dumps(selection, sort_keys=True),
                    "geometry_wall_seconds": geometry_elapsed,
                }
            )
            for pair in hbonds:
                pair["design_id"] = design_id
                pair["design"] = design_id
                pair["input_path"] = payload["input_path"]

            extraction_started = time.perf_counter()
            extraction, bare_structure = _extract_bare_binder(
                structure,
                binder_chain,
                str(config["cterminal_tag"]),
            )
            query_pdb = work_dir / "binder_only.pdb"
            query_hash = _write_and_verify_binder_query(
                bare_structure,
                query_pdb,
                binder_chain,
                int(extraction["foldseek_query_residue_count"]),
            )
            geometry["extraction_wall_seconds"] = (
                time.perf_counter() - extraction_started
            )
            foldseek.update(extraction)
            foldseek["foldseek_query_sha256"] = query_hash

            if extraction["short_peptide_flag"]:
                foldseek.update(
                    {
                        "foldseek_status": "SHORT_PEPTIDE_NA",
                        "foldseek_note": (
                            "Bare binder is shorter than 30 residues; Foldseek "
                            "was not run and no similarity value is imputed."
                        ),
                    }
                )
            elif not database.get("database_ready"):
                foldseek.update(
                    {
                        "foldseek_status": "DB_NOT_READY",
                        "foldseek_error": database.get("database_error"),
                        "foldseek_note": (
                            "Geometry succeeded, but structural novelty is "
                            "unresolved because the pinned database is unavailable."
                        ),
                    }
                )
            else:
                foldseek_attempt_started = time.perf_counter()
                foldseek_volume.reload()
                hits, search_elapsed = _run_foldseek_search(
                    query_pdb,
                    _database_base_path(database),
                    work_dir,
                )
                foldseek.update(
                    {
                        "foldseek_hit_count": len(hits),
                        "foldseek_no_hits_flag": not hits,
                        "foldseek_search_date": _utc_now().split("T", 1)[0],
                        "foldseek_wall_seconds": search_elapsed,
                    }
                )
                best = _best_hit_deterministic(hits)
                if best is None:
                    foldseek.update(
                        {
                            "foldseek_status": "NO_HITS",
                            "foldseek_note": (
                                "Foldseek completed with no hits. This is not "
                                "proof of absolute novelty, disorder, or binding."
                            ),
                        }
                    )
                else:
                    foldseek.update(
                        {
                            "foldseek_status": "OK",
                            "foldseek_best_hit_id": best["target"],
                            # Compatibility alias used by novelty_sidecar.py.
                            "foldseek_best_tm_score": best["qtmscore"],
                            "foldseek_best_qtmscore": best["qtmscore"],
                            "foldseek_best_ttmscore": best["ttmscore"],
                            "foldseek_best_alntmscore": best["alntmscore"],
                            "foldseek_coverage": best["query_coverage_percent"],
                            "foldseek_aligned_length": best["alnlen"],
                            "foldseek_reported_query_length": best["qlen"],
                            "foldseek_target_length": best["tlen"],
                            "foldseek_evalue": best["evalue"],
                            "foldseek_bitscore": best["bits"],
                            "foldseek_note": (
                                "Best hit selected by query-normalized TM-score; "
                                "a database match is structural similarity, not "
                                "evidence of binding or common function."
                            ),
                        }
                    )

    except Exception as exc:
        message = _short_error(exc)
        if geometry.get("geometry_status") != "OK":
            return _failed_design_result(
                payload,
                config,
                database,
                message,
                wall_seconds=time.perf_counter() - started,
            )

        # Geometry is independent evidence and must survive a Foldseek failure.
        # An execution/parsing error is not a no-hit result and is never NA-ed
        # silently: it receives an explicit ERROR status and diagnostic message.
        if foldseek_attempt_started is not None:
            foldseek["foldseek_wall_seconds"] = (
                time.perf_counter() - foldseek_attempt_started
            )
        foldseek.update(
            {
                "foldseek_status": "ERROR",
                "foldseek_error": message,
                "foldseek_note": (
                    "Geometry succeeded, but Foldseek did not produce validated "
                    "results. Similarity metrics remain null and unresolved."
                ),
            }
        )

    elapsed = time.perf_counter() - started
    return {
        "design_id": design_id,
        "geometry": geometry,
        "foldseek": foldseek,
        "hbonds": hbonds,
        "telemetry": {
            "design_id": design_id,
            "status": geometry["geometry_status"],
            "foldseek_status": foldseek["foldseek_status"],
            "started_at_utc": design_started_at,
            "design_wall_seconds": elapsed,
            "geometry_wall_seconds": geometry.get("geometry_wall_seconds"),
            "extraction_wall_seconds": geometry.get("extraction_wall_seconds"),
            "foldseek_wall_seconds": foldseek.get("foldseek_wall_seconds"),
            "error": foldseek.get("foldseek_error"),
        },
    }


# One container at a time prepares the immutable, versioned cache. Evaluation
# itself fans out independently and never writes to the database Volume.
@app.function(
    image=evaluation_image,
    volumes=VOLUME_MOUNTS,
    cpu=2,
    memory=4096,
    timeout=DATABASE_DOWNLOAD_TIMEOUT_SECONDS + 600,
    max_containers=1,
)
def prepare_database(db_name: str, db_version: str) -> dict[str, Any]:
    return _prepare_database_impl(db_name, db_version)


@app.function(
    image=evaluation_image,
    volumes=VOLUME_MOUNTS,
    cpu=FOLDSEEK_THREADS,
    memory=DESIGN_MEMORY_MB["PDB"],
    timeout=FOLDSEEK_SUBPROCESS_TIMEOUT_SECONDS + 900,
    max_containers=MAX_DESIGN_CONTAINERS,
)
def evaluate_design(
    payload: Mapping[str, Any],
    config: Mapping[str, Any],
    database: Mapping[str, Any],
) -> dict[str, Any]:
    return _evaluate_design_impl(payload, config, database)


# ---------------------------------------------------------------------------
# Aggregation and remote telemetry
# ---------------------------------------------------------------------------


def _csv_string(frame: Any) -> str:
    """Use an explicit NA token in CSV while preserving nulls in returned JSON."""
    return frame.to_csv(index=False, na_rep="NA", lineterminator="\n")


def _aggregate_results(
    results: list[Mapping[str, Any]],
) -> dict[str, str]:
    """Merge geometry and novelty exactly by design_id, never by row order."""
    import pandas as pd

    scorer = _import_scorer()
    geometry_columns = GEOMETRY_EXTRA_COLUMNS + [
        column for column in scorer.OUTPUT_COLUMNS if column != "design"
    ]
    geometry_rows = [result["geometry"] for result in results]
    foldseek_rows = [result["foldseek"] for result in results]

    geometry_frame = pd.DataFrame(geometry_rows, columns=geometry_columns)
    foldseek_frame = pd.DataFrame(foldseek_rows, columns=FOLDSEEK_OUTPUT_COLUMNS)
    if not geometry_frame.empty:
        if geometry_frame["design_id"].duplicated().any():
            raise ValueError("Duplicate design_id in geometry results")
        if foldseek_frame["design_id"].duplicated().any():
            raise ValueError("Duplicate design_id in Foldseek results")

    merged = geometry_frame.merge(
        foldseek_frame,
        on="design_id",
        how="outer",
        validate="one_to_one",
        sort=True,
    )

    hbond_columns = HBOND_EXTRA_COLUMNS + scorer.HBOND_OUTPUT_COLUMNS
    hbond_rows = [pair for result in results for pair in result.get("hbonds", [])]
    hbond_frame = pd.DataFrame(hbond_rows, columns=hbond_columns)
    return {
        "geometry_csv": _csv_string(geometry_frame),
        "foldseek_csv": _csv_string(foldseek_frame),
        "merged_csv": _csv_string(merged),
        "hbond_csv": _csv_string(hbond_frame),
    }


def _package_versions() -> dict[str, str]:
    return {
        package: importlib_metadata.version(package)
        for package in ("biopython", "numpy", "pandas")
    }


def _base_summary(
    payloads: list[Mapping[str, Any]],
    ingestion: Mapping[str, Any],
    config: Mapping[str, Any],
    database: Mapping[str, Any],
) -> dict[str, Any]:
    """Construct the honest run manifest, including a valid zero-input state."""
    manifest_hasher = hashlib.sha256()
    for payload in sorted(payloads, key=lambda item: str(item["design_id"])):
        manifest_hasher.update(str(payload["design_id"]).encode("utf-8"))
        manifest_hasher.update(b"\0")
        manifest_hasher.update(str(payload["input_sha256"]).encode("ascii"))
        manifest_hasher.update(b"\n")

    return {
        "schema_version": "1.0",
        "scientific_question": (
            "What SITE-1 interface geometry is observed in each modelled "
            "binder--Hantaan Gc complex, and what is the best Foldseek "
            "structural match to its bare, binder-only chain?"
        ),
        "status": "EMPTY_INPUT" if not payloads else "PROCESSED",
        "empty_input": not payloads,
        "synthetic_data": bool(config["synthetic_data"]),
        "input": dict(ingestion),
        "input_manifest_sha256": manifest_hasher.hexdigest(),
        "configuration": dict(config),
        "database": dict(database),
        "software": {
            "python": platform.python_version(),
            "foldseek_release": FOLDSEEK_RELEASE,
            "foldseek_download_url": FOLDSEEK_DOWNLOAD_URL,
            "packages": _package_versions(),
            "score_patch_contacts_sha256": _sha256_file(
                Path(REMOTE_SOURCE_ROOT) / "score_patch_contacts.py"
            ),
            "patch_definitions_sha256": _sha256_file(
                Path(REMOTE_SOURCE_ROOT) / "structures" / "patch_definitions.json"
            ),
        },
        "foldseek_protocol": {
            "command": "foldseek easy-search query target output tmp",
            "format_mode": 0,
            "format_output": list(FOLDSEEK_FORMAT_FIELDS),
            "threads": FOLDSEEK_THREADS,
            "other_search_parameters": (
                "Foldseek 10-941cd33 defaults; no thresholds were changed"
            ),
            "best_hit_rule": (
                "Maximum query-normalized TM-score (qTM), then alignment TM, "
                "lower E-value, higher bits, then lexical target ID for ties"
            ),
            "coverage_rule": "100 * (qend - qstart + 1) / qlen",
            "tag_rule": "Remove only an exact configured C-terminal sequence suffix",
            "chain_rule": (
                "Use the sole non-target CA-bearing polymer chain, or an "
                "explicit override; never infer among ambiguous protein chains"
            ),
        },
        "interpretation_limits": [
            "Interface descriptors describe the supplied model coordinates; they do not measure affinity, kinetics, expression, solubility, or experimental binding.",
            "Inferred hydrogen-bond geometry is not experimental validation.",
            "Foldseek measures structural similarity to entries in the pinned database; no hit is not proof of novelty, disorder, or absence of a fold.",
            "Foldseek metrics are null for bare binders shorter than 30 residues and are not imputed.",
            "DIRECT_C_TERMINAL_CONTACT is a model-geometry review flag, not proof of assay-tag occlusion.",
            "No composite score or design ranking is produced.",
        ],
    }


@app.function(image=evaluation_image, cpu=2, memory=4096, timeout=24 * 60 * 60)
def run_evaluation(
    payloads: list[Mapping[str, Any]],
    ingestion: Mapping[str, Any],
    raw_config: Mapping[str, Any],
) -> dict[str, Any]:
    """Remote coordinator: all scale/timing measurements originate here."""
    wall_started = time.perf_counter()
    started_at_utc = _utc_now()
    config = _validate_config(raw_config)

    database_wait_started = time.perf_counter()
    try:
        database = prepare_database.remote(
            str(config["db_name"]), str(config["db_version"])
        )
    except Exception as exc:
        # Geometry and the empty-state report remain useful when a large DB is
        # unavailable. Foldseek fields become unresolved, never zero.
        database = {
            "database_ready": False,
            "database_name": config["db_name"],
            "database_version": config["db_version"],
            "database_release_date": None,
            "database_error": _short_error(exc),
            "cache_hit": None,
        }
    database_wait_seconds = time.perf_counter() - database_wait_started

    map_started = time.perf_counter()
    map_error: str | None = None
    results: list[Mapping[str, Any]] = []
    if payloads:
        try:
            # Avoid silently attempting AFDB50 with PDB-sized worker memory.
            design_function = evaluate_design.with_options(
                memory=DESIGN_MEMORY_MB[str(config["db_name"])]
            )
            # Fully exhaust the iterator. zip(payloads, map(...)) alone stops
            # after the final payload without advancing the map to its clean
            # StopIteration, which can trigger Modal async-generator warnings.
            mapped_results = list(
                design_function.map(
                    payloads,
                    kwargs={"config": config, "database": database},
                    return_exceptions=True,
                )
            )
            if len(mapped_results) != len(payloads):
                raise RuntimeError(
                    "Modal map returned an incomplete result set: "
                    f"{len(mapped_results)} results for {len(payloads)} inputs"
                )
            for payload, result in zip(payloads, mapped_results):
                if isinstance(result, BaseException):
                    result = _failed_design_result(
                        payload,
                        config,
                        database,
                        _short_error(result),
                    )
                results.append(result)
        except Exception as exc:
            map_error = _short_error(exc)
            results = [
                _failed_design_result(
                    payload,
                    config,
                    database,
                    f"Modal design map failed: {map_error}",
                )
                for payload in payloads
            ]
    design_map_seconds = time.perf_counter() - map_started

    aggregation_started = time.perf_counter()
    results.sort(key=lambda result: str(result["design_id"]))
    artifacts = _aggregate_results(results)
    aggregation_seconds = time.perf_counter() - aggregation_started

    summary = _base_summary(payloads, ingestion, config, database)
    geometry_statuses = [
        result["geometry"].get("geometry_status") for result in results
    ]
    foldseek_statuses = [
        result["foldseek"].get("foldseek_status") for result in results
    ]
    summary["scale"] = {
        "input_count": len(payloads),
        "inputs_processed": len(results),
        "nonempty_input_count": sum(bool(item["pdb_bytes"]) for item in payloads),
        "geometry_ok_count": geometry_statuses.count("OK"),
        "geometry_error_count": geometry_statuses.count("ERROR"),
        "foldseek_ok_count": foldseek_statuses.count("OK"),
        "foldseek_no_hits_count": foldseek_statuses.count("NO_HITS"),
        "foldseek_short_peptide_na_count": foldseek_statuses.count("SHORT_PEPTIDE_NA"),
        "foldseek_db_not_ready_count": foldseek_statuses.count("DB_NOT_READY"),
        "foldseek_not_run_geometry_error_count": foldseek_statuses.count(
            "NOT_RUN_GEOMETRY_ERROR"
        ),
        "foldseek_error_count": foldseek_statuses.count("ERROR"),
        "hbond_record_count": sum(len(result.get("hbonds", [])) for result in results),
        "max_design_containers": MAX_DESIGN_CONTAINERS,
        "design_worker_memory_mb": DESIGN_MEMORY_MB[str(config["db_name"])],
        "map_error": map_error,
    }
    summary["telemetry"] = {
        "timing_scope": (
            "time.perf_counter measured inside the remote run_evaluation Modal "
            "function; includes database wait/preparation, design map, and "
            "aggregation; excludes local file reading and result download"
        ),
        "started_at_utc": started_at_utc,
        "database_wait_wall_seconds": database_wait_seconds,
        "design_map_wall_seconds": design_map_seconds,
        "aggregation_wall_seconds": aggregation_seconds,
        "per_design": [result["telemetry"] for result in results],
    }
    summary["errors"] = [
        {
            "design_id": result["design_id"],
            "geometry_error": result["geometry"].get("geometry_error"),
            "foldseek_error": result["foldseek"].get("foldseek_error"),
        }
        for result in results
        if result["geometry"].get("geometry_error")
        or result["foldseek"].get("foldseek_error")
    ]
    if not payloads:
        summary["scale"]["inputs_processed"] = 0
        summary["database_readiness_checked"] = True

    # This is the final operation timed by the coordinator. The exact elapsed
    # value is stored without client-side substitution or rounding.
    summary["telemetry"]["pipeline_wall_seconds"] = time.perf_counter() - wall_started
    summary["telemetry"]["finished_at_utc"] = _utc_now()
    return {"summary": summary, **artifacts}


# ---------------------------------------------------------------------------
# Local CLI and artifact output
# ---------------------------------------------------------------------------


def _write_outputs(result: Mapping[str, Any], output_dir: Path) -> dict[str, Path]:
    """Write the returned artifacts atomically after the remote run completes."""
    output_dir.mkdir(parents=True, exist_ok=True)
    filenames = {
        "geometry_csv": "geometry_site1.csv",
        "foldseek_csv": "foldseek_novelty.csv",
        "merged_csv": "modal_eval_merged.csv",
        "hbond_csv": "hbond_pairs.csv",
    }
    paths: dict[str, Path] = {}
    for key, filename in filenames.items():
        path = output_dir / filename
        temporary = output_dir / f".{filename}.{uuid.uuid4().hex}.tmp"
        temporary.write_text(str(result[key]), encoding="utf-8", newline="")
        os.replace(temporary, path)
        paths[key] = path

    summary_path = output_dir / "modal_eval_summary.json"
    temporary = output_dir / f".modal_eval_summary.{uuid.uuid4().hex}.tmp"
    temporary.write_text(
        json.dumps(result["summary"], indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary, summary_path)
    paths["summary"] = summary_path
    return paths


def _run_from_local(
    input_dir: Path,
    output_dir: Path,
    config: Mapping[str, Any],
) -> dict[str, Any]:
    payloads, ingestion = _collect_inputs(input_dir)
    result = run_evaluation.remote(payloads, ingestion, config)
    paths = _write_outputs(result, output_dir)
    summary = result["summary"]
    print(
        "Modal evaluation complete: "
        f"inputs={summary['scale']['input_count']}, "
        f"geometry_ok={summary['scale']['geometry_ok_count']}, "
        f"foldseek_ok={summary['scale']['foldseek_ok_count']}, "
        f"no_hits={summary['scale']['foldseek_no_hits_count']}, "
        f"short_peptide_na={summary['scale']['foldseek_short_peptide_na_count']}, "
        f"remote_wall_seconds={summary['telemetry']['pipeline_wall_seconds']:.3f}"
    )
    print(f"Summary: {paths['summary']}")
    return result


@app.local_entrypoint()
def main(
    input_dir: str = "results/site1",
    output_dir: str = "results/site1_eval",
    target_chain: str = "A",
    binder_chain: str = "",
    db_name: str = "PDB",
    db_version: str = "",
    cterminal_tag: str = DEFAULT_CTERMINAL_TAG,
) -> None:
    """Run SITE-1 evaluation; use --binder-chain only to resolve ambiguity.

    ``modal run modal_eval.py --input-dir results/site1`` is the normal command.
    The default PDB pin is 250101 (pdb100). Use --db-version only after reviewing
    new upstream metadata. An empty or missing input directory is a valid run.
    """
    config = {
        "target_chain": target_chain,
        "binder_chain": binder_chain or None,
        "db_name": db_name,
        "db_version": db_version or None,
        "cterminal_tag": cterminal_tag,
        "synthetic_data": False,
    }
    _run_from_local(Path(input_dir), Path(output_dir), config)


# ---------------------------------------------------------------------------
# Synthetic end-to-end test fixtures
# ---------------------------------------------------------------------------


def _pdb_atom(
    serial: int,
    atom: str,
    residue_name: str,
    chain: str,
    residue_number: int,
    x: float,
    y: float,
    z: float,
    element: str,
) -> str:
    """Return one fixed-column PDB ATOM record for synthetic validation only."""
    return (
        f"ATOM  {serial:5d} {atom:^4s} {residue_name:3s} {chain}"
        f"{residue_number:4d}    {x:8.3f}{y:8.3f}{z:8.3f}"
        f"  1.00 20.00          {element:>2s}\n"
    )


def _write_synthetic_complex(
    path: Path,
    bare_binder_length: int,
    include_cterminal_tag: bool,
) -> None:
    """Build a minimal but parseable target/binder complex with full backbones.

    These coordinates are software fixtures, not predicted Hantaan binders. The
    standard fixture includes the exact 64-aa tag to exercise suffix stripping.
    """
    lines = ["MODEL        1\n"]
    serial = 1

    def add_residue(
        chain: str,
        number: int,
        x: float,
        y: float,
        z: float,
        residue_name: str = "ALA",
    ) -> None:
        nonlocal serial
        # Small backbone offsets avoid identical coordinates while retaining a
        # simple extended/helical-ish geometry suitable for parser testing.
        for atom, element, dx, dy, dz in (
            ("N", "N", -0.8, 0.0, 0.2),
            ("CA", "C", 0.0, 0.0, 0.0),
            ("C", "C", 0.9, 0.1, -0.2),
            ("O", "O", 1.5, 0.2, -0.3),
        ):
            lines.append(
                _pdb_atom(
                    serial,
                    atom,
                    residue_name,
                    chain,
                    number,
                    x + dx,
                    y + dy,
                    z + dz,
                    element,
                )
            )
            serial += 1

    # All four SITE-1 author-numbered residues are present, plus two neighbours.
    for index, number in enumerate((271, 272, 273, 274, 275, 276)):
        add_residue("A", number, index * 4.2, 0.0, 0.0)

    binder_length = bare_binder_length + (
        len(DEFAULT_CTERMINAL_TAG) if include_cterminal_tag else 0
    )
    one_to_three = dict(
        zip(
            "ACDEFGHIKLMNPQRSTVWY",
            "ALA CYS ASP GLU PHE GLY HIS ILE LYS LEU MET ASN PRO GLN ARG "
            "SER THR VAL TRP TYR".split(),
        )
    )
    for index in range(binder_length):
        # The first residues contact the target; later residues trace away from
        # it. No claim is made that this synthetic backbone is physically valid.
        residue_name = "ALA"
        if include_cterminal_tag and index >= bare_binder_length:
            tag_aa = DEFAULT_CTERMINAL_TAG[index - bare_binder_length]
            residue_name = one_to_three[tag_aa]
        add_residue(
            "B",
            index + 1,
            index * 1.5,
            4.0 + (index % 3) * 0.4,
            (index % 4) * 0.8,
            residue_name=residue_name,
        )
    lines.extend(["ENDMDL\n", "END\n"])
    path.write_text("".join(lines), encoding="utf-8")


if __name__ == "__main__":
    # End-to-end cloud smoke test. It runs the actual pinned Foldseek search for
    # the 40-aa bare binder and skips the 20-aa peptide. No Foldseek values are
    # mocked. The only outputs are clearly marked synthetic_data=true.
    with tempfile.TemporaryDirectory(prefix="site1_synthetic_inputs_") as temp_dir:
        synthetic_inputs = Path(temp_dir)
        _write_synthetic_complex(
            synthetic_inputs / "synthetic_short.pdb",
            bare_binder_length=20,
            include_cterminal_tag=False,
        )
        _write_synthetic_complex(
            synthetic_inputs / "synthetic_standard_tagged.pdb",
            bare_binder_length=40,
            include_cterminal_tag=True,
        )
        synthetic_config = {
            "target_chain": "A",
            "binder_chain": None,
            "db_name": "PDB",
            "db_version": DEFAULT_DATABASE_VERSIONS["PDB"],
            "cterminal_tag": DEFAULT_CTERMINAL_TAG,
            "synthetic_data": True,
        }
        with modal.enable_output():
            with app.run():
                synthetic_result = _run_from_local(
                    synthetic_inputs,
                    Path("results/modal_eval_synthetic"),
                    synthetic_config,
                )

    if synthetic_result["summary"]["scale"]["input_count"] != 2:
        raise AssertionError("Synthetic test did not process exactly two inputs")
    if not synthetic_result["summary"]["database"].get("database_ready"):
        raise AssertionError("Synthetic test requires the real pinned Foldseek DB")

    synthetic_rows = {
        row["design_id"]: row
        for row in csv.DictReader(io.StringIO(synthetic_result["merged_csv"]))
    }
    short_row = synthetic_rows["synthetic_short"]
    standard_row = synthetic_rows["synthetic_standard_tagged"]
    if short_row["short_peptide_flag"].lower() != "true":
        raise AssertionError("The 20-aa fixture was not flagged as short")
    if short_row["foldseek_status"] != "SHORT_PEPTIDE_NA":
        raise AssertionError("The short fixture unexpectedly invoked Foldseek")
    if short_row["foldseek_best_tm_score"] != "NA":
        raise AssertionError("The short fixture has a fabricated TM-score")
    if standard_row["cterminal_tag_excluded_from_foldseek"].lower() != "true":
        raise AssertionError("The standard fixture's exact tag was not excluded")
    if int(float(standard_row["foldseek_query_residue_count"])) != 40:
        raise AssertionError("Foldseek query does not contain exactly 40 bare residues")
    if standard_row["foldseek_status"] not in {"OK", "NO_HITS"}:
        raise AssertionError("The standard fixture did not complete a real search")
    print(
        "Synthetic end-to-end checks passed. Fixtures are not real candidates "
        "and their metrics must not be used in the submission."
    )
