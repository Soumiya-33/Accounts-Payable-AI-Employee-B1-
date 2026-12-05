"""Shared visual theme, CSS injection, and UI helper components."""

from __future__ import annotations

from html import escape
from typing import Any

import streamlit as st

PALETTE: dict[str, str] = {
    "green": "#1F6F5B",
    "green2": "#2E9C7F",
    "teal": "#17A2B8",
    "amber": "#F2A93B",
    "red": "#D9534F",
    "navy": "#1F3A5F",
    "purple": "#6C63FF",
    "bg": "#F4F2EA",
    "card": "#FFFFFF",
    "ink": "#14213D",
    "muted": "#6B7785",
}

GRADIENTS: dict[str, str] = {
    "navy": "linear-gradient(135deg, #1F3A5F 0%, #35609A 100%)",
    "green": "linear-gradient(135deg, #1F8A5B 0%, #3CB98A 100%)",
    "amber": "linear-gradient(135deg, #E8920F 0%, #F5BE55 100%)",
    "red": "linear-gradient(135deg, #C9433F 0%, #E57A76 100%)",
    "teal": "linear-gradient(135deg, #17A2B8 0%, #5CC7D8 100%)",
}

PILL_STYLES: dict[str, tuple[str, str, str]] = {
    "ok": ("#E8F6EE", "#1F6F5B", "#BEE5CF"),
    "warn": ("#FEF3DC", "#A66A08", "#F9DDA3"),
    "bad": ("#FBEAEA", "#B83B37", "#F2C0BE"),
    "info": ("#E7F4F7", "#146C7C", "#BEE3EC"),
}

STEP_COLORS: dict[str, str] = {
    "green": PALETTE["green"],
    "green2": PALETTE["green2"],
    "teal": PALETTE["teal"],
    "purple": PALETTE["purple"],
    "amber": PALETTE["amber"],
    "red": PALETTE["red"],
    "navy": PALETTE["navy"],
}

THEME_CSS = """
<span class="ap-css-hook"></span>
<style>
/* Collapse hidden CSS-only markdown containers so they add zero vertical gaps */
div[data-testid="stElementContainer"]:has(.ap-css-hook) {
    display: none !important;
    margin: 0 !important;
    padding: 0 !important;
    height: 0 !important;
}
/* Hide Streamlit chrome/footer/toolbar actions while preserving sidebar expand button */
[data-testid="stDecoration"],
[data-testid="stToolbarActions"],
[data-testid="stAppDeployButton"],
[data-testid="stMainMenu"],
[data-testid="stFileUploaderDropzoneInstructions"] small,
[data-testid="InputInstructions"],
footer {
    display: none !important;
}

/* Warm light-cream page canvas and high-contrast projector typography */
html, body, .stApp {
    background-color: #F4F2EA;
    color: #14213D;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
    font-size: 16px;
}

.block-container {
    width: 100% !important;
    max-width: 1280px !important;
    margin-left: auto !important;
    margin-right: auto !important;
    padding: 1.5rem 2.2rem 2.2rem 2.2rem !important;
}

[data-testid="stVerticalBlock"] {
    gap: 20px !important;
}
div[data-testid="stVerticalBlockBorderWrapper"] {
    height: auto !important;
    min-height: 0 !important;
    margin: 0 !important;
}
div[data-testid="stVerticalBlockBorderWrapper"] [data-testid="stVerticalBlock"] {
    gap: 12px !important;
}
[data-testid="stHorizontalBlock"] {
    gap: 12px !important;
}

/* Bold navy headings */
h1, h2, h3, h4 {
    color: #1F3A5F !important;
    font-weight: 700 !important;
    letter-spacing: -0.015em;
    overflow-wrap: break-word;
}
h1 {
    font-size: clamp(1.7rem, 2.5vw, 2.25rem) !important;
    line-height: 1.2 !important;
    margin-bottom: 0.2rem !important;
}
h2, h3 {
    font-size: clamp(1.2rem, 1.8vw, 1.45rem) !important;
    line-height: 1.3 !important;
}

p, li, label, span {
    color: inherit;
}

[data-testid="stCaptionContainer"],
.ap-muted {
    color: #6B7785 !important;
    font-size: 0.92rem !important;
}

/* White cards via st.container(border=True) */
div[data-testid="stVerticalBlockBorderWrapper"] {
    background-color: #FFFFFF;
    border: 1px solid #E6E3DA !important;
    border-radius: 18px !important;
    box-shadow: 0 4px 16px rgba(20, 33, 61, 0.05);
    padding: 18px 20px !important;
}

/* Responsive grids for KPI and workflow step cards (zero height collapse or overlap) */
.ap-kpi-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 12px;
    align-items: stretch;
    width: 100%;
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}
.ap-step-grid {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 12px;
    align-items: stretch;
    width: 100%;
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}
.ap-kpi-card,
.ap-step-card {
    box-sizing: border-box;
}
@media (max-width: 1100px) {
    .ap-kpi-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .ap-step-grid {
        grid-template-columns: repeat(3, minmax(0, 1fr));
    }
}
@media (max-width: 640px) {
    .ap-kpi-grid, .ap-step-grid {
        grid-template-columns: minmax(0, 1fr);
    }
}

/* Metric typography */
[data-testid="stMetricLabel"] {
    color: #6B7785 !important;
    font-size: 0.95rem !important;
    font-weight: 600 !important;
}
[data-testid="stMetricValue"] {
    color: #14213D !important;
    font-size: 1.9rem !important;
    font-weight: 800 !important;
}

/* Buttons: primary = solid green + shadow; secondary = #EAF0F6; danger = red outline */
.stButton > button,
.stDownloadButton > button {
    border-radius: 12px !important;
    font-weight: 700 !important;
    font-size: 0.96rem !important;
    padding: 0.55rem 1.2rem !important;
    transition: transform 0.12s ease, box-shadow 0.15s ease, background-color 0.15s ease;
}

.stButton > button[kind="primary"],
.stButton > button[data-testid="stBaseButton-primary"] {
    background: linear-gradient(135deg, #1F6F5B 0%, #2E9C7F 100%) !important;
    color: #FFFFFF !important;
    border: none !important;
    box-shadow: 0 6px 14px rgba(31, 111, 91, 0.24) !important;
}
.stButton > button[kind="primary"]:hover,
.stButton > button[data-testid="stBaseButton-primary"]:hover {
    filter: brightness(1.05);
    box-shadow: 0 8px 18px rgba(31, 111, 91, 0.30) !important;
}

.stButton > button[kind="secondary"],
.stButton > button[data-testid="stBaseButton-secondary"] {
    background-color: #EAF0F6 !important;
    color: #14213D !important;
    border: 1px solid #D4DEE8 !important;
}
.stButton > button[kind="secondary"]:hover,
.stButton > button[data-testid="stBaseButton-secondary"]:hover {
    background-color: #DCE6F0 !important;
}

/* Danger buttons targeted via widget key (reject_* / danger_*) or review action row */
div[class*="st-key-reject_"] button,
div[class*="st-key-danger_"] button,
div[data-testid="stElementContainer"]:has(.ap-review-actions-anchor)
  + div[data-testid="stHorizontalBlock"]
  > div[data-testid="stColumn"]:nth-of-type(2) button {
    background-color: #FFFFFF !important;
    color: #D9534F !important;
    border: 1.5px solid #D9534F !important;
    box-shadow: none !important;
}
div[class*="st-key-reject_"] button:hover,
div[class*="st-key-danger_"] button:hover,
div[data-testid="stElementContainer"]:has(.ap-review-actions-anchor)
  + div[data-testid="stHorizontalBlock"]
  > div[data-testid="stColumn"]:nth-of-type(2) button:hover {
    background-color: #FDF2F2 !important;
}

/* White sidebar with full-height flex layout for bottom note */
section[data-testid="stSidebar"] {
    background-color: #FFFFFF !important;
    border-right: 1px solid #E6E3DA !important;
    min-width: 245px !important;
    max-width: 270px !important;
}
section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {
    display: flex;
    flex-direction: column;
    min-height: 100vh;
}
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {
    flex: 1;
    display: flex;
    flex-direction: column;
    padding-top: 0.4rem !important;
    padding-bottom: 24px !important;
}
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] > div {
    flex: 1;
    display: flex;
    flex-direction: column;
}

/* Sidebar nav links (both st.navigation and st.page_link) */
section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"],
section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"] {
    border-radius: 12px !important;
    padding: 0.6rem 0.9rem !important;
    margin: 0.15rem 0 !important;
    color: #14213D !important;
    font-weight: 600 !important;
    font-size: 0.98rem !important;
    text-decoration: none !important;
}
section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"]:hover,
section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"]:hover {
    background-color: #F2F5F4 !important;
}

/* Active sidebar item: green gradient, white text, 12px radius, soft shadow */
div[data-testid="stElementContainer"]:has(.ap-nav-active) + div[data-testid="stElementContainer"] a[data-testid="stPageLink-NavLink"],
section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"][aria-current="page"] {
    background: linear-gradient(135deg, #1F6F5B 0%, #2E9C7F 100%) !important;
    color: #FFFFFF !important;
    border-radius: 12px !important;
    box-shadow: 0 6px 14px rgba(31, 111, 91, 0.24) !important;
}
div[data-testid="stElementContainer"]:has(.ap-nav-active) + div[data-testid="stElementContainer"] a[data-testid="stPageLink-NavLink"] *,
section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"][aria-current="page"] * {
    color: #FFFFFF !important;
}

/* Sidebar menu spacing and bottom note with 24px clearance from bottom edge */
section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
    gap: 6px !important;
}
div[data-testid="stElementContainer"]:has(.ap-sidebar-note) {
    margin-top: auto !important;
    margin-bottom: 24px !important;
    padding-top: 16px !important;
}

/* Responsive tables and tight checkboxes */
[data-testid="stDataFrame"] {
    width: 100% !important;
    overflow-x: auto !important;
}
[data-testid="stCheckbox"] label {
    gap: 0.45rem !important;
    align-items: center !important;
}
</style>
"""


def apply_theme() -> None:
    """Configure page layout and inject the shared CSS theme block."""
    try:
        st.set_page_config(
            page_title="AP AI Employee",
            page_icon=":material/fact_check:",
            layout="wide",
            initial_sidebar_state="expanded",
        )
    except st.errors.StreamlitAPIException:
        pass
    st.markdown(THEME_CSS, unsafe_allow_html=True)


def kpi_card_html(label: str, value: Any, caption: str = "", gradient: str = "navy") -> str:
    """Return HTML for a gradient KPI card with white text and a faint corner circle."""
    bg_gradient = GRADIENTS.get(gradient, gradient)
    val_str = str(value)
    val_font = (
        "clamp(1.15rem, 1.45vw, 1.55rem)"
        if len(val_str) > 8
        else "clamp(1.6rem, 2.2vw, 2.05rem)"
    )
    caption_html = (
        f"<div style='display:inline-block;align-self:flex-start;margin-top:10px;padding:4px 10px;"
        f"border-radius:999px;background:rgba(255,255,255,0.18);color:#FFFFFF;"
        f"font-size:0.82rem;font-weight:600;white-space:nowrap;max-width:100%;"
        f"overflow:hidden;text-overflow:ellipsis;'>{escape(str(caption))}</div>"
        if caption
        else ""
    )
    return (
        f"<div class='ap-kpi-card' style='position:relative;overflow:hidden;border-radius:18px;"
        f"padding:18px 20px;background:{bg_gradient};color:#FFFFFF;min-width:0;box-sizing:border-box;"
        f"display:flex;flex-direction:column;justify-content:space-between;"
        f"box-shadow:0 8px 20px rgba(20,33,61,0.12);'>"
        f"<div style='position:absolute;right:-22px;bottom:-28px;width:110px;height:110px;"
        f"border-radius:999px;background:rgba(255,255,255,0.12);pointer-events:none;'></div>"
        f"<div style='min-width:0;'>"
        f"<div style='font-size:clamp(0.78rem,0.95vw,0.92rem);font-weight:600;opacity:0.94;"
        f"margin-bottom:8px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;'>"
        f"{escape(str(label))}</div>"
        f"<div style='font-size:{val_font};font-weight:800;line-height:1.15;"
        f"letter-spacing:-0.02em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;'>"
        f"{escape(val_str)}</div>"
        f"</div>"
        f"{caption_html}"
        f"</div>"
    )


def kpi_card(label: str, value: Any, caption: str = "", gradient: str = "navy") -> None:
    """Render a gradient KPI card with white text and a faint corner circle."""
    st.markdown(kpi_card_html(label, value, caption, gradient), unsafe_allow_html=True)


def kpi_cards_row(cards: list[tuple[str, Any, str, str]]) -> None:
    """Render a uniform-height 4-column grid of KPI cards with 16px gaps."""
    cards_markup = "".join(kpi_card_html(lbl, val, cap, grad) for lbl, val, cap, grad in cards)
    st.markdown(f"<div class='ap-kpi-grid'>{cards_markup}</div>", unsafe_allow_html=True)


def pill(text: str, kind: str = "info") -> str:
    """Return an inline HTML pill badge for ok/warn/bad/info states."""
    bg, fg, border = PILL_STYLES.get(kind, PILL_STYLES["info"])
    return (
        f"<span style='background-color:{bg};color:{fg};border:1px solid {border};"
        f"padding:4px 12px;border-radius:999px;font-weight:700;font-size:0.84rem;"
        f"display:inline-block;white-space:nowrap;'>{escape(str(text))}</span>"
    )


def step_card_html(number: int | str, title: str, color: str = "green") -> str:
    """Return HTML for a white rounded workflow step card with colored number circle."""
    circle_bg = STEP_COLORS.get(color, color)
    return (
        f"<div class='ap-step-card' style='background:#FFFFFF;border:1px solid #E6E3DA;border-radius:14px;"
        f"padding:10px 14px;box-shadow:0 2px 8px rgba(20,33,61,0.04);box-sizing:border-box;"
        f"display:flex;align-items:center;gap:10px;min-width:0;'>"
        f"<span style='background:{circle_bg};color:#FFFFFF;width:28px;height:28px;"
        f"border-radius:999px;display:inline-flex;align-items:center;justify-content:center;"
        f"font-size:0.86rem;font-weight:800;flex-shrink:0;'>{escape(str(number))}</span>"
        f"<span style='color:#14213D;font-weight:700;font-size:0.94rem;line-height:1.25;'>{escape(str(title))}</span>"
        f"</div>"
    )


def step_card(number: int | str, title: str, color: str = "green") -> None:
    """Render a white rounded workflow step card with a colored number circle."""
    st.markdown(step_card_html(number, title, color), unsafe_allow_html=True)


def step_cards_row(steps: tuple[tuple[int | str, str, str], ...]) -> None:
    """Render workflow step cards in a non-overlapping responsive CSS grid."""
    items_markup = "".join(step_card_html(num, title, color) for num, title, color in steps)
    st.markdown(f"<div class='ap-step-grid'>{items_markup}</div>", unsafe_allow_html=True)


def render_sidebar_brand(debug_mock: bool = False) -> None:
    """Render the sidebar logo square, title, and two-line tagline."""
    doc_check_svg = (
        "<svg width='20' height='20' viewBox='0 0 24 24' fill='none' "
        "stroke='#FFFFFF' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'>"
        "<path d='M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z'/>"
        "<polyline points='14 2 14 8 20 8'/>"
        "<polyline points='9 15 11 17 15 13'/>"
        "</svg>"
    )
    debug_badge = (
        " <span style='background:#FEF3DC;color:#A66A08;padding:2px 8px;border-radius:999px;"
        "font-weight:700;font-size:0.72rem;vertical-align:middle;'>MOCK</span>"
        if debug_mock
        else ""
    )
    brand_html = (
        "<div style='margin-bottom:14px;'>"
        "<div style='display:flex;align-items:center;gap:10px;margin-bottom:8px;'>"
        f"<div style='width:36px;height:36px;border-radius:10px;"
        f"background:linear-gradient(135deg,#1F6F5B 0%,#17A2B8 100%);"
        f"display:flex;align-items:center;justify-content:center;flex-shrink:0;"
        f"box-shadow:0 4px 10px rgba(31,111,91,0.22);'>{doc_check_svg}</div>"
        f"<div style='font-size:1.15rem;font-weight:800;color:#1F3A5F;white-space:nowrap;'>"
        f"AP AI Employee{debug_badge}</div>"
        "</div>"
        "<div style='color:#6B7785;font-size:0.86rem;line-height:1.35;'>"
        "Supplier invoices,<br/>read, checked and routed."
        "</div>"
        "</div>"
    )
    st.markdown(brand_html, unsafe_allow_html=True)


def render_sidebar_note() -> None:
    """Render the reassurance note directly below the sidebar menu items."""
    note_html = (
        "<div class='ap-sidebar-note' style='background:#E7F5F0;border:1px solid #BFE3D6;"
        "border-radius:14px;padding:16px;line-height:1.5;box-sizing:border-box;'>"
        "<div style='font-size:15px;font-weight:700;color:#1F3A5F;line-height:1.5;margin-bottom:4px;'>"
        "Every decision is explained.</div>"
        "<div style='font-size:14px;color:#44546A;line-height:1.5;'>"
        "Nothing is paid without a rule check or a person's approval.</div>"
        "</div>"
    )
    st.markdown(note_html, unsafe_allow_html=True)

