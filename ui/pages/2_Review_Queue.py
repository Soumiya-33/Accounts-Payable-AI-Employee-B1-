"""Page 2: Human review queue for flagged and reviewed invoices."""

from __future__ import annotations

from html import escape
from typing import Any

import pandas as pd
import streamlit as st

import api_client
from api_client import ApiError
import labels

DECISION_BADGE_COLORS: dict[str, tuple[str, str, str]] = {
    "AUTO_APPROVE": ("#ECFDF5", "#15803D", "#BBF7D0"),
    "FLAG": ("#FEF3C7", "#B45309", "#FDE68A"),
    "REJECT": ("#FEE2E2", "#B91C1C", "#FECACA"),
}

STATUS_BADGE_COLORS: dict[str, tuple[str, str, str]] = {
    "PROCESSED": ("#ECFDF5", "#15803D", "#BBF7D0"),
    "PAID_SCHEDULED": ("#ECFDF5", "#15803D", "#BBF7D0"),
    "NEEDS_REVIEW": ("#FEF3C7", "#B45309", "#FDE68A"),
    "REJECTED": ("#FEE2E2", "#B91C1C", "#FECACA"),
    "PROCESSING_FAILED": ("#FEE2E2", "#B91C1C", "#FECACA"),
    "UPLOADED": ("#F1F5F9", "#334155", "#CBD5E1"),
    "PROCESSING": ("#DBEAFE", "#1E40AF", "#BFDBFE"),
}

ACTION_BUTTON_CSS = """
<style>
div[data-testid="stElementContainer"]:has(.ap-review-actions-anchor)
  + div[data-testid="stHorizontalBlock"]
  > div[data-testid="stColumn"]:nth-of-type(1) button {
    background-color: #1F6F5B !important;
    color: #FFFFFF !important;
    border: 1px solid #1F6F5B !important;
}
div[data-testid="stElementContainer"]:has(.ap-review-actions-anchor)
  + div[data-testid="stHorizontalBlock"]
  > div[data-testid="stColumn"]:nth-of-type(2) button {
    background-color: #FFFFFF !important;
    color: #DC2626 !important;
    border: 1.5px solid #DC2626 !important;
}
div[data-testid="stElementContainer"]:has(.ap-review-actions-anchor)
  + div[data-testid="stHorizontalBlock"]
  > div[data-testid="stColumn"]:nth-of-type(3) button {
    background-color: #F1F5F9 !important;
    color: #334155 !important;
    border: 1px solid #CBD5E1 !important;
}
</style>
"""


def _pill_html(style_key: str, palette: dict[str, tuple[str, str, str]], display: str) -> str:
    bg, fg, border = palette.get(style_key, ("#F1F5F9", "#334155", "#CBD5E1"))
    return (
        f"<span style='background-color:{bg};color:{fg};border:1px solid {border};"
        f"padding:3px 10px;border-radius:999px;font-weight:700;font-size:0.84rem;"
        f"display:inline-block;white-space:nowrap;'>{escape(display)}</span>"
    )


def _render_badge(style_key: str, palette: dict[str, tuple[str, str, str]]) -> None:
    st.markdown(_pill_html(style_key, palette, labels.label(style_key)), unsafe_allow_html=True)


def _load_all_invoices() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    page = 1
    while True:
        res = api_client.list(page=page, page_size=100)
        batch = res.get("items") or []
        items.extend(batch)
        total_pages = int(res.get("total_pages") or 0)
        if page >= total_pages or not batch:
            break
        page += 1
    return items


def _render_queue_table(items: list[dict[str, Any]]) -> None:
    rows_html: list[str] = []
    for item in items:
        raw_dec = str(item.get("decision") or "-")
        raw_stat = str(item.get("status") or "-")
        dec_pill = _pill_html(raw_dec, DECISION_BADGE_COLORS, labels.label(raw_dec)) if raw_dec != "-" else "-"
        stat_pill = _pill_html(raw_stat, STATUS_BADGE_COLORS, labels.label(raw_stat)) if raw_stat != "-" else "-"
        rows_html.append(
            "<tr style='border-bottom:1px solid #F1F5F9;'>"
            f"<td style='padding:10px 12px;white-space:nowrap;font-weight:600;color:#0F172A;'>{escape(str(item.get('invoice_number') or '-'))}</td>"
            f"<td style='padding:10px 12px;white-space:normal;word-break:break-word;min-width:180px;color:#334155;'>{escape(str(item.get('vendor_name') or '-'))}</td>"
            f"<td style='padding:10px 12px;white-space:nowrap;font-weight:600;color:#0F172A;'>{escape(api_client.money(item.get('total')))}</td>"
            f"<td style='padding:10px 12px;'>{dec_pill}</td>"
            f"<td style='padding:10px 12px;'>{stat_pill}</td>"
            "</tr>"
        )

    table_html = (
        "<div style='overflow-x:auto;width:100%;border:1px solid #E5E7EB;border-radius:10px;background:#FFFFFF;'>"
        "<table style='width:100%;border-collapse:collapse;font-size:0.9rem;text-align:left;'>"
        "<thead style='background:#F8FAFC;border-bottom:1px solid #E5E7EB;color:#475569;font-size:0.82rem;text-transform:uppercase;'>"
        "<tr>"
        "<th style='padding:10px 12px;white-space:nowrap;'>Invoice No.</th>"
        "<th style='padding:10px 12px;white-space:nowrap;'>Vendor</th>"
        "<th style='padding:10px 12px;white-space:nowrap;'>Amount</th>"
        "<th style='padding:10px 12px;white-space:nowrap;'>Decision</th>"
        "<th style='padding:10px 12px;white-space:nowrap;'>Status</th>"
        "</tr></thead>"
        f"<tbody>{''.join(rows_html)}</tbody>"
        "</table></div>"
    )
    st.markdown(table_html, unsafe_allow_html=True)


def _render_rules_section(rule_results: list[dict[str, Any]]) -> None:
    st.markdown("**Checks & exceptions**")
    if not rule_results:
        st.caption("No check results recorded.")
        return

    failed_rules = [r for r in rule_results if not bool(r.get("passed"))]
    passed_rules = [r for r in rule_results if bool(r.get("passed"))]

    if failed_rules:
        for r in failed_rules:
            title = labels.label(r.get("code"))
            msg = str(r.get("message") or "-")
            st.error(f":material/cancel: **{title}** — {msg}")
    else:
        st.success(":material/check_circle: All checks passed.")

    if passed_rules:
        with st.expander(f"Checks passed ({len(passed_rules)})", expanded=False):
            for r in passed_rules:
                title = labels.label(r.get("code"))
                msg = str(r.get("message") or "-")
                st.markdown(f":material/check_circle: **{title}** — {msg}")


def _render_action_feedback() -> None:
    feedback = st.session_state.get("review_action_feedback")
    if not feedback:
        return

    kind = feedback.get("kind")
    if kind == "review":
        outcome = feedback.get("outcome")
        if outcome == "APPROVE":
            st.success("Invoice approved.")
        elif outcome == "REJECT":
            st.success("Invoice rejected.")
        else:
            st.success("Review recorded.")
    elif kind == "email":
        st.success("Email to vendor prepared (demo, nothing is sent).")
        st.info(
            f"**To:** {feedback.get('recipient', '-')}\n\n"
            f"**Subject:** {feedback.get('subject', '-')}\n\n"
            f"**Body:** {feedback.get('body', '-')}"
        )


def _ext_text(value: Any) -> str:
    if value is None:
        return "Not printed"
    cleaned = str(value).strip()
    return cleaned if cleaned else "Not printed"


def _render_trusted_field(
    field_label: str,
    value: Any,
    field_key: str,
    grounding: dict[str, Any],
    evidence: dict[str, Any],
) -> None:
    display_val = _ext_text(value)
    is_grounded = bool(grounding.get(field_key))
    ev_raw = evidence.get(field_key)
    ev_text = str(ev_raw).strip() if ev_raw is not None and str(ev_raw).strip() else None

    if is_grounded:
        trust_md = ":green[:material/check_circle:] Found in document"
    else:
        trust_md = ":orange[:material/warning:] Could not verify"

    st.write(f"**{field_label}:** {display_val}")
    if ev_text:
        st.caption(trust_md, help=ev_text)
    else:
        st.caption(trust_md)


def _split_email_draft(raw_draft: str) -> tuple[str | None, str]:
    text = raw_draft.strip()
    if not text:
        return (None, "")
    lines = text.splitlines()
    first_line = lines[0].strip()
    if first_line.lower().startswith("subject:"):
        subject = first_line.split(":", 1)[1].strip()
        rest = "\n".join(lines[1:]).lstrip("\n").strip()
        return (subject or None, rest)
    if "\n\n" in text:
        head, tail = text.split("\n\n", 1)
        if head.strip().lower().startswith("subject:"):
            return (head.split(":", 1)[1].strip() or None, tail.strip())
    return (None, text)


def _render_invoice_detail(detail: dict[str, Any]) -> None:
    invoice_id = detail.get("invoice_id", "-")
    extraction = detail.get("extraction") or {}
    decision_obj = detail.get("decision") or {}
    status_raw = str(detail.get("status") or "-")
    decision_raw = str(decision_obj.get("decision") or "-")
    grounding = extraction.get("grounding") or {}
    evidence = extraction.get("evidence") or {}

    st.subheader(f"Invoice {invoice_id}")
    top1, top2, top3 = st.columns(3, gap="medium")
    with top1:
        st.caption("Status")
        _render_badge(status_raw, STATUS_BADGE_COLORS)
    with top2:
        st.caption("Recommendation")
        _render_badge(decision_raw, DECISION_BADGE_COLORS)
    with top3:
        st.caption("Required approver")
        st.markdown(
            f"<span style='font-size:1.05rem;font-weight:700;color:#0F172A;'>"
            f"{escape(labels.approver_label(decision_obj.get('required_approver')))}</span>",
            unsafe_allow_html=True,
        )

    st.markdown("**Invoice details**")
    f1, f2, f3 = st.columns(3, gap="medium")
    with f1:
        st.write(f"**Vendor:** {_ext_text(extraction.get('vendor_name'))}")
        _render_trusted_field("GSTIN", extraction.get("vendor_gstin"), "vendor_gstin", grounding, evidence)
        st.write(f"**Currency:** {_ext_text(extraction.get('currency'))}")
    with f2:
        _render_trusted_field("Invoice No.", extraction.get("invoice_number"), "invoice_number", grounding, evidence)
        st.write(f"**Invoice date:** {_ext_text(extraction.get('invoice_date'))}")
        st.write(f"**Due date:** {_ext_text(extraction.get('due_date'))}")
    with f3:
        _render_trusted_field("Purchase order", extraction.get("po_number"), "po_number", grounding, evidence)
        st.write(f"**Bank last 4:** {_ext_text(extraction.get('bank_account_last4'))}")

    m1, m2, m3 = st.columns(3, gap="medium")
    m1.metric("Subtotal", api_client.money(extraction.get("subtotal")))
    m2.metric("Tax", api_client.money(extraction.get("tax_amount")))
    with m3:
        st.metric("Total", api_client.money(extraction.get("total")))
        total_grounded = bool(grounding.get("total"))
        total_ev_raw = evidence.get("total")
        total_ev = str(total_ev_raw).strip() if total_ev_raw is not None and str(total_ev_raw).strip() else None
        total_trust = (
            ":green[:material/check_circle:] Found in document"
            if total_grounded
            else ":orange[:material/warning:] Could not verify"
        )
        if total_ev:
            st.caption(total_trust, help=total_ev)
        else:
            st.caption(total_trust)

    evidence_entries = [
        (display_name, str(evidence.get(key)).strip())
        for key, display_name in (
            ("invoice_number", "Invoice No."),
            ("vendor_gstin", "GSTIN"),
            ("po_number", "Purchase order"),
            ("total", "Total"),
        )
        if evidence.get(key) is not None and str(evidence.get(key)).strip()
    ]
    if evidence_entries:
        with st.expander("Where this was found", expanded=False):
            for field_name, snippet in evidence_entries:
                st.markdown(f"- **{field_name}:** {escape(snippet)}")

    warnings = [str(w).strip() for w in (extraction.get("extraction_warnings") or []) if w is not None and str(w).strip()]
    if warnings:
        warning_text = warnings[0] if len(warnings) == 1 else "\n".join(f"- {w}" for w in warnings)
        st.warning(warning_text, icon=":material/warning:")

    st.markdown("**Line items**")
    line_items = extraction.get("line_items") or []
    if line_items:
        line_rows = [
            {
                "Description": _ext_text(item.get("description")),
                "Quantity": _ext_text(item.get("quantity")),
                "Unit price": api_client.money(item.get("unit_price")),
                "Tax rate": f"{item.get('tax_rate')}%" if item.get("tax_rate") is not None else "Not printed",
                "Line total": api_client.money(item.get("line_total")),
            }
            for item in line_items
        ]
        st.dataframe(pd.DataFrame(line_rows), width="stretch", hide_index=True)
    else:
        st.caption("No line items found.")

    reasons = decision_obj.get("reasons") or []
    if reasons:
        st.markdown("**Summary of issues**")
        st.markdown("\n".join(f"- {reason}" for reason in reasons))

    _render_rules_section(decision_obj.get("rule_results") or [])

    summary_text = (
        detail.get("summary_text")
        or detail.get("case_summary")
        or decision_obj.get("summary_text")
        or decision_obj.get("case_summary")
    )
    if summary_text and str(summary_text).strip():
        st.markdown("**Case summary**")
        st.write(str(summary_text).strip())

    email_draft = (
        detail.get("email_draft")
        or detail.get("vendor_email_draft")
        or decision_obj.get("email_draft")
        or decision_obj.get("vendor_email_draft")
    )
    if email_draft and str(email_draft).strip():
        subject_part, body_part = _split_email_draft(str(email_draft))
        with st.container(border=True):
            st.markdown("**Draft email to vendor (demo, nothing is sent)**")
            if subject_part:
                st.markdown(f"**Subject:** {escape(subject_part)}")
            st.write(body_part or "-")

    matched_vendor = detail.get("matched_vendor")
    matched_po = detail.get("matched_po")
    matched_receipts = detail.get("matched_receipts")
    if any(val is not None for val in (matched_vendor, matched_po, matched_receipts)):
        st.markdown("**Vendor, PO & receipt comparison**")
        if matched_vendor is not None:
            st.write(matched_vendor)
        if matched_po is not None:
            st.write(matched_po)
        if matched_receipts is not None:
            st.write(matched_receipts)

    existing_review = detail.get("review")
    if isinstance(existing_review, dict) and existing_review:
        st.markdown("**Latest review**")
        st.write(
            f"**Decision:** {existing_review.get('outcome') or '-'} · "
            f"**Reviewer:** {existing_review.get('reviewer') or '-'}"
        )
        if existing_review.get("comment"):
            st.caption(f"Note: {existing_review['comment']}")


def _render_actions(invoice_id: str) -> None:
    st.subheader("Reviewer actions")

    reviewer = st.text_input("Reviewer name", value="Finance Manager", key=f"reviewer_{invoice_id}")
    comment = st.text_area(
        "Comment (required when rejecting)",
        placeholder="Enter review notes...",
        key=f"comment_{invoice_id}",
    )

    st.markdown("<div class='ap-review-actions-anchor'></div>", unsafe_allow_html=True)
    col_approve, col_reject, col_email = st.columns(3, gap="medium")

    with col_approve:
        if st.button("Approve", type="primary", width="stretch", key=f"approve_{invoice_id}"):
            if not reviewer.strip():
                st.error("Reviewer name is required.")
            else:
                try:
                    with st.spinner("Saving approval..."):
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
                    st.session_state["_review_just_acted"] = True
                    st.rerun()
                except ApiError as exc:
                    st.error(labels.friendly_ui_error(exc))

    with col_reject:
        if st.button("Reject", width="stretch", key=f"reject_{invoice_id}"):
            if not reviewer.strip():
                st.error("Reviewer name is required.")
            elif not comment.strip():
                st.error("A comment is required when rejecting an invoice.")
            else:
                try:
                    with st.spinner("Saving rejection..."):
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
                    st.session_state["_review_just_acted"] = True
                    st.rerun()
                except ApiError as exc:
                    st.error(labels.friendly_ui_error(exc))

    with col_email:
        if st.button(
            "Send email",
            width="stretch",
            key=f"email_{invoice_id}",
        ):
            try:
                with st.spinner("Preparing vendor email..."):
                    res = api_client.send_email(invoice_id, "CORRECTION_REQUEST")
                st.session_state["review_action_feedback"] = {
                    "kind": "email",
                    **res,
                }
                st.session_state["_review_just_acted"] = True
                st.rerun()
            except ApiError as exc:
                st.error(labels.friendly_ui_error(exc))


st.markdown(ACTION_BUTTON_CSS, unsafe_allow_html=True)
st.header("Review Queue")
st.caption("Inspect flagged invoices and record your approval or rejection.")

try:
    with st.spinner("Loading invoices..."):
        all_invoices = _load_all_invoices()
except ApiError as exc:
    st.error(labels.friendly_ui_error(exc))
    st.stop()

pending_items = [item for item in all_invoices if item.get("status") == "NEEDS_REVIEW"]
all_flagged = [item for item in all_invoices if item.get("decision") == "FLAG"]
approved_items = [
    item
    for item in all_invoices
    if item.get("decision") == "FLAG" and item.get("status") in ("PROCESSED", "PAID_SCHEDULED")
]
rejected_items = [item for item in all_invoices if item.get("status") == "REJECTED"]

tab_map: dict[str, list[dict[str, Any]]] = {
    "All flagged": all_flagged,
    "Pending": pending_items,
    "Approved": approved_items,
    "Rejected": rejected_items,
}

with st.container(border=True):
    selected_tab = st.segmented_control(
        "Filter invoices",
        options=["All flagged", "Pending", "Approved", "Rejected"],
        default="Pending",
        label_visibility="collapsed",
        key="review_queue_tab",
    )
    if not selected_tab or selected_tab not in tab_map:
        selected_tab = "Pending"

    tab_items = tab_map[selected_tab]
    st.subheader(f"{selected_tab} ({len(tab_items)})")

    if not tab_items:
        if not st.session_state.pop("_review_just_acted", False):
            st.session_state.pop("review_action_feedback", None)
        st.session_state["_review_prev_tab"] = selected_tab
        st.session_state["_review_prev_invoice"] = None
        _render_action_feedback()
        st.info("Nothing here yet.")
        st.stop()

    _render_queue_table(tab_items)

    id_options = [item["invoice_id"] for item in tab_items]
    labels_by_id = {
        item["invoice_id"]: (
            f"{item['invoice_id']} · {item.get('invoice_number') or '-'} · "
            f"{item.get('vendor_name') or 'Unknown vendor'} · {api_client.money(item.get('total'))}"
        )
        for item in tab_items
    }
    selected_id = st.selectbox(
        "Select an invoice to inspect",
        options=id_options,
        format_func=lambda inv_id: labels_by_id.get(inv_id, inv_id),
        key=f"review_selected_invoice_id_{selected_tab}",
    )

just_acted = st.session_state.pop("_review_just_acted", False)
prev_tab = st.session_state.get("_review_prev_tab")
prev_inv = st.session_state.get("_review_prev_invoice")

if not just_acted and (
    (prev_tab is not None and selected_tab != prev_tab)
    or (prev_inv is not None and selected_id != prev_inv)
):
    st.session_state.pop("review_action_feedback", None)

st.session_state["_review_prev_tab"] = selected_tab
st.session_state["_review_prev_invoice"] = selected_id

_render_action_feedback()

try:
    with st.spinner("Loading invoice details..."):
        detail = api_client.get(selected_id)
except ApiError as exc:
    st.error(labels.friendly_ui_error(exc))
else:
    with st.container(border=True):
        _render_invoice_detail(detail)

    with st.container(border=True):
        _render_actions(selected_id)
