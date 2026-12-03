"""Streamlit entry point for the Accounts Payable AI Employee UI."""

from __future__ import annotations

import streamlit as st

import api_client

st.set_page_config(
    page_title="AP AI Employee",
    page_icon="🧾",
    layout="wide",
)


def render_sidebar() -> None:
    """Render shared sidebar title, mode badge, health check, and tagline."""
    with st.sidebar:
        st.title("AP AI Employee")
        st.caption("AI reads. Python decides. Humans judge.")

        mock_mode = api_client.is_mock_mode()
        if mock_mode:
            st.markdown(
                "<span style='background-color:#FEF3C7;color:#92400E;"
                "padding:3px 10px;border-radius:12px;font-weight:600;font-size:0.85rem;'>"
                "MOCK MODE</span>",
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                "<span style='background-color:#DCFCE7;color:#166534;"
                "padding:3px 10px;border-radius:12px;font-weight:600;font-size:0.85rem;'>"
                "LIVE MODE</span>",
                unsafe_allow_html=True,
            )

        st.divider()
        st.subheader("Backend Status")
        try:
            with st.spinner("Checking backend health..."):
                health = api_client.health()
            db_state = health.get("database") or "unknown"
            vendors_loaded = health.get("vendors_loaded")
            vendors_label = vendors_loaded if vendors_loaded is not None else "-"
            st.markdown(
                "<span style='color:#15803D;font-weight:600;'>● Healthy</span>",
                unsafe_allow_html=True,
            )
            st.caption(f"Database: {db_state} · Vendors: {vendors_label}")
        except api_client.ApiError as exc:
            st.markdown(
                "<span style='color:#B91C1C;font-weight:600;'>● Unreachable</span>",
                unsafe_allow_html=True,
            )
            st.caption(api_client.friendly_error(exc))

        if not mock_mode:
            st.caption(f"API: {api_client.get_api_url()}")


render_sidebar()

pages = [
    st.Page("pages/1_Upload.py", title="Upload", icon="📤", default=True),
    st.Page("pages/2_Review_Queue.py", title="Review Queue", icon="🧐"),
    st.Page("pages/3_Dashboard.py", title="Dashboard", icon="📊"),
    st.Page("pages/4_Audit_Trail.py", title="Audit Trail", icon="📜"),
]

nav = st.navigation(pages)
nav.run()

