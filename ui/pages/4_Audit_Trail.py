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


def _friendly_actor(actor: str) -> tuple[str, tuple[str, str]]:
    clean = actor.strip()
    lowered = clean.lower()
    if lowered == "system":
        return ("System", ("#E2E8F0", "#334155"))
    if lowered == "ai":
        return ("AI", ("#DBEAFE", "#1E40AF"))
    if lowered.startswith("human:"):
        name = clean.split(":", 1)[1].strip() or "Reviewer"
        return (name, ("#DCFCE7", "#166534"))
    return (clean or "-", ("#F1F5F9", "#475569"))


def _friendly_event_name(event_type: str, actor_display: str) -> str:
    mapping = {
        "invoice_uploaded": "Invoice uploaded",
        "invoice_processed": "Checks completed",
        "invoice_reviewed": f"Reviewed by {actor_display}",
        "email_sent_simulated": "Email prepared",
    }
    return mapping.get(event_type, event_type.replace("_", " ").capitalize())


def _render_actor_badge(display_name: str, colors: tuple[str, str]) -> None:
    bg, fg = colors
    st.markdown(
        f"<span style='background-color:{bg};color:{fg};padding:3px 10px;"
        f"border-radius:999px;font-weight:600;font-size:0.88rem;'>{escape(display_name)}</span>",
        unsafe_allow_html=True,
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


st.header("Audit Trail")
st.caption("Chronological history of checks, reviews, and prepared emails for each invoice.")

invoices: list[dict[str, Any]] = []
list_error: ApiError | None = None
try:
    with st.spinner("Loading invoices..."):
        invoices = _load_all_invoices()
except ApiError as exc:
    list_error = exc

if list_error is not None:
    st.warning(labels.friendly_ui_error(list_error))

with st.container(border=True):
    sel_col, txt_col = st.columns([1.4, 1])

    with sel_col:
        if invoices:
            id_options = [item["invoice_id"] for item in invoices]
            labels_map = {
                item["invoice_id"]: (
                    f"{item['invoice_id']} · {item.get('invoice_number') or '-'} · "
                    f"{item.get('vendor_name') or 'Unknown vendor'} ({labels.label(item.get('status'))})"
                )
                for item in invoices
            }
            dropdown_id = st.selectbox(
                "Select an invoice",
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

events = sorted(audit_res.get("events") or [], key=lambda e: int(e.get("audit_id") or 0))

if not events:
    st.info(f"No activity recorded yet for {target_id}.")
    st.stop()

st.subheader(f"Activity timeline: {audit_res.get('invoice_id', target_id)}")
for ev in events:
    created_ist = _format_ist_timestamp(ev.get("created_at"))
    actor_name, actor_colors = _friendly_actor(str(ev.get("actor") or ""))
    event_name = _friendly_event_name(str(ev.get("event_type") or ""), actor_name)
    detail_pairs = _format_detail_items(ev.get("details"))

    with st.container(border=True):
        c1, c2, c3 = st.columns([2.0, 2.0, 1.2])
        c1.markdown(f"**{escape(event_name)}**")
        c2.write(created_ist)
        with c3:
            _render_actor_badge(actor_name, actor_colors)

        if detail_pairs:
            with st.expander("Details", expanded=False):
                for key_label, val_text in detail_pairs:
                    st.markdown(f"- **{escape(key_label)}:** {escape(val_text)}")
