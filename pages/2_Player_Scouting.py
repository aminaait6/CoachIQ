"""Player Intelligence — a premium scouting workspace.

Pick a target player, find stylistically similar profiles (age-filtered to surface
younger alternatives), read the archetype map and strengths radar, and get a
plain-English scouting report.
"""
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).resolve().parent.parent))

import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402

from components import (  # noqa: E402
    caption, insight_card, player_card, player_header_card, section_header,
)
from styles import palette as p  # noqa: E402
from styles.charts import radar, style_fig  # noqa: E402
from utils import data  # noqa: E402
from utils.page import page_title, setup  # noqa: E402

setup("Player Intelligence")
page_title("Module · Player Intelligence", "Player Intelligence",
           "Find players who match a target profile — by playing style, not just name.")

players = data.list_players()
default = "Lionel Messi" if "Lionel Messi" in players else players[0]
c1, c2 = st.columns([2, 1])
with c1:
    player = st.selectbox("Target player", players, index=players.index(default))
with c2:
    max_age = st.slider("Max age of alternatives", 18, 38, 34,
                        help="Lower this to surface younger, cheaper alternatives.")

prof = data.player_profile(player)
meta_line = f'{prof["club"]} · {prof["position"]} · Age {prof["age"]}'
player_header_card(player, meta_line, archetype=prof["archetype"])

# ------------------------------------------------------------------ Similar players
section_header("Similar Players", "Which players fit this tactical profile?")
sim = data.similar_players(player, max_age=max_age, k=6)
if len(sim) == 0:
    st.info("No comparable profiles under the current age filter — try raising it.")
else:
    left, right = st.columns(2)
    for i, (_, row) in enumerate(sim.iterrows()):
        with (left if i % 2 == 0 else right):
            player_card(row["name"], row["club"], row["position"], int(row["age"]),
                        similarity=float(row["similarity"]), archetype=row["archetype"])

# ------------------------------------------------------------------ Radar + archetype map
section_header("Style & Strengths", "What defines this player, and who plays alike?")
colL, colR = st.columns([1, 1.25])
with colL:
    caption("Strengths profile" + (f" vs {sim.iloc[0]['name']}" if len(sim) else ""))
    axes = list(prof["skills"].keys())
    vals = list(prof["skills"].values())
    compare = compare_name = None
    if len(sim):
        compare = list(data.player_profile(sim.iloc[0]["name"])["skills"].values())
        compare_name = sim.iloc[0]["name"]
    st.plotly_chart(radar(axes, vals, name=player, compare_values=compare,
                          compare_name=compare_name), width="stretch")
with colR:
    caption("Archetype map — PCA projection of player style vectors")
    pm = data.player_map()
    fig = go.Figure()
    for arche in sorted(pm["archetype"].dropna().unique()):
        sub = pm[pm["archetype"] == arche]
        fig.add_trace(go.Scatter(
            x=sub["x"], y=sub["y"], mode="markers", name=arche,
            marker=dict(size=9, opacity=0.72, line=dict(width=0)),
            text=sub["name"], hovertemplate="%{text}<br>" + arche + "<extra></extra>",
        ))
    me = pm[pm["name"] == player]
    if len(me):
        fig.add_trace(go.Scatter(
            x=me["x"], y=me["y"], mode="markers", name=player, showlegend=False,
            marker=dict(size=20, color="rgba(0,0,0,0)", line=dict(width=2.4, color="#fff")),
            hoverinfo="skip"))
    fig.update_xaxes(showticklabels=False, title="")
    fig.update_yaxes(showticklabels=False, title="")
    fig.update_layout(legend=dict(orientation="h", y=-0.06, font=dict(size=10)))
    st.plotly_chart(style_fig(fig, height=430), width="stretch")

# ------------------------------------------------------------------ Scouting report
section_header("Scouting Report", "What should the scout do next?")
ins = data.scouting_insight(player, max_age)
insight_card(ins["headline"], ins["bullets"], ins["recommendation"],
             title="Scouting Report")
