"""Per-page bootstrap shared by app.py and every file in pages/.

Streamlit runs each page independently, so each must fix imports, set page config,
inject the theme, and render the custom sidebar navigation. Centralized here so the
chrome is identical everywhere and pages stay focused on content.
"""
from pathlib import Path
import sys

import streamlit as st

from styles import palette as p

# Navigation model: (file path relative to app root, label, material icon).
# The first entry is the Dashboard (app.py entry point).
_NAV = [
    ("app.py", "Dashboard", "space_dashboard"),
    ("pages/1_Team_Intelligence.py", "Team Intelligence", "shield"),
    ("pages/2_Player_Scouting.py", "Player Intelligence", "person_search"),
    ("pages/3_Match_Predictor.py", "Match Prediction", "sports_soccer"),
    ("pages/4_Tactical_Analysis.py", "Tactical Analysis", "insights"),
    ("pages/5_Settings.py", "Settings", "settings"),
]


def _root() -> Path:
    return Path(__file__).resolve().parent.parent


def _sidebar() -> None:
    with st.sidebar:
        st.markdown(
            f'<div class="ciq-brand"><div class="logo">'
            f'<span class="mark">CQ</span> Coach<span style="color:{p.ACCENT}">IQ</span></div>'
            f'<div class="tag">Football Intelligence</div></div>',
            unsafe_allow_html=True,
        )
        st.markdown('<div class="ciq-nav-label">Platform</div>', unsafe_allow_html=True)
        for rel, label, icon in _NAV:
            # st.page_link matches registered pages by their path relative to the
            # entrypoint (coachiq/). Absolute paths do NOT match and raise.
            try:
                st.page_link(rel, label=label, icon=f":material/{icon}:")
            except Exception:
                st.markdown(f'<div style="padding:0.5rem 0.65rem;color:{p.TEXT_MUTED}">'
                            f'{label}</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="ciq-side-foot">CoachIQ · AQX Data Bowl 2.0<br>'
            'Explainable football analytics</div>',
            unsafe_allow_html=True,
        )


def setup(title: str) -> None:
    """Call at the very top of each page (before rendering content)."""
    root = _root()
    if str(root) not in sys.path:
        sys.path.append(str(root))

    st.set_page_config(page_title=f"CoachIQ · {title}", page_icon="⚽",
                       layout="wide", initial_sidebar_state="expanded")

    from styles.theme import inject_theme
    inject_theme()
    _sidebar()


def page_title(eyebrow: str, title: str, subtitle: str) -> None:
    """Standard page header block (delegates to the component style)."""
    from components import page_header
    page_header(eyebrow, title, subtitle)
