import warnings
warnings.filterwarnings("ignore")

import copy
import math
from pathlib import Path

import numpy as np
from Bio.PDB import MMCIFParser, PDBIO, PDBParser, Select, Superimposer
from Bio.PDB.MMCIF2Dict import MMCIF2Dict
from Bio.PDB.Model import Model
from Bio.PDB.Structure import Structure
from Bio.PDB.Polypeptide import is_aa
from Bio.PDB.SASA import ShrakeRupley
from Bio.SeqUtils import seq1

ROOT = Path(__file__).resolve().parent
Y_CIF = ROOT / "structures/raw/5ljy.cif"
Z_CIF = ROOT / "structures/raw/5ljz.cif"
TRIMER_PDB = ROOT / "structures/target_5ljz_trimer.pdb"
REPORT = ROOT / "docs/surface_scan.md"
MAXASA = {
    "A": 129.0, "R": 274.0, "N": 195.0, "D": 193.0, "C": 167.0,
    "E": 223.0, "Q": 225.0, "G": 104.0, "H": 224.0, "I": 197.0,
    "L": 201.0, "K": 236.0, "M": 224.0, "F": 240.0, "P": 159.0,
    "S": 155.0, "T": 172.0, "W": 285.0, "Y": 263.0, "V": 174.0,
}
EPITOPE = {78, 82, 83, 84, 85, 86, 93, 94, 95, 96, 97, 98, 100, 101, 102,
           135, 136, 137, 138, 139, 141, 232, 234, 235}
SUGARS = {"NAG", "FUL", "FUC", "BMA", "MAN", "NDG"}
GAP_FLANKS = {
    "1-14 (N-term)": [15],
    "87-89": [86, 90],
    "108-128": [107, 129],
    "205-206": [204, 207],
    "415-457 (C-term)": [414],
}
GAP_RESIDUES = {
    "1-14 (N-term)": set(range(1, 15)),
    "87-89": set(range(87, 90)),
    "108-128": set(range(108, 129)),
    "205-206": set(range(205, 207)),
    "415-457 (C-term)": set(range(415, 458)),
}
FILTERS = [
    ("rsa", "Mean RSA > 40% in both monomer and trimer"),
    ("rmsd", "Local-neighbourhood RMSD < 2.0 A"),
    ("diameter", "Maximum pairwise CA-CA distance < 20 A"),
    ("asn", "Minimum distance to Asn280 > 20 A"),
    ("gap", "Minimum distance to any 5LJY gap > 12 A"),
    ("a5", "A5-overlap fraction <= 0.5"),
]
SHORT_LABELS = {
    "rsa": "RSA", "rmsd": "local RMSD", "diameter": "max pairwise",
    "asn": "Asn280", "gap": "gap", "a5": "A5 overlap",
}


def protein_only(model, chains):
    result = copy.deepcopy(model)
    for chain in list(result):
        if chain.id not in chains:
            result.detach_child(chain.id)
    for chain in result:
        for residue in list(chain):
            if not is_aa(residue, standard=True):
                chain.detach_child(residue.id)
    return result


def operators():
    data = MMCIF2Dict(str(Z_CIF))
    result = []
    for i, oid in enumerate(data["_pdbx_struct_oper_list.id"]):
        rotation = np.array([
            [float(data[f"_pdbx_struct_oper_list.matrix[{row}][{col}]"][i]) for col in (1, 2, 3)]
            for row in (1, 2, 3)
        ])
        translation = np.array([
            float(data[f"_pdbx_struct_oper_list.vector[{row}]"][i]) for row in (1, 2, 3)
        ])
        result.append((oid, rotation, translation))
    if [item[0] for item in result] != ["1", "2", "3"]:
        raise ValueError("Expected exactly 5LJZ operators 1,2,3")
    return result


def build_assembly(raw_model, ops):
    if set(chain.id for chain in raw_model) != {"A", "B"}:
        raise ValueError("Expected deposited 5LJZ chains A and B")
    assembly = Structure("5LJZ_trimer")
    model = Model(0)
    assembly.add(model)
    for index, (_, rotation, translation) in enumerate(ops):
        chain_map = {"A": "ABC"[index], "B": "DEF"[index]}
        for raw_chain in raw_model:
            chain = copy.deepcopy(raw_chain)
            chain.detach_parent()
            chain.id = chain_map[raw_chain.id]
            for atom in chain.get_atoms():
                atom.set_coord(rotation @ atom.coord + translation)
            model.add(chain)
    return assembly


class AcceptAssembly(Select):
    def accept_model(self, model):
        return model.id == 0

    def accept_atom(self, atom):
        if atom.element == "H":
            return 0
        return 0 if atom.is_disordered() and atom.get_altloc() not in (" ", "A") else 1


def verify_trimer(path, assembly):
    written = PDBParser(QUIET=True).get_structure("verify", str(path))[0]
    max_delta = 0.0
    for chain_id in ("A", "B", "C"):
        expected = {
            residue.id[1]: residue["CA"].coord
            for residue in assembly[0][chain_id]
            if is_aa(residue, standard=True) and "CA" in residue
        }
        observed = {
            residue.id[1]: residue["CA"].coord
            for residue in written[chain_id]
            if is_aa(residue, standard=True) and "CA" in residue
        }
        if expected.keys() != observed.keys() or len(observed) != 410:
            raise ValueError(f"Trimer chain {chain_id} does not contain the expected 410 CAs")
        max_delta = max(max_delta, max(
            float(np.linalg.norm(expected[number] - observed[number])) for number in expected
        ))
    if max_delta > 0.002:
        raise ValueError(f"Existing trimer disagrees with deposited operators: {max_delta:.4f} A")
    return max_delta


def ensure_trimer(assembly):
    if TRIMER_PDB.exists():
        delta = verify_trimer(TRIMER_PDB, assembly)
        return False, delta
    io = PDBIO()
    io.set_structure(assembly)
    io.save(str(TRIMER_PDB), select=AcceptAssembly(), preserve_atom_numbering=False)
    return True, verify_trimer(TRIMER_PDB, assembly)


def rsa_values(model):
    return {
        residue.id[1]: 100.0 * residue.sasa / MAXASA[seq1(residue.resname)]
        for chain in model
        for residue in chain
        if chain.id == "A" and is_aa(residue, standard=True)
    }


def ca_residues(chain):
    return {
        residue.id[1]: residue for residue in chain
        if is_aa(residue, standard=True) and "CA" in residue
    }


def heavy_coords(residue):
    return np.array([atom.coord for atom in residue if atom.element != "H"])


def minimum_distance(left, right):
    if left is None or right is None or not len(left) or not len(right):
        return math.nan
    return float(np.linalg.norm(left[:, None, :] - right[None, :, :], axis=2).min())


def stacked(residues):
    coords = [heavy_coords(residue) for residue in residues]
    return np.vstack(coords) if coords else None


def local_fit(center_members, common, post, pre):
    fit_seed = [number for number in center_members if number in common]
    if not fit_seed:
        return math.nan, 0
    centroid = np.mean([post[number]["CA"].coord for number in fit_seed], axis=0)
    neighbourhood = [
        number for number in common
        if np.linalg.norm(post[number]["CA"].coord - centroid) < 12.0
    ]
    if len(neighbourhood) < 4:
        return math.nan, len(neighbourhood)
    superimposer = Superimposer()
    superimposer.set_atoms(
        [post[number]["CA"] for number in neighbourhood],
        [pre[number]["CA"] for number in neighbourhood],
    )
    return float(superimposer.rms), len(neighbourhood)


def score_patches(post, pre, mono_rsa, trimer_rsa, pre_rsa, asn_coords, sugar_coords):
    common = sorted(set(post) & set(pre))
    numbers = sorted(post)
    ca_coords = np.array([post[number]["CA"].coord for number in numbers])
    ca_distances = np.linalg.norm(ca_coords[:, None, :] - ca_coords[None, :, :], axis=2)
    index = {number: i for i, number in enumerate(numbers)}
    surface_centers = [number for number in numbers if mono_rsa[number] >= 30.0]
    gap_coords = {
        name: stacked([pre[flank] for flank in flanks])
        for name, flanks in GAP_FLANKS.items()
    }
    rows = []
    for center in surface_centers:
        members = sorted(
            number for number in numbers
            if ca_distances[index[center], index[number]] <= 10.0
        )
        post_coords = stacked([post[number] for number in members])
        pre_members = [number for number in members if number in pre]
        pre_coords = stacked([pre[number] for number in pre_members])
        pair_distances = ca_distances[np.ix_([index[n] for n in members], [index[n] for n in members])]
        rmsd, fit_count = local_fit(members, common, post, pre)
        gap_distances = {name: minimum_distance(pre_coords, coords) for name, coords in gap_coords.items()}
        finite_gaps = {name: value for name, value in gap_distances.items() if math.isfinite(value)}
        overlapping_gaps = [name for name, residues in GAP_RESIDUES.items() if set(members) & residues]
        nearest_gap = overlapping_gaps[0] if overlapping_gaps else (
            min(finite_gaps, key=finite_gaps.get) if finite_gaps else None
        )
        gap_distance = 0.0 if overlapping_gaps else (
            finite_gaps[nearest_gap] if nearest_gap else math.nan
        )
        row = {
            "center": center,
            "center_aa": seq1(post[center].resname),
            "center_rsa": mono_rsa[center],
            "members": members,
            "n": len(members),
            "mono_rsa": float(np.mean([mono_rsa[number] for number in members])),
            "trimer_rsa": float(np.mean([trimer_rsa[number] for number in members])),
            "pre_rsa": float(np.mean([pre_rsa[number] for number in pre_members])) if pre_members else math.nan,
            "pre_n": len(pre_members),
            "rmsd": rmsd,
            "fit_n": fit_count,
            "max_pairwise": float(pair_distances.max()),
            "asn280": minimum_distance(post_coords, asn_coords),
            "sugar": minimum_distance(post_coords, sugar_coords),
            "gap": gap_distance,
            "nearest_gap": nearest_gap,
            "a5_n": len(set(members) & EPITOPE),
            "a5_fraction": len(set(members) & EPITOPE) / len(members),
        }
        row["pass"] = {
            "rsa": row["mono_rsa"] > 40.0 and row["trimer_rsa"] > 40.0,
            "rmsd": row["rmsd"] < 2.0,
            "diameter": row["max_pairwise"] < 20.0,
            "asn": row["asn280"] > 20.0,
            "gap": row["gap"] > 12.0,
            "a5": row["a5_fraction"] <= 0.5,
        }
        rows.append(row)
    return rows, len(numbers), len(numbers) - len(surface_centers)


def fmt(value, digits=2):
    return "NA" if value is None or not math.isfinite(value) else f"{value:.{digits}f}"


def residue_ranges(numbers):
    ranges = []
    start = previous = numbers[0]
    for number in numbers[1:]:
        if number != previous + 1:
            ranges.append((start, previous))
            start = number
        previous = number
    ranges.append((start, previous))
    return ", ".join(str(start) if start == end else f"{start}-{end}" for start, end in ranges)


def score_table(rows, failures=False):
    headers = [
        "Rank", "Center", "Center RSA %", "n", "Mean RSA mono %", "Mean RSA tri %",
        "Mean RSA 5LJY % (modelled)", "Local RMSD A (fit n)", "Max CA-CA A",
        "Asn280 A", "Sugar A", "Gap A (nearest)", "A5 fraction",
    ]
    if failures:
        headers += ["Passed", "Failed independent criteria"]
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for rank, row in enumerate(rows, 1):
        values = [
            str(rank), f"{row['center']} {row['center_aa']}", fmt(row["center_rsa"]), str(row["n"]),
            fmt(row["mono_rsa"]), fmt(row["trimer_rsa"]),
            f"{fmt(row['pre_rsa'])} ({row['pre_n']}/{row['n']})",
            f"{fmt(row['rmsd'])} ({row['fit_n']})", fmt(row["max_pairwise"]),
            fmt(row["asn280"]), fmt(row["sugar"]),
            f"{fmt(row['gap'])} ({row['nearest_gap'] or 'NA'})",
            f"{row['a5_fraction']:.3f} ({row['a5_n']}/{row['n']})",
        ]
        if failures:
            failed = [SHORT_LABELS[key] for key, _ in FILTERS if not row["pass"][key]]
            values += [f"{sum(row['pass'].values())}/6", ", ".join(failed) or "none"]
        lines.append("| " + " | ".join(values) + " |")
    return lines


def make_report(rows, survivors, funnel, total_centers, central_failed, trimer_written, trimer_delta):
    lines = [
        "# Systematic surface-patch scan",
        "",
        "Generated by `python analyze_surface_scan.py` from deposited `5ljy.cif` and `5ljz.cif`. "
        "Local structural analysis only; no Tamarind jobs were submitted and no payloads were changed.",
        "",
        "Structural-state interpretation follows Tudor @adaptyv's correction: 5LJY is an extended "
        "intermediate with domain III displaced, not genuine pre-fusion; 5LJZ is the W115H post-fusion "
        "trimer. The pH 7.4 Gc-only assay conformation remains open. See `docs/assay_and_structure_guidance.md`.",
        "",
        "Assay clarification: the target His-tag is C-terminal, but the binder is immobilized and soluble "
        "Gc is flowed as the analyte, so no Gc face is sensor-blocked. Avoiding C-terminal Gc epitopes "
        "remains separate Adaptyv guidance; this scan does not apply a new C-terminal filter or change any scores.",
        "",
        "## Result",
        "",
    ]
    if survivors:
        lines.append(f"**{len(survivors)} of {len(rows)} surface-centered patches survived all six filters.**")
    else:
        lines.append(f"**No patches survived all six filters (0/{len(rows)} surface-centered patches).**")
    lines += [
        "",
        "The symmetry-built assembly is `structures/target_5ljz_trimer.pdb`, with protein chains A/B/C "
        "and corresponding deposited glycan chains D/E/F. It contains 410 protein residues per subunit. "
        f"The file was {'written' if trimer_written else 'verified and retained'}; maximum operator-to-PDB "
        f"CA discrepancy is {trimer_delta:.5f} A, consistent with PDB coordinate rounding.",
        "",
        "## Methods",
        "",
        "- Assembly: deposited `_pdbx_struct_oper_list` operators 1, 2, and 3 applied to the asymmetric unit. "
        "RSA uses protein chains only, matching `analyze_stage_d.py`.",
        "- RSA: Shrake-Rupley, 1.40 A probe, 960 points per atom; Tien et al. 2013 theoretical maxASA. "
        "Monomer is 5LJZ chain A alone; trimer RSA is read from chain A after generating all three subunits.",
        f"- Centers: {total_centers} modelled 5LJZ chain A CA residues. {central_failed} were discarded because "
        f"central-residue monomer RSA < 30%; {len(rows)} patches remained. A patch is its center plus every "
        "modelled chain A residue with CA within 10 A (inclusive). Center-specific patches are not deduplicated.",
        "- 5LJY extended-intermediate mean RSA uses chain A residues modelled at the same author number; "
        "the table reports modelled/total patch coverage. 5LJY RSA is a score, not one of the six requested filters.",
        "- Local RMSD follows `analyze_stage_e.py`: take the post-fusion CA centroid of patch residues shared "
        "with 5LJY, select shared residues within 12 A of that centroid, superimpose 5LJY onto 5LJZ with "
        "Bio.PDB.Superimposer, and report the fit RMSD over those neighbourhood CAs.",
        "- Maximum pairwise CA-CA distance uses 5LJZ chain A. Asn280 and modelled-sugar distances are minimum "
        "heavy-atom distances over all patch residues in 5LJZ. Sugars are the deposited NAG1, NAG2, and FUL3 residues.",
        "- Gap distance follows `analyze_gapflanks.py`: minimum heavy-atom distance in 5LJY from modelled patch "
        "residues to the nearest modelled flank of 1-14 (residue 15), 87-89 (86/90), 108-128 (107/129), "
        "205-206 (204/207), or 415-457 (414). A patch containing any residue inside one of these unmodelled "
        "segments is assigned 0 A rather than ignoring that residue. Otherwise the value is a flank-distance "
        "proxy because the gaps themselves have no coordinates.",
        "- A5 fraction is the number of patch residues in the established 24-residue epitope divided by total patch size.",
        "- Filter comparisons are strict where specified: RSA > 40%, RMSD < 2.0 A, pairwise distance < 20 A, "
        "Asn280 distance > 20 A, and gap distance > 12 A. A5-overlap fraction must be <= 0.5.",
        "",
        "## Filter accounting",
        "",
        "Sequential counts apply each filter only to patches surviving the preceding stages. Independent failure "
        "counts apply that criterion to every surface-centered patch and are non-exclusive, so they remain "
        "informative when an earlier stage removes everything.",
        "",
        "| Stage | Sequential input | Failed at stage | Sequential survivors | Independent failures |",
        "|---|---:|---:|---:|---:|",
    ]
    for label, evaluated, failed, survived, independent_failed in funnel:
        lines.append(f"| {label} | {evaluated} | {failed} | {survived} | {independent_failed} |")
    lines += ["", "## Ranked survivors", ""]
    if survivors:
        lines += [
            "Ranking is by increasing local RMSD, then decreasing the lower of monomer/trimer mean RSA, "
            "then increasing center author number.",
            "",
        ]
        lines += score_table(survivors)
        lines += [
            "",
            "### Survivor patch membership",
            "",
            "Residues are author-numbered 5LJZ chain A residues; ranges are inclusive.",
            "",
            "| Rank | Center | Patch residues |",
            "|---:|---:|---|",
        ]
        for rank, row in enumerate(survivors, 1):
            lines.append(f"| {rank} | {row['center']} {row['center_aa']} | {residue_ranges(row['members'])} |")
    else:
        lines.append("None.")
        finalists = [
            row for row in rows
            if all(row["pass"][key] for key, _ in FILTERS[:-1])
        ]
        if finalists:
            lines += [
                "",
                "## Final-stage blocker",
                "",
                "The following patch passed every filter except the A5-overlap fraction limit. It is not a survivor.",
                "",
            ]
            lines += score_table(finalists, failures=True)
        lines += [
            "",
            "## Diagnostic near-misses",
            "",
            "These are not survivors. The ten patches with the most independently passed criteria are shown "
            "to make the cause of the empty result inspectable; ties use local RMSD, exposure, and center number.",
            "",
        ]
        near = sorted(rows, key=lambda row: (
            -sum(row["pass"].values()),
            row["rmsd"] if math.isfinite(row["rmsd"]) else math.inf,
            -min(row["mono_rsa"], row["trimer_rsa"]),
            row["center"],
        ))[:10]
        lines += score_table(near, failures=True)
    lines += [
        "",
        "## Interpretation limits",
        "",
        "Passing these geometric filters does not establish antigenicity, neutralisation, expression, or binding. "
        "The deposited glycan is only a resolved stub, and distance to a modelled gap flank is not distance to "
        "the unobserved loop atoms. Target preparation and epitope selection remain scientific decisions for the team.",
        "",
    ]
    return "\n".join(lines)


def main():
    parser = MMCIFParser(QUIET=True)
    pre_model = parser.get_structure("5LJY", str(Y_CIF))[0]
    post_model = parser.get_structure("5LJZ", str(Z_CIF))[0]
    ops = operators()
    assembly = build_assembly(post_model, ops)
    trimer_written, trimer_delta = ensure_trimer(assembly)

    pre_a = protein_only(pre_model, {"A"})
    post_a = protein_only(post_model, {"A"})
    trimer = protein_only(assembly[0], {"A", "B", "C"})
    shrake_rupley = ShrakeRupley(probe_radius=1.40, n_points=960)
    shrake_rupley.compute(pre_a, level="R")
    shrake_rupley.compute(post_a, level="R")
    shrake_rupley.compute(trimer, level="R")
    pre_rsa = rsa_values(pre_a)
    mono_rsa = rsa_values(post_a)
    trimer_rsa = rsa_values(trimer)

    post = ca_residues(post_a["A"])
    pre = ca_residues(pre_a["A"])
    asn_coords = heavy_coords(post[280])
    sugar_coords = stacked([
        residue for chain in post_model for residue in chain if residue.resname in SUGARS
    ])
    rows, total_centers, central_failed = score_patches(
        post, pre, mono_rsa, trimer_rsa, pre_rsa, asn_coords, sugar_coords
    )

    remaining = list(rows)
    funnel = []
    for key, label in FILTERS:
        passed = [row for row in remaining if row["pass"][key]]
        funnel.append((
            label, len(remaining), len(remaining) - len(passed), len(passed),
            sum(not row["pass"][key] for row in rows),
        ))
        remaining = passed
    survivors = sorted(remaining, key=lambda row: (
        row["rmsd"], -min(row["mono_rsa"], row["trimer_rsa"]), row["center"]
    ))
    REPORT.write_text(
        make_report(rows, survivors, funnel, total_centers, central_failed, trimer_written, trimer_delta),
        encoding="utf-8",
    )
    print(f"Trimer: {TRIMER_PDB.relative_to(ROOT)} ({'written' if trimer_written else 'verified'}; max CA delta {trimer_delta:.5f} A)")
    print(f"Surface-centered patches: {len(rows)}; central RSA < 30% discarded: {central_failed}")
    for label, evaluated, failed, survived, independent_failed in funnel:
        print(f"{label}: sequential {evaluated} -> {survived} (failed {failed}); independent failures {independent_failed}")
    print(f"Survivors: {len(survivors)}")
    print(f"Report: {REPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
