import logging
import os
logger = logging.getLogger("ap_backend")
import json
from datetime import datetime, timezone

from backend.rules import run_rules, find_vendor
from backend.routing import AP_EXECUTIVE, FINANCE_HEAD, FINANCE_MANAGER, route_approver
from backend.payments import build_payment_schedule
from backend.decision import decide
from backend.audit import log_event


def current_timestamp():
    return datetime.now(timezone.utc).isoformat()

def _generate_texts(invoice, decision_json, decision):
    """Return (summary, email_draft). Any failure yields None for that part."""
    if os.getenv("DISABLE_SUMMARIES") == "1":
        return None, None
    
    try:
        from extraction.summaries import summarize_case, draft_vendor_email
    except ImportError:
        logger.warning("Summaries module not available; using fallback text.")
        return None, None

    summary = None
    email = None

    try:
        text = summarize_case(invoice, decision_json)
        summary = text.strip() if isinstance(text, str) and text.strip() else None
    except Exception as exc:
        logger.warning("summarize_case failed: %s", type(exc).__name__)

    if decision != "AUTO_APPROVE":
        try:
            text = draft_vendor_email(invoice, decision_json)
            email = text.strip() if isinstance(text, str) and text.strip() else None
        except Exception as exc:
            logger.warning("draft_vendor_email failed: %s", type(exc).__name__)

    return summary, email

def _process_invoice(conn, payload):
    """
    payload can be an ExtractionPayload Pydantic model
    or a dictionary containing extracted invoice fields.
    """

    if hasattr(payload, "model_dump"):
        invoice = payload.model_dump()
    else:
        invoice = dict(payload)

    invoice_id = invoice["invoice_id"]

    existing = conn.execute(
        "SELECT * FROM invoices WHERE invoice_id = ?",
        (invoice_id,)
    ).fetchone()

    if not existing:
        raise ValueError("Invoice does not exist. Upload it first.")

    if existing["status"] not in ("UPLOADED", "PROCESSING_FAILED"):
        raise ValueError(
            f"Invoice cannot be processed from status {existing['status']}."
        )

    # Persist extraction output before running validation.
    line_items = invoice.get("line_items", [])
    confidence = invoice.get("field_confidence", {})
    grounding = invoice.get("grounding", {})
    evidence = invoice.get("evidence", {})
    warnings = invoice.get("extraction_warnings", [])

   
    with conn:
        conn.execute(
            """
            UPDATE invoices
            SET
                vendor_name = ?,
                vendor_gstin = ?,
                invoice_number = ?,
                invoice_date = ?,
                due_date = ?,
                po_number = ?,
                line_items_json = ?,
                subtotal = ?,
                tax_amount = ?,
                total = ?,
                bank_account_last4 = ?,
                currency = ?,
                field_confidence_json = ?,
                grounding_json = ?,
                evidence_json = ?,
                extraction_warnings_json = ?,
                status = 'PROCESSING'
            WHERE invoice_id = ?
            """,
            (
                invoice.get("vendor_name"),
                invoice.get("vendor_gstin"),
                invoice.get("invoice_number"),
                invoice.get("invoice_date"),
                invoice.get("due_date"),
                invoice.get("po_number"),
                json.dumps(line_items),
                invoice.get("subtotal"),
                invoice.get("tax_amount"),
                invoice.get("total"),
                invoice.get("bank_account_last4"),
                invoice.get("currency", "INR"),
                json.dumps(confidence),
                json.dumps(grounding),
                json.dumps(evidence),
                json.dumps(warnings),
                invoice_id
            )
        )

        log_event(
            conn,
            invoice_id,
            "invoice_processing_started",
            "system",
            {"invoice_id": invoice_id}
        )

    # Use the persisted invoice fields as the basis for validation.
    results = run_rules(conn, invoice)
    outcome = decide(results)

    decision = outcome["decision"]

    timestamp = current_timestamp()

    vendor = find_vendor(conn, invoice)
    is_msme = bool(vendor["is_msme"]) if vendor else False

    required_approver = route_approver(invoice.get("total"), decision)

    # Option A: Strict threshold gating. Invoices requiring Finance Manager or
    # Finance Head authorization—or any FLAG invoice—must wait in NEEDS_REVIEW
    # before payment can be scheduled.
    requires_human_approval = (
        decision == "FLAG"
        or (
            decision == "AUTO_APPROVE"
            and required_approver in (FINANCE_MANAGER, FINANCE_HEAD)
        )
    )

    if decision == "REJECT":
        status = "REJECTED"
    elif requires_human_approval:
        status = "NEEDS_REVIEW"
    elif decision == "AUTO_APPROVE" and required_approver == AP_EXECUTIVE:
        status = "PROCESSED"
    else:
        status = "NEEDS_REVIEW"

    payment_schedule = None
    if decision != "REJECT":
        payment_schedule = build_payment_schedule(
            invoice.get("due_date"),
            is_msme
        )
    

    with conn:
        conn.execute(
            """
            INSERT INTO decisions (
                invoice_id,
                decision,
                reasons_json,
                rule_results_json,
                required_approver,
                payment_schedule_json,
                decided_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                invoice_id,
                decision,
                json.dumps(outcome["reasons"]),
                json.dumps(outcome["rule_results"]),
                required_approver,
                json.dumps(payment_schedule) if payment_schedule else None,
                timestamp
            )
        )

        conn.execute(
            """
            UPDATE invoices
            SET status = ?, summary_text = ?
            WHERE invoice_id = ?
            """,
            (
                status,
                "; ".join(outcome["reasons"])
                if outcome["reasons"]
                else "All validation rules passed.",
                invoice_id
            )
        )

        log_event(
            conn,
            invoice_id,
            "invoice_decision_created",
            "system",
            {
                "decision": decision,
                "status": status,
                "reasons": outcome["reasons"],
                "rule_results": outcome["rule_results"]
            }
        )
        if required_approver:
            log_event(
                conn,
                invoice_id,
                "approval_routed",
                "system",
                {"required_approver": required_approver, "total": invoice.get("total")}
            )

        if payment_schedule:
            event_type = (
                "payment_schedule_recommended"
                if requires_human_approval
                else "payment_scheduled"
            )
            log_event(
                conn,
                invoice_id,
                event_type,
                "system",
                payment_schedule
            )
    decision_json = {
        "invoice_id": invoice_id,
        "decision": decision,
        "status": status,
        "reasons": outcome["reasons"],
        "rule_results": outcome["rule_results"],
        "required_approver": required_approver,
        "payment_schedule": payment_schedule,
    }

    try:
        summary, email = _generate_texts(invoice, decision_json, decision)
        if summary or email:
            with conn:
                if summary:
                    conn.execute(
                        "UPDATE invoices SET summary_text = ? WHERE invoice_id = ?",
                        (summary, invoice_id),
                    )
                if email:
                    conn.execute(
                        "UPDATE invoices SET email_draft = ? WHERE invoice_id = ?",
                        (email, invoice_id),
                    )
                log_event(
                    conn,
                    invoice_id,
                    "summary_generated",
                    "ai",
                    {"summary": bool(summary), "email_draft": bool(email)},
                )
    except Exception as exc:
        logger.warning("Saving summaries failed: %s", type(exc).__name__)

    saved = conn.execute(
        "SELECT summary_text, email_draft FROM invoices WHERE invoice_id = ?",
        (invoice_id,),
    ).fetchone()

    return {
        "invoice_id": invoice_id,
        "decision": decision,
        "status": status,
        "reasons": outcome["reasons"],
        "rule_results": outcome["rule_results"],
        "required_approver": required_approver,
        "payment_schedule": payment_schedule,
        "summary_text": saved["summary_text"] if saved else None,
        "email_draft": saved["email_draft"] if saved else None,
    }
def process_invoice(conn, payload):
    """Run processing; on failure mark the invoice PROCESSING_FAILED, then re-raise."""
    try:
        return _process_invoice(conn, payload)
    except Exception as exc:
        conn.rollback()

        invoice_id = (
            payload.invoice_id if hasattr(payload, "invoice_id")
            else dict(payload).get("invoice_id")
        )

        row = conn.execute(
            "SELECT status FROM invoices WHERE invoice_id = ?",
            (invoice_id,)
        ).fetchone()

        # Only mark failures that happened mid-processing. Validation errors
        # (unknown invoice, wrong status) must not change the status.
        if row and row["status"] == "PROCESSING":
            with conn:
                conn.execute(
                    "UPDATE invoices SET status = 'PROCESSING_FAILED' WHERE invoice_id = ?",
                    (invoice_id,)
                )
                log_event(
                    conn,
                    invoice_id,
                    "processing_failed",
                    "system",
                    {"error": type(exc).__name__}
                )
        raise