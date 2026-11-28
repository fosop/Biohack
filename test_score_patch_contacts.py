import csv
import io
import tempfile
import unittest
from pathlib import Path

from score_patch_contacts import (
    OUTPUT_COLUMNS,
    discover_pdb_files,
    load_patches,
    score_file,
    write_hbonds,
    write_scores,
)


def atom_line(serial, chain, residue_number, x, residue_name="ALA"):
    return (
        f"ATOM  {serial:5d}  CA  {residue_name:3s} {chain}{residue_number:4d}    "
        f"{x:8.3f}{0.0:8.3f}{0.0:8.3f}  1.00 20.00           C\n"
    )


def named_atom_line(serial, chain, residue_number, atom_name, element, x, residue_name="ALA"):
    return (
        f"ATOM  {serial:5d} {atom_name:^4s} {residue_name:3s} {chain}{residue_number:4d}    "
        f"{x:8.3f}{0.0:8.3f}{0.0:8.3f}  1.00 20.00          {element:>2s}\n"
    )


class PatchContactTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.pdb = self.root / "design.pdb"
        lines = ["MODEL        1\n"]
        serial = 1
        for number, x in ((271, 0.0), (272, 10.0), (274, 20.0), (275, 30.0)):
            lines.append(atom_line(serial, "A", number, x))
            serial += 1
        for number, x in ((1, 4.0), (2, 14.6)):
            lines.append(atom_line(serial, "B", number, x, "UNK"))
            serial += 1
        lines += ["ENDMDL\n", "END\n"]
        self.pdb.write_text("".join(lines), encoding="utf-8")
        self.patches = {
            "TEST": {"chain": "A", "residues": [271, 272, 274, 275], "source": "fixture"},
            "MISSING": {"chain": "A", "residues": [271, 999], "source": "fixture"},
        }

    def tearDown(self):
        self.temp.cleanup()

    def score(self, cutoff=4.5, patches=None):
        return score_file(
            self.pdb,
            numbering="author",
            patches=patches or self.patches,
            target_chain_override=None,
            binder_chain="B",
            contact_cutoff=cutoff,
        )

    def write_hbond_pdb(self, acceptor_x):
        path = self.root / f"hbond_{acceptor_x}.pdb"
        binder_ca_x = acceptor_x + 1.4 if acceptor_x > 0 else acceptor_x - 1.4
        lines = [
            "MODEL        1\n",
            named_atom_line(1, "A", 271, "CA", "C", -1.4),
            named_atom_line(2, "A", 271, "N", "N", 0.0),
            named_atom_line(3, "B", 1, "O", "O", acceptor_x, "UNK"),
            named_atom_line(4, "B", 1, "CA", "C", binder_ca_x, "UNK"),
            "ENDMDL\n",
            "END\n",
        ]
        path.write_text("".join(lines), encoding="utf-8")
        return path

    def test_contact_fraction_and_interface_at_default_cutoff(self):
        row = self.score()[0]
        self.assertEqual(row["patch_present"], "4")
        self.assertEqual(row["patch_contacted"], "1")
        self.assertEqual(row["contacted_residues"], "271")
        self.assertEqual(row["patch_fraction"], "0.250000")
        self.assertEqual(row["patch_min_distance_A"], "4.0000")
        self.assertEqual(row["interface_target_residues"], "1")
        self.assertEqual(row["interface_binder_residues"], "1")
        self.assertEqual(row["binder_residues"], "2")
        self.assertEqual(row["cterm_interface_min_CA_distance_A"], "10.6000")
        self.assertEqual(row["nterm_interface_min_CA_distance_A"], "0.0000")
        self.assertEqual(row["cterm_interface_sequence_distance"], "1")
        self.assertEqual(row["cterminal_residue_in_interface"], "FALSE")
        self.assertEqual(row["terminal_tag_review"], "MEASURE_ONLY")
        self.assertEqual(len(row["input_sha256"]), 64)

    def test_cutoff_change_is_explicit(self):
        row = self.score(cutoff=5.0)[0]
        self.assertEqual(row["contacted_residues"], "271;272")
        self.assertEqual(row["patch_fraction"], "0.500000")
        self.assertEqual(row["contact_cutoff_A"], "5")
        self.assertEqual(row["interface_target_residues"], "2")
        self.assertEqual(row["interface_binder_residues"], "2")
        self.assertEqual(row["cterm_interface_min_CA_distance_A"], "0.0000")
        self.assertEqual(row["nterm_interface_min_CA_distance_A"], "0.0000")
        self.assertEqual(row["cterm_interface_sequence_distance"], "0")
        self.assertEqual(row["cterminal_residue_in_interface"], "TRUE")
        self.assertEqual(row["terminal_tag_review"], "DIRECT_C_TERMINAL_CONTACT")

    def test_no_interface_has_empty_distances_and_objective_flag(self):
        row = self.score(cutoff=0.1)[0]
        self.assertEqual(row["interface_binder_residues"], "0")
        self.assertEqual(row["cterm_interface_min_CA_distance_A"], "")
        self.assertEqual(row["nterm_interface_min_CA_distance_A"], "")
        self.assertEqual(row["cterm_interface_sequence_distance"], "")
        self.assertEqual(row["cterminal_residue_in_interface"], "FALSE")
        self.assertEqual(row["terminal_tag_review"], "NO_INTERFACE_MEASURED")

    def test_exact_cutoff_is_inclusive(self):
        self.pdb.write_text(self.pdb.read_text(encoding="utf-8").replace("  14.600", "  14.500"), encoding="utf-8")
        row = self.score()[0]
        self.assertEqual(row["contacted_residues"], "271;272")
        self.assertEqual(row["patch_fraction"], "0.500000")

    def test_missing_residue_stays_in_denominator(self):
        row = self.score()[1]
        self.assertEqual(row["missing_residues"], "999")
        self.assertEqual(row["patch_present"], "1")
        self.assertEqual(row["patch_contacted"], "1")
        self.assertEqual(row["patch_fraction"], "0.500000")

    def test_missing_binder_chain_fails(self):
        with self.assertRaisesRegex(ValueError, "binder chain 'X' not found"):
            score_file(
                self.pdb,
                numbering="author",
                patches=self.patches,
                target_chain_override=None,
                binder_chain="X",
                contact_cutoff=4.5,
            )

    def test_same_target_and_binder_chain_fails(self):
        with self.assertRaisesRegex(ValueError, "target and binder chains must differ"):
            score_file(
                self.pdb,
                numbering="author",
                patches=self.patches,
                target_chain_override="B",
                binder_chain="B",
                contact_cutoff=4.5,
            )

    def test_discovery_is_recursive_and_pdb_only(self):
        nested = self.root / "nested"
        nested.mkdir()
        child = nested / "child.PDB"
        child.write_text(self.pdb.read_text(encoding="utf-8"), encoding="utf-8")
        (nested / "notes.txt").write_text("not a structure", encoding="utf-8")
        self.assertEqual(discover_pdb_files([self.root]), sorted([self.pdb, child], key=lambda path: str(path)))

    def test_csv_schema(self):
        handle = io.StringIO()
        rows = self.score()
        write_scores(rows, handle)
        parsed = list(csv.DictReader(io.StringIO(handle.getvalue())))
        self.assertEqual(list(parsed[0]), OUTPUT_COLUMNS)
        self.assertEqual(len(parsed), 2)

    def test_physics_metrics_use_independent_five_angstrom_interface(self):
        records = []
        row = score_file(
            self.pdb,
            numbering="author",
            patches=self.patches,
            target_chain_override=None,
            binder_chain="B",
            contact_cutoff=4.5,
            interface_cutoff=5.0,
            hbond_records=records,
        )[0]
        self.assertEqual(row["n_interface_residues_binder"], "2")
        self.assertEqual(row["n_interface_residues_target"], "2")
        self.assertEqual(row["interface_cutoff_A"], "5")
        self.assertEqual(row["interface_binder_residues"], "1")
        self.assertEqual(row["interface_target_residues"], "1")
        self.assertEqual(row["n_interface_hbonds"], "0")
        self.assertEqual(row["frac_hydrophobic_sasa"], "0.000000")
        total = float(row["dsasa_total_A2"])
        buried = float(row["dsasa_binder_side_A2"]) + float(row["dsasa_target_side_A2"])
        self.assertAlmostEqual(total, buried, places=4)
        self.assertGreater(total, 0.0)
        self.assertEqual(records, [])

    def test_inferred_hydrogen_bond_and_long_format_audit(self):
        records = []
        row = score_file(
            self.write_hbond_pdb(3.2),
            numbering="author",
            patches={"TEST": {"chain": "A", "residues": [271], "source": "fixture"}},
            target_chain_override=None,
            binder_chain="B",
            contact_cutoff=4.5,
            interface_cutoff=5.0,
            hbond_records=records,
        )[0]
        self.assertEqual(row["n_interface_hbonds"], "1")
        self.assertEqual(len(records), 1)
        pair = records[0]
        self.assertEqual(pair["donor_chain"], "A")
        self.assertEqual(pair["donor_residue"], "271")
        self.assertEqual(pair["donor_atom"], "N")
        self.assertEqual(pair["acceptor_chain"], "B")
        self.assertEqual(pair["acceptor_residue"], "1")
        self.assertEqual(pair["acceptor_atom"], "O")
        self.assertEqual(pair["distance_A"], "3.2000")
        self.assertEqual(pair["angle_deg"], "180.00")
        self.assertEqual(pair["angle_method"], "inferred_H")
        handle = io.StringIO()
        write_hbonds(records, handle)
        parsed = list(csv.DictReader(io.StringIO(handle.getvalue())))
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0]["design"], "hbond_3.2")
        self.assertEqual(parsed[0]["angle_method"], "inferred_H")

    def test_hydrophobic_sasa_fraction_can_be_one(self):
        self.pdb.write_text(self.pdb.read_text(encoding="utf-8").replace("UNK", "ALA"), encoding="utf-8")
        row = self.score()[0]
        self.assertEqual(row["frac_hydrophobic_sasa"], "1.000000")

    def test_inferred_hydrogen_bond_rejects_bad_angle(self):
        records = []
        row = score_file(
            self.write_hbond_pdb(-3.2),
            numbering="author",
            patches={"TEST": {"chain": "A", "residues": [271], "source": "fixture"}},
            target_chain_override=None,
            binder_chain="B",
            contact_cutoff=4.5,
            interface_cutoff=5.0,
            hbond_records=records,
        )[0]
        self.assertEqual(row["n_interface_hbonds"], "0")
        self.assertEqual(records, [])

    def test_repository_patch_definitions(self):
        numbering, patches = load_patches(Path("structures/patch_definitions.json"))
        self.assertEqual(numbering, "author")
        self.assertEqual(patches["SITE-1"]["residues"], [271, 272, 274, 275])
        self.assertEqual(patches["SITE-3"]["residues"], [339, 387, 391])
        self.assertEqual(patches["SCAN-K233"]["residues"], [102, 229, 230, 231, 232, 233, 234, 235])
        self.assertEqual(len(patches["A5-EPITOPE"]["residues"]), 24)


if __name__ == "__main__":
    unittest.main()
