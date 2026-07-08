"""CoachIQ — Dashboard (entry point).

Run with:  streamlit run app.py   (from the coachiq/ folder)

Premium enterprise landing page. All data comes from utils/data.py (the swap
boundary); all visuals come from components/ + styles/. Backend untouched.
"""
from pathlib import Path
import sys

import streamlit as st

sys.path.append(str(Path(__file__).parent))

from components import feature_card, insight_card, kpi_row, section_header  # noqa: E402
from styles import palette as p  # noqa: E402
from utils import data, view  # noqa: E402
from utils.page import setup  # noqa: E402

setup("Dashboard")

# ------------------------------------------------------------------ Hero
st.markdown(
    f'<div style="padding:1.2rem 0 0.4rem">'
    f'<div class="ciq-eyebrow">Football Intelligence Platform</div>'
    f'<div style="font-family:Manrope;font-size:3.2rem;font-weight:800;letter-spacing:-0.03em;'
    f'line-height:1.02;margin:0.5rem 0 0.5rem;color:{p.TEXT}">'
    f'Coach<span style="color:{p.ACCENT}">IQ</span></div>'
    f'<div style="font-size:1.15rem;color:{p.TEXT_SECONDARY};max-width:680px;line-height:1.55">'
    f'Explainable AI for team analysis, player scouting, and match prediction — '
    f'turning European football data into coach-ready decisions.</div></div>',
    unsafe_allow_html=True,
)

# ------------------------------------------------------------------ KPI row
stats = data.platform_stats()
extra = view.dashboard_metrics()
st.write("")
kpi_row([
    {"label": "Matches analyzed", "value": stats["matches"], "icon": "sports_soccer"},
    {"label": "Player profiles", "value": stats["players"], "icon": "groups"},
    {"label": "Teams", "value": extra["teams"], "icon": "shield"},
    {"label": "Model vs bookmaker", "value": extra["accuracy"], "icon": "adjust",
     "sub": extra["accuracy_sub"]},
    {"label": "Average Elo", "value": extra["avg_elo"], "icon": "trending_up"},
])

# ------------------------------------------------------------------ Modules
section_header("Platform Modules", "Where do you want to start?")
c1, c2, c3, c4 = st.columns(4)
with c1:
    feature_card("shield", "Team Intelligence",
                 "Strength trajectory, tactical identity, and form — read at a glance.")
with c2:
    feature_card("person_search", "Player Intelligence",
                 "Style-based similarity scouting and archetype classification.")
with c3:
    feature_card("sports_soccer", "Match Prediction",
                 "Calibrated outcome probabilities with transparent key factors.")
with c4:
    feature_card("insights", "Tactical Analysis",
                 "Event-level shot maps, expected goals, and passing networks.")

# ------------------------------------------------------------------ Insights + quick actions
left, right = st.columns([1.6, 1])
with left:
    section_header("Latest Analysis", "What is the platform surfacing?")
    ins = view.dashboard_insight()
    insight_card(ins["headline"], ins["bullets"], ins.get("recommendation"),
                 title="Platform Briefing")

with right:
    section_header("Quick Actions")
    st.page_link("pages/1_Team_Intelligence.py", label="Analyze a team",
                 icon=":material/shield:")
    st.page_link("pages/2_Player_Scouting.py", label="Scout similar players",
                 icon=":material/person_search:")
    st.page_link("pages/3_Match_Predictor.py", label="Predict a fixture",
                 icon=":material/sports_soccer:")
    st.page_link("pages/4_Tactical_Analysis.py", label="Open tactical report",
                 icon=":material/insights:")
    st.markdown(
        f'<div class="ciq-panel" style="margin-top:0.8rem">'
        f'<div class="ciq-faint">METHODOLOGY</div>'
        f'<div style="color:{p.TEXT_SECONDARY};font-size:0.9rem;line-height:1.55;margin-top:4px">'
        f'Temporal validation · probability calibration · bookmaker benchmark. '
        f'The model never sees betting odds.</div></div>',
        unsafe_allow_html=True,
    )
