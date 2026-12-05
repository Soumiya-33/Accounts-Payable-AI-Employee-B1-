"""Streamlit entry point for the Accounts Payable AI Employee UI."""

from __future__ import annotations

import os

import streamlit as st

import api_client
import theme

theme.apply_theme()

pages = [
    st.Page("pages/1_Upload.py", title="Upload", icon=":material/upload_file:", default=True),
    st.Page("pages/2_Review_Queue.py", title="Review Queue", icon=":material/fact_check:"),
    st.Page("pages/3_Dashboard.py", title="Dashboard", icon=":material/monitoring:"),
    st.Page("pages/4_Audit_Trail.py", title="Audit Trail", icon=":material/history:"),
]

nav = st.navigation(pages, position="hidden")

with st.sidebar:
    theme.render_sidebar_brand(
        debug_mock=(os.getenv("DEBUG_UI") == "1" and api_client.is_mock_mode())
    )
    for page in pages:
        if nav == page:
            st.markdown("<div class='ap-nav-active'></div>", unsafe_allow_html=True)
        st.page_link(page, label=page.title, icon=page.icon, width="stretch")
    theme.render_sidebar_note()

nav.run()
