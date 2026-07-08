"""Team Intelligence — a team's identity, evolution, and tactical profile."""
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).resolve().parent.parent))

import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402

from components import (  # noqa: E402
    caption, insight_card, metric_row, section_header, team_header_card,
)
from styles import palette as p  # noqa: E402
from styles.charts import radar, style_fig  # noqa: E402
from utils import data  # noqa: E402
from utils.page import page_title, setup  # noqa: E402

setup("Team Intelligence")
page_title("Module · Team Intelligence", "Team Intelligence",
           "Read a club's strength trajectory, tactical identity, and current form.")

teams = data.list_teams()
default = "FC Barcelona" if "FC Barcelona" in teams else teams[0]
team = st.selectbox("Select a team", teams, index=teams.index(default))

hdr = data.team_header(team)
team_header_card(hdr)

# ------------------------------------------------------------------ Metric cards
dna = data.team_dna(team)
ha = data.team_home_away(team)
home_gf = ha[ha["venue"] == "Home"]["goals_for"].iloc[0]
away_gf = ha[ha["venue"] == "Away"]["goals_for"].iloc[0]
form_pts = {"W": 3, "D": 1, "L": 0}
form_score = sum(form_pts.get(r, 0) for r in hdr["form"])
st.write("")
metric_row([
    {"label": "Attack Rating", "value": f'{dna["Attack"]}', "sub": "/ 100 percentile"},
    {"label": "Defense Rating", "value": f'{dna["Defense"]}', "sub": "/ 100 percentile"},
    {"label": "Form (last 5)", "value": f'{form_score}/15', "sub": "points"},
    {"label": "Home Attack", "value": f'{home_gf:.2f}', "sub": "goals / match"},
    {"label": "Away Attack", "value": f'{away_gf:.2f}', "sub": "goals / match"},
])

# ------------------------------------------------------------------ Elo evolution
section_header("Strength Evolution", "How has this team evolved?")
elo = data.team_elo_history(team)
fig = go.Figure()
fig.add_trace(go.Scatter(
    x=elo["date"], y=elo["elo"], mode="lines",
    line=dict(color=p.ACCENT, width=2.5, shape="spline"),
    fill="tozeroy", fillcolor="rgba(56,189,248,0.08)",
    hovertemplate="%{x|%b %Y}<br>Elo %{y:.0f}<extra></extra>",
))
if len(elo):
    fig.update_yaxes(range=[elo["elo"].min() - 40, elo["elo"].max() + 40], title="Elo rating")
st.plotly_chart(style_fig(fig, height=330), width="stretch")

# ------------------------------------------------------------------ Profile
section_header("Performance Profile", "Where does this team win and lose games?")
colA, colB = st.columns(2)
with colA:
    caption("Tactical fingerprint")
    rfig = radar(["Attack", "Defense", "Possession", "Build-up Speed", "Pressing"],
                 [dna["Attack"], dna["Defense"], dna["Possession"],
                  dna["Build-up Speed"], dna["Pressing"]], name=team)
    st.plotly_chart(rfig, width="stretch")
with colB:
    caption("Home vs Away — goals per match")
    hfig = go.Figure()
    hfig.add_trace(go.Bar(x=ha["venue"], y=ha["goals_for"], name="Goals for",
                          marker_color=p.ACCENT, marker_line_width=0))
    hfig.add_trace(go.Bar(x=ha["venue"], y=ha["goals_against"], name="Goals against",
                          marker_color=p.DANGER, marker_line_width=0))
    hfig.update_layout(barmode="group", legend=dict(orientation="h", y=-0.15))
    hfig.update_yaxes(title="Goals per match")
    st.plotly_chart(style_fig(hfig, height=360), width="stretch")

# Recent form timeline
caption("Recent form timeline")
pts = [form_pts.get(r, 0) for r in hdr["form"]]
tfig = go.Figure()
tfig.add_trace(go.Scatter(
    x=[f"Match {i+1}" for i in range(len(pts))], y=pts, mode="lines+markers",
    line=dict(color=p.TEXT_MUTED, width=2),
    marker=dict(size=13, color=[p.WIN if v == 3 else p.DRAW if v == 1 else p.LOSS for v in pts],
                line=dict(width=0)),
    text=hdr["form"], hovertemplate="%{x}<br>%{text}<extra></extra>",
))
tfig.update_yaxes(title="Points", tickvals=[0, 1, 3], range=[-0.4, 3.4])
st.plotly_chart(style_fig(tfig, height=230), width="stretch")

# ------------------------------------------------------------------ Insight
section_header("Analysis Summary", "What should the coach take away?")
ins = data.team_insight(team)
insight_card(ins["headline"], ins["bullets"], ins["recommendation"], title="Team Report")
