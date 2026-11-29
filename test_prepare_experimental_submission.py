import csv
import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from prepare_experimental_submission import main


MAPPING_DISCLAIMER = (
    "Ranking is based strictly on the mapped metric. The scientific validity of this "
    "mapping must be approved by authorized team members."
)
AA1_TO_3 = {
    "A": "ALA",
    "C": "CYS",
    "D": "ASP",
    "E": "GLU",
    "F": "PHE",
    "G": "GLY",
}


def atom_line(serial, residue_number, residue_name):
    return (
        f"ATOM  {serial:5d}  CA  {residue_name:3s} B{residue_number:4d}    "
        f"{0.0:8.3f}{0.0:8.3f}{0.0:8.3f}  1.00 20.00           C\n"
    )


def write_chain_b_pdb(path, sequence):
    path.write_text(
        "".join(
            atom_line(index, index, AA1_TO_3[amino_acid])
            for index, amino_acid in enumerate(sequence, start=1)
        )
        + "END\n",
        encoding="utf-8",
    )


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ExperimentalSubmissionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.pdb_dir = self.root / "pdbs"
        self.pdb_dir.mkdir()
        self.output_dir = self.root / "output"
        self.output_dir.mkdir()
        self.metrics_csv = self.root / "rfdiffusion_a5_metrics.csv"
        self.final_csv = self.output_dir / "submission_top50.csv"
        self.final_audit = self.output_dir / "submission_audit.json"
        self.dry_run_csv = self.output_dir / "dry_run_preview.csv"
        self.dry_run_report = self.output_dir / "dry_run_report.json"
        self.final_csv.write_text("pre-existing final CSV\n", encoding="utf-8")
        self.final_audit.write_text('{"pre-existing": true}\n', encoding="utf-8")
        self.write_metrics(ipSAE_header="ipSAE")

    def tearDown(self):
        self.temp.cleanup()

    def write_metrics(self, ipSAE_header):
        sequences = {"design_low": "ACDEFG", "design_high": "FGDEAC"}
        for design, sequence in sequences.items():
            write_chain_b_pdb(self.pdb_dir / f"{design}.pdb", sequence)
        headers = [
            "Design",
            "Sequence",
            "PDB_File",
            "Average_pLDDT",
            "Average_i_pAE",
            ipSAE_header,
            "ipTM",
            "Average_ShapeComplementarity",
            "Average_dG",
            "scRMSD",
            "instability_index",
            "GRAVY",
        ]
        with self.metrics_csv.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=headers)
            writer.writeheader()
            for design, score in (("design_low", 0.68), ("design_high", 0.74)):
                writer.writerow(
                    {
                        "Design": design,
                        "Sequence": sequences[design],
                        "PDB_File": f"{design}.pdb",
                        "Average_pLDDT": 0.91,
                        "Average_i_pAE": 8.5,
                        ipSAE_header: score,
                        "ipTM": 0.65,
                        "Average_ShapeComplementarity": 0.55,
                        "Average_dG": -12.0,
                        "scRMSD": 1.5,
                        "instability_index": 30,
                        "GRAVY": 0.1,
                    }
                )

    def run_cli(self, *extra_args):
        argv = [
            str(self.pdb_dir),
            str(self.metrics_csv),
            "--output-dir",
            str(self.output_dir),
            *extra_args,
        ]
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            result = main(argv)
        return result, stdout.getvalue(), stderr.getvalue()

    def assert_final_outputs_unchanged(self):
        self.assertEqual(
            self.final_csv.read_text(encoding="utf-8"), "pre-existing final CSV\n"
        )
        self.assertEqual(
            self.final_audit.read_text(encoding="utf-8"), '{"pre-existing": true}\n'
        )

    def test_dry_run_accepts_reviewed_mapping_and_standard_columns(self):
        result, _, stderr = self.run_cli(
            "--dry-run", "--column", "ipSAE_min=ipSAE"
        )
        self.assertEqual(result, 0, stderr)
        self.assert_final_outputs_unchanged()
        self.assertTrue(self.dry_run_csv.is_file())
        self.assertTrue(self.dry_run_report.is_file())

        with self.dry_run_csv.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual([row["name"] for row in rows], ["design_high", "design_low"])
        self.assertEqual([row["rank"] for row in rows], ["1", "2"])
        self.assertEqual(rows[0]["ipSAE_min"], "0.74")
        self.assertEqual(rows[0]["ipSAE_source_column"], "ipSAE")

        report = json.loads(self.dry_run_report.read_text(encoding="utf-8"))
        self.assertEqual(report["status"], "dry_run")
        self.assertIsNone(report["outputs"]["submission_csv"])
        self.assertEqual(report["disclaimer"], MAPPING_DISCLAIMER)
        resolution = report["column_mapping"]["metric_resolution"]
        self.assertEqual(resolution["ipSAE_min"]["method"], "explicit_operator_override")
        self.assertEqual(resolution["ipSAE_min"]["column"], "ipSAE")
        self.assertEqual(
            resolution["PAE_interaction"]["method"], "recognized_standard_alias"
        )
        self.assertEqual(resolution["PAE_interaction"]["column"], "Average_i_pAE")
        self.assertEqual(report["column_mapping"]["metrics"]["ipTM"], "ipTM")

        hashes = report["input_file_hashes"]
        self.assertEqual(hashes["algorithm"], "SHA-256")
        self.assertEqual(hashes["metrics_csv"]["sha256"], sha256(self.metrics_csv))
        pdb_hashes = {Path(item["path"]).name: item["sha256"] for item in hashes["pdb_files"]}
        self.assertEqual(
            pdb_hashes,
            {
                "design_high.pdb": sha256(self.pdb_dir / "design_high.pdb"),
                "design_low.pdb": sha256(self.pdb_dir / "design_low.pdb"),
            },
        )

    def test_missing_exact_ipSAE_min_lists_schema_and_writes_nothing(self):
        result, _, stderr = self.run_cli("--dry-run")
        self.assertEqual(result, 2)
        self.assertIn("Available columns", stderr)
        self.assertIn("Average_i_pAE", stderr)
        self.assertIn("ipSAE", stderr)
        self.assertIn("--column ipSAE_min=AVAILABLE_COLUMN", stderr)
        self.assertIn("--column ipSAE_min=design_to_target_ipsae", stderr)
        self.assertFalse(self.dry_run_csv.exists())
        self.assertFalse(self.dry_run_report.exists())
        self.assert_final_outputs_unchanged()

    def test_exact_ipSAE_min_column_needs_no_override(self):
        self.write_metrics(ipSAE_header="ipSAE_min")
        result, _, stderr = self.run_cli("--dry-run")
        self.assertEqual(result, 0, stderr)
        report = json.loads(self.dry_run_report.read_text(encoding="utf-8"))
        resolution = report["column_mapping"]["metric_resolution"]["ipSAE_min"]
        self.assertEqual(resolution["method"], "exact_canonical_column")
        self.assertEqual(resolution["column"], "ipSAE_min")
        self.assert_final_outputs_unchanged()

    def test_final_run_writes_ranked_csv_and_audited_mapping(self):
        result, _, stderr = self.run_cli("--column", "ipSAE_min=ipSAE")
        self.assertEqual(result, 0, stderr)
        with self.final_csv.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            self.assertEqual(reader.fieldnames, ["name", "sequence"])
            rows = list(reader)
        self.assertEqual([row["name"] for row in rows], ["design_high", "design_low"])
        audit = json.loads(self.final_audit.read_text(encoding="utf-8"))
        self.assertEqual(audit["status"], "ok")
        self.assertEqual(audit["disclaimer"], MAPPING_DISCLAIMER)
        self.assertEqual(audit["outputs"]["submission_csv"], "submission_top50.csv")
        self.assertFalse(self.dry_run_csv.exists())
        self.assertFalse(self.dry_run_report.exists())


if __name__ == "__main__":
    unittest.main()
