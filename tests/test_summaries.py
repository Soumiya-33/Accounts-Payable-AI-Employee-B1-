"""Offline unit tests for extraction.summaries (mocked LLM, tmp_path cache)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from extraction.llm import LLMError
from extraction import summaries

TRUTH_DIR = Path("data/truth")

ALL_RULE_CODES = (
    "PRICE_MISMATCH",
    "QTY_OVER_RECEIVED",
    "DUPLICATE_EXACT",
    "DUPLICATE_POSSIBLE",
    "VENDOR_UNKNOWN",
    "PO_MISSING",
    "GSTIN_FORMAT",
    "MATHS_ERROR",
    "BANK_CHANGED",
    "LOW_CONFIDENCE",
    "CUSTOM_UNKNOWN_RULE",
)


def _sample_invoice() -> dict[str, Any]:
    return json.loads((TRUTH_DIR / "invoice_0001.json").read_text(encoding="utf-8"))


def _sample_decision(
    code: str = "PRICE_MISMATCH",
    severity: str = "FLAG",
    message: str = "Unit price 350.00 exceeds PO price 320.00.",
    decision: str = "FLAG",
) -> dict[str, Any]:
    return {
        "invoice_id": "INV-DEMO-0001",
        "decision": decision,
        "status": "NEEDS_REVIEW",
        "reasons": ["ignored plain reason"],
        "rule_results": [
            {
                "code": code,
                "passed": False,
                "severity": severity,
                "message": message,
            }
        ],
        "required_approver": "AP_EXECUTIVE",
        "payment_schedule": None,
    }


@pytest.fixture(autouse=True)
def _isolated_summary_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Ensure tests never touch the real data/cache directory."""
    cache_dir = tmp_path / "cache"
    monkeypatch.setattr(summaries, "CACHE_DIR", cache_dir)
    return cache_dir


def test_good_ai_answers_are_returned_for_all_three_functions() -> None:
    """Verify valid fact-grounded AI replies are returned verbatim."""
    inv = _sample_invoice()
    dec = _sample_decision()

    ai_summary = (
        "Invoice KIC/2026/1001 from Kaveri Industrial Components Pvt Ltd for INR 18880.00 "
        "was flagged for PRICE_MISMATCH (350.00 vs 320.00). Please review as AP_EXECUTIVE."
    )
    ai_email = (
        "Subject: Price Discrepancy on Invoice KIC/2026/1001\n\n"
        "Dear Kaveri Industrial Components Pvt Ltd,\n\n"
        "For invoice KIC/2026/1001 (INR 18880.00), unit price 350.00 differs from PO price 320.00. "
        "Please send a corrected invoice or credit note.\n\nRegards,\nAP Team"
    )
    ai_reminder = (
        "Reminder: Invoice KIC/2026/1001 from Kaveri Industrial Components Pvt Ltd (INR 18880.00) "
        "requires AP_EXECUTIVE review for PRICE_MISMATCH."
    )

    with patch("extraction.summaries.ask_llm", return_value=ai_summary):
        assert summaries.summarize_case(inv, dec) == ai_summary

    with patch("extraction.summaries.ask_llm", return_value=ai_email):
        email = summaries.draft_vendor_email(inv, dec)
        assert email == ai_email
        assert email.startswith("Subject:")

    with patch("extraction.summaries.ask_llm", return_value=ai_reminder):
        assert summaries.draft_approver_reminder(inv, dec) == ai_reminder


def test_invented_number_or_date_falls_back_to_template_and_is_not_cached() -> None:
    """Verify unsupported numbers or dates trigger template fallback without caching."""
    inv = _sample_invoice()
    dec = _sample_decision()

    bad_num_reply = "Invoice KIC/2026/1001 has a bogus discrepancy of INR 99999.00."
    with patch("extraction.summaries.ask_llm", return_value=bad_num_reply):
        out = summaries.summarize_case(inv, dec)

    assert "99999" not in out
    assert "PRICE_MISMATCH" in out
    assert list(summaries.CACHE_DIR.glob("*.json")) == []

    bad_date_reply = "Invoice KIC/2026/1001 must be fixed by 2029-12-31."
    with patch("extraction.summaries.ask_llm", return_value=bad_date_reply):
        out_date = summaries.summarize_case(inv, dec)

    assert "2029-12-31" not in out_date
    assert "PRICE_MISMATCH" in out_date
    assert list(summaries.CACHE_DIR.glob("*.json")) == []


def test_llm_error_empty_and_fenced_answers_fall_back_without_caching() -> None:
    """Verify LLMError, empty responses, and code fences all fall back cleanly."""
    inv = _sample_invoice()
    dec = _sample_decision()

    err = LLMError("MISSING_API_KEY", "secret-key-never-shown", provider="gemini")
    with patch("extraction.summaries.ask_llm", side_effect=err):
        summary = summaries.summarize_case(inv, dec)
        email = summaries.draft_vendor_email(inv, dec)
        reminder = summaries.draft_approver_reminder(inv, dec)

    assert "secret-key-never-shown" not in summary
    assert "PRICE_MISMATCH" in summary
    assert email.startswith("Subject:")
    assert "\n\n" in email
    assert "KIC/2026/1001" in reminder
    assert list(summaries.CACHE_DIR.glob("*.json")) == []

    for bad_reply in ("   ", "```text\nInvoice KIC/2026/1001\n```", "No subject line body"):
        with patch("extraction.summaries.ask_llm", return_value=bad_reply):
            email_out = summaries.draft_vendor_email(inv, dec)
            assert email_out.startswith("Subject:")
            assert "\n\n" in email_out

    assert list(summaries.CACHE_DIR.glob("*.json")) == []


def test_missing_keys_and_null_required_approver_are_tolerated() -> None:
    """Verify sparse invoice/decision dicts with null approver and schedule work."""
    sparse_invoice: dict[str, Any] = {"invoice_id": "INV-DEMO-0099"}
    sparse_decision: dict[str, Any] = {
        "decision": "FLAG",
        "required_approver": None,
        "payment_schedule": None,
        "rule_results": [
            {"code": "PO_MISSING", "passed": False, "severity": "FLAG", "message": "PO missing."}
        ],
    }

    with patch("extraction.summaries.ask_llm", side_effect=LLMError("TIMEOUT", "timeout")):
        summary = summaries.summarize_case(sparse_invoice, sparse_decision)
        email = summaries.draft_vendor_email(sparse_invoice, sparse_decision)
        reminder = summaries.draft_approver_reminder(sparse_invoice)

    assert "INV-DEMO-0099" in summary
    assert email.startswith("Subject:")
    assert "INV-DEMO-0099" in reminder


@pytest.mark.parametrize("rule_code", ALL_RULE_CODES)
def test_fallback_templates_render_for_all_rule_codes(rule_code: str) -> None:
    """Verify every required rule code and generic fallback render cleanly."""
    inv = _sample_invoice()
    severity = "REJECT" if rule_code == "DUPLICATE_EXACT" else "FLAG"
    dec = _sample_decision(
        code=rule_code,
        severity=severity,
        message=f"Rule {rule_code} triggered.",
        decision=severity,
    )

    with patch("extraction.summaries.ask_llm", side_effect=LLMError("NETWORK_ERROR", "offline")):
        summary = summaries.summarize_case(inv, dec)
        email = summaries.draft_vendor_email(inv, dec)
        reminder = summaries.draft_approver_reminder(inv, dec)

    assert rule_code in summary
    assert email.startswith("Subject:")
    assert "\n\n" in email
    assert rule_code in email
    assert "KIC/2026/1001" in reminder


def test_auto_approve_case_and_neutral_vendor_email() -> None:
    """Verify AUTO_APPROVE works for summarize_case and returns neutral vendor email."""
    inv = _sample_invoice()
    auto_dec: dict[str, Any] = {
        "invoice_id": "INV-DEMO-0001",
        "decision": "AUTO_APPROVE",
        "status": "PROCESSED",
        "rule_results": [
            {"code": "VENDOR_UNKNOWN", "passed": True, "severity": "INFO", "message": "OK"}
        ],
        "required_approver": "AP_EXECUTIVE",
        "payment_schedule": None,
    }

    with patch("extraction.summaries.ask_llm", side_effect=LLMError("TIMEOUT", "offline")):
        summary = summaries.summarize_case(inv, auto_dec)
    assert "AUTO_APPROVE" in summary

    with patch("extraction.summaries.ask_llm") as mock_llm:
        email = summaries.draft_vendor_email(inv, auto_dec)
    assert mock_llm.call_count == 0
    assert email.startswith("Subject:")
    assert "\n\n" in email
    assert "no action" in email.lower()


def test_summary_cache_hit_skips_second_llm_call() -> None:
    """Verify valid AI summary is cached and second call skips ask_llm."""
    inv = _sample_invoice()
    dec = _sample_decision()
    ai_summary = (
        "Invoice KIC/2026/1001 from Kaveri Industrial Components Pvt Ltd (INR 18880.00) "
        "was flagged for PRICE_MISMATCH (350.00 vs 320.00)."
    )

    with patch("extraction.summaries.ask_llm", return_value=ai_summary) as mock_llm:
        first = summaries.summarize_case(inv, dec)
        second = summaries.summarize_case(inv, dec)

    assert mock_llm.call_count == 1
    assert first == ai_summary
    assert second == ai_summary
