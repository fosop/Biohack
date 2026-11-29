#!/usr/bin/env python3
"""Audit competitor CSV metrics against source-pinned Adaptyv protein-qc thresholds."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import sys
import time
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_INPUT = SCRIPT_DIR.parent / "results" / "competitor_benchmark_freya_dario.csv"
DEFAULT_OUTPUT = SCRIPT_DIR / "audit_results.json"
ADAPTYV_COMMIT = "59dd63374314baa2fb1f9864f190775bd7466647"
ADAPTYV_ROOT = (
    "https://raw.githubusercontent.com/adaptyvbio/protein-design-skills/"
    f"{ADAPTYV_COMMIT}/skills/protein-qc"
)
MISSING_TOKENS = {"", "na", "n/a", "nan", "none", "null", "missing", "."}


@dataclass(frozen=True)
class Rule:
    operator: str
    threshold: float
    unit: str = ""

    def passes(self, value: float) -> bool:
        if self.operator == ">":
            return value > self.threshold
        if self.operator == "<":
            return value < self.threshold
        if self.operator == "<=":
            return value <= self.threshold
        raise ValueError(f"Unsupported operator: {self.operator}")

    def expression(self) -> str:
        unit = f" {self.unit}" if self.unit else ""
        return f"{self.operator} {self.threshold:g}{unit}"


PROFILE_RULES: dict[str, dict[str, Rule]] = {
    "requested": {
        "pLDDT": Rule(">", 0.85),
        "scRMSD": Rule("<", 2.0, "Angstrom"),
        "ipSAE_min": Rule(">", 0.61),
        "ipTM": Rule(">", 0.50),
        "PAE_interaction": Rule("<", 10.0, "Angstrom"),
        "shape_complementarity": Rule(">", 0.62),
        "interface_dG": Rule("<", -10.0, "kcal/mol"),
        "instability_index": Rule("<", 40.0),
        "GRAVY": Rule("<", 0.4),
    },
    "standard": {
        "pLDDT": Rule(">", 0.85),
        "scRMSD": Rule("<", 2.0, "Angstrom"),
        "ipSAE_min": Rule(">", 0.61),
        "ipTM": Rule(">", 0.50),
        "PAE_interaction": Rule("<", 12.0, "Angstrom"),
        "shape_complementarity": Rule(">", 0.50),
        "interface_dG": Rule("<", -10.0, "kcal/mol"),
        "instability_index": Rule("<", 40.0),
        "GRAVY": Rule("<", 0.4),
    },
    "stringent": {
        "pLDDT": Rule(">", 0.90),
        "scRMSD": Rule("<", 1.5, "Angstrom"),
        "ipSAE_min": Rule(">", 0.70),
        "ipTM": Rule(">", 0.60),
        "PAE_interaction": Rule("<", 10.0, "Angstrom"),
        "shape_complementarity": Rule(">", 0.62),
        "interface_dG": Rule("<", -15.0, "kcal/mol"),
        "instability_index": Rule("<", 30.0),
        "GRAVY": Rule("<", 0.2),
    },
}

PROFILE_DESCRIPTIONS = {
    "requested": (
        "User-requested hybrid: Adaptyv standard cutoffs except stringent PAE_interaction "
        "and shape_complementarity. This is not an official named Adaptyv profile."
    ),
    "standard": (
        "Adaptyv SKILL.md quick-reference standard cutoffs, restricted to the metrics "
        "requested for this audit."
    ),
    "stringent": (
        "Adaptyv SKILL.md quick-reference stringent cutoffs, restricted to the metrics "
        "requested for this audit."
    ),
}

ALIASES = {
    "design_id": ("designid", "id", "name", "design", "designname"),
    "sequence": ("sequence", "bindersequence", "designsequence", "aminoacidsequence", "seq"),
    "pass_filters": ("passfilters", "passedfilters", "filterpass"),
    "pLDDT": ("plddt", "meanplddt", "averageplddt", "plddtmean"),
    "scRMSD": ("scrmsd", "selfconsistencyrmsd", "rmsdsc"),
    "ipSAE_min": ("ipsaemin", "minipsae", "minimumipsae"),
    "ipTM": ("iptm", "interfaceiptm"),
    "PAE_interaction": ("paeinteraction", "interactionpae", "interfacepae", "paeinter"),
    "shape_complementarity": ("shapecomplementarity", "shapecomp", "scvalue"),
    "interface_dG": ("interfacedg", "interfaceenergy", "bindingdg", "interfacebindingenergy"),
    "instability_index": ("instabilityindex", "instability"),
    "GRAVY": ("gravy", "gravyscore"),
}

VALUE_RANGES = {
    "pLDDT": (0.0, 1.0),
    "ipSAE_min": (0.0, 1.0),
    "ipTM": (0.0, 1.0),
    "shape_complementarity": (0.0, 1.0),
    "scRMSD": (0.0, math.inf),
    "PAE_interaction": (0.0, math.inf),
}

SOURCE_DISCREPANCIES = [
    (
        "The requested profile mixes standard and stringent thresholds: PAE_interaction < 10 Å "
        "and shape_complementarity > 0.62 are stringent in the main quick-reference table, while "
        "the other requested numeric cutoffs are standard."
    ),
    (
        "The main SKILL.md gives stringent shape complementarity > 0.62, whereas "
        "references/binding-qc.md gives > 0.60. This audit follows SKILL.md (> 0.62)."
    ),
    (
        "The main quick-reference standard PAE_interaction cutoff is < 12 Å, but the sequential "
        "pipeline and binding-qc.md filtering strategy use < 10 Å. The named standard profile "
        "here follows the quick-reference table (< 12 Å)."
    ),
    (
        "The main SKILL.md hydrophobic-run pattern is [AILMFWVY]{6,}, while the expression-qc "
        "example uses VILMFYW and omits alanine. This audit follows SKILL.md and includes alanine."
    ),
    (
        "The main SKILL.md liability scan includes N[GSNTH], while the requested liability audit "
        "is limited to NG/NS. Other liability motifs are therefore outside this audit's scope."
    ),
    (
        "The expression-qc find_hydrophobic_runs example does not flush a run reaching the final "
        "residue. This audit uses the main SKILL.md regular expression so terminal runs count."
    ),
]

CAVEATS = [
    (
        "Adaptyv protein-qc does not define one canonical pass_filters boolean combining every "
        "metric and liability. derived_pass is an explicit audit policy: every available numeric "
        "criterion and the requested-liability LOW-severity criterion must pass; any observed "
        "failure makes it false; otherwise unavailable criteria make it not_evaluable."
    ),
    (
        "A liability severity score <= 15 (LOW) is considered acceptable for the derived policy. "
        "Individual motif flags are still reported and are not hidden by an acceptable total."
    ),
    (
        "Only precomputed CSV metrics are thresholded. Missing model- or structure-derived values "
        "are not inferred from sequences or treated as scientific failures."
    ),
    (
        "The standard and stringent profiles cover only the nine requested numeric metrics. "
        "Adaptyv also lists pTM, interface BUNS, ESM2 PLL, folding delta-G, and additional "
        "detailed-reference checks; those are outside derived_pass in this audit."
    ),
    (
        "ipSAE_min must be the minimum of the two asymmetric ipSAE directions. A generic ipSAE "
        "column is not automatically accepted as ipSAE_min."
    ),
    "QC metrics are pre-screening filters, not predictors of experimental binding affinity.",
]


class AuditError(Exception):
    pass


def normalize_name(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_number(raw: Any) -> tuple[float | None, str]:
    if raw is None or str(raw).strip().casefold() in MISSING_TOKENS:
        return None, "missing"
    try:
        value = float(str(raw).strip())
    except ValueError:
        return None, "invalid"
    if not math.isfinite(value):
        return None, "invalid"
    return value, "available"


def parse_bool(raw: Any) -> bool | None | str:
    if raw is None or str(raw).strip().casefold() in MISSING_TOKENS:
        return "missing"
    value = str(raw).strip().casefold()
    if value in {"true", "1", "yes", "y", "pass", "passed"}:
        return True
    if value in {"false", "0", "no", "n", "fail", "failed"}:
        return False
    return "invalid"


def resolve_columns(headers: list[str], overrides: list[str]) -> dict[str, str]:
    canonical = {normalize_name(name): name for name in ALIASES}
    mapping: dict[str, str] = {}
    for override in overrides:
        if "=" not in override:
            raise AuditError(f"Invalid --column override {override!r}; expected METRIC=CSV_COLUMN")
        metric, header = (part.strip() for part in override.split("=", 1))
        name = canonical.get(normalize_name(metric))
        if name is None:
            raise AuditError(f"Unknown metric in --column override: {metric!r}")
        if header not in headers:
            raise AuditError(f"Override column {header!r} is not present in the CSV")
        mapping[name] = header

    normalized_headers: dict[str, list[str]] = {}
    for header in headers:
        normalized_headers.setdefault(normalize_name(header), []).append(header)
    for metric, aliases in ALIASES.items():
        if metric in mapping:
            continue
        matches = [
            header
            for alias in aliases
            for header in normalized_headers.get(alias, [])
        ]
        if len(matches) > 1:
            raise AuditError(
                f"Ambiguous columns for {metric}: {matches}. Use --column {metric}=CSV_COLUMN"
            )
        if matches:
            mapping[metric] = matches[0]
    return mapping


def determine_plddt_scale(
    rows: list[dict[str, str]], mapping: dict[str, str], requested: str
) -> str:
    if requested != "auto":
        return requested
    header = mapping.get("pLDDT")
    if header is None:
        return "unit"
    values = [parse_number(row.get(header))[0] for row in rows]
    values = [value for value in values if value is not None]
    if not values or all(0 <= value <= 1 for value in values):
        return "unit"
    if all(1 < value <= 100 for value in values):
        return "percent"
    raise AuditError(
        "pLDDT values mix unit and percent scales or exceed 100; use --plddt-scale explicitly "
        "after correcting the input"
    )


def scan_liabilities(sequence: str | None) -> dict[str, Any]:
    if sequence is None or not sequence.strip():
        return {
            "status": "missing",
            "severity_score": None,
            "severity_level": None,
            "acceptable_low_severity": None,
            "clean": None,
            "hits": [],
        }
    seq = re.sub(r"\s+", "", sequence).upper()
    hits: list[dict[str, Any]] = []
    cysteine_positions = [index + 1 for index, aa in enumerate(seq) if aa == "C"]
    if len(cysteine_positions) % 2:
        hits.append({
            "check": "odd_cysteines",
            "positions_1based": cysteine_positions,
            "observed": len(cysteine_positions),
            "severity": 20,
        })
    for match in re.finditer(r"N[GS]", seq):
        motif = match.group()
        hits.append({
            "check": f"deamidation_{motif}",
            "positions_1based": [match.start() + 1],
            "observed": motif,
            "severity": 8 if motif == "NG" else 7,
        })
    for match in re.finditer(r"[KR]{3,}", seq):
        hits.append({
            "check": "polybasic",
            "positions_1based": [match.start() + 1],
            "observed": match.group(),
            "severity": 8 + len(match.group()),
        })
    for match in re.finditer(r"[AILMFWVY]{6,}", seq):
        hits.append({
            "check": "hydrophobic_run",
            "positions_1based": [match.start() + 1],
            "observed": match.group(),
            "severity": 8 + len(match.group()),
        })
    raw_score = sum(hit["severity"] for hit in hits)
    score = min(raw_score, 100)
    if score <= 15:
        level = "LOW"
    elif score <= 35:
        level = "MODERATE"
    elif score <= 60:
        level = "HIGH"
    else:
        level = "CRITICAL"
    return {
        "status": "available",
        "sequence_length": len(seq),
        "raw_severity_score": raw_score,
        "severity_score": score,
        "severity_level": level,
        "acceptable_low_severity": score <= 15,
        "clean": not hits,
        "hits": hits,
    }


def prepare_designs(
    rows: list[dict[str, str]], mapping: dict[str, str], plddt_scale: str
) -> list[dict[str, Any]]:
    designs = []
    metrics = list(PROFILE_RULES["requested"])
    for index, row in enumerate(rows, start=2):
        id_header = mapping.get("design_id")
        design_id = row.get(id_header, "").strip() if id_header else ""
        values: dict[str, dict[str, Any]] = {}
        for metric in metrics:
            header = mapping.get(metric)
            value, status = parse_number(row.get(header)) if header else (None, "missing")
            if value is not None and metric == "pLDDT" and plddt_scale == "percent":
                value /= 100.0
            if value is not None and metric in VALUE_RANGES:
                lower, upper = VALUE_RANGES[metric]
                if not lower <= value <= upper:
                    value, status = None, "invalid"
            values[metric] = {"value": value, "status": status}
        sequence_header = mapping.get("sequence")
        sequence = row.get(sequence_header) if sequence_header else None
        pass_header = mapping.get("pass_filters")
        reported = parse_bool(row.get(pass_header)) if pass_header else "missing"
        designs.append({
            "row_number": index,
            "design_id": design_id or f"row_{index}",
            "values": values,
            "liabilities": scan_liabilities(sequence),
            "reported_pass_filters": reported,
            "audits": {},
        })
    return designs


def evaluate_profiles(designs: list[dict[str, Any]], profiles: list[str]) -> None:
    for design in designs:
        for profile in profiles:
            statuses = []
            metric_results = {}
            for metric, rule in PROFILE_RULES[profile].items():
                value_info = design["values"][metric]
                if value_info["status"] != "available":
                    status = value_info["status"]
                else:
                    passed = rule.passes(value_info["value"])
                    status = "pass" if passed else "fail"
                statuses.append(status)
                metric_results[metric] = {
                    "value": value_info["value"],
                    "status": status,
                    "criterion": rule.expression(),
                }
            liability_pass = design["liabilities"]["acceptable_low_severity"]
            if liability_pass is None:
                statuses.append("missing")
            else:
                statuses.append("pass" if liability_pass else "fail")
            if "fail" in statuses:
                derived = False
            elif any(status in {"missing", "invalid"} for status in statuses):
                derived = None
            else:
                derived = True
            design["audits"][profile] = {
                "derived_pass": derived,
                "metrics": metric_results,
            }


def summarize_profile(designs: list[dict[str, Any]], profile: str) -> dict[str, Any]:
    total = len(designs)
    metrics = {}
    for metric, rule in PROFILE_RULES[profile].items():
        statuses = [design["audits"][profile]["metrics"][metric]["status"] for design in designs]
        metrics[metric] = {
            "criterion": rule.expression(),
            "passed": statuses.count("pass"),
            "failed": statuses.count("fail"),
            "missing": statuses.count("missing"),
            "invalid": statuses.count("invalid"),
            "evaluated": statuses.count("pass") + statuses.count("fail"),
            "total": total,
        }
    derived = [design["audits"][profile]["derived_pass"] for design in designs]
    matrix = {
        reported: {audit: 0 for audit in ("true", "false", "not_evaluable")}
        for reported in ("true", "false", "missing", "invalid")
    }
    for design in designs:
        reported = design["reported_pass_filters"]
        reported_key = "missing" if reported == "missing" else "invalid" if reported == "invalid" else str(reported).lower()
        audit = design["audits"][profile]["derived_pass"]
        audit_key = "not_evaluable" if audit is None else str(audit).lower()
        matrix[reported_key][audit_key] += 1
    return {
        "description": PROFILE_DESCRIPTIONS[profile],
        "metrics": metrics,
        "derived_pass": {
            "true": derived.count(True),
            "false": derived.count(False),
            "not_evaluable": derived.count(None),
            "total": total,
        },
        "reported_pass_filters_comparison": {
            "matrix": matrix,
            "reported_false_reproduced_as_false": matrix["false"]["false"],
            "reported_false_contradicted_by_pass": matrix["false"]["true"],
            "reported_true_contradicted_by_fail": matrix["true"]["false"],
        },
    }


def summarize_liabilities(designs: list[dict[str, Any]]) -> dict[str, Any]:
    checks = (
        "odd_cysteines",
        "deamidation_NG",
        "deamidation_NS",
        "polybasic",
        "hydrophobic_run",
    )
    check_summary = {}
    for check in checks:
        matching = [
            design for design in designs
            if any(hit["check"] == check for hit in design["liabilities"]["hits"])
        ]
        check_summary[check] = {
            "designs_flagged": len(matching),
            "total_hits": sum(
                hit["check"] == check
                for design in designs
                for hit in design["liabilities"]["hits"]
            ),
            "total_designs": len(designs),
        }
    levels = {level: 0 for level in ("LOW", "MODERATE", "HIGH", "CRITICAL")}
    for design in designs:
        level = design["liabilities"]["severity_level"]
        if level is not None:
            levels[level] += 1
    return {
        "scope": "Odd cysteines, NG/NS, [KR]{3,}, and SKILL.md [AILMFWVY]{6,} only",
        "positions": "1-based",
        "severity_policy": "LOW <= 15; MODERATE 16-35; HIGH 36-60; CRITICAL >= 61; cap score at 100",
        "evaluated_sequences": sum(design["liabilities"]["status"] == "available" for design in designs),
        "missing_sequences": sum(design["liabilities"]["status"] == "missing" for design in designs),
        "acceptable_low_severity": sum(design["liabilities"]["acceptable_low_severity"] is True for design in designs),
        "unacceptable_above_low_severity": sum(design["liabilities"]["acceptable_low_severity"] is False for design in designs),
        "clean_no_requested_hits": sum(design["liabilities"]["clean"] is True for design in designs),
        "severity_levels": levels,
        "checks": check_summary,
        "total_designs": len(designs),
    }


def summarize_numeric_column(rows: list[dict[str, str]], column: str, rule: Rule) -> dict[str, Any]:
    statuses = []
    values = []
    for row in rows:
        value, status = parse_number(row.get(column))
        if status == "available":
            values.append(value)
            statuses.append("pass" if rule.passes(value) else "fail")
        else:
            statuses.append(status)
    passed = statuses.count("pass")
    failed = statuses.count("fail")
    return {
        "column": column,
        "criterion": rule.expression(),
        "passed": passed,
        "failed": failed,
        "missing": statuses.count("missing"),
        "invalid": statuses.count("invalid"),
        "evaluated": passed + failed,
        "total": len(rows),
        "pass_rate_of_evaluated_percent": round(100 * passed / (passed + failed), 6) if passed + failed else None,
        "minimum": min(values) if values else None,
        "maximum": max(values) if values else None,
    }


def summarize_boolean_column(rows: list[dict[str, str]], column: str) -> dict[str, Any]:
    values = [parse_bool(row.get(column)) for row in rows]
    return {
        "column": column,
        "true": values.count(True),
        "false": values.count(False),
        "missing": values.count("missing"),
        "invalid": values.count("invalid"),
        "total": len(rows),
    }


def extract_annotation(summary: str, name: str) -> dict[str, Any] | None:
    match = re.search(
        rf"(?:^|;\s*)({re.escape(name)}(?:x(\d+))?\([^)]*\))",
        summary,
        flags=re.IGNORECASE,
    )
    if not match:
        return None
    return {
        "text": match.group(1),
        "count": int(match.group(2)) if match.group(2) else 1,
    }


def build_pitch_examples(rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    annotated = []
    for csv_row, row in enumerate(rows, start=2):
        polyreactive = extract_annotation(row["liability_violations_summary"], "Polyreactive")
        unpaired = extract_annotation(row["liability_violations_summary"], "UnpairedCys")
        if polyreactive and unpaired:
            value, status = parse_number(row.get("ipSAE_min"))
            annotated.append((csv_row, row, polyreactive, unpaired, value, status))
    annotated.sort(
        key=lambda item: item[4] if item[5] == "available" else -math.inf,
        reverse=True,
    )
    examples = []
    for csv_row, row, polyreactive, unpaired, value, status in annotated[:2]:
        cysteines = row["sequence"].count("C")
        exact_ipsae = (
            f"ipSAE_min={row['ipSAE_min']}, which does not satisfy Adaptyv ipSAE_min > 0.61"
            if status == "available"
            else "exact ipSAE_min is missing"
        )
        examples.append({
            "csv_row": csv_row,
            "job": row["job"],
            "design_id": row["id"],
            "evidence": row["evidence"],
            "ipSAE_min": value,
            "cysteine_count_from_sequence": cysteines,
            "adaptyv_odd_cysteine_failure": cysteines % 2 == 1,
            "dario_annotations": [polyreactive["text"], unpaired["text"]],
            "quote": (
                f"{row['id']} (job {row['job']}, CSV row {csv_row}) has {exact_ipsae}. "
                f"Dario's liability summary reports \"{polyreactive['text']}\" and "
                f"\"{unpaired['text']}\". The sequence has {cysteines} cysteines, so the "
                "UnpairedCys annotation is not an Adaptyv odd-cysteine-count failure."
            ),
        })
    for csv_row, row in enumerate(rows, start=2):
        value, status = parse_number(row.get("ipSAE_min"))
        if (
            parse_bool(row.get("pass_filters")) is True
            and status == "available"
            and not Rule(">", 0.61).passes(value)
        ):
            examples.append({
                "csv_row": csv_row,
                "job": row["job"],
                "design_id": row["id"],
                "evidence": row["evidence"],
                "ipSAE_min": value,
                "reported_pass_filters": row["pass_filters"],
                "reported_gate_ipSAE_std": row["gate_ipSAE_std"],
                "quote": (
                    f"{row['id']} (job {row['job']}, CSV row {csv_row}) is marked "
                    f"pass_filters=True, but its exact ipSAE_min={row['ipSAE_min']} does not "
                    "satisfy Adaptyv ipSAE_min > 0.61 and "
                    f"gate_ipSAE_std={row['gate_ipSAE_std']}."
                ),
            })
            break
    return examples


def summarize_htnv_cohort(rows: list[dict[str, str]]) -> dict[str, Any]:
    exact_ipsae = summarize_numeric_column(rows, "ipSAE_min", Rule(">", 0.61))
    design_ipsae = summarize_numeric_column(rows, "design_ipsae_min", Rule(">", 0.61))
    selected_statuses = []
    selected_values = []
    selected_sources = []
    for row in rows:
        value, status = parse_number(row.get("ipSAE_min"))
        source = "ipSAE_min"
        if status == "missing":
            value, status = parse_number(row.get("design_ipsae_min"))
            source = "design_ipsae_min_fallback"
        if status == "available":
            selected_values.append(value)
            selected_statuses.append("pass" if value > 0.61 else "fail")
        else:
            selected_statuses.append(status)
        selected_sources.append(source)
    selected_passed = selected_statuses.count("pass")
    selected_failed = selected_statuses.count("fail")
    best_available = {
        "criterion": "ipSAE-min-like value > 0.61",
        "selection_rule": "Use exact ipSAE_min; only when it is blank, use design_ipsae_min",
        "passed": selected_passed,
        "failed": selected_failed,
        "missing": selected_statuses.count("missing"),
        "invalid": selected_statuses.count("invalid"),
        "evaluated": selected_passed + selected_failed,
        "total": len(rows),
        "pass_rate_of_evaluated_percent": (
            round(100 * selected_passed / (selected_passed + selected_failed), 6)
            if selected_passed + selected_failed else None
        ),
        "maximum": max(selected_values) if selected_values else None,
        "source_counts": dict(Counter(selected_sources)),
        "interpretation": (
            "Cohort-wide sensitivity analysis, not a claim that design_ipsae_min is identical "
            "to the Boltz-2 ipSAE_min column"
        ),
    }
    annotation_summaries = {}
    for name in ("Polyreactive", "UnpairedCys"):
        annotations = [
            extract_annotation(row["liability_violations_summary"], name) for row in rows
        ]
        annotation_summaries[name] = {
            "designs_flagged": sum(annotation is not None for annotation in annotations),
            "total_annotation_instances": sum(
                annotation["count"] for annotation in annotations if annotation is not None
            ),
            "total": len(rows),
            "source_column": "liability_violations_summary",
            "status": (
                "Dario-reported annotation; no polyreactivity criterion exists in the reviewed "
                "Adaptyv protein-qc reference" if name == "Polyreactive" else
                "Dario-reported free-cysteine annotation; distinct from Adaptyv's odd-count rule"
            ),
        }
    odd_cysteines = [row["sequence"].count("C") % 2 == 1 for row in rows]
    structured_unpaired = [parse_number(row.get("unpaired_cys"))[0] for row in rows]
    cys_count_mismatches = sum(
        int(float(row["cys_count"])) != row["sequence"].count("C") for row in rows
    )
    gates = {
        column: summarize_boolean_column(rows, column)
        for column in (
            "gate_scRMSD",
            "gate_expression",
            "gate_pLDDT",
            "gate_pTM",
            "gate_ipTM",
            "gate_ipSAE_std",
            "gate_no_tail",
        )
    }
    reported_pass = summarize_boolean_column(rows, "pass_filters")
    contradictions = sum(
        parse_bool(row.get("pass_filters")) is True
        and parse_bool(row.get("gate_ipSAE_std")) is False
        for row in rows
    )
    return {
        "cohort": {
            "total": len(rows),
            "unique_job_and_id": len({(row["job"], row["id"]) for row in rows}),
            "unique_sequences": len({row["sequence"] for row in rows}),
            "evidence_counts": dict(Counter(row["evidence"] for row in rows)),
        },
        "headline_counts": {
            "exact_ipSAE_min_failed": exact_ipsae["failed"],
            "exact_ipSAE_min_passed": exact_ipsae["passed"],
            "exact_ipSAE_min_missing": exact_ipsae["missing"],
            "best_available_ipSAE_failed_sensitivity": selected_failed,
            "best_available_ipSAE_passed_sensitivity": selected_passed,
            "adaptyv_odd_cysteine_failures": sum(odd_cysteines),
            "dario_unpaired_cys_annotation_designs": annotation_summaries["UnpairedCys"]["designs_flagged"],
            "dario_polyreactivity_annotation_designs": annotation_summaries["Polyreactive"]["designs_flagged"],
            "reported_pass_filters_true": reported_pass["true"],
            "reported_pass_filters_false": reported_pass["false"],
            "reported_true_but_gate_ipSAE_std_false": contradictions,
        },
        "failure_mode_distribution": {
            "exact_ipSAE_min": exact_ipsae,
            "design_ipsae_min_secondary_column": design_ipsae,
            "best_available_ipSAE_sensitivity": best_available,
            "b2_ipTM": summarize_numeric_column(rows, "b2_iptm", Rule(">", 0.50)),
            "b2_pLDDT": summarize_numeric_column(rows, "b2_plddt", Rule(">", 0.85)),
            "b2_pTM": summarize_numeric_column(rows, "b2_ptm", Rule(">", 0.70)),
            "instability": summarize_numeric_column(rows, "instability", Rule("<", 40.0)),
            "GRAVY": summarize_numeric_column(rows, "gravy", Rule("<", 0.4)),
            "odd_cysteines_from_sequence": {
                "criterion": "Odd cysteine count is flagged",
                "failed": sum(odd_cysteines),
                "passed": len(rows) - sum(odd_cysteines),
                "total": len(rows),
                "structured_unpaired_cys_nonzero": sum(
                    value is not None and value != 0 for value in structured_unpaired
                ),
                "cys_count_column_mismatches": cys_count_mismatches,
            },
            "polybasic_runs_from_sequence": {
                "criterion": "[KR]{3,} is flagged",
                "failed": sum(bool(re.search(r"[KR]{3,}", row["sequence"])) for row in rows),
                "total": len(rows),
            },
            "hydrophobic_runs_from_sequence": {
                "criterion": "[AILMFWVY]{6,} is flagged",
                "failed": sum(bool(re.search(r"[AILMFWVY]{6,}", row["sequence"])) for row in rows),
                "total": len(rows),
            },
            "dario_annotations": annotation_summaries,
            "dario_liability_bands": dict(Counter(row["liability_band"] for row in rows)),
        },
        "reported_gates": gates,
        "reported_pass_filters": reported_pass,
        "methodological_notes": [
            "Forty CPU_only rows have no exact ipSAE_min; they are missing, not ipSAE failures in the exact-column analysis.",
            "The all-row fallback is reported separately because design_ipsae_min and ipSAE_min are different columns with different value distributions.",
            "No odd cysteine counts occur in this cohort. Dario's UnpairedCys free-text annotations therefore cannot be quoted as Adaptyv odd-count failures.",
            "Polyreactivity is a Dario free-text annotation, not a threshold defined by the reviewed Adaptyv protein-qc skill.",
            "Two pass_filters=True rows coexist with gate_ipSAE_std=False, so pass_filters is not equivalent to passing Adaptyv's ipSAE_min filter.",
        ],
        "pitch_examples": build_pitch_examples(rows),
    }


def source_metadata() -> dict[str, Any]:
    return {
        "repository": "https://github.com/adaptyvbio/protein-design-skills",
        "commit": ADAPTYV_COMMIT,
        "primary_skill": f"{ADAPTYV_ROOT}/SKILL.md",
        "binding_reference": f"{ADAPTYV_ROOT}/references/binding-qc.md",
        "expression_reference": f"{ADAPTYV_ROOT}/references/expression-qc.md",
        "structural_reference": f"{ADAPTYV_ROOT}/references/structural-qc.md",
    }


def run_audit(args: argparse.Namespace) -> dict[str, Any]:
    input_path = args.input.resolve()
    if not input_path.is_file():
        raise AuditError(f"Input CSV not found: {input_path}")
    with input_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise AuditError("Input CSV has no header")
        headers = reader.fieldnames
        if any(header is None or not header.strip() for header in headers):
            raise AuditError("Input CSV contains an empty header")
        if len(set(headers)) != len(headers):
            raise AuditError("Input CSV contains duplicate headers")
        rows = list(reader)
    mapping = resolve_columns(headers, args.column)
    plddt_scale = determine_plddt_scale(rows, mapping, args.plddt_scale)
    designs = prepare_designs(rows, mapping, plddt_scale)
    profiles = list(PROFILE_RULES) if args.profile == "all" else [args.profile]
    evaluate_profiles(designs, profiles)
    result = {
        "status": "ok",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "input": {
            "path": str(input_path),
            "sha256": sha256_file(input_path),
            "design_count": len(designs),
            "expected_design_count": args.expected_designs,
            "design_count_matches_expected": len(designs) == args.expected_designs,
            "headers": headers,
            "resolved_columns": mapping,
            "column_overrides": args.column,
            "plddt_scale_applied": plddt_scale,
        },
        "adaptyv_source": source_metadata(),
        "source_discrepancies": SOURCE_DISCREPANCIES,
        "caveats": CAVEATS,
        "profiles": {profile: summarize_profile(designs, profile) for profile in profiles},
        "liabilities": summarize_liabilities(designs),
    }
    htnv_columns = {
        "job",
        "id",
        "evidence",
        "ipSAE_min",
        "design_ipsae_min",
        "gate_ipSAE_std",
        "liability_violations_summary",
    }
    if htnv_columns.issubset(headers):
        result["htnv_cohort_audit"] = summarize_htnv_cohort(rows)
    if args.include_designs:
        result["designs"] = designs
    return result


def blocked_result(args: argparse.Namespace, started: float, error: Exception) -> dict[str, Any]:
    return {
        "status": "blocked",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "input": {
            "path": str(args.input.resolve()),
            "expected_design_count": args.expected_designs,
            "design_count": None,
        },
        "adaptyv_source": source_metadata(),
        "error": {"type": type(error).__name__, "message": str(error)},
        "wall_seconds": round(time.perf_counter() - started, 6),
        "source_discrepancies": SOURCE_DISCREPANCIES,
        "caveats": CAVEATS,
        "message": "No numerical QC reproduction was possible; missing input is not a competitor software failure.",
    }


def print_summary(result: dict[str, Any]) -> None:
    total = result["input"]["design_count"]
    for profile, summary in result["profiles"].items():
        print(f"[{profile}]")
        for metric, values in summary["metrics"].items():
            print(
                f"{metric} {values['criterion']}: {values['passed']}/{total} pass; "
                f"{values['failed']} fail; {values['missing']} missing; {values['invalid']} invalid"
            )
        aggregate = summary["derived_pass"]
        print(
            f"derived_pass: {aggregate['true']} true, {aggregate['false']} false, "
            f"{aggregate['not_evaluable']} not evaluable"
        )
        comparison = summary["reported_pass_filters_comparison"]
        print(
            "Reported false reproduced as false: "
            f"{comparison['reported_false_reproduced_as_false']}/{total}"
        )
    liabilities = result["liabilities"]
    print(
        f"Acceptable LOW liability severity: {liabilities['acceptable_low_severity']}/{total}; "
        f"{liabilities['missing_sequences']} missing sequences"
    )
    if "htnv_cohort_audit" in result:
        cohort = result["htnv_cohort_audit"]
        counts = cohort["headline_counts"]
        print(
            f"Exact ipSAE_min: {counts['exact_ipSAE_min_failed']} fail, "
            f"{counts['exact_ipSAE_min_passed']} pass, "
            f"{counts['exact_ipSAE_min_missing']} missing"
        )
        print(
            "Best-available ipSAE sensitivity: "
            f"{counts['best_available_ipSAE_failed_sensitivity']} fail, "
            f"{counts['best_available_ipSAE_passed_sensitivity']} pass"
        )
        print(
            f"Adaptyv odd-cysteine failures: {counts['adaptyv_odd_cysteine_failures']}/{total}; "
            "Dario UnpairedCys annotations: "
            f"{counts['dario_unpaired_cys_annotation_designs']}/{total}; "
            "Dario Polyreactive annotations: "
            f"{counts['dario_polyreactivity_annotation_designs']}/{total}"
        )
        print(
            f"Reported pass_filters: {counts['reported_pass_filters_true']} true, "
            f"{counts['reported_pass_filters_false']} false; "
            "true with gate_ipSAE_std=false: "
            f"{counts['reported_true_but_gate_ipSAE_std_false']}"
        )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--profile", choices=("requested", "standard", "stringent", "all"), default="all")
    parser.add_argument("--plddt-scale", choices=("auto", "unit", "percent"), default="auto")
    parser.add_argument("--column", action="append", default=[], metavar="METRIC=CSV_COLUMN")
    parser.add_argument("--expected-designs", type=int, default=85)
    parser.add_argument("--include-designs", action="store_true")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    started = time.perf_counter()
    try:
        result = run_audit(args)
        result["wall_seconds"] = round(time.perf_counter() - started, 6)
    except (AuditError, OSError, csv.Error) as error:
        result = blocked_result(args, started, error)
        exit_code = 2
    else:
        exit_code = 0
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    if result["status"] == "blocked":
        print(f"BLOCKED: {result['error']['message']}", file=sys.stderr)
        print(f"Wrote blocked audit record to {args.output}", file=sys.stderr)
    else:
        print_summary(result)
        print(f"Wrote {args.output}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
