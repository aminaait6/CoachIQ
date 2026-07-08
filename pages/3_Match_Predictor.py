"""Match Prediction — a Champions League-style pre-match report.

Pick two teams, get calibrated H/D/A probabilities, the key factors behind the
call (SHAP-style), a Beat-the-Bookies comparison, and a match report. The model
never uses betting odds as an input.
"""
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).resolve().parent.parent))

import streamlit as st  # noqa: E402

from components import (  # noqa: E402
    caption, comparison_card, insight_card, probability_card, section_header, shap_factor,
)
from styles import palette as p  # noqa: E402
from utils import data  # noqa: E402
from utils.page import page_title, setup  # noqa: E402

setup("Match Prediction")
page_title("Module · Match Prediction", "Match Predictor",
           "Explainable win probabilities — learned from football, not from the bookmaker.")

teams = data.list_teams()
d_home = "FC Barcelona" if "FC Barcelona" in teams else teams[0]
d_away = "Real Madrid CF" if "Real Madrid CF" in teams else teams[1]
c1, c2, c3 = st.columns([1, 0.18, 1])
with c1:
    home = st.selectbox("Home team", teams, index=teams.index(d_home))
with c2:
    st.markdown('<div style="text-align:center;font-family:Manrope;font-weight:800;'
                f'color:{p.TEXT_FAINT};padding-top:2.0rem">VS</div>', unsafe_allow_html=True)
with c3:
    away = st.selectbox("Away team", teams, index=teams.index(d_away))

if home == away:
    st.warning("Select two different teams.")
    st.stop()

pred = data.predict_match(home, away)

# ------------------------------------------------------------------ Fixture banner
st.markdown(
    f'<div class="ciq-entity" style="text-align:center;margin-top:0.3rem">'
    f'<div style="display:flex;justify-content:center;align-items:center;gap:1.6rem;flex-wrap:wrap">'
    f'<div class="name" style="font-size:1.5rem">{home}</div>'
    f'<div style="color:{p.TEXT_FAINT};font-family:Manrope;font-weight:800">VS</div>'
    f'<div class="name" style="font-size:1.5rem">{away}</div></div>'
    f'<div class="meta">Model-estimated outcome probabilities</div></div>',
    unsafe_allow_html=True,
)

# ------------------------------------------------------------------ Probability cards
st.write("")
probs = {"home": pred["p_home"], "draw": pred["p_draw"], "away": pred["p_away"]}
lead_key = max(probs, key=probs.get)
pc1, pc2, pc3 = st.columns(3)
with pc1:
    probability_card(f"{home} win", pred["p_home"], p.SUCCESS, lead=(lead_key == "home"))
with pc2:
    probability_card("Draw", pred["p_draw"], p.TEXT_MUTED, lead=(lead_key == "draw"))
with pc3:
    probability_card(f"{away} win", pred["p_away"], p.ACCENT, lead=(lead_key == "away"))

# ------------------------------------------------------------------ Key factors
section_header("Key Factors", "Which football factors drive this prediction?")
st.markdown(f'<div class="ciq-muted" style="margin-bottom:0.4rem">Each factor pushes the '
            f'prediction toward <span style="color:{p.SUCCESS};font-weight:600">'
            f'{home}</span> (right) or <span style="color:{p.DANGER};font-weight:600">'
            f'{away}</span> (left) — the language of a SHAP explanation, made readable.</div>',
            unsafe_allow_html=True)
drivers = pred["drivers"]
max_abs = max((abs(v) for _, v in drivers), default=1.0) or 1.0
st.markdown('<div class="ciq-card">', unsafe_allow_html=True)
for label, val in drivers:
    shap_factor(label, val, max_abs)
st.markdown('</div>', unsafe_allow_html=True)

# ------------------------------------------------------------------ Beat the bookies
section_header("Beat the Bookies", "Does the model agree with the market?")
book = pred.get("bookmaker")
if book:
    rows = [("Home", "home", pred["p_home"], p.SUCCESS),
            ("Draw", "draw", pred["p_draw"], p.TEXT_MUTED),
            ("Away", "away", pred["p_away"], p.ACCENT)]
    cols = st.columns(3)
    for col, (lbl, key, mv, color) in zip(cols, rows):
        with col:
            diff = (mv - book[key]) * 100
            arrow = "▲" if diff >= 0 else "▼"
            caption(f"{lbl} — CoachIQ vs bookmaker")
            comparison_card("CoachIQ", f"{mv*100:.0f}%", accent=color)
            st.markdown(
                f'<div class="ciq-compare" style="margin-top:0.4rem">'
                f'<div class="c-lab">Bookmaker</div>'
                f'<div class="c-val" style="color:{p.TEXT_SECONDARY}">{book[key]*100:.0f}%'
                f' <span style="font-size:0.9rem;color:{p.SUCCESS if diff>=0 else p.DANGER}">'
                f'{arrow} {abs(diff):.0f}</span></div></div>',
                unsafe_allow_html=True)
else:
    st.info("No bookmaker odds on record for this exact fixture — model probabilities "
            "shown above stand alone.")

st.markdown(
    f'<div class="ciq-panel" style="margin-top:0.8rem;border-left:3px solid {p.ACCENT}">'
    f'<b style="color:{p.TEXT}">Why this matters.</b> '
    f'<span class="ciq-muted">The model does <b>not</b> use bookmaker odds as an input. '
    f'It independently learns football patterns from form, ratings and home advantage — so '
    f'agreement with the market is a validation, and disagreement is a potential edge.</span></div>',
    unsafe_allow_html=True)

# ------------------------------------------------------------------ Match report
section_header("Match Report", "What is the bottom line?")
ins = data.match_insight(pred)
insight_card(ins["headline"], ins["bullets"], ins["recommendation"], title="Match Report")
caption("Method: calibrated 3-class model, temporally validated (train on earlier seasons, "
        "test on later). Draws are inherently hard to call — probabilities are reported "
        "honestly, not rounded to look confident.")
