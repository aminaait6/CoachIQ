"""Tactical Analysis — an analyst-room view of a single match.

Shot map with true xG, an expected-goals summary, and a passing network. Real
StatsBomb event data when present; a labeled sample otherwise.
"""
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).resolve().parent.parent))

import numpy as np  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402

from components import caption, insight_card, metric_row, pill, section_header  # noqa: E402
from styles import palette as p  # noqa: E402
from styles.charts import style_fig  # noqa: E402
from utils import data  # noqa: E402
from utils.page import page_title, setup  # noqa: E402

setup("Tactical Analysis")
page_title("Module · Tactical Analysis", "Tactical Analysis",
           "An event-level report for a single match — shots, expected goals, and build-up.")

# ------------------------------------------------------------------ Match selector
matches = data.tactical_matches()
labels = matches["label"].tolist()
default_mid = data.default_showcase_match()
default_idx = int(matches.index[matches["match_id"] == default_mid][0]) \
    if default_mid in set(matches["match_id"]) else 0
choice = st.selectbox("Select a match", labels, index=default_idx)
match_id = int(matches.iloc[labels.index(choice)]["match_id"])

summary = data.tactical_summary(match_id)
home, away = summary.get("home", "Home"), summary.get("away", "Away")
score = f'{summary.get("score_home", "")}–{summary.get("score_away", "")}'
badge = (pill("Real StatsBomb data", "green") if data.TACTICAL_IS_REAL
         else pill("Sample data · illustrative", "gray"))
st.markdown(
    f'<div class="ciq-entity" style="margin-top:0.3rem">'
    f'<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.6rem">'
    f'<div><div class="name" style="font-size:1.55rem">{home} '
    f'<span style="color:{p.ACCENT}">{score}</span> {away}</div>'
    f'<div class="meta">Event-level analysis · true expected goals (xG)</div></div>'
    f'<div>{badge}</div></div></div>',
    unsafe_allow_html=True,
)

# ------------------------------------------------------------------ xG summary
section_header("Match Summary", "Who created the better chances?")
metric_row([
    {"label": f"xG · {home}", "value": f'{summary["xg_home"]:.2f}'},
    {"label": f"xG · {away}", "value": f'{summary["xg_away"]:.2f}'},
    {"label": f"Shots · {home}", "value": summary["shots_home"]},
    {"label": f"Shots · {away}", "value": summary["shots_away"]},
    {"label": f"Possession · {home}", "value": f'{summary["possession_home"]}%'},
])


def _draw_pitch(fig: go.Figure, x_max: int = 120, y_max: int = 80) -> None:
    """Draw a minimal full pitch (StatsBomb 120x80 coords)."""
    line = dict(color=p.BORDER_STRONG, width=1.4)
    fig.add_shape(type="rect", x0=0, y0=0, x1=x_max, y1=y_max, line=line)
    fig.add_shape(type="line", x0=60, y0=0, x1=60, y1=y_max, line=line)
    fig.add_shape(type="circle", x0=50, y0=30, x1=70, y1=50, line=line)
    fig.add_shape(type="rect", x0=102, y0=18, x1=120, y1=62, line=line)
    fig.add_shape(type="rect", x0=114, y0=30, x1=120, y1=50, line=line)
    fig.add_shape(type="rect", x0=0, y0=18, x1=18, y1=62, line=line)
    fig.add_shape(type="rect", x0=0, y0=30, x1=6, y1=50, line=line)
    fig.update_xaxes(range=[-2, x_max + 2], showgrid=False, showticklabels=False, zeroline=False)
    fig.update_yaxes(range=[-2, y_max + 2], showgrid=False, showticklabels=False,
                     zeroline=False, scaleanchor="x", scaleratio=1)


# ------------------------------------------------------------------ Shot map
section_header("Shot Map & Expected Goals",
               "Where did chances come from, and how good were they?")
shots = data.tactical_shots(match_id).copy()
# StatsBomb records every shot attacking left->right; mirror the away team to the
# left goal for a readable two-ended map.
away_mask = shots["team"] == away
shots.loc[away_mask, "x"] = 120 - shots.loc[away_mask, "x"]
shots.loc[away_mask, "y"] = 80 - shots.loc[away_mask, "y"]

sfig = go.Figure()
_draw_pitch(sfig)
for team, color in [(home, p.ACCENT), (away, p.WARNING)]:
    sub = shots[shots["team"] == team]
    goals = sub[sub["outcome"] == "Goal"]
    misses = sub[sub["outcome"] != "Goal"]
    sfig.add_trace(go.Scatter(
        x=misses["x"], y=misses["y"], mode="markers", name=f"{team} shot",
        marker=dict(size=misses["xg"] * 45 + 6, color=color, opacity=0.45,
                    line=dict(width=1, color=color)),
        hovertemplate="%{customdata[0]}<br>xG %{customdata[1]:.2f}<extra>" + team + "</extra>",
        customdata=misses[["player", "xg"]].to_numpy()))
    sfig.add_trace(go.Scatter(
        x=goals["x"], y=goals["y"], mode="markers", name=f"{team} goal",
        marker=dict(size=goals["xg"] * 45 + 12, color=color, symbol="star",
                    line=dict(width=1.5, color="#fff")),
        hovertemplate="GOAL · %{customdata[0]}<br>xG %{customdata[1]:.2f}<extra>" + team + "</extra>",
        customdata=goals[["player", "xg"]].to_numpy()))
sfig.update_layout(legend=dict(orientation="h", y=-0.05))
caption(f"Marker size ∝ shot quality (xG). Stars are goals. "
        f"{home} attack →, {away} attack ← (mirrored for clarity).")
st.plotly_chart(style_fig(sfig, height=440), width="stretch")

# ------------------------------------------------------------------ Passing network
section_header("Passing Network", "How did the team build its play?")
net_team = st.radio("Team", data.tactical_teams(match_id), horizontal=True, key="net_team")
nodes = data.tactical_passes(match_id, team=net_team)
nfig = go.Figure()
_draw_pitch(nfig)
coords = nodes[["x", "y"]].to_numpy()
for i in range(len(coords)):
    d = np.linalg.norm(coords - coords[i], axis=1)
    for j in np.argsort(d)[1:3]:
        nfig.add_trace(go.Scatter(
            x=[coords[i, 0], coords[j, 0]], y=[coords[i, 1], coords[j, 1]],
            mode="lines", line=dict(color="rgba(56,189,248,0.30)", width=1.4),
            hoverinfo="skip", showlegend=False))
nfig.add_trace(go.Scatter(
    x=nodes["x"], y=nodes["y"], mode="markers+text",
    text=nodes["player"], textposition="middle center",
    textfont=dict(size=9, color=p.BG),
    marker=dict(size=nodes["passes"] * 0.55 + 18, color=p.ACCENT,
                line=dict(width=1.5, color="#fff")),
    hovertemplate="%{text}<br>%{customdata} passes<extra></extra>",
    customdata=nodes["passes"], showlegend=False))
caption("Node size ∝ passing volume; edges show the dominant build-up links.")
st.plotly_chart(style_fig(nfig, height=440), width="stretch")

# ------------------------------------------------------------------ Insight
section_header("Tactical Notes", "What does this match tell an analyst?")
ins = data.tactical_insight(match_id)
insight_card(ins["headline"], ins["bullets"], ins["recommendation"], title="Tactical Report")
