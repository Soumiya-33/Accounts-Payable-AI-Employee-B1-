"""Regression tests for processor summary persistence and repeat /process behavior."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest

from backend import db as backend_db
from backend import load_data as backend_load_data
from backend import main as backend_main
from backend.services import processor

TRUTH_DIR = Path(__file__).resolve().parent.parent / "data" / "truth"
INVOICES_DIR = Path(__file__).resolve().parent.parent / "data" / "invoices"


def _load_truth_payload(name: str) -> dict:
    return json.loads((TRUTH_DIR / name).read_text(encoding="utf-8"))


@pytest.fixture()
def temp_backend_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point backend DB and uploads to isolated tmp_path without touching data/."""
    db_path = tmp_path / "test_ap.db"
    upload_dir = tmp_path / "uploads"
    monkeypatch.setattr(backend_db, "DATABASE_PATH", db_path)
    monkeypatch.setattr(backend_main, "UPLOAD_DIR", upload_dir)
    monkeypatch.delenv("DISABLE_SUMMARIES", raising=False)
    backend_db.init_db()
    backend_load_data.load_all_data()
    return db_path


def _seed_uploaded_invoice(conn, invoice_id: str, file_name: str) -> None:
    conn.execute(
        """
        INSERT INTO invoices (invoice_id, file_name, stored_path, uploaded_at, status)
        VALUES (?, ?, ?, '2026-12-01T00:00:00+00:00', 'UPLOADED')
        """,
        (invoice_id, file_name, f"/tmp/{invoice_id}.pdf"),
    )


def test_process_invoice_when_summary_generation_succeeds(
    temp_backend_env: Path,
) -> None:
    payload = _load_truth_payload("invoice_0029.json")
    payload["invoice_id"] = "INV-TEST-0029"

    with backend_db.get_db() as conn:
        _seed_uploaded_invoice(conn, "INV-TEST-0029", "invoice_0029.pdf")

        with (
            patch("extraction.summaries.summarize_case", return_value="AI flagged price summary."),
            patch(
                "extraction.summaries.draft_vendor_email",
                return_value="Subject: Price Check\n\nPlease verify unit price.",
            ),
        ):
            res = processor.process_invoice(conn, payload)

        assert res["invoice_id"] == "INV-TEST-0029"
        assert res["decision"] == "FLAG"
        assert res["status"] == "NEEDS_REVIEW"
        assert res["summary_text"] == "AI flagged price summary."
        assert res["email_draft"] == "Subject: Price Check\n\nPlease verify unit price."

        audit_types = [
            r["event_type"]
            for r in conn.execute(
                "SELECT event_type FROM audit_log WHERE invoice_id = ? ORDER BY audit_id",
                ("INV-TEST-0029",),
            ).fetchall()
        ]
        assert "summary_generated" in audit_types


def test_process_invoice_when_summary_generation_fails(
    temp_backend_env: Path,
) -> None:
    payload = _load_truth_payload("invoice_0029.json")
    payload["invoice_id"] = "INV-TEST-FAILSUM"

    with backend_db.get_db() as conn:
        _seed_uploaded_invoice(conn, "INV-TEST-FAILSUM", "invoice_0029.pdf")

        # Case 1: summarize/draft functions raise inside _generate_texts
        with (
            patch("extraction.summaries.summarize_case", side_effect=RuntimeError("boom")),
            patch("extraction.summaries.draft_vendor_email", side_effect=RuntimeError("boom")),
        ):
            res = processor.process_invoice(conn, payload)

        assert res["decision"] == "FLAG"
        assert res["status"] == "NEEDS_REVIEW"
        assert res["summary_text"]  # deterministic fallback reason saved on invoices row
        assert res["email_draft"] is None

    # Case 2: _generate_texts or saving raises into the outer try/except handler
    payload2 = _load_truth_payload("invoice_0001.json")
    payload2["invoice_id"] = "INV-TEST-OUTERFAIL"
    with backend_db.get_db() as conn:
        _seed_uploaded_invoice(conn, "INV-TEST-OUTERFAIL", "invoice_0001.pdf")

        with patch.object(processor, "_generate_texts", side_effect=RuntimeError("unexpected")):
            res2 = processor.process_invoice(conn, payload2)

        assert res2["decision"] == "AUTO_APPROVE"
        assert res2["status"] == "PROCESSED"
        assert res2["summary_text"] == "All validation rules passed."
        assert res2["email_draft"] is None


def test_process_invoice_when_summaries_disabled(
    temp_backend_env: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DISABLE_SUMMARIES", "1")
    payload = _load_truth_payload("invoice_0001.json")
    payload["invoice_id"] = "INV-TEST-DISABLED"

    with backend_db.get_db() as conn:
        _seed_uploaded_invoice(conn, "INV-TEST-DISABLED", "invoice_0001.pdf")
        res = processor.process_invoice(conn, payload)

        assert res["decision"] == "AUTO_APPROVE"
        assert res["status"] == "PROCESSED"
        assert res["summary_text"] == "All validation rules passed."
        assert res["email_draft"] is None

        summary_events = conn.execute(
            "SELECT COUNT(*) FROM audit_log WHERE invoice_id = ? AND event_type = 'summary_generated'",
            ("INV-TEST-DISABLED",),
        ).fetchone()[0]
        assert summary_events == 0


def test_repeat_process_returns_existing_result_without_duplicates(
    temp_backend_env: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DISABLE_SUMMARIES", "1")
    pdf_bytes = (INVOICES_DIR / "invoice_0029.pdf").read_bytes()
    truth_payload = _load_truth_payload("invoice_0029.json")

    def fake_extract(row):
        return {
            **truth_payload,
            "invoice_id": row["invoice_id"],
            "file_name": row["file_name"],
        }

    with (
        patch.object(backend_main, "extract_for_invoice", side_effect=fake_extract) as mock_extract,
        TestClient(backend_main.app) as client,
    ):
        upload_resp = client.post(
            "/invoices/upload",
            files={"file": ("invoice_0029.pdf", pdf_bytes, "application/pdf")},
        )
        assert upload_resp.status_code == 201
        invoice_id = upload_resp.json()["invoice_id"]

        first = client.post(f"/invoices/{invoice_id}/process")
        assert first.status_code == 200
        first_json = first.json()
        assert first_json["invoice_id"] == invoice_id
        assert first_json["decision"] == "FLAG"
        assert first_json["status"] == "NEEDS_REVIEW"
        assert first_json["summary_text"]

        with backend_db.get_db() as conn:
            decisions_before = conn.execute(
                "SELECT COUNT(*) FROM decisions WHERE invoice_id = ?",
                (invoice_id,),
            ).fetchone()[0]
            audits_before = conn.execute(
                "SELECT COUNT(*) FROM audit_log WHERE invoice_id = ?",
                (invoice_id,),
            ).fetchone()[0]

        second = client.post(f"/invoices/{invoice_id}/process")
        assert second.status_code == 200
        second_json = second.json()

        assert second_json == first_json
        assert mock_extract.call_count == 1

        with backend_db.get_db() as conn:
            decisions_after = conn.execute(
                "SELECT COUNT(*) FROM decisions WHERE invoice_id = ?",
                (invoice_id,),
            ).fetchone()[0]
            audits_after = conn.execute(
                "SELECT COUNT(*) FROM audit_log WHERE invoice_id = ?",
                (invoice_id,),
            ).fetchone()[0]

        assert decisions_before == 1
        assert decisions_after == 1
        assert audits_after == audits_before


def test_process_missing_invoice_returns_404(temp_backend_env: Path) -> None:
    with TestClient(backend_main.app) as client:
        resp = client.post("/invoices/INV-DOES-NOT-EXIST/process")

    assert resp.status_code == 404
    body = resp.json()
    assert body["code"] == "INVOICE_NOT_FOUND"
    assert "detail" in body
