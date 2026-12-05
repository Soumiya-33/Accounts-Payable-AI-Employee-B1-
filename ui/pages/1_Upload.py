"""Page 1: Upload and process single or demo supplier invoice PDFs."""

from __future__ import annotations

from collections import Counter
from html import escape
from pathlib import Path
from typing import Any

import streamlit as st

import api_client
from api_client import ApiError
import labels
import theme

theme.apply_theme()

DEMO_INVOICES_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "invoices"

DECISION_BADGE_STYLES: dict[str, tuple[str, str, str]] = {
    "AUTO_APPROVE": ("#ECFDF5", "#15803D", "#BBF7D0"),
    "FLAG": ("#FEF3C7", "#B45309", "#FDE68A"),
    "REJECT": ("#FEE2E2", "#B91C1C", "#FECACA"),
    "ERROR": ("#FEE2E2", "#B91C1C", "#FECACA"),
}

STATUS_TAG_STYLES: dict[str, tuple[str, str, str]] = {
    "PROCESSED": ("#ECFDF5", "#15803D", "#BBF7D0"),
    "PAID_SCHEDULED": ("#ECFDF5", "#15803D", "#BBF7D0"),
    "NEEDS_REVIEW": ("#FEF3C7", "#B45309", "#FDE68A"),
    "REJECTED": ("#FEE2E2", "#B91C1C", "#FECACA"),
    "PROCESSING_FAILED": ("#FEE2E2", "#B91C1C", "#FECACA"),
    "UPLOADED": ("#F1F5F9", "#334155", "#CBD5E1"),
}

PIPELINE_STEPS: tuple[str, ...] = (
    "Capture",
    "Extract",
    "Match",
    "Decide",
    "Approve and pay",
)


def _render_step_strip(completed: bool = False) -> None:
    parts: list[str] = []
    for idx, step_name in enumerate(PIPELINE_STEPS, start=1):
        if completed and idx <= 4:
            pill_bg, pill_fg = "#DCFCE7", "#15803D"
            text_color = "#15803D"
        else:
            pill_bg, pill_fg = "#1F6F5B", "#FFFFFF"
            text_color = "#0F172A"
        parts.append(
            f"<div style='display:flex;align-items:center;gap:8px;white-space:nowrap;'>"
            f"<span style='background:{pill_bg};color:{pill_fg};width:24px;height:24px;"
            f"border-radius:999px;display:inline-flex;align-items:center;justify-content:center;"
            f"font-size:0.8rem;font-weight:700;'>{idx}</span>"
            f"<span style='color:{text_color};font-weight:600;font-size:0.95rem;'>{escape(step_name)}</span>"
            f"</div>"
        )
        if idx < len(PIPELINE_STEPS):
            parts.append("<span style='color:#94A3B8;font-weight:700;font-size:1rem;'>&rarr;</span>")

    strip_html = (
        "<div style='background:#FFFFFF;border:1px solid #E5E7EB;border-radius:12px;"
        "padding:12px 20px;margin:2px 0 6px 0;display:flex;align-items:center;"
        "justify-content:space-between;flex-wrap:wrap;gap:12px;"
        "box-shadow:0 1px 2px rgba(15,23,42,0.04);'>"
        + "".join(parts)
        + "</div>"
    )
    st.markdown(strip_html, unsafe_allow_html=True)


def _render_pill(text: str, style_key: str, palette: dict[str, tuple[str, str, str]]) -> str:
    bg, fg, border = palette.get(style_key, ("#F1F5F9", "#334155", "#E2E8F0"))
    return (
        f"<span style='background-color:{bg};color:{fg};border:1px solid {border};"
        f"padding:3px 10px;border-radius:999px;font-weight:700;font-size:0.82rem;"
        f"display:inline-block;white-space:nowrap;'>{escape(text)}</span>"
    )


def _build_results_table_html(rows: list[dict[str, Any]]) -> str:
    body_rows: list[str] = []
    for row in rows:
        raw_dec = str(row.get("decision") or "-")
        raw_stat = str(row.get("status") or "-")
        dec_text = "Error" if raw_dec == "ERROR" else labels.label(raw_dec)
        stat_text = labels.label(raw_stat)
        dec_badge = _render_pill(dec_text, raw_dec, DECISION_BADGE_STYLES) if raw_dec != "-" else "-"
        stat_badge = _render_pill(stat_text, raw_stat, STATUS_TAG_STYLES) if raw_stat != "-" else "-"
        approver = labels.approver_label(row.get("required_approver"))
        body_rows.append(
            "<tr style='border-bottom:1px solid #F1F5F9;'>"
            f"<td style='padding:10px 12px;white-space:nowrap;font-weight:600;color:#0F172A;'>{escape(str(row.get('invoice_id') or '-'))}</td>"
            f"<td style='padding:10px 12px;'>{dec_badge}</td>"
            f"<td style='padding:10px 12px;'>{stat_badge}</td>"
            f"<td style='padding:10px 12px;white-space:nowrap;color:#334155;'>{escape(approver)}</td>"
            f"<td style='padding:10px 12px;white-space:normal;word-break:break-word;min-width:260px;color:#334155;line-height:1.4;'>"
            f"{escape(str(row.get('reasons') or '-'))}</td>"
            "</tr>"
        )

    return (
        "<div style='max-height:350px;overflow-y:auto;overflow-x:auto;width:100%;"
        "border:1px solid #E5E7EB;border-radius:10px;background:#FFFFFF;'>"
        "<table style='width:100%;border-collapse:collapse;font-size:0.9rem;text-align:left;'>"
        "<thead style='position:sticky;top:0;z-index:1;background:#F8FAFC;border-bottom:1px solid #E5E7EB;"
        "color:#475569;font-size:0.82rem;text-transform:uppercase;'>"
        "<tr>"
        "<th style='padding:10px 12px;white-space:nowrap;'>Invoice</th>"
        "<th style='padding:10px 12px;white-space:nowrap;'>Decision</th>"
        "<th style='padding:10px 12px;white-space:nowrap;'>Status</th>"
        "<th style='padding:10px 12px;white-space:nowrap;'>Approver</th>"
        "<th style='padding:10px 12px;white-space:nowrap;'>Notes</th>"
        "</tr></thead>"
        f"<tbody>{''.join(body_rows)}</tbody>"
        "</table></div>"
    )


def _render_single_result(proc_res: dict[str, Any]) -> None:
    with st.container(border=True):
        st.subheader(f"Invoice {proc_res.get('invoice_id', '-')}")

        raw_dec = str(proc_res.get("decision") or "-")
        raw_stat = str(proc_res.get("status") or "-")

        col1, col2, col3 = st.columns(3, gap="medium")
        with col1:
            st.markdown("**Decision**")
            st.markdown(
                _render_pill(labels.label(raw_dec), raw_dec, DECISION_BADGE_STYLES),
                unsafe_allow_html=True,
            )
        with col2:
            st.markdown("**Status**")
            st.markdown(
                _render_pill(labels.label(raw_stat), raw_stat, STATUS_TAG_STYLES),
                unsafe_allow_html=True,
            )
        with col3:
            st.markdown("**Required approver**")
            st.write(labels.approver_label(proc_res.get("required_approver")))

        st.markdown("**Reasons**")
        reasons = proc_res.get("reasons") or []
        if reasons:
            st.markdown("\n".join(f"- {reason}" for reason in reasons))
        else:
            st.success("All checks passed.")

        st.markdown("**Payment schedule**")
        schedule = proc_res.get("payment_schedule")
        if not schedule:
            st.write("Not scheduled.")
        else:
            sched_col1, sched_col2, sched_col3 = st.columns(3, gap="medium")
            sched_col1.metric("Invoice due date", schedule.get("invoice_due_date") or "-")
            sched_col2.metric("Suggested pay date", schedule.get("recommended_pay_date") or "-")
            sched_col3.metric("Statutory deadline", schedule.get("statutory_deadline") or "Not set")
            for warning in schedule.get("warnings") or []:
                st.warning(warning)


def _render_bulk_counters(rows: list[dict[str, Any]], container: Any = None) -> None:
    counts = Counter(row["decision"] for row in rows)
    target = container if container is not None else st
    with target.container(border=True):
        st.markdown(
            "<h3 style='text-align:center;margin-bottom:0.6rem;'>Summary</h3>",
            unsafe_allow_html=True,
        )
        c1, c2, c3, c4 = st.columns(4, gap="medium")
        cards = [
            (c1, "Processed", len(rows), "Total invoices run", "#F8FAFC", "#E2E8F0"),
            (c2, "Auto-approved", counts.get("AUTO_APPROVE", 0), "Passed all checks", "#ECFDF5", "#BBF7D0"),
            (c3, "Needs review", counts.get("FLAG", 0), "Sent to review queue", "#FFFBEB", "#FDE68A"),
            (c4, "Rejected", counts.get("REJECT", 0), "Stopped by checks", "#FEF2F2", "#FECACA"),
        ]
        for col, card_label, value, caption, bg, border in cards:
            with col:
                with st.container(border=True):
                    st.markdown("<div class='ap-kpi-card'></div>", unsafe_allow_html=True)
                    st.metric(card_label, value)
                    st.markdown(
                        f"<div style='background:{bg};border:1px solid {border};border-radius:8px;"
                        f"padding:4px 8px;color:#334155;font-size:0.82rem;font-weight:600;text-align:center;'>"
                        f"{escape(caption)}</div>",
                        unsafe_allow_html=True,
                    )


def _render_needs_attention(rows: list[dict[str, Any]], failures: list[dict[str, str]]) -> None:
    if failures:
        st.error(f"{len(failures)} invoice(s) could not be processed.")
        for fail in failures:
            st.caption(f"- {fail.get('invoice_label', '-')}: {fail.get('detail', '-')}")

    flagged_or_rejected = [r for r in rows if r.get("decision") in ("FLAG", "REJECT")]
    if not flagged_or_rejected:
        return

    total_attention = len(flagged_or_rejected)
    shown_items = flagged_or_rejected[:12]

    with st.container(border=True):
        st.markdown(
            "<h3 style='text-align:center;margin-bottom:0.25rem;'>Needs attention</h3>",
            unsafe_allow_html=True,
        )
        subtitle = "Invoices flagged for review or rejected"
        if total_attention > 12:
            subtitle += f" (showing 12 of {total_attention})"
        st.markdown(
            f"<p style='text-align:center;color:#64748B;font-size:0.9rem;margin-bottom:0.8rem;'>{escape(subtitle)}</p>",
            unsafe_allow_html=True,
        )

        for item in shown_items:
            raw_dec = str(item.get("decision") or "-")
            raw_stat = str(item.get("status") or "-")
            dec_badge = _render_pill(labels.label(raw_dec), raw_dec, DECISION_BADGE_STYLES)
            stat_badge = _render_pill(labels.label(raw_stat), raw_stat, STATUS_TAG_STYLES)
            st.markdown(
                f"<div style='border:1px solid #E5E7EB;border-radius:10px;padding:10px 14px;"
                f"margin-bottom:8px;background:#FAFAFA;display:flex;align-items:center;"
                f"justify-content:space-between;flex-wrap:wrap;gap:10px;'>"
                f"<div><strong>{escape(str(item.get('invoice_id', '-')))}</strong><br/>"
                f"<span style='color:#334155;font-size:0.88rem;'>{escape(str(item.get('reasons', '-')))}</span></div>"
                f"<div style='display:flex;gap:8px;align-items:center;'>{dec_badge}{stat_badge}</div>"
                f"</div>",
                unsafe_allow_html=True,
            )

        try:
            st.page_link("pages/2_Review_Queue.py", label="Open Review Queue", icon=":material/fact_check:")
        except Exception:
            st.caption("Open Review Queue from the sidebar to review these invoices.")


# ---------------------------------------------------------------------------
# Page Header & Progress Steps
# ---------------------------------------------------------------------------
has_processed = bool(st.session_state.get("bulk_demo_results") or st.session_state.get("last_single_result"))
st.header("Upload & Process Invoices")
st.caption("Upload supplier invoice PDFs or run the sample invoice batch.")
_render_step_strip(completed=has_processed)

# ---------------------------------------------------------------------------
# Single Invoice Upload
# ---------------------------------------------------------------------------
with st.container(border=True):
    st.subheader("Single invoice upload")

    uploaded_file = st.file_uploader(
        "Choose an invoice PDF",
        type=["pdf"],
        accept_multiple_files=False,
        key="single_pdf_uploader",
    )

    if st.button("Upload and process", type="primary", disabled=(uploaded_file is None)):
        if uploaded_file is not None:
            try:
                with st.spinner("Reading and checking invoice..."):
                    upload_res = api_client.upload(uploaded_file.name, uploaded_file.getvalue())
                    proc_res = api_client.process(upload_res["invoice_id"])
                st.session_state["last_single_result"] = {"process": proc_res}
            except ApiError as exc:
                st.error(labels.friendly_ui_error(exc))

single_saved = st.session_state.get("last_single_result")
if single_saved:
    _render_single_result(single_saved["process"])

# ---------------------------------------------------------------------------
# Sample Batch Runner
# ---------------------------------------------------------------------------
with st.container(border=True):
    st.subheader("Sample invoice batch")

    existing_total = 0
    list_check_error: str | None = None
    try:
        with st.spinner("Checking loaded invoices..."):
            existing = api_client.list(page=1, page_size=1)
        existing_total = int(existing.get("total_items") or 0)
    except ApiError as exc:
        list_check_error = labels.friendly_ui_error(exc)

    if list_check_error:
        st.warning(list_check_error)

    confirm_duplicates = True
    if existing_total > 0:
        st.warning(
            f"{existing_total} invoice(s) are already loaded. "
            "Running this batch again will create duplicate invoices that will be rejected."
        )
        confirm_duplicates = st.checkbox("I understand", key="bulk_confirm_duplicates")

    run_bulk = st.button(
        "Process all demo invoices",
        type="primary",
        disabled=(existing_total > 0 and not confirm_duplicates),
    )

# ---------------------------------------------------------------------------
# Batch Output: Counters first -> Scrollable Results Table -> Needs attention
# ---------------------------------------------------------------------------
if run_bulk:
    demo_paths = sorted(DEMO_INVOICES_DIR.glob("invoice_*.pdf"))
    if not demo_paths:
        st.warning("No sample invoice PDFs were found.")
    else:
        total_files = len(demo_paths)
        rows: list[dict[str, Any]] = []
        failures: list[dict[str, str]] = []

        progress_bar = st.progress(0, text="Starting invoice batch...")
        counters_placeholder = st.empty()
        table_container = st.container(border=True)
        with table_container:
            st.subheader("Processed invoices")
            table_placeholder = st.empty()

        with st.spinner("Reading and checking sample invoices..."):
            for idx, pdf_path in enumerate(demo_paths, start=1):
                try:
                    pdf_bytes = pdf_path.read_bytes()
                    up_res = api_client.upload(pdf_path.name, pdf_bytes)
                    proc_res = api_client.process(up_res["invoice_id"])
                    rows.append(
                        {
                            "invoice_id": proc_res.get("invoice_id") or up_res.get("invoice_id") or "-",
                            "decision": proc_res.get("decision") or "-",
                            "status": proc_res.get("status") or "-",
                            "required_approver": proc_res.get("required_approver"),
                            "reasons": "; ".join(proc_res.get("reasons") or []) or "-",
                        }
                    )
                except ApiError as exc:
                    friendly_msg = labels.friendly_ui_error(exc)
                    failures.append(
                        {
                            "invoice_label": pdf_path.stem,
                            "detail": friendly_msg,
                        }
                    )
                    rows.append(
                        {
                            "invoice_id": pdf_path.stem,
                            "decision": "ERROR",
                            "status": "PROCESSING_FAILED",
                            "required_approver": None,
                            "reasons": friendly_msg,
                        }
                    )
                except OSError as exc:
                    failures.append(
                        {
                            "invoice_label": pdf_path.stem,
                            "detail": str(exc),
                        }
                    )
                    rows.append(
                        {
                            "invoice_id": pdf_path.stem,
                            "decision": "ERROR",
                            "status": "PROCESSING_FAILED",
                            "required_approver": None,
                            "reasons": str(exc),
                        }
                    )

                progress_bar.progress(idx / total_files, text=f"Processed {idx} of {total_files} invoices")
                _render_bulk_counters(rows, container=counters_placeholder)
                table_placeholder.markdown(_build_results_table_html(rows), unsafe_allow_html=True)

        st.session_state["bulk_demo_results"] = rows
        st.session_state["bulk_demo_errors"] = failures
        _render_needs_attention(rows, failures)
else:
    saved_rows = st.session_state.get("bulk_demo_results")
    saved_failures = st.session_state.get("bulk_demo_errors", [])
    if saved_rows:
        _render_bulk_counters(saved_rows)
        with st.container(border=True):
            st.subheader("Processed invoices")
            st.markdown(_build_results_table_html(saved_rows), unsafe_allow_html=True)
        _render_needs_attention(saved_rows, saved_failures)
