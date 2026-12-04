"""Accuracy evaluation script comparing extract_invoice() output against data/truth/*.json."""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import json
from pathlib import Path
import time
from typing import Any

from extraction import reader

REPO_ROOT = Path(__file__).resolve().parent.parent
INVOICES_DIR = REPO_ROOT / "data" / "invoices"
TRUTH_DIR = REPO_ROOT / "data" / "truth"
REPORT_PATH = Path(__file__).resolve().parent / "accuracy_report.md"

SCANNED_FILES = frozenset({
    "invoice_0024.pdf",
    "invoice_0025.pdf",
    "invoice_0026.pdf",
    "invoice_0027.pdf",
})

HEADER_FIELDS = (
    "vendor_name",
    "vendor_gstin",
    "invoice_number",
    "invoice_date",
    "due_date",
    "po_number",
    "subtotal",
    "tax_amount",
    "total",
    "currency",
    "bank_account_last4",
)

LINE_ITEM_SUBFIELDS = (
    "description",
    "quantity",
    "unit_price",
    "tax_rate",
    "line_total",
)

ALL_ACCURACY_FIELDS = (
    *HEADER_FIELDS,
    "line_items_count",
    *(f"line_item.{sub}" for sub in LINE_ITEM_SUBFIELDS),
)

KEY_CONFIDENCE_FIELDS = ("invoice_number", "vendor_gstin", "po_number", "total")


@dataclass
class FieldStats:
    """Tracks correct vs. total counts for one field."""

    correct: int = 0
    total: int = 0

    def record(self, matched: bool) -> None:
        """Increment total and, when matched is True, correct."""
        self.total += 1
        if matched:
            self.correct += 1

    def format_cell(self) -> str:
        """Format as 'correct/total (pct%)' or 'N/A' when empty."""
        if self.total == 0:
            return "N/A (0/0)"
        pct = (self.correct / self.total) * 100.0
        return f"{self.correct}/{self.total} ({pct:.1f}%)"


@dataclass
class WrongValue:
    """Represents one mismatched field value between extracted output and truth."""

    file_name: str
    field: str
    extracted: Any
    expected: Any


@dataclass
class EvaluationSummary:
    """Aggregated evaluation results across digital and scanned invoice groups."""

    digital: dict[str, FieldStats] = field(
        default_factory=lambda: {name: FieldStats() for name in ALL_ACCURACY_FIELDS}
    )
    scanned: dict[str, FieldStats] = field(
        default_factory=lambda: {name: FieldStats() for name in ALL_ACCURACY_FIELDS}
    )
    field_confidence_stats: dict[str, FieldStats] = field(
        default_factory=lambda: {name: FieldStats() for name in KEY_CONFIDENCE_FIELDS}
    )
    grounding_stats: dict[str, FieldStats] = field(
        default_factory=lambda: {name: FieldStats() for name in KEY_CONFIDENCE_FIELDS}
    )
    wrong_values: list[WrongValue] = field(default_factory=list)
    failed_invoices: list[tuple[str, str]] = field(default_factory=list)
    unexpected_warnings: list[tuple[str, list[str]]] = field(default_factory=list)
    missing_warnings: list[tuple[str, list[str]]] = field(default_factory=list)
    files_evaluated: list[str] = field(default_factory=list)
    stopped_on_rate_limit: bool = False


def _values_equal(extracted: Any, expected: Any) -> bool:
    """Treat a missing key (None) and explicit null as equal."""
    if extracted is None and expected is None:
        return True
    return extracted == expected


def _is_extraction_failed(extracted: dict[str, Any]) -> bool:
    """Return True when extraction_warnings starts with 'Extraction failed:'."""
    warnings = extracted.get("extraction_warnings") or []
    return bool(warnings and isinstance(warnings[0], str) and warnings[0].startswith("Extraction failed:"))


def _is_rate_limit_failure(extracted: dict[str, Any]) -> bool:
    """Return True if the failure payload came from a rate-limit or quota error."""
    if not _is_extraction_failed(extracted):
        return False
    first = str(extracted["extraction_warnings"][0]).lower()
    return "rate limit" in first or "quota" in first


def compare_invoice(
    file_name: str,
    extracted: dict[str, Any],
    truth: dict[str, Any],
    summary: EvaluationSummary,
) -> None:
    """Compare one extracted invoice dict against truth and update summary."""
    summary.files_evaluated.append(file_name)
    group = summary.scanned if file_name in SCANNED_FILES else summary.digital

    if _is_extraction_failed(extracted):
        summary.failed_invoices.append((file_name, str(extracted["extraction_warnings"][0])))

    for field_name in HEADER_FIELDS:
        ext_val = extracted.get(field_name)
        exp_val = truth.get(field_name)
        matched = _values_equal(ext_val, exp_val)
        group[field_name].record(matched)
        if not matched:
            summary.wrong_values.append(WrongValue(file_name, field_name, ext_val, exp_val))

    ext_items = extracted.get("line_items") or []
    exp_items = truth.get("line_items") or []
    count_matched = len(ext_items) == len(exp_items)
    group["line_items_count"].record(count_matched)
    if not count_matched:
        summary.wrong_values.append(
            WrongValue(file_name, "line_items_count", len(ext_items), len(exp_items))
        )

    max_lines = max(len(ext_items), len(exp_items))
    for idx in range(max_lines):
        ext_line = ext_items[idx] if idx < len(ext_items) and isinstance(ext_items[idx], dict) else {}
        exp_line = exp_items[idx] if idx < len(exp_items) and isinstance(exp_items[idx], dict) else {}
        for sub in LINE_ITEM_SUBFIELDS:
            ext_sub = ext_line.get(sub)
            exp_sub = exp_line.get(sub)
            matched = _values_equal(ext_sub, exp_sub)
            group[f"line_item.{sub}"].record(matched)
            if not matched:
                summary.wrong_values.append(
                    WrongValue(file_name, f"line_items[{idx}].{sub}", ext_sub, exp_sub)
                )

    ext_conf = extracted.get("field_confidence") or {}
    exp_conf = truth.get("field_confidence") or {}
    ext_ground = extracted.get("grounding") or {}
    exp_ground = truth.get("grounding") or {}

    for key_field in KEY_CONFIDENCE_FIELDS:
        summary.field_confidence_stats[key_field].record(
            _values_equal(ext_conf.get(key_field), exp_conf.get(key_field))
        )
        summary.grounding_stats[key_field].record(
            _values_equal(ext_ground.get(key_field), exp_ground.get(key_field))
        )

    ext_warnings = list(extracted.get("extraction_warnings") or [])
    exp_warnings = list(truth.get("extraction_warnings") or [])
    if ext_warnings and not exp_warnings:
        summary.unexpected_warnings.append((file_name, ext_warnings))
    elif not ext_warnings and exp_warnings:
        summary.missing_warnings.append((file_name, exp_warnings))


def format_report(summary: EvaluationSummary) -> str:
    """Render the Markdown accuracy report."""
    lines: list[str] = [
        "# Extraction Accuracy Report",
        "",
        f"Invoices evaluated: **{len(summary.files_evaluated)}** "
        f"({', '.join(summary.files_evaluated) if summary.files_evaluated else 'none'})",
        "",
        "## Per-Field Accuracy",
        "",
        "| Field | Digital Invoices | Scanned Invoices (0024-0027) |",
        "|---|---:|---:|",
    ]

    for field_name in ALL_ACCURACY_FIELDS:
        lines.append(
            f"| `{field_name}` | {summary.digital[field_name].format_cell()} | "
            f"{summary.scanned[field_name].format_cell()} |"
        )

    lines.extend([
        "",
        "## Separate Checks: Confidence, Grounding & Warnings",
        "",
        "| Key Field | `field_confidence` Match | `grounding` Match |",
        "|---|---:|---:|",
    ])
    for key_field in KEY_CONFIDENCE_FIELDS:
        lines.append(
            f"| `{key_field}` | {summary.field_confidence_stats[key_field].format_cell()} | "
            f"{summary.grounding_stats[key_field].format_cell()} |"
        )

    lines.append("")
    lines.append(
        f"- **Non-empty `extraction_warnings` when truth is empty:** "
        f"{len(summary.unexpected_warnings)}"
    )
    for fname, warns in summary.unexpected_warnings:
        lines.append(f"  - `{fname}`: {warns}")

    lines.append(
        f"- **Empty `extraction_warnings` when truth is non-empty:** "
        f"{len(summary.missing_warnings)}"
    )
    for fname, warns in summary.missing_warnings:
        lines.append(f"  - `{fname}`: expected {warns}")

    lines.extend(["", "## Wrong Values", ""])
    if not summary.wrong_values:
        lines.append("None.")
    else:
        lines.append("| File | Field | Extracted | Expected |")
        lines.append("|---|---|---|---|")
        for item in summary.wrong_values:
            lines.append(
                f"| `{item.file_name}` | `{item.field}` | "
                f"`{json.dumps(item.extracted)}` | `{json.dumps(item.expected)}` |"
            )

    lines.extend(["", "## Failed Extractions", ""])
    if not summary.failed_invoices:
        lines.append("None.")
    else:
        for fname, reason in summary.failed_invoices:
            lines.append(f"- `{fname}`: {reason}")

    return "\n".join(lines) + "\n"


def _is_cache_hit(pdf_path: Path) -> bool:
    """Check whether pdf_path already has a valid cache entry for current prompt and model."""
    fingerprint = reader._read_pdf_fingerprint(str(pdf_path))
    if not fingerprint:
        return False
    cache_file = reader.CACHE_DIR / f"{fingerprint}.json"
    if not cache_file.is_file():
        return False
    try:
        cached = json.loads(cache_file.read_text(encoding="utf-8"))
        return isinstance(cached, dict) and cached.get("meta") == reader._get_cache_meta()
    except (OSError, json.JSONDecodeError):
        return False


def _resolve_pdf_paths(files: list[str] | None) -> list[Path]:
    """Resolve CLI file arguments into sorted PDF paths under INVOICES_DIR when relative."""
    if not files:
        return sorted(INVOICES_DIR.glob("*.pdf"))
    resolved: list[Path] = []
    for entry in files:
        candidate = Path(entry)
        if not candidate.is_file():
            candidate = INVOICES_DIR / Path(entry).name
        resolved.append(candidate)
    return resolved


def run_evaluation(
    files: list[str] | None = None,
    delay_seconds: float = 6.0,
    report_path: Path = REPORT_PATH,
) -> EvaluationSummary:
    """Run extract_invoice across selected PDFs, compare with truth, and save report."""
    pdf_paths = _resolve_pdf_paths(files)
    summary = EvaluationSummary()

    for idx, pdf_path in enumerate(pdf_paths):
        file_name = pdf_path.name
        truth_path = TRUTH_DIR / pdf_path.with_suffix(".json").name
        truth = json.loads(truth_path.read_text(encoding="utf-8"))

        was_cached = _is_cache_hit(pdf_path)
        extracted = reader.extract_invoice(str(pdf_path))
        compare_invoice(file_name, extracted, truth, summary)

        if _is_rate_limit_failure(extracted):
            summary.stopped_on_rate_limit = True
            completed = len(summary.files_evaluated)
            print(
                f"Rate limit or quota error encountered on {file_name}. "
                f"Stopped immediately after {completed} invoice(s). "
                "Re-running will continue from the cache."
            )
            break

        has_more = idx < len(pdf_paths) - 1
        if not was_cached and has_more and delay_seconds > 0:
            time.sleep(delay_seconds)

    report = format_report(summary)
    report_path.write_text(report, encoding="utf-8")
    print(report)
    return summary


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for invoice extraction evaluation."""
    parser = argparse.ArgumentParser(description="Evaluate extract_invoice against truth JSONs.")
    parser.add_argument(
        "files",
        nargs="*",
        help="Optional invoice filenames or paths (default: all data/invoices/*.pdf).",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=6.0,
        help="Seconds to sleep between live LLM calls (default: 6.0).",
    )
    args = parser.parse_args(argv)
    summary = run_evaluation(files=args.files or None, delay_seconds=args.delay)
    return 1 if summary.stopped_on_rate_limit else 0


if __name__ == "__main__":
    raise SystemExit(main())
