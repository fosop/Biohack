"""Parse BindCraft result CSVs into a sorted design table.

Every surviving metric is AlphaFold2-derived and therefore measures model confidence, not binding.
In particular, pLDDT, pTM, ipTM, i_pAE, Hotspot_RMSD, Binder_pLDDT, and Binder_RMSD are not
experimental affinity, specificity, or epitope-engagement measurements.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path
from typing import Any, Iterable, Mapping, TextIO

METRIC_ALIASES: dict[str, tuple[str, ...]] = {
    "pLDDT": ("pLDDT", "Average_pLDDT"),
    "pTM": ("pTM", "Average_pTM"),
    "ipTM": ("ipTM", "i_pTM", "Average_i_pTM"),
    "i_pAE": ("i_pAE", "Average_i_pAE"),
    "Hotspot_RMSD": ("Hotspot_RMSD", "Average_Hotspot_RMSD"),
    "Binder_pLDDT": ("Binder_pLDDT", "Average_Binder_pLDDT"),
    "Binder_RMSD": ("Binder_RMSD", "Average_Binder_RMSD"),
}
OUTPUT_COLUMNS = [
    "Design",
    "site",
    "pLDDT",
    "pTM",
    "ipTM",
    "i_pAE",
    "Hotspot_RMSD",
    "Binder_pLDDT",
    "Binder_RMSD",
    "length",
    "contains_cysteine",
    "sequence",
]
SITE_RESIDUES = {
    "SITE-1": {"271", "272", "274", "275"},
    "SITE-3": {"339", "387", "391"},
}


def _first_value(row: Mapping[str, Any], names: Iterable[str]) -> Any:
    for name in names:
        value = row.get(name)
        if value not in (None, ""):
            return value
    return ""


def _number(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return None


def _number_text(value: Any) -> str:
    number = _number(value)
    if number is None:
        return "" if value in (None, "") else str(value)
    return f"{number:.6g}"


def _residue_numbers(text: Any) -> set[str]:
    return set(re.findall(r"\d+", str(text or "")))


def infer_site_from_hotspot(hotspot_text: Any) -> str | None:
    numbers = _residue_numbers(hotspot_text)
    matches = [site for site, residues in SITE_RESIDUES.items() if residues <= numbers]
    if len(matches) == 1:
        return matches[0]
    return None


def infer_site_from_path(path: Path) -> str | None:
    normalized = str(path).replace("\\", "/").upper()
    compact = re.sub(r"[^A-Z0-9]+", "", normalized)
    if "SITE1" in compact:
        return "SITE-1"
    if "SITE3" in compact:
        return "SITE-3"
    return None


def find_design_csvs(results_dir: Path) -> list[Path]:
    if not results_dir.exists():
        raise FileNotFoundError(f"results directory does not exist: {results_dir}")
    if not results_dir.is_dir():
        raise NotADirectoryError(f"not a results directory: {results_dir}")
    preferred = sorted(path for path in results_dir.rglob("final_design_stats.csv") if path.is_file())
    if preferred:
        return preferred
    fallback = sorted(path for path in results_dir.rglob("*.csv") if path.is_file() and path.name != "provenance.csv")
    if fallback:
        return fallback
    raise FileNotFoundError(f"no design CSV found under {results_dir}")


def _row_site(row: Mapping[str, Any], csv_path: Path, results_dir: Path, explicit_site: str | None) -> str:
    if explicit_site:
        return explicit_site
    for key in ("Target_Hotspot", "Hotspot", "hotspotResidues", "InterfaceResidues"):
        site = infer_site_from_hotspot(row.get(key))
        if site:
            return site
    return infer_site_from_path(csv_path) or infer_site_from_path(results_dir) or "unknown"


def parse_design_rows(csv_paths: Iterable[Path], *, results_dir: Path, site: str | None = None) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for csv_path in csv_paths:
        with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None:
                raise ValueError(f"CSV has no header: {csv_path}")
            for row_number, row in enumerate(reader, start=2):
                sequence = str(row.get("Sequence") or row.get("sequence") or "").strip()
                length_value = row.get("Length") or row.get("length") or (len(sequence) if sequence else "")
                output = {
                    "Design": str(row.get("Design") or row.get("design") or f"{csv_path.stem}:{row_number}"),
                    "site": _row_site(row, csv_path, results_dir, site),
                    "length": _number_text(length_value),
                    "contains_cysteine": "TRUE" if "C" in sequence.upper() else "FALSE",
                    "sequence": sequence,
                }
                for output_name, aliases in METRIC_ALIASES.items():
                    output[output_name] = _number_text(_first_value(row, aliases))
                rows.append(output)
    rows.sort(key=lambda row: (_number(row["i_pAE"]) is None, _number(row["i_pAE"]) or 0.0, row["Design"]))
    return rows


def write_table(rows: Iterable[Mapping[str, str]], handle: TextIO) -> None:
    writer = csv.DictWriter(handle, fieldnames=OUTPUT_COLUMNS, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)


def parse_results_directory(results_dir: Path, *, site: str | None = None) -> list[dict[str, str]]:
    csv_paths = find_design_csvs(results_dir)
    return parse_design_rows(csv_paths, results_dir=results_dir, site=site)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Emit a cysteine- and site-annotated BindCraft design table as CSV.")
    parser.add_argument("results_dir", type=Path, help="Directory containing a BindCraft results archive extraction")
    parser.add_argument("--site", choices=("SITE-1", "SITE-3"), help="Override site inference for every row")
    parser.add_argument("--output", type=Path, help="Write CSV to this path instead of stdout")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    rows = parse_results_directory(args.results_dir, site=args.site)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("w", encoding="utf-8", newline="") as handle:
            write_table(rows, handle)
    else:
        write_table(rows, sys.stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
