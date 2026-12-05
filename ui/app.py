"""Streamlit entry point for the Accounts Payable AI Employee UI."""

from __future__ import annotations

import os

import streamlit as st

import api_client

st.set_page_config(
    page_title="AP AI Employee",
    page_icon=":material/receipt_long:",
    layout="wide",
    initial_sidebar_state="expanded",
)

GLOBAL_CSS = """
<style>
/* Hide Streamlit right-side deploy/toolbar actions while keeping stExpandSidebarButton visible */
[data-testid="stDecoration"],
[data-testid="stToolbarActions"],
[data-testid="stAppDeployButton"],
[data-testid="stMainMenu"],
[data-testid="stFileUploaderDropzoneInstructions"] small,
[data-testid="InputInstructions"] {
    display: none !important;
}

/* Light grey canvas matching clean SaaS dashboard */
.stApp {
    background-color: #F4F6F5;
    color: #0F172A;
    font-size: 16px;
}

/* Centered fluid workspace with balanced padding and no dead side voids */
.block-container {
    width: 100% !important;
    max-width: 1280px !important;
    margin-left: auto !important;
    margin-right: auto !important;
    padding: 1.5rem 2rem 2rem 2rem !important;
}

[data-testid="stVerticalBlock"] {
    gap: 0.75rem;
}

/* Thin, consistent anchored sidebar */
section[data-testid="stSidebar"] {
    background-color: #FFFFFF;
    border-right: 1px solid #E5E7EB;
    min-width: 240px !important;
    max-width: 270px !important;
}

/* Equal-height horizontal KPI card rows */
div[data-testid="stHorizontalBlock"]:has(.ap-kpi-card) {
    align-items: stretch !important;
}
div[data-testid="stHorizontalBlock"]:has(.ap-kpi-card) > div[data-testid="stColumn"] > div,
div[data-testid="stHorizontalBlock"]:has(.ap-kpi-card) div[data-testid="stVerticalBlockBorderWrapper"] {
    height: 100% !important;
}

/* White rounded bordered cards */
div[data-testid="stVerticalBlockBorderWrapper"] {
    background-color: #FFFFFF;
    border: 1px solid #E5E7EB !important;
    border-radius: 12px !important;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
    padding: 1.15rem 1.35rem !important;
}

/* Fluid, projector-ready high-contrast typography */
h1 {
    color: #0F172A !important;
    font-size: clamp(1.55rem, 2.4vw, 2.05rem) !important;
    line-height: 1.25 !important;
    letter-spacing: -0.015em;
    margin-bottom: 0.25rem !important;
    overflow-wrap: break-word;
}
h2, h3 {
    color: #0F172A !important;
    font-size: clamp(1.15rem, 1.7vw, 1.4rem) !important;
    line-height: 1.3 !important;
    letter-spacing: -0.01em;
    overflow-wrap: break-word;
}
[data-testid="stMetricLabel"] {
    color: #64748B !important;
    font-size: 0.92rem !important;
    font-weight: 600 !important;
}
[data-testid="stMetricValue"] {
    color: #0F172A !important;
    font-size: 1.75rem !important;
    font-weight: 700 !important;
}
[data-testid="stCaptionContainer"] {
    color: #64748B !important;
    font-size: 0.88rem !important;
}

/* Horizontal overflow safety for wide tables */
[data-testid="stDataFrame"] {
    width: 100% !important;
    overflow-x: auto !important;
}

/* Soft rounded buttons */
.stButton > button {
    border-radius: 10px !important;
    font-weight: 600 !important;
    font-size: 0.95rem !important;
    padding: 0.5rem 1.1rem !important;
}

/* Tighten checkbox spacing with label */
[data-testid="stCheckbox"] label {
    gap: 0.45rem !important;
    align-items: center !important;
}
</style>
"""

st.markdown(GLOBAL_CSS, unsafe_allow_html=True)


def render_sidebar() -> None:
    """Render minimal sidebar: one-line app name, tagline, and optional debug badge."""
    with st.sidebar:
        st.markdown(
            "<div style='font-size:1.25rem;font-weight:700;color:#0F172A;"
            "white-space:nowrap;overflow:hidden;text-overflow:ellipsis;'>AP AI Employee</div>",
            unsafe_allow_html=True,
        )
        st.caption("AI reads. Python decides. Humans judge.")
        if os.getenv("DEBUG_UI") == "1" and api_client.is_mock_mode():
            st.markdown(
                "<span style='background:#FEF3C7;color:#92400E;padding:2px 8px;"
                "border-radius:999px;font-weight:700;font-size:0.75rem;'>MOCK</span>",
                unsafe_allow_html=True,
            )


pages = [
    st.Page("pages/1_Upload.py", title="Upload", icon=":material/upload_file:", default=True),
    st.Page("pages/2_Review_Queue.py", title="Review Queue", icon=":material/fact_check:"),
    st.Page("pages/3_Dashboard.py", title="Dashboard", icon=":material/monitoring:"),
    st.Page("pages/4_Audit_Trail.py", title="Audit Trail", icon=":material/history:"),
]

nav = st.navigation(pages, position="sidebar", expanded=True)
render_sidebar()
nav.run()
