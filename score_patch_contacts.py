"""Independent geometric interface metrics for designed complexes.

The learned-model confidence terms used elsewhere are never read or blended into
this table. dsasa_total_A2 is the total buried area across both partners, equal
to dsasa_binder_side_A2 + dsasa_target_side_A2; it is not a per-side average.
Hydrogen bonds are geometric detections, with explicit-H angles when hydrogens
are present and clearly labelled inferred-H surrogate angles otherwise.
"""

import argparse
import copy
import csv
import hashlib
import json
import sys
from pathlib import Path
from typing import Iterable, Mapping, TextIO

import numpy as np
from Bio.PDB import PDBParser
from Bio.PDB.NeighborSearch import NeighborSearch
from Bio.PDB.SASA import ShrakeRupley
from Bio.SeqUtils import seq1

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
    "dsasa_total_A2",
    "dsasa_binder_side_A2",
    "dsasa_target_side_A2",
    "n_interface_residues_binder",
    "n_interface_residues_target",
    "n_interface_hbonds",
    "frac_hydrophobic_sasa",
    "interface_cutoff_A",
    "cterm_interface_min_CA_distance_A",
    "nterm_interface_min_CA_distance_A",
    "cterm_interface_sequence_distance",
    "cterminal_residue_in_interface",
    "terminal_tag_review",
]
HBOND_OUTPUT_COLUMNS = [
    "design",
    "input_path",
    "input_sha256",
    "target_chain",
    "binder_chain",
    "interface_cutoff_A",
    "donor_chain",
    "donor_residue",
    "donor_resname",
    "donor_atom",
    "acceptor_chain",
    "acceptor_residue",
    "acceptor_resname",
    "acceptor_atom",
    "distance_A",
    "angle_deg",
    "angle_method",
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


def polymer_model(model, chain_ids: set[str]):
    result = copy.deepcopy(model)
    for chain in list(result):
        if chain.id not in chain_ids:
            result.detach_child(chain.id)
    for chain in result:
        for residue in list(chain):
            if residue.id[0] != " " or "CA" not in residue:
                chain.detach_child(residue.id)
    return result


def chain_sasa(model, chain_id: str) -> float:
    return float(sum(residue.sasa for residue in model[chain_id]))


def sasa_metrics(model, target_chain: str, binder_chain: str) -> dict[str, str]:
    complex_model = polymer_model(model, {target_chain, binder_chain})
    target_model = polymer_model(model, {target_chain})
    binder_model = polymer_model(model, {binder_chain})
    shrake_rupley = ShrakeRupley(probe_radius=1.40, n_points=960)
    for structure in (complex_model, target_model, binder_model):
        shrake_rupley.compute(structure, level="R")
    complex_binder = chain_sasa(complex_model, binder_chain)
    complex_target = chain_sasa(complex_model, target_chain)
    binder_alone = chain_sasa(binder_model, binder_chain)
    target_alone = chain_sasa(target_model, target_chain)
    binder_side = binder_alone - complex_binder
    target_side = target_alone - complex_target
    hydrophobic_area = float(sum(
        residue.sasa for residue in binder_model[binder_chain]
        if seq1(residue.resname) in set("AILMFWVY")
    ))
    return {
        "dsasa_total_A2": f"{binder_side + target_side:.6f}",
        "dsasa_binder_side_A2": f"{binder_side:.6f}",
        "dsasa_target_side_A2": f"{target_side:.6f}",
        "frac_hydrophobic_sasa": f"{hydrophobic_area / binder_alone:.6f}" if binder_alone > 0 else "",
    }


def is_donor(atom) -> bool:
    residue_name = atom.get_parent().resname
    if atom.element == "N" and not (residue_name == "PRO" and atom.name == "N"):
        return True
    return atom.element == "O" and atom.name in {"OG", "OG1", "OH"}


def is_acceptor(atom) -> bool:
    if atom.element == "O":
        return True
    return atom.get_parent().resname == "HIS" and atom.name in {"ND1", "NE2"}


def hydrogen_bond_angle(donor, hydrogen, acceptor) -> float:
    hydrogen_coord = hydrogen.coord if hasattr(hydrogen, "coord") else hydrogen
    left = donor.coord - hydrogen_coord
    right = acceptor.coord - hydrogen_coord
    denominator = float(np.linalg.norm(left) * np.linalg.norm(right))
    if denominator == 0:
        return 0.0
    cosine = float(np.clip(np.dot(left, right) / denominator, -1.0, 1.0))
    return float(np.degrees(np.arccos(cosine)))


def best_hydrogen_geometry(donor, acceptor, neighbor_search: NeighborSearch):
    donor_chain = donor.get_parent().get_parent().id
    nearby = neighbor_search.search(donor.coord, 1.75, "A")
    explicit_hydrogens = [
        atom for atom in nearby
        if atom.element == "H"
        and atom.get_parent().get_parent().id == donor_chain
        and np.linalg.norm(atom.coord - donor.coord) <= 1.25
    ]
    if explicit_hydrogens:
        return max(hydrogen_bond_angle(donor, hydrogen, acceptor) for hydrogen in explicit_hydrogens), "explicit_H"
    heavy_neighbors = [
        atom for atom in nearby
        if atom != donor
        and atom.element != "H"
        and atom.get_parent().get_parent().id == donor_chain
    ]
    directions = []
    for atom in heavy_neighbors:
        vector = atom.coord - donor.coord
        length = float(np.linalg.norm(vector))
        if length > 0:
            directions.append(vector / length)
    if not directions:
        return None
    direction = -np.sum(directions, axis=0)
    direction_length = float(np.linalg.norm(direction))
    if direction_length < 1e-8:
        return None
    inferred_hydrogen = donor.coord + direction / direction_length
    return hydrogen_bond_angle(donor, inferred_hydrogen, acceptor), "inferred_H"


def detect_hbonds(
    target: Mapping[int, object],
    binder: Mapping[int, object],
    target_chain: str,
    binder_chain: str,
    interface_cutoff: float,
) -> list[dict[str, str]]:
    atoms = [atom for residue in list(target.values()) + list(binder.values()) for atom in residue]
    neighbor_search = NeighborSearch(atoms)
    donors = [atom for atom in atoms if is_donor(atom)]
    records = []
    for donor in donors:
        donor_chain = donor.get_parent().get_parent().id
        for acceptor in neighbor_search.search(donor.coord, 3.5, "A"):
            acceptor_chain = acceptor.get_parent().get_parent().id
            if acceptor_chain == donor_chain or {donor_chain, acceptor_chain} != {target_chain, binder_chain}:
                continue
            if not is_acceptor(acceptor):
                continue
            distance = float(np.linalg.norm(donor.coord - acceptor.coord))
            if distance >= 3.5:
                continue
            geometry = best_hydrogen_geometry(donor, acceptor, neighbor_search)
            if geometry is None:
                continue
            angle, method = geometry
            if angle <= 120.0:
                continue
            donor_residue = donor.get_parent()
            acceptor_residue = acceptor.get_parent()
            records.append({
                "target_chain": target_chain,
                "binder_chain": binder_chain,
                "interface_cutoff_A": f"{interface_cutoff:.6g}",
                "donor_chain": donor_chain,
                "donor_residue": str(donor_residue.id[1]),
                "donor_resname": donor_residue.resname,
                "donor_atom": donor.name,
                "acceptor_chain": acceptor_chain,
                "acceptor_residue": str(acceptor_residue.id[1]),
                "acceptor_resname": acceptor_residue.resname,
                "acceptor_atom": acceptor.name,
                "distance_A": f"{distance:.4f}",
                "angle_deg": f"{angle:.2f}",
                "angle_method": method,
            })
    records.sort(key=lambda row: (
        row["donor_chain"], int(row["donor_residue"]), row["donor_atom"],
        row["acceptor_chain"], int(row["acceptor_residue"]), row["acceptor_atom"],
    ))
    return records


def physics_metrics(
    model,
    target: Mapping[int, object],
    binder: Mapping[int, object],
    target_chain: str,
    binder_chain: str,
    interface_cutoff: float,
) -> tuple[dict[str, str], list[dict[str, str]]]:
    target_coords = coordinates(target.values())
    binder_coords = coordinates(binder.values())
    interface_target = {
        number for number, residue in target.items()
        if minimum_distance(residue, binder_coords) <= interface_cutoff
    }
    interface_binder = {
        number for number, residue in binder.items()
        if minimum_distance(residue, target_coords) <= interface_cutoff
    }
    records = detect_hbonds(target, binder, target_chain, binder_chain, interface_cutoff)
    metrics = sasa_metrics(model, target_chain, binder_chain)
    metrics.update({
        "n_interface_residues_binder": str(len(interface_binder)),
        "n_interface_residues_target": str(len(interface_target)),
        "n_interface_hbonds": str(len(records)),
        "interface_cutoff_A": f"{interface_cutoff:.6g}",
    })
    return metrics, records


def score_file(
    path: Path,
    *,
    numbering: str,
    patches: Mapping[str, dict],
    target_chain_override: str | None,
    binder_chain: str,
    contact_cutoff: float,
    interface_cutoff: float = 5.0,
    hbond_records: list[dict[str, str]] | None = None,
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
    physics_cache = {}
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
        if target_chain not in physics_cache:
            metrics, pairs = physics_metrics(
                model, target, binder, target_chain, binder_chain, interface_cutoff
            )
            for pair in pairs:
                pair.update({
                    "design": path.stem,
                    "input_path": str(path),
                    "input_sha256": input_hash,
                })
            physics_cache[target_chain] = metrics
            if hbond_records is not None:
                hbond_records.extend(pairs)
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
            **physics_cache[target_chain],
            **terminal_geometry(binder, interface_binder),
        })
    return rows


def write_scores(rows: Iterable[Mapping[str, str]], handle: TextIO) -> None:
    writer = csv.DictWriter(handle, fieldnames=OUTPUT_COLUMNS, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


def write_hbonds(rows: Iterable[Mapping[str, str]], handle: TextIO) -> None:
    writer = csv.DictWriter(handle, fieldnames=HBOND_OUTPUT_COLUMNS, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Score geometric target-patch contacts in RFdiffusion or refolded complex PDBs.")
    parser.add_argument("inputs", nargs="+", type=Path, help="PDB files or directories searched recursively")
    parser.add_argument("--definitions", type=Path, default=DEFAULT_DEFINITIONS, help="Patch-definition JSON")
    parser.add_argument("--patches", nargs="+", help="Subset of patch names; default is every definition")
    parser.add_argument("--target-chain", help="Override the target chain from the definitions")
    parser.add_argument("--binder-chain", default="B", help="Binder chain ID; default: B")
    parser.add_argument("--contact-cutoff", type=float, default=4.5, help="Inclusive heavy-atom patch-contact cutoff in Angstrom; default: 4.5")
    parser.add_argument("--interface-cutoff", type=float, default=5.0, help="Inclusive heavy-atom cutoff for interface-residue metrics in Angstrom; default: 5.0")
    parser.add_argument("--fail-on-missing", action="store_true", help="Fail if any defined patch residue is absent")
    parser.add_argument("--output", type=Path, help="Write CSV here instead of stdout")
    parser.add_argument("--hbond-output", type=Path, help="Long-format H-bond pair CSV; default: <output>_hbonds.csv or hbond_pairs.csv")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    for name, cutoff in (("contact", args.contact_cutoff), ("interface", args.interface_cutoff)):
        if not np.isfinite(cutoff) or cutoff <= 0:
            raise ValueError(f"{name} cutoff must be a positive finite number")
    numbering, patches = load_patches(args.definitions.expanduser().resolve())
    if args.patches:
        unknown = sorted(set(args.patches) - set(patches))
        if unknown:
            raise ValueError(f"Unknown patches: {unknown}; available: {sorted(patches)}")
        patches = {name: patches[name] for name in args.patches}
    files = discover_pdb_files(args.inputs)
    rows = []
    hbond_records = []
    for path in files:
        scored = score_file(
            path,
            numbering=numbering,
            patches=patches,
            target_chain_override=args.target_chain,
            binder_chain=args.binder_chain,
            contact_cutoff=args.contact_cutoff,
            interface_cutoff=args.interface_cutoff,
            hbond_records=hbond_records,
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
    hbond_path = args.hbond_output or (
        args.output.with_name(f"{args.output.stem}_hbonds.csv") if args.output else Path("hbond_pairs.csv")
    )
    if args.output and hbond_path == args.output:
        raise ValueError("H-bond output must differ from the main score output")
    hbond_path.parent.mkdir(parents=True, exist_ok=True)
    with hbond_path.open("w", encoding="utf-8", newline="") as handle:
        write_hbonds(hbond_records, handle)
    print(f"Scored {len(files)} PDB files across {len(patches)} patches: {len(rows)} rows", file=sys.stderr)
    print(f"H-bond audit: {len(hbond_records)} pairs written to {hbond_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
