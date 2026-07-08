"""Settings — data sources, methodology, and platform information."""
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).resolve().parent.parent))

import streamlit as st  # noqa: E402

from components import caption, metric_row, pill, section_header  # noqa: E402
from styles import palette as p  # noqa: E402
from utils import data, view  # noqa: E402
from utils.page import page_title, setup  # noqa: E402

setup("Settings")
page_title("Platform · Settings", "Settings",
           "Data sources, model methodology, and platform configuration.")

# ------------------------------------------------------------------ Data sources
section_header("Data Sources", "What is CoachIQ running on?")
mode_ok = not data.IS_PLACEHOLDER
tac_ok = getattr(data, "TACTICAL_IS_REAL", False)
col1, col2 = st.columns(2)
with col1:
    st.markdown(
        f'<div class="ciq-card"><div style="display:flex;justify-content:space-between;'
        f'align-items:center"><b style="color:{p.TEXT}">European Soccer Database</b>'
        f'{pill("Connected" if mode_ok else "Sample", "green" if mode_ok else "gray")}</div>'
        f'<div class="ciq-muted" style="margin-top:8px;font-size:0.9rem;line-height:1.5">'
        f'Modules 1–3 (Team, Player, Match). 25,979 matches across 11 leagues, '
        f'2008–2016, with player &amp; team attributes and bookmaker odds.</div></div>',
        unsafe_allow_html=True)
with col2:
    st.markdown(
        f'<div class="ciq-card"><div style="display:flex;justify-content:space-between;'
        f'align-items:center"><b style="color:{p.TEXT}">StatsBomb Open Data</b>'
        f'{pill("Connected" if tac_ok else "Sample", "green" if tac_ok else "gray")}</div>'
        f'<div class="ciq-muted" style="margin-top:8px;font-size:0.9rem;line-height:1.5">'
        f'Module 4 (Tactical). Event-level data with true expected goals (xG) and '
        f'player locations for the showcase matches.</div></div>',
        unsafe_allow_html=True)

# ------------------------------------------------------------------ Model
section_header("Model Methodology", "How is the match model evaluated?")
try:
    m = data._match_model()["metrics"]
    metric_row([
        {"label": "Test accuracy", "value": f'{m.get("accuracy", 0)*100:.1f}%'},
        {"label": "Bookmaker accuracy", "value": f'{(m.get("bookmaker_accuracy") or 0)*100:.1f}%'},
        {"label": "Training matches", "value": f'{m.get("train_rows", 0):,}'},
        {"label": "Test from", "value": str(m.get("test_start_date", "—"))},
    ])
except Exception:
    caption("Model metrics unavailable in sample mode.")

st.markdown(
    f'<div class="ciq-panel" style="margin-top:0.8rem">'
    f'<div class="ciq-faint">PRINCIPLES</div>'
    f'<ul style="margin:0.5rem 0 0;padding-left:1.1rem;color:{p.TEXT_SECONDARY};line-height:1.7">'
    f'<li>Temporal (walk-forward) validation — train on earlier seasons, test on later.</li>'
    f'<li>Probability calibration over raw accuracy — 67% should mean 67%.</li>'
    f'<li>Bookmaker odds are a benchmark, never a model input.</li>'
    f'<li>Player attributes are scouting-profile ratings, stated openly.</li>'
    f'</ul></div>',
    unsafe_allow_html=True)

# ------------------------------------------------------------------ Appearance
section_header("Appearance", "Display preferences")
c1, c2 = st.columns(2)
with c1:
    st.selectbox("Theme", ["Dark (default)"], disabled=True,
                 help="CoachIQ ships with a single premium dark theme.")
with c2:
    st.selectbox("Chart density", ["Comfortable", "Compact"], index=0,
                 help="Presentation preference (visual only).")
caption("CoachIQ · AQX Sports Analytics Data Bowl 2.0 — explainable football intelligence.")
