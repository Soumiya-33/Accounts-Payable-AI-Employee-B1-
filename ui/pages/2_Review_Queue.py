"""Page 2: Human review queue for NEEDS_REVIEW invoices."""

from __future__ import annotations

from html import escape
from typing import Any

import pandas as pd
import streamlit as st

import api_client
from api_client import ApiError

GRAY_NOTE_STYLE = "color:#64748B;font-size:0.9rem;font-style:italic;"


def _grey_note(text: str = "Not provided by backend yet") -> None:
    st.markdown(f"<span style='{GRAY_NOTE_STYLE}'>{escape(text)}</span>", unsafe_allow_html=True)


def _format_status(status: str | None) -> str:
    if status == "PAID_SCHEDULED":
        return "Payment scheduled (simulated)"
    return status or "-"


def _load_all_needs_review() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    page = 1
    while True:
        res = api_client.list(status="NEEDS_REVIEW", page=page, page_size=100)
        batch = res.get("items") or []
        items.extend(batch)
        total_pages = int(res.get("total_pages") or 0)
        if page >= total_pages or not batch:
            break
        page += 1
    return items


def _style_rule_results(df: pd.DataFrame) -> Any:
    def _highlight_failed(row: pd.Series) -> list[str]:
        if not bool(row.get("passed", True)):
            return ["background-color: #FEE2E2; color: #991B1B; font-weight: 600;" for _ in row]
        return ["" for _ in row]

    return df.style.apply(_highlight_failed, axis=1)


def _render_action_feedback() -> None:
    feedback = st.session_state.get("review_action_feedback")
    if not feedback:
        return

    kind = feedback.get("kind")
    if kind == "review":
        st.success(
            f"Review saved ({feedback.get('review_id', '-')}) for {feedback.get('invoice_id', '-')} "
            f"— Outcome: {feedback.get('outcome', '-')} | Backend status: {_format_status(feedback.get('status'))}"
        )
    elif kind == "email":
        tag = escape(str(feedback.get("email_status") or "SIMULATED"))
        st.markdown(
            f"<span style='background-color:#DBEAFE;color:#1E40AF;padding:3px 10px;"
            f"border-radius:10px;font-weight:700;font-size:0.85rem;'>{tag}</span> "
            f"<strong>Simulated Vendor Email Logged</strong> for <code>{escape(str(feedback.get('invoice_id', '-')))}</code>",
            unsafe_allow_html=True,
        )
        st.info(
            f"**To:** {feedback.get('recipient', '-')}\n\n"
            f"**Subject:** {feedback.get('subject', '-')}\n\n"
            f"**Body:** {feedback.get('body', '-')}"
        )


def _render_invoice_detail(detail: dict[str, Any]) -> None:
    invoice_id = detail.get("invoice_id", "-")
    extraction = detail.get("extraction") or {}
    decision_obj = detail.get("decision") or {}

    st.subheader(f"Invoice Detail: {invoice_id}")
    top1, top2, top3 = st.columns(3)
    top1.metric("Backend Status", _format_status(detail.get("status")))
    top2.metric("Automated Decision", decision_obj.get("decision") or "-")
    top3.metric("Required Approver", decision_obj.get("required_approver") or "None")

    st.markdown("**Extracted Invoice Fields**")
    f1, f2, f3 = st.columns(3)
    with f1:
        st.write(f"**File Name:** {detail.get('file_name') or '-'}")
        st.write(f"**Vendor Name:** {extraction.get('vendor_name') or '-'}")
        st.write(f"**Vendor GSTIN:** {extraction.get('vendor_gstin') or '-'}")
    with f2:
        st.write(f"**Invoice Number:** {extraction.get('invoice_number') or '-'}")
        st.write(f"**Invoice Date:** {extraction.get('invoice_date') or '-'}")
        st.write(f"**Due Date:** {extraction.get('due_date') or '-'}")
    with f3:
        st.write(f"**PO Number:** {extraction.get('po_number') or '-'}")
        st.write(f"**Bank Last 4:** {extraction.get('bank_account_last4') or '-'}")
        st.write(f"**Currency:** {extraction.get('currency') or '-'}")

    m1, m2, m3 = st.columns(3)
    m1.metric("Subtotal", api_client.money(extraction.get("subtotal")))
    m2.metric("Tax Amount", api_client.money(extraction.get("tax_amount")))
    m3.metric("Total", api_client.money(extraction.get("total")))

    warnings = extraction.get("extraction_warnings") or []
    for warning in warnings:
        st.warning(warning)

    st.markdown("**Line Items**")
    line_items = extraction.get("line_items") or []
    if line_items:
        line_rows = [
            {
                "description": item.get("description") or "-",
                "quantity": item.get("quantity") or "-",
                "unit_price": api_client.money(item.get("unit_price")),
                "tax_rate": f"{item.get('tax_rate')}%" if item.get("tax_rate") is not None else "-",
                "line_total": api_client.money(item.get("line_total")),
            }
            for item in line_items
        ]
        st.dataframe(pd.DataFrame(line_rows), width="stretch", hide_index=True)
    else:
        st.caption("No line items extracted.")

    st.markdown("**Decision Reasons**")
    reasons = decision_obj.get("reasons") or []
    if reasons:
        st.markdown("\n".join(f"- {reason}" for reason in reasons))
    else:
        st.caption("No reasons listed.")

    st.markdown("**Validation Rule Results**")
    rule_results = decision_obj.get("rule_results") or []
    if rule_results:
        rules_df = pd.DataFrame(
            [
                {
                    "code": r.get("code") or "-",
                    "passed": bool(r.get("passed")) if r.get("passed") is not None else False,
                    "severity": r.get("severity") or "-",
                    "message": r.get("message") or "-",
                }
                for r in rule_results
            ]
        )
        st.dataframe(_style_rule_results(rules_df), width="stretch", hide_index=True)
    else:
        st.caption("No rule results returned.")

    st.markdown("**Case Summary & Draft Vendor Email**")
    summary_text = detail.get("summary_text") or decision_obj.get("summary_text")
    email_draft = detail.get("email_draft") or decision_obj.get("email_draft")
    if summary_text:
        st.write(f"**Summary:** {summary_text}")
    else:
        st.write("**Summary:**")
        _grey_note("Not provided by backend yet")

    if email_draft:
        st.write("**Draft Vendor Email:**")
        st.code(str(email_draft), language=None)
    else:
        st.write("**Draft Vendor Email:**")
        _grey_note("Not provided by backend yet")

    st.markdown("**Vendor / PO / Goods Receipt Comparison**")
    matched_vendor = detail.get("matched_vendor")
    matched_po = detail.get("matched_po")
    matched_receipts = detail.get("matched_receipts")
    if any(val is not None for val in (matched_vendor, matched_po, matched_receipts)):
        if matched_vendor is not None:
            st.json({"matched_vendor": matched_vendor})
        if matched_po is not None:
            st.json({"matched_po": matched_po})
        if matched_receipts is not None:
            st.json({"matched_receipts": matched_receipts})
    else:
        _grey_note("Not provided by backend yet")

    existing_review = detail.get("review")
    if isinstance(existing_review, dict) and existing_review:
        st.markdown("**Latest Review Record**")
        st.write(
            f"**Outcome:** {existing_review.get('outcome') or '-'} · "
            f"**Reviewer:** {existing_review.get('reviewer') or '-'} · "
            f"**At:** {existing_review.get('reviewed_at') or '-'}"
        )
        if existing_review.get("comment"):
            st.caption(f"Comment: {existing_review['comment']}")


def _render_actions(invoice_id: str) -> None:
    st.divider()
    st.subheader("Reviewer Actions")

    reviewer = st.text_input("Reviewer Name", value="Finance Manager", key=f"reviewer_{invoice_id}")
    comment = st.text_area(
        "Reviewer Comment (required for Reject)",
        placeholder="Enter review notes...",
        key=f"comment_{invoice_id}",
    )

    col_approve, col_reject, col_email = st.columns(3)

    with col_approve:
        if st.button("Approve", type="primary", width="stretch", key=f"approve_{invoice_id}"):
            if not reviewer.strip():
                st.error("Reviewer name is required.")
            else:
                try:
                    with st.spinner("Submitting approval..."):
                        res = api_client.review(
                            invoice_id,
                            reviewer.strip(),
                            "APPROVE",
                            comment.strip() or None,
                        )
                    st.session_state["review_action_feedback"] = {
                        "kind": "review",
                        **res,
                    }
                    st.rerun()
                except ApiError as exc:
                    st.error(api_client.friendly_error(exc))

    with col_reject:
        if st.button("Reject", width="stretch", key=f"reject_{invoice_id}"):
            if not reviewer.strip():
                st.error("Reviewer name is required.")
            elif not comment.strip():
                st.error("A comment is required when rejecting an invoice.")
            else:
                try:
                    with st.spinner("Submitting rejection..."):
                        res = api_client.review(
                            invoice_id,
                            reviewer.strip(),
                            "REJECT",
                            comment.strip(),
                        )
                    st.session_state["review_action_feedback"] = {
                        "kind": "review",
                        **res,
                    }
                    st.rerun()
                except ApiError as exc:
                    st.error(api_client.friendly_error(exc))

    with col_email:
        if st.button(
            "Send email to vendor (simulated)",
            width="stretch",
            key=f"email_{invoice_id}",
        ):
            try:
                with st.spinner("Logging simulated vendor email..."):
                    res = api_client.send_email(invoice_id, "CORRECTION_REQUEST")
                st.session_state["review_action_feedback"] = {
                    "kind": "email",
                    **res,
                }
                st.rerun()
            except ApiError as exc:
                st.error(api_client.friendly_error(exc))


st.header("Review Queue")
st.caption("Inspect flagged invoices (NEEDS_REVIEW), verify deterministic rule results, and record human decisions.")

_render_action_feedback()

try:
    with st.spinner("Loading review queue..."):
        queue_items = _load_all_needs_review()
except ApiError as exc:
    st.error(api_client.friendly_error(exc))
    st.stop()

if not queue_items:
    st.info("No invoices currently have status NEEDS_REVIEW. Process demo or uploaded invoices first.")
    st.stop()

left_col, right_col = st.columns([1.05, 1.45], gap="large")

with left_col:
    st.subheader(f"Pending Review ({len(queue_items)})")
    queue_table = pd.DataFrame(
        [
            {
                "invoice_number": item.get("invoice_number") or "-",
                "vendor_name": item.get("vendor_name") or "-",
                "total": api_client.money(item.get("total")),
                "decision": item.get("decision") or "-",
                "file_name": item.get("file_name") or "-",
            }
            for item in queue_items
        ]
    )
    st.dataframe(queue_table, width="stretch", hide_index=True)

    id_options = [item["invoice_id"] for item in queue_items]
    labels_by_id = {
        item["invoice_id"]: (
            f"{item['invoice_id']} · {item.get('invoice_number') or '-'} · "
            f"{item.get('vendor_name') or 'Unknown Vendor'} · {api_client.money(item.get('total'))}"
        )
        for item in queue_items
    }
    selected_id = st.selectbox(
        "Select an invoice to inspect",
        options=id_options,
        format_func=lambda inv_id: labels_by_id.get(inv_id, inv_id),
        key="review_selected_invoice_id",
    )

with right_col:
    try:
        with st.spinner(f"Loading details for {selected_id}..."):
            detail = api_client.get(selected_id)
    except ApiError as exc:
        st.error(api_client.friendly_error(exc))
    else:
        _render_invoice_detail(detail)
        _render_actions(selected_id)
