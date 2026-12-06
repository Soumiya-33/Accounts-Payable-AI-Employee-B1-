"""End-to-end tests across all 40 synthetic invoices against ground_truth.json."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend import db as backend_db
from backend import eval_ground_truth

ROOT = Path(__file__).resolve().parent.parent
INVOICES_DIR = ROOT / "data" / "invoices"
TRUTH_DIR = ROOT / "data" / "truth"


def _stub_extract_invoice(stored_path: str, invoice_id: str | None = None, file_name: str | None = None) -> dict:
    target_name = Path(file_name or stored_path).with_suffix(".json").name
    payload = json.loads((TRUTH_DIR / target_name).read_text(encoding="utf-8"))
    if invoice_id:
        payload["invoice_id"] = invoice_id
    if file_name:
        payload["file_name"] = file_name
    return payload


def test_end_to_end_40_invoices_match_ground_truth_and_keep_real_db_untouched(
    api_client: TestClient,
) -> None:
    expected = eval_ground_truth.load_expected()
    assert len(expected) == 40

    mismatches: list[tuple[str, str, list[str], str, list[str]]] = []

    with patch("extraction.reader.extract_invoice", side_effect=_stub_extract_invoice):
        for entry in expected:
            file_name = entry["file_name"]
            pdf_bytes = (INVOICES_DIR / file_name).read_bytes()

            up = api_client.post(
                "/invoices/upload",
                files={"file": (file_name, pdf_bytes, "application/pdf")},
            )
            assert up.status_code == 201, f"Upload failed for {file_name}: {up.text}"
            invoice_id = up.json()["invoice_id"]

            proc = api_client.post(f"/invoices/{invoice_id}/process")
            assert proc.status_code == 200, f"Process failed for {file_name}: {proc.text}"
            body = proc.json()

            exp_dec = entry["expected_decision"]
            exp_codes = sorted(entry["expected_codes"])
            got_codes = sorted(r["code"] for r in body["rule_results"] if not r["passed"])

            if body["decision"] != exp_dec or got_codes != exp_codes:
                mismatches.append((file_name, exp_dec, exp_codes, body["decision"], got_codes))

    assert mismatches == [], f"Ground-truth mismatches found: {mismatches}"

    stats = api_client.get("/stats")
    assert stats.status_code == 200
    stats_body = stats.json()
    assert stats_body["total_invoices"] == 40
    assert stats_body["by_decision"] == {
        "AUTO_APPROVE": 28,
        "FLAG": 11,
        "REJECT": 1,
    }


def test_eval_ground_truth_reports_failed_invoices_explicitly(
    api_client: TestClient,
    capsys,
    monkeypatch,
) -> None:
    sample_entries = eval_ground_truth.load_expected()[:2]
    monkeypatch.setattr(eval_ground_truth, "RETRIES", 0)
    monkeypatch.setattr(eval_ground_truth, "load_expected", lambda: sample_entries)
    monkeypatch.setattr(eval_ground_truth, "TestClient", lambda *a, **kw: api_client)

    def _fail_second(stored_path: str, invoice_id: str | None = None, file_name: str | None = None) -> dict:
        if file_name == sample_entries[1]["file_name"]:
            return {
                **_stub_extract_invoice(stored_path, invoice_id=invoice_id, file_name=file_name),
                "extraction_warnings": ["Extraction failed: simulated failure."],
            }
        return _stub_extract_invoice(stored_path, invoice_id=invoice_id, file_name=file_name)

    with patch("extraction.reader.extract_invoice", side_effect=_fail_second):
        eval_ground_truth.main()

    out = capsys.readouterr().out
    assert "Total 2 | correct 1 | wrong 1 | accuracy 50.0%" in out
    assert sample_entries[1]["file_name"] in out
    assert "ERROR" in out

    # Confirm real demo DB remains untouched by isolated E2E test execution.
    assert backend_db.DATABASE_PATH != ROOT / "data" / "ap_employee.db"
