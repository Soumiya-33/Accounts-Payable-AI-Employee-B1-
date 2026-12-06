"""Regression tests for strict approval-tier gating and persistent SQLite/upload storage."""

from __future__ import annotations

from decimal import Decimal
import json
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest

from backend import db as backend_db
from backend import load_data as backend_load_data
from backend import main as backend_main

INVOICES_DIR = Path(__file__).resolve().parent.parent / "data" / "invoices"
TRUTH_DIR = Path(__file__).resolve().parent.parent / "data" / "truth"


def _seed_exact_total_po(conn, total_str: str, po_number: str = "PO-GATE-1") -> dict:
    """Create deterministic vendor/PO/receipt records whose tax-inclusive total matches total_str."""
    total_dec = Decimal(total_str)
    # Use 0.00 tax rate so unit_price == subtotal == total with exact 2dp math.
    conn.execute(
        """
        INSERT OR IGNORE INTO vendors (vendor_id, name, gstin, is_msme, payment_terms_days, bank_last4, email)
        VALUES ('VGATE', 'Gate Test Engineering Pvt Ltd', '27AAACG9999K1Z1', 0, 30, '7788', 'gate@example.invalid')
        """
    )
    conn.execute(
        "INSERT OR REPLACE INTO purchase_orders (po_number, vendor_id) VALUES (?, 'VGATE')",
        (po_number,),
    )
    conn.execute(
        """
        INSERT OR REPLACE INTO purchase_order_lines (
            po_line_id, po_number, description, quantity, unit_price, total_amount, gst_rate
        )
        VALUES (?, ?, 'Precision Assembly', '1', ?, ?, '0.00')
        """,
        (f"POL-{po_number}", po_number, str(total_dec), str(total_dec)),
    )
    conn.execute(
        """
        INSERT OR REPLACE INTO receipts (
            receipt_id, po_number, po_line_id, description, quantity_received, received_date
        )
        VALUES (?, ?, ?, 'Precision Assembly', '1', '2026-11-05')
        """,
        (f"REC-{po_number}", po_number, f"POL-{po_number}"),
    )
    return {
        "vendor_name": "Gate Test Engineering Pvt Ltd",
        "vendor_gstin": "27AAACG9999K1Z1",
        "invoice_number": f"GATE-{po_number}",
        "invoice_date": "2026-11-10",
        "due_date": "2026-12-20",
        "po_number": po_number,
        "line_items": [
            {
                "description": "Precision Assembly",
                "quantity": "1",
                "unit_price": str(total_dec),
                "tax_rate": "0.00",
                "line_total": str(total_dec),
            }
        ],
        "subtotal": str(total_dec),
        "tax_amount": "0.00",
        "total": str(total_dec),
        "bank_account_last4": "7788",
        "currency": "INR",
        "field_confidence": {
            "invoice_number": 1.0,
            "vendor_gstin": 1.0,
            "po_number": 1.0,
            "total": 1.0,
        },
        "grounding": {
            "invoice_number": True,
            "vendor_gstin": True,
            "po_number": True,
            "total": True,
        },
        "evidence": {},
        "extraction_warnings": [],
    }


def _upload_and_process(client: TestClient, payload: dict) -> tuple[str, dict]:
    pdf_bytes = (INVOICES_DIR / "invoice_0001.pdf").read_bytes()
    up = client.post(
        "/invoices/upload",
        files={"file": ("sample.pdf", pdf_bytes, "application/pdf")},
    )
    assert up.status_code == 201
    inv_id = up.json()["invoice_id"]
    full_payload = {**payload, "invoice_id": inv_id, "file_name": "sample.pdf"}
    with patch("backend.main.extract_for_invoice", return_value=full_payload):
        proc = client.post(f"/invoices/{inv_id}/process")
    assert proc.status_code == 200
    return inv_id, proc.json()


# ---------------------------------------------------------------------------
# Task 1 & 3: Strict Approval Threshold Gating Workflows
# ---------------------------------------------------------------------------


def test_50000_auto_approve_workflow_completes_without_manager_gate(
    api_client: TestClient,
) -> None:
    with backend_db.get_db() as conn:
        payload = _seed_exact_total_po(conn, "50000.00", po_number="PO-50K")

    inv_id, body = _upload_and_process(api_client, payload)
    assert body["decision"] == "AUTO_APPROVE"
    assert body["required_approver"] == "AP_EXECUTIVE"
    assert body["status"] == "PROCESSED"

    events = [e["event_type"] for e in api_client.get(f"/audit/{inv_id}").json()["events"]]
    assert "payment_scheduled" in events
    assert "payment_schedule_recommended" not in events

    assert (
        api_client.post(
            f"/invoices/{inv_id}/send-email",
            json={"email_type": "APPROVAL_NOTIFICATION"},
        ).status_code
        == 200
    )
    assert (
        api_client.post(
            f"/invoices/{inv_id}/send-email",
            json={"email_type": "PAYMENT_SCHEDULED"},
        ).status_code
        == 200
    )


@pytest.mark.parametrize(
    ("total_str", "expected_approver", "reviewer_name"),
    [
        ("50000.01", "FINANCE_MANAGER", "R. Sharma (Finance Manager)"),
        ("200000.00", "FINANCE_MANAGER", "R. Sharma (Finance Manager)"),
        ("200000.01", "FINANCE_HEAD", "N. Iyer (Finance Head)"),
    ],
)
def test_above_50k_auto_approve_requires_human_approval_before_payment_scheduling(
    api_client: TestClient,
    total_str: str,
    expected_approver: str,
    reviewer_name: str,
) -> None:
    with backend_db.get_db() as conn:
        payload = _seed_exact_total_po(conn, total_str, po_number=f"PO-{total_str.replace('.', '')}")

    inv_id, body = _upload_and_process(api_client, payload)

    # Rule decision stays AUTO_APPROVE, but workflow gates in NEEDS_REVIEW.
    assert body["decision"] == "AUTO_APPROVE"
    assert body["required_approver"] == expected_approver
    assert body["status"] == "NEEDS_REVIEW"
    assert body["payment_schedule"] is not None

    # Before approval: only recommendation audit event exists; no payment_scheduled.
    events_before = [e["event_type"] for e in api_client.get(f"/audit/{inv_id}").json()["events"]]
    assert "payment_schedule_recommended" in events_before
    assert "payment_scheduled" not in events_before

    # Pending approval notifications are allowed in NEEDS_REVIEW, while
    # PAYMENT_SCHEDULED remains blocked until approved (PAID_SCHEDULED).
    notif = api_client.post(
        f"/invoices/{inv_id}/send-email",
        json={"email_type": "APPROVAL_NOTIFICATION"},
    )
    assert notif.status_code == 200
    assert notif.json()["email_status"] == "SIMULATED"
    assert expected_approver in notif.json()["body"]

    blocked_pay = api_client.post(
        f"/invoices/{inv_id}/send-email",
        json={"email_type": "PAYMENT_SCHEDULED"},
    )
    assert blocked_pay.status_code == 409
    assert blocked_pay.json()["code"] == "INVALID_STATE"

    # Authorized approval moves invoice to PAID_SCHEDULED and logs payment_scheduled.
    rev = api_client.post(
        f"/invoices/{inv_id}/review",
        json={"reviewer": reviewer_name, "outcome": "APPROVE", "comment": "Approved within slab"},
    )
    assert rev.status_code == 201
    assert rev.json()["status"] == "PAID_SCHEDULED"

    detail = api_client.get(f"/invoices/{inv_id}").json()
    assert detail["decision"]["decision"] == "AUTO_APPROVE"
    assert detail["decision"]["required_approver"] == expected_approver
    assert detail["status"] == "PAID_SCHEDULED"

    events_after = [e["event_type"] for e in api_client.get(f"/audit/{inv_id}").json()["events"]]
    assert events_after.index("payment_schedule_recommended") < events_after.index("review_recorded")
    assert events_after.index("review_recorded") < events_after.index("payment_scheduled")

    # Payment emails succeed only after approval.
    assert (
        api_client.post(
            f"/invoices/{inv_id}/send-email",
            json={"email_type": "PAYMENT_SCHEDULED"},
        ).status_code
        == 200
    )
    post_approval_notif = api_client.post(
        f"/invoices/{inv_id}/send-email",
        json={"email_type": "APPROVAL_NOTIFICATION"},
    )
    assert post_approval_notif.status_code == 200
    assert "approved" in post_approval_notif.json()["subject"].lower()


def test_flag_invoice_cannot_be_payment_scheduled_before_approval(
    api_client: TestClient,
) -> None:
    payload = json.loads((TRUTH_DIR / "invoice_0029.json").read_text(encoding="utf-8"))
    inv_id, body = _upload_and_process(api_client, payload)

    assert body["decision"] == "FLAG"
    assert body["status"] == "NEEDS_REVIEW"

    events_before = [e["event_type"] for e in api_client.get(f"/audit/{inv_id}").json()["events"]]
    assert "payment_schedule_recommended" in events_before
    assert "payment_scheduled" not in events_before

    assert (
        api_client.post(
            f"/invoices/{inv_id}/send-email",
            json={"email_type": "APPROVAL_NOTIFICATION"},
        ).status_code
        == 200
    )
    assert (
        api_client.post(
            f"/invoices/{inv_id}/send-email",
            json={"email_type": "PAYMENT_SCHEDULED"},
        ).status_code
        == 409
    )

    rev = api_client.post(
        f"/invoices/{inv_id}/review",
        json={"reviewer": "AP Reviewer", "outcome": "APPROVE", "comment": "Price variance accepted"},
    )
    assert rev.status_code == 201
    assert rev.json()["status"] == "PAID_SCHEDULED"

    events_after = [e["event_type"] for e in api_client.get(f"/audit/{inv_id}").json()["events"]]
    assert "payment_scheduled" in events_after


def test_reject_invoice_cannot_enter_payment_workflow(api_client: TestClient) -> None:
    # Seed invoice_0001 as the prior invoice so invoice_0040 triggers DUPLICATE_EXACT -> REJECT.
    prior = json.loads((TRUTH_DIR / "invoice_0001.json").read_text(encoding="utf-8"))
    dup = json.loads((TRUTH_DIR / "invoice_0040.json").read_text(encoding="utf-8"))

    _upload_and_process(api_client, prior)
    dup_id, body = _upload_and_process(api_client, dup)

    assert body["decision"] == "REJECT"
    assert body["status"] == "REJECTED"
    assert body["required_approver"] is None
    assert body["payment_schedule"] is None

    events = [e["event_type"] for e in api_client.get(f"/audit/{dup_id}").json()["events"]]
    assert "payment_scheduled" not in events
    assert "payment_schedule_recommended" not in events

    assert (
        api_client.post(
            f"/invoices/{dup_id}/review",
            json={"reviewer": "Reviewer", "outcome": "APPROVE"},
        ).status_code
        == 409
    )
    for email_type in ("APPROVAL_NOTIFICATION", "CORRECTION_REQUEST", "PAYMENT_SCHEDULED"):
        assert (
            api_client.post(
                f"/invoices/{dup_id}/send-email",
                json={"email_type": email_type},
            ).status_code
            == 409
        )


def test_human_rejected_invoice_blocks_payment_scheduled_email(
    api_client: TestClient,
) -> None:
    payload = json.loads((TRUTH_DIR / "invoice_0029.json").read_text(encoding="utf-8"))
    inv_id, _ = _upload_and_process(api_client, payload)

    rej = api_client.post(
        f"/invoices/{inv_id}/review",
        json={"reviewer": "Finance Manager", "outcome": "REJECT", "comment": "Denied"},
    )
    assert rej.status_code == 201
    assert rej.json()["status"] == "REJECTED"

    resp = api_client.post(
        f"/invoices/{inv_id}/send-email",
        json={"email_type": "PAYMENT_SCHEDULED"},
    )
    assert resp.status_code == 409
    assert resp.json()["code"] == "INVALID_STATE"


def test_send_email_defense_in_depth_blocks_unapproved_elevated_processed_row(
    api_client: TestClient,
) -> None:
    with backend_db.get_db() as conn:
        payload = _seed_exact_total_po(conn, "56000.00", po_number="PO-56K-DEF")
    inv_id, _ = _upload_and_process(api_client, payload)

    with backend_db.get_db() as conn:
        conn.execute("UPDATE invoices SET status = 'PROCESSED' WHERE invoice_id = ?", (inv_id,))

    for email_type in ("PAYMENT_SCHEDULED", "APPROVAL_NOTIFICATION"):
        resp = api_client.post(
            f"/invoices/{inv_id}/send-email",
            json={"email_type": email_type},
        )
        assert resp.status_code == 409
        assert resp.json()["code"] == "INVALID_STATE"


# ---------------------------------------------------------------------------
# Task 2 & 3: Persistence Across Reconnection & App Reinitialization
# ---------------------------------------------------------------------------


def test_invoices_audit_and_uploaded_files_survive_reconnection_and_reinit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    persistent_root = tmp_path / "var_data"
    db_path = persistent_root / "ap_employee.db"
    upload_dir = persistent_root / "uploads"

    monkeypatch.setenv("DATABASE_PATH", str(db_path))
    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))
    monkeypatch.setenv("DISABLE_SUMMARIES", "1")
    monkeypatch.setattr(backend_db, "DATABASE_PATH", db_path)
    monkeypatch.setattr(backend_main, "UPLOAD_DIR", upload_dir)

    pdf_bytes = (INVOICES_DIR / "invoice_0004.pdf").read_bytes()
    truth_0004 = json.loads((TRUTH_DIR / "invoice_0004.json").read_text(encoding="utf-8"))

    # Boot 1: cold start seeds vendors, uploads invoice_0004, processes it.
    with TestClient(backend_main.app) as client1:
        assert client1.get("/health").json()["vendors_loaded"] == 10
        up = client1.post(
            "/invoices/upload",
            files={"file": ("invoice_0004.pdf", pdf_bytes, "application/pdf")},
        )
        assert up.status_code == 201
        inv_id = up.json()["invoice_id"]

        with patch(
            "backend.main.extract_for_invoice",
            return_value={**truth_0004, "invoice_id": inv_id},
        ):
            proc = client1.post(f"/invoices/{inv_id}/process")
        assert proc.status_code == 200
        assert proc.json()["decision"] == "AUTO_APPROVE"
        assert proc.json()["required_approver"] == "FINANCE_MANAGER"
        assert proc.json()["status"] == "NEEDS_REVIEW"

    # Simulate app restart / reinitialization against the same persistent storage.
    backend_db.init_db()
    assert backend_load_data.seed_if_empty() is False

    # Boot 2: fresh TestClient lifespan starts up against the same DB & upload dir.
    with TestClient(backend_main.app) as client2:
        health = client2.get("/health")
        assert health.status_code == 200
        assert health.json()["vendors_loaded"] == 10

        listed = client2.get("/invoices?page=1&page_size=20")
        assert listed.status_code == 200
        assert listed.json()["total_items"] == 1
        assert listed.json()["items"][0]["invoice_id"] == inv_id

        detail = client2.get(f"/invoices/{inv_id}")
        assert detail.status_code == 200
        assert detail.json()["extraction"]["total"] == "56000.00"
        assert detail.json()["decision"]["decision"] == "AUTO_APPROVE"

        audit = client2.get(f"/audit/{inv_id}")
        assert audit.status_code == 200
        event_types = [e["event_type"] for e in audit.json()["events"]]
        assert "invoice_uploaded" in event_types
        assert "payment_schedule_recommended" in event_types

    stored_pdf = upload_dir / f"{inv_id}.pdf"
    assert stored_pdf.is_file()
    assert stored_pdf.read_bytes() == pdf_bytes


def test_resolve_storage_path_handles_relative_and_absolute_env_paths(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CUSTOM_REL_DB", "data/custom_local.db")
    rel = backend_db.resolve_storage_path("CUSTOM_REL_DB", tmp_path / "fallback.db")
    assert rel == backend_db.BASE_DIR / "data" / "custom_local.db"

    abs_target = tmp_path / "var" / "ap_employee.db"
    monkeypatch.setenv("CUSTOM_ABS_DB", str(abs_target))
    resolved_abs = backend_db.resolve_storage_path("CUSTOM_ABS_DB", tmp_path / "fallback.db")
    assert resolved_abs == abs_target
