"""CoachIQ data boundary — THE swap point between UI and real data.

================================================================================
WHY THIS FILE EXISTS
================================================================================
Every page in CoachIQ gets its data ONLY through the functions in this module.
No page reads a CSV, queries SQLite, or fabricates numbers inline. That means:

  * Today  -> these functions return realistic, DETERMINISTIC placeholder data
             (seeded, so the demo is identical every run — no surprises on stage).
  * Later  -> you replace each function body with a read from the Parquet feature
             store (team_features.parquet, player_vectors.parquet,
             match_features.parquet) defined in PIPELINE.md. The function
             SIGNATURES and RETURN SHAPES stay the same, so no page changes.

Each function documents the real source it will map to. Search for "REAL SOURCE".

The rule from the brief — "Do not create fake ML results" — is honored like this:
placeholders are clearly labeled as illustrative sample data via IS_PLACEHOLDER,
and the UI surfaces a "Sample data" badge so judges are never misled. When the
Parquet artifacts exist, flip DATA_MODE to "parquet".
================================================================================
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from functools import lru_cache

import numpy as np
import pandas as pd

from utils import config as _cfg

# When real artifacts exist, the app reads Parquet; otherwise it falls back to
# clearly labeled placeholder data so pages still render during development.
_REQUIRED_ARTIFACTS = [
    "dim_team.parquet",
    "dim_player.parquet",
    "team_features.parquet",
    "player_vectors.parquet",
    "match_features.parquet",
]


def _feature_store_ready() -> bool:
    return all((_cfg.FEATURE_STORE_DIR / name).exists() for name in _REQUIRED_ARTIFACTS) and (
        _cfg.MODEL_DIR / "match_model.json"
    ).exists()


DATA_MODE = "parquet" if _feature_store_ready() else "placeholder"
IS_PLACEHOLDER = DATA_MODE == "placeholder"

# One global seed => the demo shows the same numbers every single run.
_SEED = 42


def _rng(salt: int = 0) -> np.random.Generator:
    return np.random.default_rng(_SEED + salt)


def _stable_salt(*parts: object, modulo: int = 10_000) -> int:
    """Stable integer seed salt across Python processes and machines."""
    key = "|".join(str(p) for p in parts)
    digest = hashlib.blake2s(key.encode("utf-8"), digest_size=4).hexdigest()
    return int(digest, 16) % modulo


@lru_cache(maxsize=None)
def _parquet(name: str) -> pd.DataFrame:
    return pd.read_parquet(_cfg.FEATURE_STORE_DIR / name)


@lru_cache(maxsize=1)
def _match_model() -> dict:
    return json.loads((_cfg.MODEL_DIR / "match_model.json").read_text(encoding="utf-8"))


def _parquet_mode() -> bool:
    return DATA_MODE == "parquet"


def _team_lookup() -> pd.DataFrame:
    return _parquet("dim_team.parquet")


def _player_lookup() -> pd.DataFrame:
    return _parquet("dim_player.parquet").merge(
        _parquet("player_vectors.parquet")[[
            "player_api_id", "archetype", "pca_x", "pca_y", "performance_score",
        ]],
        on=["player_api_id", "performance_score"],
        how="inner",
    )


def _latest_team_row(team_api_id: int) -> pd.Series:
    rows = _parquet("team_features.parquet")
    sub = rows[rows["team_api_id"] == team_api_id].sort_values("date")
    if sub.empty:
        raise KeyError(f"Unknown team_api_id: {team_api_id}")
    return sub.iloc[-1]


def _team_id(name: str) -> int | None:
    teams = _team_lookup()
    row = teams[teams["team_long_name"] == name]
    if row.empty:
        return None
    return int(row.iloc[0]["team_api_id"])


def _scale_score(value: float, low: float, high: float) -> int:
    if pd.isna(value) or high <= low:
        return 50
    return int(np.clip(round((value - low) / (high - low) * 100), 0, 100))


# ==============================================================================
# STATIC REFERENCE / DIMENSION DATA
# REAL SOURCE: dim_team.parquet, dim_player.parquet
# ==============================================================================

_TEAMS = [
    # name, league, short, base_elo
    ("Barcelona", "La Liga", "BAR", 1845),
    ("Real Madrid", "La Liga", "RMA", 1838),
    ("Atlético Madrid", "La Liga", "ATM", 1760),
    ("Manchester City", "Premier League", "MCI", 1852),
    ("Liverpool", "Premier League", "LIV", 1815),
    ("Manchester United", "Premier League", "MUN", 1748),
    ("Chelsea", "Premier League", "CHE", 1739),
    ("Bayern Munich", "Bundesliga", "BAY", 1861),
    ("Borussia Dortmund", "Bundesliga", "BVB", 1772),
    ("Juventus", "Serie A", "JUV", 1794),
    ("Inter", "Serie A", "INT", 1770),
    ("Napoli", "Serie A", "NAP", 1758),
    ("Paris Saint-Germain", "Ligue 1", "PSG", 1820),
]


@dataclass(frozen=True)
class Team:
    name: str
    league: str
    short: str
    elo: int


def list_teams() -> list[str]:
    """All selectable team names, alphabetical. REAL SOURCE: dim_team.parquet."""
    if _parquet_mode():
        return sorted(_team_lookup()["team_long_name"].dropna().unique().tolist())
    return sorted(t[0] for t in _TEAMS)


def get_team(name: str) -> Team:
    if _parquet_mode():
        teams = _team_lookup()
        row = teams[teams["team_long_name"] == name]
        if not row.empty:
            item = row.iloc[0]
            latest = _latest_team_row(int(item["team_api_id"]))
            return Team(
                str(item["team_long_name"]),
                str(item.get("league_name") or "—"),
                str(item.get("team_short_name") or str(item["team_long_name"])[:3]).upper(),
                int(round(latest["elo_pre"])),
            )
    for n, lg, sh, elo in _TEAMS:
        if n == name:
            return Team(n, lg, sh, elo)
    # Fallback keeps the UI robust if an unknown name is passed.
    return Team(name, "—", name[:3].upper(), 1600)


# ==============================================================================
# PLATFORM-LEVEL STATS (Home page)
# REAL SOURCE: row counts from the Match / League / Player tables.
# ==============================================================================

def platform_stats() -> dict:
    if _parquet_mode():
        matches = _parquet("match_features.parquet")
        players = _parquet("dim_player.parquet")
        teams = _team_lookup()
        seasons = sorted(matches["season"].dropna().unique())
        return {
            "matches": f"{len(matches):,}",
            "leagues": f"{teams['league_id'].nunique():,}",
            "players": f"{len(players):,}",
            "seasons": f"{seasons[0].split('/')[0]}–{seasons[-1].split('/')[-1]}" if seasons else "—",
        }
    return {
        "matches": "25,000+",
        "leagues": "11",
        "players": "10,000+",
        "seasons": "2008–2016",
    }


# ==============================================================================
# MODULE 1 — TEAM INTELLIGENCE
# REAL SOURCE: team_features.parquet (elo_pre, form_ppg_5, gf_5, ga_5, style cols)
# ==============================================================================

def team_header(name: str) -> dict:
    """Headline card values for a team. REAL SOURCE: latest team_features row."""
    if _parquet_mode():
        team_api_id = _team_id(name)
        if team_api_id is not None:
            t = get_team(name)
            tf = _parquet("team_features.parquet")
            sub = tf[tf["team_api_id"] == team_api_id].sort_values("date")
            latest = sub.iloc[-1]
            season = sub[sub["season"] == latest["season"]]
            first_elo = season.iloc[0]["elo_pre"] if len(season) else latest["elo_pre"]
            league_latest = (
                tf[tf["league_id"] == latest["league_id"]]
                .sort_values("date")
                .groupby("team_api_id", as_index=False)
                .tail(1)
                .sort_values("elo_pre", ascending=False)
                .reset_index(drop=True)
            )
            rank_rows = league_latest.index[league_latest["team_api_id"] == team_api_id].tolist()
            return {
                "name": t.name,
                "league": t.league,
                "short": t.short,
                "elo": int(round(latest["elo_pre"])),
                "elo_delta": int(round(latest["elo_pre"] - first_elo)),
                "form": sub["result"].tail(5).tolist(),
                "rank": int(rank_rows[0] + 1) if rank_rows else "—",
            }
    t = get_team(name)
    rng = _rng(_stable_salt("team_header", name))
    form = [str(r) for r in rng.choice(["W", "W", "W", "D", "L"], size=5,
                                       p=[0.34, 0.24, 0.16, 0.16, 0.10])]
    return {
        "name": t.name,
        "league": t.league,
        "short": t.short,
        "elo": t.elo,
        "elo_delta": int(rng.integers(-40, 130)),   # change over last season
        "form": form,
        "rank": int(rng.integers(1, 6)),
    }


def team_elo_history(name: str) -> pd.DataFrame:
    """Elo trajectory over the sample period.

    REAL SOURCE: team_features.parquet -> select elo_pre ordered by date for team.
    Returns columns: date, elo.
    """
    if _parquet_mode():
        team_api_id = _team_id(name)
        if team_api_id is not None:
            rows = _parquet("team_features.parquet")
            sub = rows[rows["team_api_id"] == team_api_id].sort_values("date")
            return sub[["date", "elo_pre"]].rename(columns={"elo_pre": "elo"}).reset_index(drop=True)
    t = get_team(name)
    rng = _rng(_stable_salt("team_elo_history", name))
    n = 96  # ~ monthly points across the sample window
    dates = pd.date_range("2008-08-01", periods=n, freq="ME")
    # Random walk that lands near the team's known current elo.
    steps = rng.normal(0, 14, size=n).cumsum()
    series = 1500 + steps
    series = series - series[-1] + t.elo  # anchor endpoint to current elo
    return pd.DataFrame({"date": dates, "elo": series.round(0)})


def team_dna(name: str) -> dict:
    """Tactical identity metrics (0-100). REAL SOURCE: Team_Attributes as-of join.

    Keys map to buildUpPlaySpeed, buildUpPlayPassing, chanceCreation*, defence*.
    """
    if _parquet_mode():
        team_api_id = _team_id(name)
        if team_api_id is not None:
            tf = _parquet("team_features.parquet")
            latest = _latest_team_row(team_api_id)
            latest_by_team = tf.sort_values("date").groupby("team_api_id", as_index=False).tail(1)
            attack_raw = latest[["chance_shooting", "chance_passing", "buildup_speed"]].mean()
            defense_raw = latest[["defence_pressure", "defence_width", "defence_aggression"]].mean()
            possession_raw = latest[["buildup_passing", "chance_passing"]].mean()
            return {
                "Attack": _scale_score(attack_raw, latest_by_team[["chance_shooting", "chance_passing", "buildup_speed"]].mean(axis=1).min(), latest_by_team[["chance_shooting", "chance_passing", "buildup_speed"]].mean(axis=1).max()),
                "Defense": _scale_score(defense_raw, latest_by_team[["defence_pressure", "defence_width", "defence_aggression"]].mean(axis=1).min(), latest_by_team[["defence_pressure", "defence_width", "defence_aggression"]].mean(axis=1).max()),
                "Possession": _scale_score(possession_raw, latest_by_team[["buildup_passing", "chance_passing"]].mean(axis=1).min(), latest_by_team[["buildup_passing", "chance_passing"]].mean(axis=1).max()),
                "Build-up Speed": int(round(latest["buildup_speed"])) if pd.notna(latest["buildup_speed"]) else 50,
                "Pressing": int(round(latest["defence_pressure"])) if pd.notna(latest["defence_pressure"]) else 50,
            }
    rng = _rng(_stable_salt("team_dna", name))
    return {
        "Attack": int(rng.integers(62, 96)),
        "Defense": int(rng.integers(55, 92)),
        "Possession": int(rng.integers(58, 94)),
        "Build-up Speed": int(rng.integers(40, 90)),
        "Pressing": int(rng.integers(45, 90)),
    }


def team_home_away(name: str) -> pd.DataFrame:
    """Home vs away goals for/against. REAL SOURCE: aggregate of Match by venue.

    Columns: venue, goals_for, goals_against.
    """
    if _parquet_mode():
        team_api_id = _team_id(name)
        if team_api_id is not None:
            rows = _parquet("team_features.parquet")
            sub = rows[rows["team_api_id"] == team_api_id]
            grouped = sub.groupby("is_home").agg(
                goals_for=("goals_for", "mean"),
                goals_against=("goals_against", "mean"),
            )
            return pd.DataFrame({
                "venue": ["Home", "Away"],
                "goals_for": [
                    round(float(grouped.loc[True, "goals_for"]), 2) if True in grouped.index else np.nan,
                    round(float(grouped.loc[False, "goals_for"]), 2) if False in grouped.index else np.nan,
                ],
                "goals_against": [
                    round(float(grouped.loc[True, "goals_against"]), 2) if True in grouped.index else np.nan,
                    round(float(grouped.loc[False, "goals_against"]), 2) if False in grouped.index else np.nan,
                ],
            })
    rng = _rng(_stable_salt("team_home_away", name))
    return pd.DataFrame({
        "venue": ["Home", "Away"],
        "goals_for": [round(rng.uniform(2.0, 2.8), 2), round(rng.uniform(1.3, 2.1), 2)],
        "goals_against": [round(rng.uniform(0.6, 1.1), 2), round(rng.uniform(1.0, 1.7), 2)],
    })


def team_attack_defense(name: str) -> dict:
    """Attack & defense ratings (0-100) for the profile comparison."""
    if _parquet_mode():
        dna = team_dna(name)
        return {"attack": dna["Attack"], "defense": dna["Defense"]}
    rng = _rng(_stable_salt("team_attack_defense", name))
    return {"attack": int(rng.integers(68, 95)), "defense": int(rng.integers(58, 90))}


def team_insight(name: str) -> dict:
    """AI Insight Card content for a team.

    REAL SOURCE (later): a rules/NLG function reading the team's real features and
    emitting headline + bullet drivers. Kept as structured data (not a hard string)
    so the same renderer works for real output.
    """
    hdr = team_header(name)
    dna = team_dna(name)
    strong = max(dna, key=dna.get)
    weak = min(dna, key=dna.get)
    trend = "rising" if hdr["elo_delta"] >= 0 else "declining"
    return {
        "headline": (
            f"{name} rates as an elite **{strong.lower()}** side with a "
            f"{trend} strength trajectory."
        ),
        "bullets": [
            f"Elo {'+' if hdr['elo_delta'] >= 0 else ''}{hdr['elo_delta']} over the last "
            f"season — form is {trend}.",
            f"Strongest dimension: **{strong}** ({dna[strong]}/100).",
            f"Main improvement opportunity: **{weak}** ({dna[weak]}/100).",
        ],
        "recommendation": (
            f"Prioritize {weak.lower()} to convert strong {strong.lower()} output into "
            f"more consistent results, especially away from home."
        ),
    }


# ==============================================================================
# MODULE 2 — PLAYER SCOUTING
# REAL SOURCE: player_vectors.parquet (z-scored skills, archetype, pca_x/y)
# ==============================================================================

_SKILL_AXES = ["Passing", "Shooting", "Dribbling", "Defense", "Physical", "Pace"]

_PLAYERS = [
    # name, club, position, age, archetype
    ("Luka Modrić", "Real Madrid", "CM", 30, "Deep-Lying Playmaker"),
    ("Andrés Iniesta", "Barcelona", "CM", 31, "Deep-Lying Playmaker"),
    ("Toni Kroos", "Real Madrid", "CM", 25, "Deep-Lying Playmaker"),
    ("David Silva", "Manchester City", "AM", 29, "Creative Winger"),
    ("Kevin De Bruyne", "Manchester City", "AM", 24, "Creative Winger"),
    ("Sergio Busquets", "Barcelona", "DM", 27, "Deep-Lying Playmaker"),
    ("Lionel Messi", "Barcelona", "RW", 28, "Creative Winger"),
    ("Cristiano Ronaldo", "Real Madrid", "LW", 30, "Goal Poacher"),
    ("Sergio Ramos", "Real Madrid", "CB", 29, "Ball-Playing Defender"),
    ("Gerard Piqué", "Barcelona", "CB", 28, "Ball-Playing Defender"),
    ("Robert Lewandowski", "Bayern Munich", "ST", 27, "Goal Poacher"),
    ("Paul Pogba", "Juventus", "CM", 22, "Box-to-Box Engine"),
]

_ARCHETYPES = ["Deep-Lying Playmaker", "Creative Winger", "Ball-Playing Defender",
               "Goal Poacher", "Box-to-Box Engine"]


def list_players() -> list[str]:
    if _parquet_mode():
        players = _player_lookup().sort_values("performance_score", ascending=False)
        return players["player_name"].dropna().head(800).tolist()
    return [pl[0] for pl in _PLAYERS]


def _player_row(name: str):
    if _parquet_mode():
        players = _player_lookup()
        row = players[players["player_name"] == name]
        if not row.empty:
            item = row.iloc[0]
            club = str(item.get("club") or "—")  # real club, derived from lineups
            return (
                str(item["player_name"]),
                club,
                str(item.get("position_group") or "Player"),
                int(round(float(item["age"]))) if pd.notna(item["age"]) else 0,
                str(item.get("archetype") or "Player Profile"),
            )
    for row in _PLAYERS:
        if row[0] == name:
            return row
    return (name, "—", "CM", 27, "Box-to-Box Engine")


def _skill_vector(name: str) -> dict:
    """Per-player 0-100 profile on the six radar axes.

    REAL SOURCE: player_vectors.parquet raw skill columns collapsed to 6 groups.
    Archetype biases the shape so similar players genuinely look similar.
    """
    if _parquet_mode():
        vectors = _parquet("player_vectors.parquet")
        row = vectors[vectors["player_name"] == name]
        if not row.empty:
            item = row.iloc[0]
            groups = {
                "Passing": ["short_passing", "long_passing", "vision"],
                "Shooting": ["finishing", "shot_power", "long_shots", "positioning"],
                "Dribbling": ["dribbling", "ball_control", "agility"],
                "Defense": ["interceptions", "marking", "standing_tackle", "sliding_tackle"],
                "Physical": ["stamina", "strength", "jumping", "balance"],
                "Pace": ["acceleration", "sprint_speed"],
            }
            return {
                label: int(round(float(item[cols].mean())))
                for label, cols in groups.items()
            }
    _, _, _, _, arche = _player_row(name)
    base = {
        "Deep-Lying Playmaker": [92, 55, 78, 62, 60, 60],
        "Creative Winger":      [85, 78, 90, 40, 58, 82],
        "Ball-Playing Defender":[80, 45, 60, 90, 84, 66],
        "Goal Poacher":         [70, 94, 82, 38, 74, 84],
        "Box-to-Box Engine":    [80, 74, 80, 76, 82, 78],
    }[arche]
    rng = _rng(_stable_salt("skill_vector", name))
    vals = np.clip(np.array(base) + rng.integers(-6, 7, size=6), 30, 99)
    return dict(zip(_SKILL_AXES, [int(v) for v in vals]))


def player_profile(name: str) -> dict:
    n, club, pos, age, arche = _player_row(name)
    return {"name": n, "club": club, "position": pos, "age": age,
            "archetype": arche, "skills": _skill_vector(n)}


def similar_players(name: str, max_age: int | None = None, k: int = 6) -> pd.DataFrame:
    """Cosine-similar players by style vector.

    REAL SOURCE: cosine KNN over z-scored player_vectors, excluding overall_rating.
    Returns: name, club, position, age, similarity (0-1), archetype.
    """
    if _parquet_mode():
        vectors = _parquet("player_vectors.parquet")  # already carries a real 'club'
        players = _player_lookup()[["player_api_id", "player_name", "age", "position_group"]]
        df = vectors.merge(players, on=["player_api_id", "player_name", "age"], how="left")
        row = df[df["player_name"] == name]
        if row.empty:
            return pd.DataFrame(columns=["name", "club", "position", "age", "similarity", "archetype"])
        z_cols = [c for c in vectors.columns if c.endswith("_z")]
        matrix = df[z_cols].to_numpy(dtype=float)
        target = row.iloc[0][z_cols].to_numpy(dtype=float)
        denom = np.linalg.norm(matrix, axis=1) * np.linalg.norm(target)
        similarity = np.divide(matrix @ target, denom, out=np.zeros(len(df)), where=denom != 0)
        out = pd.DataFrame({
            "name": df["player_name"],
            "club": df["club"].fillna("—"),
            "position": df["position_group"].fillna("Player"),
            "age": df["age"].round(0).fillna(0).astype(int),
            "similarity": similarity.round(4),
            "archetype": df["archetype"],
        })
        out = out[out["name"] != name].sort_values("similarity", ascending=False)
        if max_age is not None:
            out = out[out["age"] <= max_age]
        return out.head(k).reset_index(drop=True)
    target = np.array(list(_skill_vector(name).values()), dtype=float)
    rows = []
    for n, club, pos, age, arche in _PLAYERS:
        if n == name:
            continue
        v = np.array(list(_skill_vector(n).values()), dtype=float)
        cos = float(np.dot(target, v) / (np.linalg.norm(target) * np.linalg.norm(v)))
        rows.append({"name": n, "club": club, "position": pos, "age": age,
                     "similarity": round(cos, 4), "archetype": arche})
    df = pd.DataFrame(rows).sort_values("similarity", ascending=False)
    if max_age is not None:
        df = df[df["age"] <= max_age]
    return df.head(k).reset_index(drop=True)


def player_map() -> pd.DataFrame:
    """2D PCA scatter of all players, colored by archetype cluster.

    REAL SOURCE: player_vectors.parquet pca_x, pca_y, archetype_cluster.
    Layout here is derived deterministically from each player's skill vector so
    the map is stable and clusters are visually separated.
    """
    if _parquet_mode():
        vectors = _parquet("player_vectors.parquet")
        players = _player_lookup()[["player_api_id", "player_name", "age"]]
        df = vectors.merge(players, on=["player_api_id", "player_name", "age"], how="left")
        top = df.sort_values("performance_score", ascending=False).head(350)
        return pd.DataFrame({
            "name": top["player_name"],
            "archetype": top["archetype"],
            "age": top["age"].round(0).fillna(0).astype(int),
            "club": top["club"].fillna("—") if "club" in top.columns else "—",
            "x": top["pca_x"],
            "y": top["pca_y"],
        })
    rng = _rng(99)
    rows = []
    # Give each archetype a rough centroid so clusters separate on screen.
    centroids = {
        a: (float(np.cos(2 * np.pi * i / len(_ARCHETYPES))),
            float(np.sin(2 * np.pi * i / len(_ARCHETYPES))))
        for i, a in enumerate(_ARCHETYPES)
    }
    for n, club, pos, age, arche in _PLAYERS:
        cx, cy = centroids[arche]
        rows.append({
            "name": n, "archetype": arche, "age": age, "club": club,
            "x": cx * 2.4 + rng.normal(0, 0.28),
            "y": cy * 2.4 + rng.normal(0, 0.28),
        })
    return pd.DataFrame(rows)


def scouting_insight(name: str, max_age: int | None) -> dict:
    prof = player_profile(name)
    sim = similar_players(name, max_age=max_age, k=3)
    younger = sim[sim["age"] < prof["age"]]
    alt = younger.iloc[0] if len(younger) else (sim.iloc[0] if len(sim) else None)
    bullets = [
        f"Profile classified as **{prof['archetype']}** from clustering of style attributes.",
        f"Closest stylistic match: **{sim.iloc[0]['name']}** "
        f"({sim.iloc[0]['similarity']*100:.0f}% similar)." if len(sim) else
        "No comparable profiles within the current filter.",
    ]
    if alt is not None:
        bullets.append(
            f"Scouting angle: **{alt['name']}** ({alt['club']}, age {alt['age']}) offers a "
            f"similar style{' at a younger age' if alt['age'] < prof['age'] else ''}."
        )
    return {
        "headline": f"{name}'s profile is closest to {prof['archetype'].lower()}s.",
        "bullets": bullets,
        "recommendation": "Use the age filter to surface cheaper, younger alternatives "
                          "that match the same tactical style.",
    }


# ==============================================================================
# MODULE 3 — MATCH PREDICTOR
# REAL SOURCE: match_features.parquet + trained GBM (probs) + SHAP (drivers)
# ==============================================================================

def predict_match(home: str, away: str) -> dict:
    """Model probabilities + SHAP-style drivers for a fixture.

    REAL SOURCE (later):
      * probs  <- calibrated GBM.predict_proba on the assembled feature row
      * drivers<- shap_values for that row, mapped to readable feature names
      * bookmaker <- consensus de-margined odds from match_features (BENCHMARK)
    Return shape is kept identical so swapping in the real model is a drop-in.
    """
    if _parquet_mode():
        return _predict_match_parquet(home, away)
    ht, at = get_team(home), get_team(away)
    # A transparent, explainable stand-in: logistic on the Elo gap + home edge.
    # (This is illustrative — clearly a placeholder, not a trained model output.)
    home_edge = 65  # Elo points of home advantage
    diff = (ht.elo + home_edge) - at.elo
    p_home = 1 / (1 + 10 ** (-diff / 400))
    # Carve a draw share that shrinks as the gap widens.
    p_draw = 0.27 * np.exp(-abs(diff) / 500)
    p_home_adj = p_home * (1 - p_draw)
    p_away_adj = (1 - p_home) * (1 - p_draw)
    probs = np.array([p_home_adj, p_draw, p_away_adj])
    probs = probs / probs.sum()

    # SHAP-style contribution list (sign = direction toward home win).
    rng = _rng(_stable_salt("predict_match", home, away))
    drivers = [
        ("Elo rating advantage", round((diff) / 400, 2)),
        ("Recent form (last 5)", round(float(rng.uniform(-0.15, 0.30)), 2)),
        ("Home advantage", round(0.12 + float(rng.uniform(0, 0.06)), 2)),
        ("Lineup strength", round(float(rng.uniform(-0.20, 0.25)), 2)),
        ("Defensive stability", round(float(rng.uniform(-0.22, 0.18)), 2)),
        ("Attacking efficiency", round(float(rng.uniform(-0.15, 0.28)), 2)),
    ]
    drivers.sort(key=lambda d: abs(d[1]), reverse=True)

    # Bookmaker consensus (BENCHMARK ONLY — never an input to the model).
    noise = rng.normal(0, 0.03, size=3)
    book = np.clip(probs + noise, 0.02, None)
    book = book / book.sum()

    return {
        "home": home, "away": away,
        "p_home": float(probs[0]), "p_draw": float(probs[1]), "p_away": float(probs[2]),
        "drivers": drivers,
        "bookmaker": {"home": float(book[0]), "draw": float(book[1]), "away": float(book[2])},
    }


def _predict_match_parquet(home: str, away: str) -> dict:
    model = _match_model()
    feature_cols = model["feature_cols"]
    match_features = _parquet("match_features.parquet")
    home_id = _team_id(home)
    away_id = _team_id(away)
    if home_id is None or away_id is None:
        raise ValueError("Unknown team selected")

    exact = match_features[
        (match_features["home_team_api_id"] == home_id)
        & (match_features["away_team_api_id"] == away_id)
    ].dropna(subset=feature_cols)
    bookmaker = None
    source = "projected_latest_team_features"
    if not exact.empty:
        row = exact.sort_values("date").iloc[-1]
        feature_values = row[feature_cols].astype(float).to_numpy()
        odds = row[["p_home_odds", "p_draw_odds", "p_away_odds"]]
        if odds.notna().all():
            bookmaker = {
                "home": float(odds["p_home_odds"]),
                "draw": float(odds["p_draw_odds"]),
                "away": float(odds["p_away_odds"]),
            }
        source = f"historical_fixture_{int(row['match_api_id'])}"
    else:
        feature_values = np.array([
            _projected_match_features(home_id, away_id).get(col, np.nan)
            for col in feature_cols
        ], dtype=float)

    mean = np.array(model["mean"], dtype=float)
    scale = np.array(model["scale"], dtype=float)
    clean = np.where(np.isnan(feature_values), mean, feature_values)
    z = (clean - mean) / scale
    weights = np.array(model["weights"], dtype=float)
    bias = np.array(model["bias"], dtype=float)
    probs = softmax_1d(z @ weights + bias)

    home_vs_away = z * (weights[:, 0] - weights[:, 2])
    labels = {
        "elo_diff": "Elo rating advantage",
        "form_ppg_diff": "Recent form (last 5)",
        "gf_diff": "Recent attacking output",
        "ga_diff": "Recent defensive record",
        "lineup_rating_diff": "Lineup strength",
        "attack_rating_diff": "Attacking talent",
        "defense_rating_diff": "Defensive talent",
        "buildup_speed_diff": "Build-up speed",
        "buildup_passing_diff": "Build-up passing",
        "chance_shooting_diff": "Chance creation shooting",
        "defence_pressure_diff": "Defensive pressure",
        "defence_width_diff": "Defensive width",
        "home_advantage": "Home advantage",
    }
    drivers = [
        (labels.get(col, col), round(float(value), 2))
        for col, value in zip(feature_cols, home_vs_away)
        if not np.isnan(value)
    ]
    drivers.sort(key=lambda d: abs(d[1]), reverse=True)

    return {
        "home": home,
        "away": away,
        "p_home": float(probs[0]),
        "p_draw": float(probs[1]),
        "p_away": float(probs[2]),
        "drivers": drivers[:8],
        "bookmaker": bookmaker,
        "model_metrics": model.get("metrics", {}),
        "source": source,
    }


def _projected_match_features(home_id: int, away_id: int) -> dict:
    home_row = _latest_team_row(home_id)
    away_row = _latest_team_row(away_id)
    latest_lineups = _latest_team_lineups()
    home_lineup = latest_lineups.get(home_id, {})
    away_lineup = latest_lineups.get(away_id, {})
    values = {
        "elo_diff": home_row["elo_pre"] - away_row["elo_pre"],
        "form_ppg_diff": home_row["form_ppg_5"] - away_row["form_ppg_5"],
        "gf_diff": home_row["gf_5"] - away_row["gf_5"],
        "ga_diff": home_row["ga_5"] - away_row["ga_5"],
        "lineup_rating_diff": home_lineup.get("lineup_rating", np.nan) - away_lineup.get("lineup_rating", np.nan),
        "attack_rating_diff": home_lineup.get("attack_rating", np.nan) - away_lineup.get("attack_rating", np.nan),
        "defense_rating_diff": home_lineup.get("defense_rating", np.nan) - away_lineup.get("defense_rating", np.nan),
        "buildup_speed_diff": home_row["buildup_speed"] - away_row["buildup_speed"],
        "buildup_passing_diff": home_row["buildup_passing"] - away_row["buildup_passing"],
        "chance_shooting_diff": home_row["chance_shooting"] - away_row["chance_shooting"],
        "defence_pressure_diff": home_row["defence_pressure"] - away_row["defence_pressure"],
        "defence_width_diff": home_row["defence_width"] - away_row["defence_width"],
        "home_advantage": 1.0,
    }
    return values


@lru_cache(maxsize=1)
def _latest_team_lineups() -> dict[int, dict]:
    mf = _parquet("match_features.parquet")
    rows = []
    for side in ["home", "away"]:
        sub = mf[[
            "date", f"{side}_team_api_id", f"{side}_lineup_rating",
            f"{side}_attack_rating", f"{side}_defense_rating",
        ]].rename(columns={
            f"{side}_team_api_id": "team_api_id",
            f"{side}_lineup_rating": "lineup_rating",
            f"{side}_attack_rating": "attack_rating",
            f"{side}_defense_rating": "defense_rating",
        })
        rows.append(sub)
    latest = (
        pd.concat(rows, ignore_index=True)
        .dropna(subset=["team_api_id"])
        .sort_values("date")
        .groupby("team_api_id", as_index=False)
        .tail(1)
    )
    return {
        int(row["team_api_id"]): {
            "lineup_rating": float(row["lineup_rating"]) if pd.notna(row["lineup_rating"]) else np.nan,
            "attack_rating": float(row["attack_rating"]) if pd.notna(row["attack_rating"]) else np.nan,
            "defense_rating": float(row["defense_rating"]) if pd.notna(row["defense_rating"]) else np.nan,
        }
        for _, row in latest.iterrows()
    }


def softmax_1d(logits: np.ndarray) -> np.ndarray:
    shifted = logits - np.max(logits)
    exp = np.exp(shifted)
    return exp / exp.sum()


def match_insight(pred: dict) -> dict:
    home, away = pred["home"], pred["away"]
    outcome_probs = {"home": pred["p_home"], "draw": pred["p_draw"], "away": pred["p_away"]}
    fav_key = max(outcome_probs, key=outcome_probs.get)
    fav_txt = {"home": home, "draw": "a draw", "away": away}[fav_key]
    pos = [d for d in pred["drivers"] if d[1] > 0][:3]
    return {
        "headline": (
            f"The model favors **{fav_txt}** at "
            f"**{outcome_probs[fav_key]*100:.0f}%**."
        ),
        "bullets": [f"{'+' if v > 0 else ''}{v} · {label}" for label, v in pos],
        "recommendation": (
            "Probabilities are model-derived from football features only — bookmaker "
            "odds are shown for comparison, never used as an input."
        ),
    }


# ==============================================================================
# MODULE 4 — TACTICAL ANALYSIS (StatsBomb showcase)
# REAL SOURCE: StatsBomb open-data event JSON via utils/statsbomb.py.
# This module uses REAL measured data (true xG, true event locations) whenever the
# StatsBomb files are present; it falls back to a labeled sample only if they are
# missing, so the page always renders.
# ==============================================================================

from utils import config as _cfg  # noqa: E402

try:
    from utils import statsbomb as _sb
    _SB_OK = _cfg.statsbomb_available()
except Exception:  # pragma: no cover - defensive
    _SB_OK = False

# The tactical page reports real data separately from the placeholder badge.
TACTICAL_IS_REAL = _SB_OK


def tactical_matches() -> pd.DataFrame:
    """Selectable showcase matches. Columns: match_id, label. Best stage first."""
    if _SB_OK:
        am = _sb.available_matches()
        return am[["match_id", "label", "stage", "competition"]].copy()
    return pd.DataFrame([{"match_id": 0, "label": "Sample match (StatsBomb data not found)",
                          "stage": "", "competition": ""}])


def default_showcase_match() -> int:
    if _SB_OK:
        m = tactical_matches()
        return int(m.iloc[0]["match_id"])
    return 0


def tactical_shots(match_id: int | None = None) -> pd.DataFrame:
    """Shot map. Columns: x, y, xg, team, player, outcome. StatsBomb 120x80 coords."""
    if _SB_OK:
        return _sb.shots(match_id if match_id is not None else default_showcase_match())
    # Labeled fallback (only if StatsBomb files are absent).
    rng = _rng(7)
    n = 22
    xg = np.clip(rng.beta(1.6, 6, size=n), 0.01, 0.95)
    return pd.DataFrame({
        "x": rng.uniform(84, 119, size=n), "y": rng.uniform(18, 62, size=n),
        "xg": xg.round(3), "team": rng.choice(["Home", "Away"], size=n, p=[0.6, 0.4]),
        "player": "", "outcome": np.where(rng.uniform(size=n) < xg * 1.1, "Goal", "No goal"),
    })


def tactical_passes(match_id: int | None = None, team: str | None = None) -> pd.DataFrame:
    """Passing-network nodes. Columns: player, x, y, passes."""
    if _SB_OK:
        return _sb.passing_network(
            match_id if match_id is not None else default_showcase_match(), team=team)
    positions = [
        ("GK", 8, 40, 40), ("RB", 28, 66, 55), ("RCB", 22, 52, 70),
        ("LCB", 22, 28, 70), ("LB", 28, 14, 55), ("DM", 45, 40, 88),
        ("RCM", 62, 58, 74), ("LCM", 62, 22, 74), ("RW", 92, 70, 52),
        ("ST", 100, 40, 60), ("LW", 92, 10, 52),
    ]
    return pd.DataFrame([{"player": p, "x": x, "y": y, "passes": v}
                         for p, x, y, v in positions])


def tactical_summary(match_id: int | None = None) -> dict:
    if _SB_OK:
        return _sb.summary(match_id if match_id is not None else default_showcase_match())
    return {"match": "Sample match (StatsBomb data not found)", "home": "Home", "away": "Away",
            "xg_home": 2.34, "xg_away": 1.18, "shots_home": 14, "shots_away": 9,
            "possession_home": 61, "score_home": 2, "score_away": 1}


def tactical_teams(match_id: int | None = None) -> list[str]:
    """The two teams in a match, home first (for the passing-network selector)."""
    s = tactical_summary(match_id)
    return [s.get("home", "Home"), s.get("away", "Away")]


def tactical_insight(match_id: int | None = None) -> dict:
    if _SB_OK:
        return _sb.insight(match_id if match_id is not None else default_showcase_match())
    return {
        "headline": "Home side dominated chance quality (xG 2.34 vs 1.18).",
        "bullets": ["Higher shot volume and quality.", "Build-up via the deep pivot."],
        "recommendation": "Sample data — add StatsBomb JSON files to see real analysis.",
    }


def cached(fn_name: str, *args):
    """Optional cache wrapper (kept simple; providers are cheap for the demo)."""
    return globals()[fn_name](*args)
