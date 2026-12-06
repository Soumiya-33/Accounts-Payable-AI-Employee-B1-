"""Unit tests for remaining AP financial rules, decision precedence, and payment scheduling."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from backend import db as backend_db
from backend.decision import decide
from backend.payments import build_payment_schedule
from backend.rules import (
    check_gstin_format,
    check_low_confidence,
    check_maths_error,
    check_po_missing,
    check_vendor_unknown,
)


def test_vendor_unknown_registered_and_unregistered(seeded_sample_db: Path) -> None:
    with backend_db.get_db() as conn:
        ok_res, ok_vendor = check_vendor_unknown(
            conn,
            {"vendor_name": "Alpha Industrial Supplies", "vendor_gstin": "27AABCU9603R1ZM"},
        )
        bad_res, bad_vendor = check_vendor_unknown(
            conn,
            {"vendor_name": "Unknown Vendor Pvt Ltd", "vendor_gstin": "27ZZZZZ9999Z1Z9"},
        )

    assert ok_res["passed"] is True
    assert ok_res["severity"] == "INFO"
    assert ok_vendor is not None

    assert bad_res["passed"] is False
    assert bad_res["severity"] == "FLAG"
    assert bad_vendor is None


def test_gstin_format_valid_malformed_and_missing() -> None:
    valid = check_gstin_format({"vendor_gstin": " 27aabcu9603r1zm "})
    malformed = check_gstin_format({"vendor_gstin": "27AABCU9603R1"})
    missing = check_gstin_format({"vendor_gstin": None})

    assert valid["passed"] is True
    assert valid["severity"] == "INFO"
    assert malformed["passed"] is False
    assert malformed["severity"] == "FLAG"
    assert missing["passed"] is False
    assert missing["severity"] == "FLAG"


def test_po_missing_paths(seeded_sample_db: Path) -> None:
    base_vendor = {"vendor_name": "Alpha Industrial Supplies", "vendor_gstin": "27AABCU9603R1ZM"}
    with backend_db.get_db() as conn:
        valid = check_po_missing(conn, {**base_vendor, "po_number": "PO-1001"})
        missing = check_po_missing(conn, {**base_vendor, "po_number": None})
        nonexistent = check_po_missing(conn, {**base_vendor, "po_number": "PO-9999"})
        wrong_vendor = check_po_missing(conn, {**base_vendor, "po_number": "PO-2001"})
        unknown_vendor = check_po_missing(
            conn,
            {"vendor_name": "Unregistered", "vendor_gstin": None, "po_number": None},
        )

    assert valid["passed"] is True
    assert missing["passed"] is False and missing["severity"] == "FLAG"
    assert nonexistent["passed"] is False and nonexistent["severity"] == "FLAG"
    assert wrong_vendor["passed"] is False and wrong_vendor["severity"] == "FLAG"
    assert unknown_vendor["passed"] is True and unknown_vendor["severity"] == "INFO"


def test_maths_error_exact_and_discrepancies() -> None:
    exact = check_maths_error(
        {
            "subtotal": "1000.00",
            "tax_amount": "180.00",
            "total": "1180.00",
            "line_items": [{"description": "Widget", "quantity": "10", "unit_price": "100.00", "line_total": "1000.00"}],
        }
    )
    bad_line_sum = check_maths_error(
        {
            "subtotal": "1000.00",
            "tax_amount": "180.00",
            "total": "1180.00",
            "line_items": [{"description": "Widget", "quantity": "10", "unit_price": "100.00", "line_total": "999.00"}],
        }
    )
    bad_total = check_maths_error(
        {
            "subtotal": "1000.00",
            "tax_amount": "180.00",
            "total": "1181.00",
            "line_items": [{"description": "Widget", "quantity": "10", "unit_price": "100.00", "line_total": "1000.00"}],
        }
    )
    missing_total = check_maths_error({"subtotal": "1000.00", "tax_amount": "180.00", "total": None, "line_items": []})

    assert exact["passed"] is True
    assert bad_line_sum["passed"] is False and bad_line_sum["severity"] == "FLAG"
    assert bad_total["passed"] is False and bad_total["severity"] == "FLAG"
    assert missing_total["passed"] is False and missing_total["severity"] == "FLAG"


def test_low_confidence_threshold_and_null_field_skipping() -> None:
    at_threshold = check_low_confidence(
        {"invoice_number": "INV-1", "field_confidence": {"invoice_number": 0.80}}
    )
    below_threshold = check_low_confidence(
        {"invoice_number": "INV-1", "field_confidence": {"invoice_number": 0.79}}
    )
    missing_field_ignored = check_low_confidence(
        {"po_number": None, "field_confidence": {"po_number": 0.0}}
    )

    assert at_threshold["passed"] is True
    assert below_threshold["passed"] is False and below_threshold["severity"] == "FLAG"
    assert missing_field_ignored["passed"] is True


def test_decision_precedence_reject_over_flag_over_approve() -> None:
    rejected = decide(
        [
            {"code": "PRICE_MISMATCH", "passed": False, "severity": "FLAG", "message": "Price off"},
            {"code": "DUPLICATE_EXACT", "passed": False, "severity": "REJECT", "message": "Duplicate"},
        ]
    )
    flagged = decide(
        [
            {"code": "VENDOR_UNKNOWN", "passed": True, "severity": "INFO", "message": "OK"},
            {"code": "PRICE_MISMATCH", "passed": False, "severity": "FLAG", "message": "Price off"},
        ]
    )
    approved = decide(
        [{"code": "VENDOR_UNKNOWN", "passed": True, "severity": "INFO", "message": "OK"}]
    )

    assert rejected["decision"] == "REJECT"
    assert flagged["decision"] == "FLAG"
    assert approved["decision"] == "AUTO_APPROVE"


def test_payment_schedule_calculations_and_msme_warning() -> None:
    today = date(2026, 11, 10)
    standard = build_payment_schedule("2026-11-20", is_msme=False, today=today)
    close_due = build_payment_schedule("2026-11-11", is_msme=False, today=today)
    overdue = build_payment_schedule("2026-11-05", is_msme=True, today=today)
    missing = build_payment_schedule(None, is_msme=True, today=today)

    assert standard["recommended_pay_date"] == "2026-11-18"
    assert standard["statutory_deadline"] is None
    assert standard["warnings"] == []

    assert close_due["recommended_pay_date"] == "2026-11-10"
    assert len(close_due["warnings"]) == 1

    assert overdue["recommended_pay_date"] == "2026-11-10"
    assert overdue["statutory_deadline"] is None
    assert any("MSME" in w for w in overdue["warnings"])
    assert any("overdue" in w for w in overdue["warnings"])

    assert missing["invoice_due_date"] is None
    assert missing["recommended_pay_date"] is None
    assert len(missing["warnings"]) == 2
