"""Page 1: Upload and process single or demo supplier invoice PDFs."""

from __future__ import annotations

from collections import Counter
from html import escape
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

import api_client
from api_client import ApiError

DEMO_INVOICES_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "invoices"

DECISION_BADGE_STYLES: dict[str, tuple[str, str]] = {
    "AUTO_APPROVE": ("#DCFCE7", "#166534"),
    "FLAG": ("#FEF3C7", "#92400E"),
    "REJECT": ("#FEE2E2", "#991B1B"),
}

PIPELINE_STEPS: tuple[str, ...] = (
    "Capture",
    "Extract",
    "Match",
    "Decide",
    "Approve and pay",
)


def _render_step_strip() -> None:
    parts: list[str] = []
    for idx, label in enumerate(PIPELINE_STEPS, start=1):
        parts.append(
            f"<div style='display:flex;align-items:center;gap:8px;'>"
            f"<span style='background:#1F6F5B;color:#FFFFFF;width:24px;height:24px;"
            f"border-radius:999px;display:inline-flex;align-items:center;justify-content:center;"
            f"font-size:0.8rem;font-weight:700;'>{idx}</span>"
            f"<span style='color:#0F172A;font-weight:600;font-size:0.95rem;'>{escape(label)}</span>"
            f"</div>"
        )
        if idx < len(PIPELINE_STEPS):
            parts.append("<span style='color:#94A3B8;font-weight:700;font-size:1rem;'>→</span>")

    strip_html = (
        "<div style='background:#FFFFFF;border:1px solid #E2E8F0;border-radius:12px;"
        "padding:10px 18px;margin:4px 0 16px 0;display:flex;align-items:center;"
        "justify-content:space-between;flex-wrap:wrap;gap:10px;'>"
        + "".join(parts)
        + "</div>"
    )
    st.markdown(strip_html, unsafe_allow_html=True)


def _format_status(status: str | None) -> str:
    if status == "PAID_SCHEDULED":
        return "Payment scheduled (simulated)"
    return status or "-"


def _render_decision_badge(decision: str | None) -> None:
    label = decision or "UNKNOWN"
    bg, fg = DECISION_BADGE_STYLES.get(label, ("#E2E8F0", "#334155"))
    st.markdown(
        f"<span style='background-color:{bg};color:{fg};padding:4px 12px;"
        f"border-radius:999px;font-weight:700;font-size:0.95rem;'>{escape(label)}</span>",
        unsafe_allow_html=True,
    )


def _render_single_result(upload_res: dict[str, Any], proc_res: dict[str, Any]) -> None:
    with st.container(border=True):
        st.subheader(f"Result: {proc_res.get('invoice_id', '-')}")
        st.caption(f"File: {upload_res.get('file_name', '-')}")

        col1, col2, col3 = st.columns(3)
        with col1:
            st.markdown("**Decision**")
            _render_decision_badge(proc_res.get("decision"))
        with col2:
            st.markdown("**Status**")
            st.write(_format_status(proc_res.get("status")))
        with col3:
            st.markdown("**Required Approver**")
            st.write(proc_res.get("required_approver") or "None")

        st.markdown("**Reasons**")
        reasons = proc_res.get("reasons") or []
        if reasons:
            st.markdown("\n".join(f"- {reason}" for reason in reasons))
        else:
            st.write("- No issues flagged by validation rules.")

        st.markdown("**Payment Schedule**")
        schedule = proc_res.get("payment_schedule")
        if not schedule:
            st.write("None (not scheduled).")
        else:
            sched_col1, sched_col2, sched_col3 = st.columns(3)
            sched_col1.metric("Invoice Due Date", schedule.get("invoice_due_date") or "-")
            sched_col2.metric("Recommended Pay Date (Simulated)", schedule.get("recommended_pay_date") or "-")
            sched_col3.metric("Statutory Deadline", schedule.get("statutory_deadline") or "Not set")
            warnings = schedule.get("warnings") or []
            for warning in warnings:
                st.warning(warning)


def _render_bulk_summary(rows: list[dict[str, Any]], failures: list[dict[str, str]]) -> None:
    counts = Counter(row["decision"] for row in rows)
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        with st.container(border=True):
            st.metric("Processed Rows", len(rows))
            st.caption("Total demo PDFs run")
    with c2:
        with st.container(border=True):
            st.metric("AUTO_APPROVE", counts.get("AUTO_APPROVE", 0))
            st.caption("Passed all rules")
    with c3:
        with st.container(border=True):
            st.metric("FLAG", counts.get("FLAG", 0))
            st.caption("Sent to review queue")
    with c4:
        with st.container(border=True):
            st.metric("REJECT", counts.get("REJECT", 0))
            st.caption("Hard-stop rejections")

    if failures:
        st.error(f"{len(failures)} invoice(s) failed during bulk processing.")
        st.dataframe(pd.DataFrame(failures), width="stretch", hide_index=True)
    elif rows:
        st.success(f"Finished processing {len(rows)} demo invoice(s) with no API errors.")


st.header("Upload & Process Invoices")
st.caption("Upload supplier PDFs or run the synthetic demo invoice batch through the backend.")
_render_step_strip()

# ---------------------------------------------------------------------------
# A) Single invoice upload
# ---------------------------------------------------------------------------
with st.container(border=True):
    st.subheader("A) Single Invoice Upload")

    uploaded_file = st.file_uploader(
        "Choose an invoice PDF",
        type=["pdf"],
        accept_multiple_files=False,
        key="single_pdf_uploader",
    )

    if st.button("Upload and process", type="primary", disabled=(uploaded_file is None)):
        if uploaded_file is not None:
            try:
                with st.spinner(f"Uploading and processing {uploaded_file.name}..."):
                    upload_res = api_client.upload(uploaded_file.name, uploaded_file.getvalue())
                    proc_res = api_client.process(upload_res["invoice_id"])
                st.session_state["last_single_result"] = {
                    "upload": upload_res,
                    "process": proc_res,
                }
            except ApiError as exc:
                st.error(api_client.friendly_error(exc))

single_saved = st.session_state.get("last_single_result")
if single_saved:
    _render_single_result(single_saved["upload"], single_saved["process"])

# ---------------------------------------------------------------------------
# B) Bulk demo runner
# ---------------------------------------------------------------------------
with st.container(border=True):
    st.subheader("B) Demo Dataset Bulk Runner")

    existing_total = 0
    list_check_error: str | None = None
    try:
        with st.spinner("Checking existing invoices..."):
            existing = api_client.list(page=1, page_size=1)
        existing_total = int(existing.get("total_items") or 0)
    except ApiError as exc:
        list_check_error = api_client.friendly_error(exc)

    if list_check_error:
        st.warning(list_check_error)

    confirm_duplicates = True
    if existing_total > 0:
        st.warning(
            f"There are already {existing_total} invoice(s) in the system. "
            "Running the demo batch again creates duplicate uploads that will trigger REJECT (DUPLICATE_EXACT)."
        )
        confirm_duplicates = st.checkbox("I understand", key="bulk_confirm_duplicates")

    run_bulk = st.button(
        "Process all demo invoices",
        type="primary",
        disabled=(existing_total > 0 and not confirm_duplicates),
    )

    if run_bulk:
        demo_paths = sorted(DEMO_INVOICES_DIR.glob("invoice_*.pdf"))
        if not demo_paths:
            st.warning("No demo PDFs found in data/invoices/.")
        else:
            total_files = len(demo_paths)
            rows: list[dict[str, Any]] = []
            failures: list[dict[str, str]] = []

            progress_bar = st.progress(0, text="Starting demo invoice batch...")
            table_placeholder = st.empty()

            with st.spinner("Uploading and processing demo invoices..."):
                for idx, pdf_path in enumerate(demo_paths, start=1):
                    try:
                        pdf_bytes = pdf_path.read_bytes()
                        up_res = api_client.upload(pdf_path.name, pdf_bytes)
                        proc_res = api_client.process(up_res["invoice_id"])
                        rows.append(
                            {
                                "file_name": pdf_path.name,
                                "invoice_id": proc_res.get("invoice_id") or up_res.get("invoice_id") or "-",
                                "decision": proc_res.get("decision") or "-",
                                "status": _format_status(proc_res.get("status")),
                                "required_approver": proc_res.get("required_approver") or "-",
                                "reasons": "; ".join(proc_res.get("reasons") or []) or "-",
                            }
                        )
                    except ApiError as exc:
                        friendly_msg = api_client.friendly_error(exc)
                        failures.append(
                            {
                                "file_name": pdf_path.name,
                                "code": exc.code,
                                "detail": friendly_msg,
                            }
                        )
                        rows.append(
                            {
                                "file_name": pdf_path.name,
                                "invoice_id": "-",
                                "decision": "ERROR",
                                "status": exc.code,
                                "required_approver": "-",
                                "reasons": friendly_msg,
                            }
                        )
                    except OSError as exc:
                        failures.append(
                            {
                                "file_name": pdf_path.name,
                                "code": "FILE_ERROR",
                                "detail": str(exc),
                            }
                        )
                        rows.append(
                            {
                                "file_name": pdf_path.name,
                                "invoice_id": "-",
                                "decision": "ERROR",
                                "status": "FILE_ERROR",
                                "required_approver": "-",
                                "reasons": str(exc),
                            }
                        )

                    progress_bar.progress(idx / total_files, text=f"Processed {pdf_path.name} ({idx}/{total_files})")
                    table_placeholder.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

            st.session_state["bulk_demo_results"] = rows
            st.session_state["bulk_demo_errors"] = failures
            _render_bulk_summary(rows, failures)
    else:
        saved_rows = st.session_state.get("bulk_demo_results")
        saved_failures = st.session_state.get("bulk_demo_errors", [])
        if saved_rows:
            st.dataframe(pd.DataFrame(saved_rows), width="stretch", hide_index=True)
            _render_bulk_summary(saved_rows, saved_failures)
