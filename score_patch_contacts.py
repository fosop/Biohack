import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path
from typing import Iterable, Mapping, TextIO

import numpy as np
from Bio.PDB import PDBParser

ROOT = Path(__file__).resolve().parent
DEFAULT_DEFINITIONS = ROOT / "structures/patch_definitions.json"
OUTPUT_COLUMNS = [
    "design",
    "input_path",
    "input_sha256",
    "patch",
    "patch_source",
    "numbering",
    "target_chain",
    "binder_chain",
    "contact_cutoff_A",
    "patch_residues",
    "patch_defined",
    "patch_present",
    "patch_contacted",
    "contacted_residues",
    "missing_residues",
    "patch_fraction",
    "patch_min_distance_A",
    "interface_target_residues",
    "interface_binder_residues",
    "binder_residues",
    "cterm_interface_min_CA_distance_A",
    "nterm_interface_min_CA_distance_A",
    "cterm_interface_sequence_distance",
    "cterminal_residue_in_interface",
    "terminal_tag_review",
]


def load_patches(path: Path) -> tuple[str, dict[str, dict]]:
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    numbering = data.get("numbering")
    patches = data.get("patches")
    if not numbering or not isinstance(patches, dict) or not patches:
        raise ValueError(f"Invalid patch definitions: {path}")
    for name, patch in patches.items():
        residues = patch.get("residues")
        if not patch.get("chain") or not isinstance(residues, list) or not residues:
            raise ValueError(f"Patch {name} needs a chain and non-empty residues")
        if len(set(residues)) != len(residues) or any(not isinstance(n, int) for n in residues):
            raise ValueError(f"Patch {name} has duplicate or non-integer residues")
    return numbering, patches


def discover_pdb_files(inputs: Iterable[Path]) -> list[Path]:
    files = []
    for input_path in inputs:
        path = input_path.expanduser().resolve()
        if not path.exists():
            raise FileNotFoundError(path)
        if path.is_file():
            if path.suffix.lower() != ".pdb":
                raise ValueError(f"Not a PDB file: {path}")
            files.append(path)
        else:
            files.extend(candidate for candidate in path.rglob("*") if candidate.is_file() and candidate.suffix.lower() == ".pdb")
    unique = sorted(set(files), key=lambda path: str(path))
    if not unique:
        raise FileNotFoundError("No PDB files found in the supplied inputs")
    return unique


def polymer_residues(chain) -> dict[int, object]:
    result = {}
    for residue in chain:
        if residue.id[0] != " " or "CA" not in residue:
            continue
        number = residue.id[1]
        if number in result:
            raise ValueError(f"Duplicate residue number {number} in chain {chain.id}; insertion codes need explicit handling")
        result[number] = residue
    return result


def coordinates(residues: Iterable[object]) -> np.ndarray:
    return np.array([
        atom.coord
        for residue in residues
        for atom in residue
        if atom.element != "H"
    ])


def minimum_distance(residue, other_coords: np.ndarray) -> float:
    own_coords = coordinates([residue])
    if not len(own_coords) or not len(other_coords):
        return float("inf")
    return float(np.linalg.norm(own_coords[:, None, :] - other_coords[None, :, :], axis=2).min())


def format_numbers(numbers: Iterable[int]) -> str:
    return ";".join(str(number) for number in sorted(numbers))


def terminal_geometry(binder: Mapping[int, object], interface_binder: set[int]) -> dict[str, str]:
    ordered_numbers = list(binder)
    nterm_number = ordered_numbers[0]
    cterm_number = ordered_numbers[-1]

    def ca_distance(terminal_number: int) -> float:
        if not interface_binder:
            return float("inf")
        terminal_coord = binder[terminal_number]["CA"].coord
        return min(
            float(np.linalg.norm(terminal_coord - binder[number]["CA"].coord))
            for number in interface_binder
        )

    def sequence_distance(terminal_number: int) -> str:
        if not interface_binder:
            return ""
        terminal_index = ordered_numbers.index(terminal_number)
        return str(min(
            abs(ordered_numbers.index(number) - terminal_index)
            for number in interface_binder
        ))

    cterm_distance = ca_distance(cterm_number)
    nterm_distance = ca_distance(nterm_number)
    cterm_in_interface = cterm_number in interface_binder
    if not interface_binder:
        review = "NO_INTERFACE_MEASURED"
    elif cterm_in_interface:
        review = "DIRECT_C_TERMINAL_CONTACT"
    else:
        review = "MEASURE_ONLY"
    return {
        "cterm_interface_min_CA_distance_A": f"{cterm_distance:.4f}" if np.isfinite(cterm_distance) else "",
        "nterm_interface_min_CA_distance_A": f"{nterm_distance:.4f}" if np.isfinite(nterm_distance) else "",
        "cterm_interface_sequence_distance": sequence_distance(cterm_number),
        "cterminal_residue_in_interface": "TRUE" if cterm_in_interface else "FALSE",
        "terminal_tag_review": review,
    }


def score_file(
    path: Path,
    *,
    numbering: str,
    patches: Mapping[str, dict],
    target_chain_override: str | None,
    binder_chain: str,
    contact_cutoff: float,
) -> list[dict[str, str]]:
    structure = PDBParser(QUIET=True).get_structure(path.stem, str(path))
    model = structure[0]
    if binder_chain not in model:
        raise ValueError(f"{path}: binder chain {binder_chain!r} not found; available chains: {[chain.id for chain in model]}")
    binder = polymer_residues(model[binder_chain])
    if not binder:
        raise ValueError(f"{path}: binder chain {binder_chain!r} has no CA-bearing polymer residues")
    binder_coords = coordinates(binder.values())
    input_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    rows = []
    interface_cache = {}
    for patch_name, patch in patches.items():
        target_chain = target_chain_override or patch["chain"]
        if target_chain == binder_chain:
            raise ValueError(f"{path}: target and binder chains must differ, got {target_chain!r}")
        if target_chain not in model:
            raise ValueError(f"{path}: target chain {target_chain!r} not found; available chains: {[chain.id for chain in model]}")
        if target_chain not in interface_cache:
            target = polymer_residues(model[target_chain])
            target_coords = coordinates(target.values())
            interface_target = {
                number for number, residue in target.items()
                if minimum_distance(residue, binder_coords) <= contact_cutoff
            }
            interface_binder = {
                number for number, residue in binder.items()
                if minimum_distance(residue, target_coords) <= contact_cutoff
            }
            interface_cache[target_chain] = target, interface_target, interface_binder
        target, interface_target, interface_binder = interface_cache[target_chain]
        defined = list(patch["residues"])
        present = [number for number in defined if number in target]
        missing = [number for number in defined if number not in target]
        distances = {number: minimum_distance(target[number], binder_coords) for number in present}
        contacted = [number for number in present if distances[number] <= contact_cutoff]
        finite_distances = [distance for distance in distances.values() if np.isfinite(distance)]
        rows.append({
            "design": path.stem,
            "input_path": str(path),
            "input_sha256": input_hash,
            "patch": patch_name,
            "patch_source": str(patch.get("source", "")),
            "numbering": numbering,
            "target_chain": target_chain,
            "binder_chain": binder_chain,
            "contact_cutoff_A": f"{contact_cutoff:.6g}",
            "patch_residues": format_numbers(defined),
            "patch_defined": str(len(defined)),
            "patch_present": str(len(present)),
            "patch_contacted": str(len(contacted)),
            "contacted_residues": format_numbers(contacted),
            "missing_residues": format_numbers(missing),
            "patch_fraction": f"{len(contacted) / len(defined):.6f}",
            "patch_min_distance_A": f"{min(finite_distances):.4f}" if finite_distances else "",
            "interface_target_residues": str(len(interface_target)),
            "interface_binder_residues": str(len(interface_binder)),
            "binder_residues": str(len(binder)),
            **terminal_geometry(binder, interface_binder),
        })
    return rows


def write_scores(rows: Iterable[Mapping[str, str]], handle: TextIO) -> None:
    writer = csv.DictWriter(handle, fieldnames=OUTPUT_COLUMNS, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Score geometric target-patch contacts in RFdiffusion or refolded complex PDBs.")
    parser.add_argument("inputs", nargs="+", type=Path, help="PDB files or directories searched recursively")
    parser.add_argument("--definitions", type=Path, default=DEFAULT_DEFINITIONS, help="Patch-definition JSON")
    parser.add_argument("--patches", nargs="+", help="Subset of patch names; default is every definition")
    parser.add_argument("--target-chain", help="Override the target chain from the definitions")
    parser.add_argument("--binder-chain", default="B", help="Binder chain ID; default: B")
    parser.add_argument("--contact-cutoff", type=float, default=4.5, help="Inclusive heavy-atom contact cutoff in Angstrom; default: 4.5")
    parser.add_argument("--fail-on-missing", action="store_true", help="Fail if any defined patch residue is absent")
    parser.add_argument("--output", type=Path, help="Write CSV here instead of stdout")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    if not np.isfinite(args.contact_cutoff) or args.contact_cutoff <= 0:
        raise ValueError("contact cutoff must be a positive finite number")
    numbering, patches = load_patches(args.definitions.expanduser().resolve())
    if args.patches:
        unknown = sorted(set(args.patches) - set(patches))
        if unknown:
            raise ValueError(f"Unknown patches: {unknown}; available: {sorted(patches)}")
        patches = {name: patches[name] for name in args.patches}
    files = discover_pdb_files(args.inputs)
    rows = []
    for path in files:
        scored = score_file(
            path,
            numbering=numbering,
            patches=patches,
            target_chain_override=args.target_chain,
            binder_chain=args.binder_chain,
            contact_cutoff=args.contact_cutoff,
        )
        for row in scored:
            if row["missing_residues"]:
                message = f"{path}: {row['patch']}: missing author-numbered residues {row['missing_residues']}"
                if args.fail_on_missing:
                    raise ValueError(message)
                print(f"WARNING: {message}", file=sys.stderr)
        rows.extend(scored)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("w", encoding="utf-8", newline="") as handle:
            write_scores(rows, handle)
    else:
        write_scores(rows, sys.stdout)
    print(f"Scored {len(files)} PDB files across {len(patches)} patches: {len(rows)} rows", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
