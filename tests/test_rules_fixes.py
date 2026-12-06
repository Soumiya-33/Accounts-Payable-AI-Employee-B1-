"""Regression tests for Task 02 financial rules fixes and policy boundaries."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Optional

import pytest

from backend import db as backend_db
from backend.decision import decide
from backend.routing import route_approver
from backend.rules import (
    check_bank_changed,
    check_duplicate_exact,
    check_duplicate_possible,
    check_price_mismatch,
    check_qty_over_received,
    run_rules,
)


@pytest.fixture()
def isolated_rules_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Create a fresh isolated SQLite DB with deterministic vendor/PO/receipt fixtures."""
    db_path = tmp_path / "rules_test.db"
    monkeypatch.setattr(backend_db, "DATABASE_PATH", db_path)
    backend_db.init_db()

    with backend_db.get_db() as conn:
        conn.execute(
            """
            INSERT INTO vendors (vendor_id, name, gstin, is_msme, payment_terms_days, bank_last4, email)
            VALUES ('V001', 'Alpha Industrial Supplies', '27AABCU9603R1ZM', 0, 30, '4321', 'alpha@example.com')
            """
        )
        conn.execute(
            """
            INSERT INTO vendors (vendor_id, name, gstin, is_msme, payment_terms_days, bank_last4, email)
            VALUES ('V002', 'Beta Precision Works', '29AADCB2230M1Z2', 0, 30, '9876', 'beta@example.com')
            """
        )
        conn.execute(
            """
            INSERT INTO vendors (vendor_id, name, gstin, is_msme, payment_terms_days, bank_last4, email)
            VALUES ('V003', 'Gamma No Bank Vendor', '27AAACG1234F1Z5', 0, 30, '', 'gamma@example.com')
            """
        )
        conn.execute(
            """
            INSERT INTO purchase_orders (po_number, vendor_id)
            VALUES ('PO-1001', 'V001')
            """
        )
        conn.execute(
            """
            INSERT INTO purchase_order_lines (
                po_line_id, po_number, description, quantity, unit_price, total_amount, gst_rate
            )
            VALUES ('POL-1001-1', 'PO-1001', 'Industrial Widget', '10.00', '100.00', '1000.00', '18')
            """
        )
        conn.execute(
            """
            INSERT INTO receipts (receipt_id, po_number, po_line_id, description, quantity_received, received_date)
            VALUES ('REC-1001-1', 'PO-1001', 'POL-1001-1', 'Industrial Widget', '10.00', '2026-11-05')
            """
        )
        conn.execute(
            """
            INSERT INTO purchase_orders (po_number, vendor_id)
            VALUES ('PO-DEC', 'V001')
            """
        )
        conn.execute(
            """
            INSERT INTO purchase_order_lines (
                po_line_id, po_number, description, quantity, unit_price, total_amount, gst_rate
            )
            VALUES ('POL-DEC-1', 'PO-DEC', 'Precision Chemical', '1.00', '100.00', '100.00', '18')
            """
        )
        conn.execute(
            """
            INSERT INTO receipts (receipt_id, po_number, po_line_id, description, quantity_received, received_date)
            VALUES ('REC-DEC-1', 'PO-DEC', 'POL-DEC-1', 'Precision Chemical', '0.1', '2026-11-05')
            """
        )
        conn.execute(
            """
            INSERT INTO receipts (receipt_id, po_number, po_line_id, description, quantity_received, received_date)
            VALUES ('REC-DEC-2', 'PO-DEC', 'POL-DEC-1', 'Precision Chemical', '0.2', '2026-11-06')
            """
        )

    return db_path


def _base_invoice(
    invoice_id: str = "INV-NEW-1",
    vendor_name: str = "Alpha Industrial Supplies",
    vendor_gstin: str = "27AABCU9603R1ZM",
    invoice_number: str = "AI-2026-001",
    invoice_date: str = "2026-11-10",
    po_number: str = "PO-1001",
    bank_account_last4: Optional[str] = "4321",
    unit_price: str = "100.00",
    quantity: str = "10.00",
    description: str = "Industrial Widget",
    confidence: float = 0.96,
) -> dict:
    qty_dec = Decimal(quantity)
    price_dec = Decimal(unit_price)
    line_total = (qty_dec * price_dec).quantize(Decimal("0.01"))
    subtotal = line_total
    tax_amount = (subtotal * Decimal("0.18")).quantize(Decimal("0.01"))
    total = (subtotal + tax_amount).quantize(Decimal("0.01"))
    return {
        "invoice_id": invoice_id,
        "vendor_name": vendor_name,
        "vendor_gstin": vendor_gstin,
        "invoice_number": invoice_number,
        "invoice_date": invoice_date,
        "po_number": po_number,
        "bank_account_last4": bank_account_last4,
        "currency": "INR",
        "subtotal": str(subtotal),
        "tax_amount": str(tax_amount),
        "total": str(total),
        "field_confidence": {"vendor_name": confidence, "total": confidence},
        "line_items": [
            {
                "description": description,
                "quantity": quantity,
                "unit_price": unit_price,
                "line_total": str(line_total),
            }
        ],
    }


def _seed_prior_invoice(
    conn,
    invoice_id: str,
    vendor_gstin: str,
    invoice_number: str,
    invoice_date: str = "2026-11-10",
    total: str = "1180.00",
) -> None:
    conn.execute(
        """
        INSERT INTO invoices (
            invoice_id, file_name, stored_path, uploaded_at, status,
            vendor_gstin, invoice_number, invoice_date, total
        )
        VALUES (?, ?, ?, '2026-11-10T00:00:00+00:00', 'PROCESSED', ?, ?, ?, ?)
        """,
        (
            invoice_id,
            f"{invoice_id}.pdf",
            f"/tmp/{invoice_id}.pdf",
            vendor_gstin,
            invoice_number,
            invoice_date,
            total,
        ),
    )


# ---------------------------------------------------------------------------
# Fix A: QTY_OVER_RECEIVED Decimal precision
# ---------------------------------------------------------------------------


def test_qty_over_received_exact_match_passes(isolated_rules_db: Path) -> None:
    invoice = _base_invoice(quantity="10.00")
    with backend_db.get_db() as conn:
        res = check_qty_over_received(conn, invoice)
    assert res["code"] == "QTY_OVER_RECEIVED"
    assert res["passed"] is True
    assert res["severity"] == "INFO"


def test_qty_over_received_below_received_passes(isolated_rules_db: Path) -> None:
    invoice = _base_invoice(quantity="8.50")
    with backend_db.get_db() as conn:
        res = check_qty_over_received(conn, invoice)
    assert res["passed"] is True
    assert res["severity"] == "INFO"


def test_qty_over_received_above_received_flags(isolated_rules_db: Path) -> None:
    invoice = _base_invoice(quantity="10.01")
    with backend_db.get_db() as conn:
        res = check_qty_over_received(conn, invoice)
    assert res["passed"] is False
    assert res["severity"] == "FLAG"


def test_qty_over_received_multiple_receipts_decimal_precision(
    isolated_rules_db: Path,
) -> None:
    # Receipts for POL-DEC-1 are '0.1' and '0.2' -> exact Decimal 0.3,
    # whereas binary float/SQLite REAL produces 0.30000000000000004.
    exact_invoice = _base_invoice(
        po_number="PO-DEC",
        description="Precision Chemical",
        quantity="0.3",
    )
    slightly_over_invoice = _base_invoice(
        po_number="PO-DEC",
        description="Precision Chemical",
        quantity="0.30000000000000004",
    )
    with backend_db.get_db() as conn:
        res_exact = check_qty_over_received(conn, exact_invoice)
        res_over = check_qty_over_received(conn, slightly_over_invoice)

    assert res_exact["passed"] is True
    assert res_exact["severity"] == "INFO"
    assert res_over["passed"] is False
    assert res_over["severity"] == "FLAG"


def test_qty_over_received_unmatched_po_line_preserves_existing_behavior(
    isolated_rules_db: Path,
) -> None:
    invoice = _base_invoice(description="Nonexistent Line Item", quantity="999.00")
    with backend_db.get_db() as conn:
        qty_res = check_qty_over_received(conn, invoice)
        price_res = check_price_mismatch(conn, invoice)
    assert qty_res["passed"] is True
    assert qty_res["severity"] == "INFO"
    assert price_res["passed"] is False
    assert price_res["severity"] == "FLAG"


# ---------------------------------------------------------------------------
# Fix B: BANK_CHANGED optional bank_account_last4 handling
# ---------------------------------------------------------------------------


def test_bank_changed_matching_suffix_passes(isolated_rules_db: Path) -> None:
    invoice = _base_invoice(bank_account_last4=" 4321 ")
    with backend_db.get_db() as conn:
        res = check_bank_changed(conn, invoice)
    assert res["passed"] is True
    assert res["severity"] == "INFO"


def test_bank_changed_different_suffix_flags(isolated_rules_db: Path) -> None:
    invoice = _base_invoice(bank_account_last4="9999")
    with backend_db.get_db() as conn:
        res = check_bank_changed(conn, invoice)
    assert res["passed"] is False
    assert res["severity"] == "FLAG"


@pytest.mark.parametrize("missing_value", [None, "", "   "])
def test_bank_changed_missing_invoice_suffix_passes(
    isolated_rules_db: Path,
    missing_value: Optional[str],
) -> None:
    invoice = _base_invoice(bank_account_last4=missing_value)
    with backend_db.get_db() as conn:
        res = check_bank_changed(conn, invoice)
        outcome = decide(run_rules(conn, invoice))
    assert res["passed"] is True
    assert res["severity"] == "INFO"
    assert outcome["decision"] == "AUTO_APPROVE"


def test_bank_changed_missing_invoice_suffix_does_not_mask_other_flags(
    isolated_rules_db: Path,
) -> None:
    invoice = _base_invoice(bank_account_last4=None, unit_price="105.00")
    with backend_db.get_db() as conn:
        bank_res = check_bank_changed(conn, invoice)
        outcome = decide(run_rules(conn, invoice))
    assert bank_res["passed"] is True
    assert outcome["decision"] == "FLAG"


def test_bank_changed_missing_vendor_suffix_passes(isolated_rules_db: Path) -> None:
    invoice = _base_invoice(
        vendor_name="Gamma No Bank Vendor",
        vendor_gstin="27AAACG1234F1Z5",
        bank_account_last4="1111",
    )
    with backend_db.get_db() as conn:
        res = check_bank_changed(conn, invoice)
    assert res["passed"] is True
    assert res["severity"] == "INFO"


def test_bank_changed_both_suffixes_missing_passes(isolated_rules_db: Path) -> None:
    invoice = _base_invoice(
        vendor_name="Gamma No Bank Vendor",
        vendor_gstin="27AAACG1234F1Z5",
        bank_account_last4=None,
    )
    with backend_db.get_db() as conn:
        res = check_bank_changed(conn, invoice)
    assert res["passed"] is True
    assert res["severity"] == "INFO"


# ---------------------------------------------------------------------------
# Fix C: Duplicate detection normalization
# ---------------------------------------------------------------------------


def test_duplicate_exact_case_and_whitespace_variants_reject_without_mutating_db(
    isolated_rules_db: Path,
) -> None:
    with backend_db.get_db() as conn:
        _seed_prior_invoice(
            conn,
            invoice_id="INV-PRIOR-1",
            vendor_gstin=" 27aabcu 9603r1zm ",
            invoice_number="  inv-2026-0001  ",
            invoice_date="2026-11-10",
            total="1180.00",
        )
        incoming = _base_invoice(
            invoice_id="INV-NEW-DUP",
            vendor_gstin="27AABCU9603R1ZM",
            invoice_number="INV-2026-0001",
            invoice_date="2026-11-10",
            unit_price="100.00",
            quantity="10.00",
        )
        exact_res = check_duplicate_exact(conn, incoming)
        possible_res = check_duplicate_possible(conn, incoming)
        outcome = decide(run_rules(conn, incoming))

        stored_prior = conn.execute(
            "SELECT vendor_gstin, invoice_number FROM invoices WHERE invoice_id = 'INV-PRIOR-1'"
        ).fetchone()

    assert exact_res["passed"] is False
    assert exact_res["severity"] == "REJECT"
    assert possible_res["passed"] is True
    assert outcome["decision"] == "REJECT"
    assert stored_prior["vendor_gstin"] == " 27aabcu 9603r1zm "
    assert stored_prior["invoice_number"] == "  inv-2026-0001  "


def test_duplicate_exact_incoming_whitespace_and_case_variant_matches_clean_prior(
    isolated_rules_db: Path,
) -> None:
    with backend_db.get_db() as conn:
        _seed_prior_invoice(
            conn,
            invoice_id="INV-PRIOR-CLEAN",
            vendor_gstin="27AABCU9603R1ZM",
            invoice_number="INV-2026-0002",
        )
        incoming = _base_invoice(
            invoice_id="INV-NEW-VAR",
            vendor_gstin=" 27aabcu 9603r1zm ",
            invoice_number=" inv-2026-0002 ",
        )
        exact_res = check_duplicate_exact(conn, incoming)
    assert exact_res["passed"] is False
    assert exact_res["severity"] == "REJECT"


def test_duplicate_exact_different_vendor_same_invoice_number_passes(
    isolated_rules_db: Path,
) -> None:
    with backend_db.get_db() as conn:
        _seed_prior_invoice(
            conn,
            invoice_id="INV-BETA-1",
            vendor_gstin="29AADCB2230M1Z2",
            invoice_number="SHARED-001",
        )
        incoming = _base_invoice(
            invoice_id="INV-ALPHA-1",
            vendor_gstin="27AABCU9603R1ZM",
            invoice_number="SHARED-001",
        )
        exact_res = check_duplicate_exact(conn, incoming)
    assert exact_res["passed"] is True
    assert exact_res["severity"] == "INFO"


def test_duplicate_exact_same_vendor_different_invoice_number_passes(
    isolated_rules_db: Path,
) -> None:
    with backend_db.get_db() as conn:
        _seed_prior_invoice(
            conn,
            invoice_id="INV-PRIOR-DIFF",
            vendor_gstin="27AABCU9603R1ZM",
            invoice_number="INV-2026-0010",
            invoice_date="2026-11-01",
        )
        incoming = _base_invoice(
            invoice_id="INV-NEW-DIFF",
            vendor_gstin="27AABCU9603R1ZM",
            invoice_number="INV-2026-0011",
            invoice_date="2026-11-10",
        )
        exact_res = check_duplicate_exact(conn, incoming)
        possible_res = check_duplicate_possible(conn, incoming)
    assert exact_res["passed"] is True
    assert possible_res["passed"] is True


def test_duplicate_possible_detects_gstin_case_whitespace_with_different_invoice_number(
    isolated_rules_db: Path,
) -> None:
    with backend_db.get_db() as conn:
        _seed_prior_invoice(
            conn,
            invoice_id="INV-PRIOR-POS",
            vendor_gstin=" 27aabcu 9603r1zm ",
            invoice_number="INV-2026-0100",
            invoice_date="2026-11-10",
            total="1180.00",
        )
        incoming = _base_invoice(
            invoice_id="INV-NEW-POS",
            vendor_gstin="27AABCU9603R1ZM",
            invoice_number="INV-2026-0101",
            invoice_date="2026-11-10",
            unit_price="100.00",
            quantity="10.00",
        )
        exact_res = check_duplicate_exact(conn, incoming)
        possible_res = check_duplicate_possible(conn, incoming)
    assert exact_res["passed"] is True
    assert possible_res["passed"] is False
    assert possible_res["severity"] == "FLAG"


def test_duplicate_checks_ignore_self_invoice_id(isolated_rules_db: Path) -> None:
    with backend_db.get_db() as conn:
        _seed_prior_invoice(
            conn,
            invoice_id="INV-SELF-1",
            vendor_gstin="27AABCU9603R1ZM",
            invoice_number="INV-SELF-NUM",
            invoice_date="2026-11-10",
            total="1180.00",
        )
        same_invoice = _base_invoice(
            invoice_id="INV-SELF-1",
            vendor_gstin="27AABCU9603R1ZM",
            invoice_number="INV-SELF-NUM",
            invoice_date="2026-11-10",
            unit_price="100.00",
            quantity="10.00",
        )
        assert check_duplicate_exact(conn, same_invoice)["passed"] is True
        assert check_duplicate_possible(conn, same_invoice)["passed"] is True


# ---------------------------------------------------------------------------
# Financial Policy Boundary Tests (Decimal accuracy, no policy changes)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("unit_price", "expected_passed", "expected_decision"),
    [
        ("102.00", True, "AUTO_APPROVE"),
        ("102.01", False, "FLAG"),
        ("102.50", False, "FLAG"),
    ],
)
def test_price_variance_policy_boundaries(
    isolated_rules_db: Path,
    unit_price: str,
    expected_passed: bool,
    expected_decision: str,
) -> None:
    invoice = _base_invoice(unit_price=unit_price)
    with backend_db.get_db() as conn:
        price_res = check_price_mismatch(conn, invoice)
        outcome = decide(run_rules(conn, invoice))
    assert price_res["passed"] is expected_passed
    assert outcome["decision"] == expected_decision


@pytest.mark.parametrize(
    ("total", "decision", "expected_approver"),
    [
        (str(Decimal("50000.00")), "AUTO_APPROVE", "AP_EXECUTIVE"),
        (str(Decimal("50000.01")), "AUTO_APPROVE", "FINANCE_MANAGER"),
        (str(Decimal("200000.00")), "AUTO_APPROVE", "FINANCE_MANAGER"),
        (str(Decimal("200000.01")), "AUTO_APPROVE", "FINANCE_HEAD"),
        (str(Decimal("50000.00")), "FLAG", "AP_EXECUTIVE"),
        (str(Decimal("50000.01")), "FLAG", "FINANCE_MANAGER"),
        (str(Decimal("200000.00")), "FLAG", "FINANCE_MANAGER"),
        (str(Decimal("200000.01")), "FLAG", "FINANCE_HEAD"),
        (str(Decimal("10000.00")), "REJECT", None),
    ],
)
def test_approval_routing_policy_thresholds(
    total: str,
    decision: str,
    expected_approver: Optional[str],
) -> None:
    assert route_approver(total, decision) == expected_approver
