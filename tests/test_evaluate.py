"""Offline unit tests for extraction.evaluate comparison and rate-limit handling."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from extraction import evaluate, reader

TRUTH_DIR = Path("data/truth")


def test_compare_invoice_handles_missing_key_vs_null_and_warnings() -> None:
    """Verify missing keys equal null, wrong values are listed, and warning mismatches tracked."""
    truth = json.loads((TRUTH_DIR / "invoice_0035.json").read_text(encoding="utf-8"))
    extracted = {k: v for k, v in truth.items() if k != "po_number"}  # missing po_number key
    extracted["total"] = "99999.00"
    extracted["extraction_warnings"] = []  # empty when truth has warning

    summary = evaluate.EvaluationSummary()
    evaluate.compare_invoice("invoice_0035.pdf", extracted, truth, summary)

    assert summary.digital["po_number"].correct == 1
    assert summary.digital["total"].correct == 0
    assert any(w.field == "total" and w.extracted == "99999.00" for w in summary.wrong_values)
    assert summary.missing_warnings == [
        ("invoice_0035.pdf", ["PO number is not printed on the invoice."])
    ]


def test_compare_invoice_groups_scanned_and_line_item_mismatches() -> None:
    """Verify scanned invoices go to scanned stats and line item subfields are compared."""
    truth = json.loads((TRUTH_DIR / "invoice_0024.json").read_text(encoding="utf-8"))
    extracted = json.loads((TRUTH_DIR / "invoice_0024.json").read_text(encoding="utf-8"))
    extracted["line_items"][0]["unit_price"] = "999.00"
    extracted["extraction_warnings"] = ["Unexpected warning"]

    summary = evaluate.EvaluationSummary()
    evaluate.compare_invoice("invoice_0024.pdf", extracted, truth, summary)

    assert summary.scanned["total"].correct == 1
    assert summary.scanned["line_item.unit_price"].correct == 0
    assert summary.digital["total"].total == 0
    assert summary.unexpected_warnings == [("invoice_0024.pdf", ["Unexpected warning"])]


def test_run_evaluation_stops_on_rate_limit_and_skips_sleep_on_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify rate limit stops immediately and cache hits do not sleep."""
    monkeypatch.setattr(reader, "CACHE_DIR", tmp_path / "cache")
    truth_01 = json.loads((TRUTH_DIR / "invoice_0001.json").read_text(encoding="utf-8"))
    rate_limited = {
        **truth_01,
        "extraction_warnings": ["Extraction failed: LLM provider error (rate limit)."],
    }

    report_file = tmp_path / "report.md"
    with (
        patch("extraction.evaluate._is_cache_hit", side_effect=[True, False]),
        patch("extraction.reader.extract_invoice", side_effect=[truth_01, rate_limited]) as mock_ext,
        patch("extraction.evaluate.time.sleep") as mock_sleep,
    ):
        summary = evaluate.run_evaluation(
            files=["invoice_0001.pdf", "invoice_0024.pdf", "invoice_0035.pdf"],
            delay_seconds=6.0,
            report_path=report_file,
        )

    assert summary.stopped_on_rate_limit is True
    assert mock_ext.call_count == 2
    assert mock_sleep.call_count == 0
    assert len(summary.failed_invoices) == 1
    assert report_file.is_file()
