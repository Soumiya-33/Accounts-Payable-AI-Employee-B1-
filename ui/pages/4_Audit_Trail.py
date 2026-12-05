"""Page 4: Append-only chronological activity timeline for an invoice."""

from __future__ import annotations

from datetime import datetime, timezone
from html import escape
from typing import Any
from zoneinfo import ZoneInfo

import streamlit as st

import api_client
from api_client import ApiError
import labels
import theme

theme.apply_theme()

IST_ZONE = ZoneInfo("Asia/Kolkata")

STATUS_TO_PILL_KIND: dict[str, str] = {
    "AUTO_APPROVE": "ok",
    "PROCESSED": "ok",
    "PAID_SCHEDULED": "ok",
    "FLAG": "warn",
    "NEEDS_REVIEW": "warn",
    "REJECT": "bad",
    "REJECTED": "bad",
    "PROCESSING_FAILED": "bad",
    "UPLOADED": "info",
    "PROCESSING": "info",
}

TIMELINE_DOT_COLORS: dict[str, str] = {
    "system": "#8D99AE",
    "ai": "#17A2B8",
    "review": "#F2A93B",
    "approved": "#1F8A5B",
    "email": "#6C63FF",
}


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


def _format_ist_timestamp(raw: str | None) -> str:
    if not raw:
        return "-"
    try:
        normalized = raw.replace("Z", "+00:00") if raw.endswith("Z") else raw
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        ist_dt = dt.astimezone(IST_ZONE)
        hour_12 = ist_dt.strftime("%I").lstrip("0") or "12"
        return f"{ist_dt.strftime('%d %b %Y')}, {hour_12}:{ist_dt.strftime('%M %p')}"
    except ValueError:
        return raw


def _friendly_actor(actor: str) -> tuple[str, tuple[str, str, str]]:
    clean = actor.strip()
    lowered = clean.lower()
    if lowered == "system":
        return ("System", ("#EDF2F7", "#475569", "#D7E0EA"))
    if lowered == "ai":
        return ("AI", ("#E7F4F7", "#146C7C", "#BEE3EC"))
    if lowered.startswith("human:"):
        name = clean.split(":", 1)[1].strip() or "Reviewer"
        return (name, ("#E8F6EE", "#1F6F5B", "#BEE5CF"))
    return (clean or "-", ("#EDF2F7", "#475569", "#D7E0EA"))


def _actor_pill_html(display_name: str, colors: tuple[str, str, str]) -> str:
    bg, fg, border = colors
    return (
        f"<span style='background-color:{bg};color:{fg};border:1px solid {border};"
        f"padding:3px 11px;border-radius:999px;font-weight:700;font-size:0.8rem;"
        f"display:inline-block;white-space:nowrap;'>{escape(display_name)}</span>"
    )


def _format_detail_items(details: Any) -> list[tuple[str, str]]:
    if not isinstance(details, dict) or not details:
        return []
    key_names = {
        "decision": "Decision",
        "status": "Status",
        "new_status": "New status",
        "failed_rules": "Issues found",
        "required_approver": "Required approver",
        "outcome": "Review outcome",
        "comment": "Comment",
        "email_type": "Email type",
        "recipient": "Recipient",
        "subject": "Subject",
    }
    skip_keys = {"file_name", "review_id"}
    items: list[tuple[str, str]] = []
    for k, v in details.items():
        if k in skip_keys or v is None or v == "":
            continue
        pretty_key = key_names.get(k, k.replace("_", " ").capitalize())
        if k in ("decision", "status", "new_status"):
            pretty_val = labels.label(str(v))
        elif k == "required_approver":
            pretty_val = labels.approver_label(str(v))
        elif k == "failed_rules" and isinstance(v, list):
            pretty_val = ", ".join(labels.label(str(code)) for code in v) if v else "None"
        elif k == "email_type":
            pretty_val = str(v).replace("_", " ").capitalize()
        else:
            pretty_val = str(v)
        items.append((pretty_key, pretty_val))
    return items


def _event_presentation(ev: dict[str, Any], actor_raw: str, actor_name: str) -> tuple[str, str, str]:
    event_type = str(ev.get("event_type") or "")
    details = ev.get("details") if isinstance(ev.get("details"), dict) else {}
    detail_pairs = _format_detail_items(details)

    if event_type == "invoice_uploaded":
        title = "Invoice uploaded"
        dot_kind = "system"
        summary = "Invoice received from the upload page"
        return (title, summary, dot_kind)

    if "extract" in event_type or "read" in event_type or actor_raw.strip().lower() == "ai":
        title = "Invoice read"
        dot_kind = "ai"
        summary = " · ".join(f"{k}: {v}" for k, v in detail_pairs) or "Invoice fields extracted"
        return (title, summary, dot_kind)

    if event_type == "invoice_processed":
        title = "Checks completed"
        failed = details.get("failed_rules")
        decision_val = str(details.get("decision") or "")
        if isinstance(failed, list) and failed:
            names = ", ".join(labels.label(str(c)) for c in failed)
            summary = f"{len(failed)} check{'s' if len(failed) != 1 else ''} flagged: {names}"
            dot_kind = "review"
        elif decision_val == "AUTO_APPROVE":
            summary = "All checks passed · Auto-approved"
            dot_kind = "approved"
        else:
            summary = " · ".join(f"{k}: {v}" for k, v in detail_pairs) or "Validation completed"
            dot_kind = "system"
        return (title, summary, dot_kind)

    if event_type == "invoice_reviewed":
        outcome = str(details.get("outcome") or "").upper()
        if outcome == "APPROVE":
            title = f"Approved by {actor_name}"
            dot_kind = "approved"
        elif outcome == "REJECT":
            title = f"Rejected by {actor_name}"
            dot_kind = "review"
        else:
            title = f"Reviewed by {actor_name}"
            dot_kind = "review"

        comment = str(details.get("comment") or "").strip()
        if comment:
            summary = f'"{comment}"'
        else:
            summary = " · ".join(f"{k}: {v}" for k, v in detail_pairs if k != "Review outcome") or "Decision recorded"
        return (title, summary, dot_kind)

    if event_type == "email_sent_simulated":
        title = "Email to vendor prepared"
        dot_kind = "email"
        subj = str(details.get("subject") or "").strip()
        summary = f"Demo only, nothing was sent · {subj}" if subj else "Demo only, nothing was sent"
        return (title, summary, dot_kind)

    title = event_type.replace("_", " ").capitalize() or "Activity recorded"
    dot_kind = "system"
    summary = " · ".join(f"{k}: {v}" for k, v in detail_pairs) or "Recorded in audit trail"
    return (title, summary, dot_kind)


def _render_timeline(events: list[dict[str, Any]]) -> None:
    event_cards: list[str] = []
    for ev in events:
        actor_raw = str(ev.get("actor") or "")
        actor_name, actor_colors = _friendly_actor(actor_raw)
        title, summary_line, dot_kind = _event_presentation(ev, actor_raw, actor_name)
        dot_color = TIMELINE_DOT_COLORS.get(dot_kind, TIMELINE_DOT_COLORS["system"])
        created_ist = _format_ist_timestamp(ev.get("created_at"))
        actor_pill = _actor_pill_html(actor_name, actor_colors)

        event_cards.append(
            "<div style='position:relative;margin-bottom:14px;'>"
            f"<span style='position:absolute;left:-27px;top:24px;width:14px;height:14px;"
            f"border-radius:999px;background:{dot_color};border:2px solid #F4F2EA;"
            f"box-shadow:0 0 0 1px {dot_color};'></span>"
            "<div style='background:#FFFFFF;border:1px solid #E6E3DA;border-radius:16px;"
            "padding:14px 18px;box-shadow:0 3px 12px rgba(20,33,61,0.04);"
            "display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap;'>"
            "<div style='min-width:220px;flex:1;'>"
            f"<div style='font-weight:700;font-size:0.98rem;color:#14213D;margin-bottom:2px;'>{escape(title)}</div>"
            f"<div style='font-size:0.88rem;color:#6B7785;line-height:1.4;'>{escape(summary_line)}</div>"
            "</div>"
            "<div style='text-align:right;flex-shrink:0;'>"
            f"<div>{actor_pill}</div>"
            f"<div style='color:#6B7785;font-size:0.81rem;margin-top:5px;white-space:nowrap;'>{escape(created_ist)}</div>"
            "</div>"
            "</div>"
            "</div>"
        )

    timeline_html = (
        "<div style='position:relative;padding-left:28px;margin-top:8px;'>"
        "<div style='position:absolute;left:7px;top:24px;bottom:24px;width:2px;background:#D5DCE4;'></div>"
        f"{''.join(event_cards)}"
        "</div>"
    )
    st.markdown(timeline_html, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Header & Selectbox Card with Status Pill
# ---------------------------------------------------------------------------
st.header("Audit Trail")
st.caption("Every step taken on an invoice, in order")

invoices: list[dict[str, Any]] = []
list_error: ApiError | None = None
try:
    with st.spinner("Loading invoices..."):
        invoices = _load_all_invoices()
except ApiError as exc:
    list_error = exc

if list_error is not None:
    st.warning(labels.friendly_ui_error(list_error))

invoices_by_id = {item["invoice_id"]: item for item in invoices if item.get("invoice_id")}

with st.container(border=True):
    sel_col, txt_col, pill_col = st.columns([2.1, 1.0, 0.75], vertical_alignment="bottom")

    with sel_col:
        if invoices:
            id_options = [item["invoice_id"] for item in invoices]
            labels_map = {
                item["invoice_id"]: (
                    f"{item.get('invoice_number') or item['invoice_id']} · "
                    f"{item.get('vendor_name') or 'Unknown vendor'} · {labels.label(item.get('status'))}"
                )
                for item in invoices
            }
            dropdown_id = st.selectbox(
                "Invoice",
                options=id_options,
                format_func=lambda inv_id: labels_map.get(inv_id, inv_id),
                key="audit_selected_invoice_id",
            )
        else:
            dropdown_id = ""
            st.info("No invoices loaded yet. Process invoices on the Upload page or enter an invoice ID.")

    with txt_col:
        typed_id = st.text_input(
            "Or enter an invoice ID",
            placeholder="e.g. INV-DEMO-0029",
            key="audit_typed_invoice_id",
        ).strip()

    pill_slot = pill_col.empty()

target_id = typed_id or dropdown_id
if not target_id:
    st.stop()

try:
    with st.spinner(f"Loading history for {target_id}..."):
        audit_res = api_client.audit(target_id)
except ApiError as exc:
    if exc.status_code == 404 or exc.code == "NOT_FOUND":
        st.warning(f"Invoice '{target_id}' was not found. Please check the invoice ID and try again.")
    else:
        st.error(labels.friendly_ui_error(exc))
    st.stop()

selected_inv = invoices_by_id.get(target_id)
status_code = str(selected_inv.get("status") or "") if selected_inv else ""
if not status_code:
    try:
        detail_res = api_client.get(target_id)
        status_code = str(detail_res.get("status") or "")
    except ApiError:
        status_code = ""

if status_code:
    pill_kind = STATUS_TO_PILL_KIND.get(status_code, "info")
    pill_slot.markdown(
        f"<div style='display:flex;justify-content:flex-end;padding-bottom:4px;'>"
        f"{theme.pill(labels.label(status_code), pill_kind)}"
        "</div>",
        unsafe_allow_html=True,
    )

events = sorted(audit_res.get("events") or [], key=lambda e: int(e.get("audit_id") or 0))
if not events:
    st.info(f"No activity recorded yet for {target_id}.")
    st.stop()

_render_timeline(events)
