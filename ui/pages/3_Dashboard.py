"""Page 3: Operational metrics, charts, and editable hours-saved estimator."""

from __future__ import annotations

from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

import altair as alt
import pandas as pd
import streamlit as st

import api_client
from api_client import ApiError
import labels
import theme

theme.apply_theme()

PCT_QUANT = Decimal("0.01")


def _list_by_decision(decision_filter: str) -> list[str]:
    invoice_ids: list[str] = []
    page = 1
    while True:
        res = api_client.list(decision=decision_filter, page=page, page_size=100)
        items = res.get("items") or []
        for item in items:
            inv_id = item.get("invoice_id")
            if inv_id:
                invoice_ids.append(inv_id)
        total_pages = int(res.get("total_pages") or 0)
        if page >= total_pages or not items:
            break
        page += 1
    return invoice_ids


@st.cache_data(ttl=60, show_spinner=False)
def _load_exception_rule_counts(cache_key: tuple[Any, ...]) -> tuple[dict[str, int], list[str]]:
    """Fetch failed rule_results counts from FLAG and REJECT invoices only."""
    _ = cache_key
    flag_ids = _list_by_decision("FLAG")
    reject_ids = _list_by_decision("REJECT")
    target_ids = list(dict.fromkeys(flag_ids + reject_ids))

    counts: Counter[str] = Counter()
    errors: list[str] = []

    for inv_id in target_ids:
        try:
            detail = api_client.get(inv_id)
        except ApiError as exc:
            errors.append(f"{inv_id}: {labels.friendly_ui_error(exc)}")
            continue
        rule_results = ((detail.get("decision") or {}).get("rule_results")) or []
        for rule in rule_results:
            if not bool(rule.get("passed", True)):
                code = str(rule.get("code") or "UNKNOWN")
                counts[code] += 1

    return dict(counts), errors


def _metric_card(col: Any, card_label: str, value: Any, caption: str) -> None:
    with col:
        with st.container(border=True):
            st.markdown("<div class='ap-kpi-card'></div>", unsafe_allow_html=True)
            st.metric(card_label, value)
            st.caption(caption)


def _vertical_bar_chart(df: pd.DataFrame, category_col: str) -> alt.Chart:
    return (
        alt.Chart(df)
        .mark_bar(color="#1F6F5B", cornerRadiusTopLeft=6, cornerRadiusTopRight=6)
        .encode(
            x=alt.X(f"{category_col}:N", sort=None, axis=alt.Axis(labelAngle=0, title=None)),
            y=alt.Y("Count:Q", scale=alt.Scale(domainMin=0), axis=alt.Axis(tickMinStep=1, title="Invoices")),
            tooltip=[category_col, "Count"],
        )
        .properties(height=280)
    )


header_col, refresh_col = st.columns([5, 1])
with header_col:
    st.header("Dashboard")
    st.caption("Overview of invoice volume, review status, and estimated time savings.")
with refresh_col:
    st.write("")
    if st.button("Refresh", width="stretch"):
        st.cache_data.clear()
        st.rerun()

try:
    with st.spinner("Loading dashboard metrics..."):
        stats_data = api_client.stats()
except ApiError as exc:
    st.error(labels.friendly_ui_error(exc))
    st.stop()

total_invoices = int(stats_data.get("total_invoices") or 0)
if total_invoices == 0:
    st.info("No invoices have been processed yet. Open Upload to process invoices.")
    st.stop()

by_decision = stats_data.get("by_decision") or {}
by_status = stats_data.get("by_status") or {}

auto_count = int(by_decision.get("AUTO_APPROVE") or 0)
flagged_count = int(by_decision.get("FLAG") or 0)
rejected_count = int(by_decision.get("REJECT") or 0)

auto_pct = (
    (Decimal(auto_count) / Decimal(total_invoices) * Decimal("100"))
    .quantize(PCT_QUANT, rounding=ROUND_HALF_UP)
)

# Read time-saving assumptions from session state (defaults 7, 45, 5) before rendering metric cards
min_clean_val = int(st.session_state.get("dash_min_clean", 7))
min_exception_val = int(st.session_state.get("dash_min_exception_manual", 45))
min_flagged_val = int(st.session_state.get("dash_min_flagged_review", 5))

clean_count = auto_count
exceptions_count = flagged_count + rejected_count
manual_minutes = Decimal(clean_count * min_clean_val + exceptions_count * min_exception_val)
system_minutes = Decimal(flagged_count * min_flagged_val)
hours_saved = ((manual_minutes - system_minutes) / Decimal("60")).quantize(
    PCT_QUANT, rounding=ROUND_HALF_UP
)

# ---------------------------------------------------------------------------
# 1) Metric cards
# ---------------------------------------------------------------------------
r1c1, r1c2, r1c3, r1c4 = st.columns(4, gap="medium")
_metric_card(r1c1, "Total invoices", total_invoices, "Processed so far")
_metric_card(r1c2, "Auto-approved", f"{auto_pct}%", "Passed all checks")
_metric_card(r1c3, "Needs review", flagged_count, "Waiting or reviewed")
_metric_card(r1c4, "Rejected", rejected_count, "Stopped automatically")

r2c1, r2c2, r2c3 = st.columns(3, gap="medium")
_metric_card(
    r2c1,
    "Total invoice value",
    api_client.money(stats_data.get("total_invoice_value")),
    "Sum of invoice totals",
)
_metric_card(
    r2c2,
    "Value held for review",
    api_client.money(stats_data.get("flagged_invoice_value")),
    "Total value needing review or rejected",
)
_metric_card(
    r2c3,
    "Estimated hours saved",
    f"{hours_saved} hrs",
    "Estimate",
)

# ---------------------------------------------------------------------------
# 2) Decisions chart and Statuses chart (full width, one under the other)
# ---------------------------------------------------------------------------
with st.container(border=True):
    st.subheader("Decisions")
    dec_df = pd.DataFrame(
        [
            {"Decision": labels.label("AUTO_APPROVE"), "Count": max(0, auto_count)},
            {"Decision": labels.label("FLAG"), "Count": max(0, flagged_count)},
            {"Decision": labels.label("REJECT"), "Count": max(0, rejected_count)},
        ]
    )
    st.altair_chart(_vertical_bar_chart(dec_df, "Decision"), width="stretch")

with st.container(border=True):
    st.subheader("Statuses")
    if by_status:
        grouped_status: Counter[str] = Counter()
        for raw_status, cnt in by_status.items():
            grouped_status[labels.label(raw_status)] += max(0, int(cnt or 0))
        status_df = pd.DataFrame(
            [{"Status": name, "Count": count} for name, count in grouped_status.items()]
        )
        st.altair_chart(_vertical_bar_chart(status_df, "Status"), width="stretch")
    else:
        st.caption("No status counts yet.")

# ---------------------------------------------------------------------------
# 3) Exceptions by type (horizontal bars with friendly names)
# ---------------------------------------------------------------------------
with st.container(border=True):
    st.subheader("Exceptions by type")
    cache_key = (
        api_client.is_mock_mode(),
        api_client.get_api_url(),
        total_invoices,
        flagged_count,
        rejected_count,
    )
    try:
        with st.spinner("Loading exception summary..."):
            rule_counts, detail_errors = _load_exception_rule_counts(cache_key)
    except ApiError as exc:
        st.error(labels.friendly_ui_error(exc))
    else:
        if detail_errors:
            st.warning("Some exception details could not be loaded.")
        if rule_counts:
            sorted_rules = sorted(rule_counts.items(), key=lambda pair: (-pair[1], pair[0]))
            exc_df = pd.DataFrame(
                [{"Issue": labels.label(code), "Count": max(0, count)} for code, count in sorted_rules]
            )
            horiz_chart = (
                alt.Chart(exc_df)
                .mark_bar(color="#1F6F5B", cornerRadiusTopRight=6, cornerRadiusBottomRight=6)
                .encode(
                    x=alt.X("Count:Q", scale=alt.Scale(domainMin=0), axis=alt.Axis(tickMinStep=1, title="Invoices")),
                    y=alt.Y("Issue:N", sort="-x", axis=alt.Axis(title=None)),
                    tooltip=["Issue", "Count"],
                )
                .properties(height=max(220, len(exc_df) * 42))
            )
            st.altair_chart(horiz_chart, width="stretch")
        else:
            st.caption("No exceptions found.")

# ---------------------------------------------------------------------------
# 4) Adjust time-saving estimate expander
# ---------------------------------------------------------------------------
with st.expander("Adjust time-saving estimate", expanded=False):
    a1, a2, a3 = st.columns(3)
    with a1:
        min_clean = st.number_input(
            "Minutes per clean invoice (manual)",
            min_value=0,
            value=7,
            step=1,
            key="dash_min_clean",
        )
    with a2:
        min_exception_manual = st.number_input(
            "Minutes per exception done manually",
            min_value=0,
            value=45,
            step=1,
            key="dash_min_exception_manual",
        )
    with a3:
        min_flagged_review = st.number_input(
            "Minutes per flagged review",
            min_value=0,
            value=5,
            step=1,
            key="dash_min_flagged_review",
        )

    st.caption(
        f"Formula: ({clean_count} clean × {int(min_clean)} min + "
        f"{exceptions_count} exceptions × {int(min_exception_manual)} min − "
        f"{flagged_count} flagged × {int(min_flagged_review)} min) / 60"
    )
