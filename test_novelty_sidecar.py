import csv
import io
import json
import unittest
from pathlib import Path

from novelty_sidecar import OUTPUT_COLUMNS, normalise_record, normalise_records, write_novelty_csv


def sequence_evidence():
    return {
        "max_global_identity": 12.5,
        "max_local_identity": 25.0,
        "query_coverage": 50.0,
        "aligned_length": 4,
        "database_name": "test-known-binders",
        "database_version": "fixture-v1",
        "search_date": "2026-11-28",
    }


def foldseek_evidence():
    return {
        "foldseek_best_tm_score": 0.25,
        "foldseek_coverage": 75.0,
        "foldseek_evalue": 0.01,
        "foldseek_best_hit_id": "fixture-hit",
        "foldseek_pdb_database_name": "fixture-pdb",
        "foldseek_pdb_database_version": "fixture-v1",
        "foldseek_search_date": "2026-11-28",
    }


class NoveltySidecarTests(unittest.TestCase):
    def test_schema_only_output_has_header_and_no_values(self):
        handle = io.StringIO()
        write_novelty_csv([], handle)
        rows = list(csv.reader(io.StringIO(handle.getvalue())))
        self.assertEqual(rows, [OUTPUT_COLUMNS])

    def test_short_peptide_defaults_to_unresolved(self):
        row = normalise_record({"design_id": "fixture-1", "source_method": "RFdiffusion", "sequence": "ACD"})
        self.assertEqual(row["short_peptide_flag"], "true")
        self.assertEqual(row["known_binder_max_global_identity"], "UNRESOLVED")
        self.assertEqual(row["natural_max_local_identity"], "UNRESOLVED")
        self.assertEqual(row["foldseek_best_tm_score"], "UNRESOLVED")
        self.assertIn("not been run", row["notes"])

    def test_unstructured_foldseek_is_na_with_reason(self):
        row = normalise_record({
            "design_id": "fixture-2",
            "source_method": "PepMimic/interface-derived",
            "sequence": "ACDE",
            "unstructured_na_flag": True,
            "notes": "Disordered peptide fixture",
        })
        self.assertEqual(row["foldseek_best_tm_score"], "NA")
        self.assertEqual(row["foldseek_pdb_database_version"], "NA")
        self.assertEqual(row["known_binder_max_global_identity"], "UNRESOLVED")
        self.assertIn("Disordered", row["notes"])

    def test_partial_sequence_evidence_fails(self):
        with self.assertRaises(ValueError):
            normalise_record({
                "design_id": "fixture-3",
                "source_method": "BindCraft",
                "sequence": "ACDE",
                "known_binder": {"max_global_identity": 99.0},
            })

    def test_sequence_evidence_requires_and_preserves_provenance(self):
        row = normalise_record({
            "design_id": "fixture-4",
            "source_method": "BindCraft",
            "sequence": "ACDE",
            "known_binder": sequence_evidence(),
            "unstructured_na_flag": True,
            "notes": "Synthetic validation only",
        })
        self.assertEqual(row["known_binder_max_global_identity"], "12.5")
        self.assertEqual(row["known_binder_query_coverage"], "50")
        self.assertEqual(row["known_binder_aligned_length"], "4")
        self.assertEqual(row["known_binder_evalue"], "NA")
        self.assertEqual(row["known_binder_database_version"], "fixture-v1")
        self.assertEqual(row["natural_max_global_identity"], "UNRESOLVED")

    def test_foldseek_evidence_cannot_contradict_unstructured_flag(self):
        with self.assertRaises(ValueError):
            normalise_record({
                "design_id": "fixture-5",
                "source_method": "RFdiffusion",
                "sequence": "ACDE",
                "unstructured_na_flag": True,
                "foldseek": foldseek_evidence(),
            })

    def test_duplicate_ids_and_nonstandard_sequences_fail(self):
        record = {"design_id": "duplicate", "source_method": "BindCraft", "sequence": "ACDE"}
        with self.assertRaises(ValueError):
            normalise_records([record, record])
        with self.assertRaises(ValueError):
            normalise_record({"design_id": "bad", "source_method": "BindCraft", "sequence": "ACX"})

    def test_json_schema_is_parseable(self):
        schema = json.loads(Path("novelty_sidecar.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(schema["type"], "array")
        self.assertIn("sequenceEvidence", schema["$defs"])


if __name__ == "__main__":
    unittest.main()
