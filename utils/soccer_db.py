"""Real data providers for CoachIQ Modules 1-3, backed by the Parquet feature store.

Reads the artifacts produced by pipeline/build_feature_store.py and returns the
exact shapes the pages consume (same as the placeholders in utils/data.py). If the
artifacts are missing, `READY` is False and utils/data.py falls back to placeholders.

Everything here is derived from REAL data:
  * Elo, form, standings   <- team_features.parquet
  * player style vectors   <- player_vectors.parquet (z-scored FIFA skills)
  * match probabilities    <- the trained temporal model (models/match_model.json)
  * bookmaker benchmark    <- de-margined historical odds in match_features.parquet
"""
from __future__ import annotations

import json
from functools import lru_cache

import numpy as np
import pandas as pd

from utils.config import FEATURE_STORE_DIR, MODEL_DIR

# Radar axes -> the raw FIFA skill columns that compose each axis.
RADAR_AXES = {
    "Passing": ["short_passing", "long_passing", "vision", "crossing"],
    "Shooting": ["finishing", "shot_power", "long_shots", "volleys", "penalties"],
    "Dribbling": ["dribbling", "ball_control", "agility"],
    "Defense": ["interceptions", "marking", "standing_tackle", "sliding_tackle"],
    "Physical": ["strength", "stamina", "jumping", "aggression"],
    "Pace": ["acceleration", "sprint_speed"],
}

_ARTIFACTS = ["dim_team", "dim_player", "team_features", "player_vectors"]
_MODEL_FILE = MODEL_DIR / "match_model.json"


def _artifacts_present() -> bool:
    return (all((FEATURE_STORE_DIR / f"{a}.parquet").exists() for a in _ARTIFACTS)
            and _MODEL_FILE.exists())


READY = _artifacts_present()


# ------------------------------------------------------------------ loaders (cached)
@lru_cache(maxsize=1)
def _dim_team() -> pd.DataFrame:
    return pd.read_parquet(FEATURE_STORE_DIR / "dim_team.parquet")


@lru_cache(maxsize=1)
def _dim_player() -> pd.DataFrame:
    return pd.read_parquet(FEATURE_STORE_DIR / "dim_player.parquet")


@lru_cache(maxsize=1)
def _team_features() -> pd.DataFrame:
    tf = pd.read_parquet(FEATURE_STORE_DIR / "team_features.parquet")
    tf["date"] = pd.to_datetime(tf["date"])
    return tf


@lru_cache(maxsize=1)
def _player_vectors() -> pd.DataFrame:
    pv = pd.read_parquet(FEATURE_STORE_DIR / "player_vectors.parquet")
    pos = _dim_player()[["player_api_id", "position_group"]]
    return pv.merge(pos, on="player_api_id", how="left")


@lru_cache(maxsize=1)
def _match_features() -> pd.DataFrame:
    mf = pd.read_parquet(FEATURE_STORE_DIR / "match_features.parquet")
    mf["date"] = pd.to_datetime(mf["date"])
    return mf


@lru_cache(maxsize=1)
def _model() -> dict:
    return json.loads(_MODEL_FILE.read_text(encoding="utf-8"))


# ------------------------------------------------------------------ helpers
def _team_id(name: str) -> int | None:
    row = _dim_team()[_dim_team()["team_long_name"] == name]
    return int(row.iloc[0]["team_api_id"]) if len(row) else None


def _team_rows(name: str) -> pd.DataFrame:
    tid = _team_id(name)
    return _team_features()[_team_features()["team_api_id"] == tid].sort_values("date")


def _scale01(series: pd.Series, value: float) -> int:
    """Percentile-rank a value within a distribution -> 0-100 (robust to units)."""
    if series.empty:
        return 50
    pct = (series < value).mean() * 100
    return int(np.clip(round(pct), 1, 99))


# ==============================================================================
# MODULE 1 — TEAM
# ==============================================================================
def list_teams() -> list[str]:
    tf = _team_features()
    active = set(tf["team_api_id"].unique())
    dt = _dim_team()
    names = dt[dt["team_api_id"].isin(active)]["team_long_name"].dropna().tolist()
    return sorted(names)


def team_header(name: str) -> dict:
    rows = _team_rows(name)
    dt = _dim_team()[_dim_team()["team_long_name"] == name].iloc[0]
    if rows.empty:
        return {"name": name, "league": dt.get("league_name", "—"),
                "short": dt.get("team_short_name", name[:3]), "elo": 1500,
                "elo_delta": 0, "form": ["D"] * 5, "rank": "—"}
    latest = rows.iloc[-1]
    elo = int(round(latest["elo_pre"]))
    # Elo change across the last season present for this team.
    last_season = rows["season"].iloc[-1]
    season_rows = rows[rows["season"] == last_season]
    elo_delta = int(round(latest["elo_pre"] - season_rows.iloc[0]["elo_pre"]))
    form = [("W" if r == "W" else "D" if r == "D" else "L")
            for r in rows["result"].tail(5).tolist()]
    return {
        "name": name, "league": dt.get("league_name", "—"),
        "short": dt.get("team_short_name", name[:3]),
        "elo": elo, "elo_delta": elo_delta, "form": form,
        "rank": _league_rank(name, last_season),
    }


def _league_rank(name: str, season: str) -> int | str:
    tf = _team_features()
    tid = _team_id(name)
    league = _dim_team().loc[_dim_team()["team_api_id"] == tid, "league_id"]
    if league.empty:
        return "—"
    league_id = int(league.iloc[0])
    sub = tf[(tf["season"] == season) & (tf["league_id"] == league_id)].copy()
    pts = {"W": 3, "D": 1, "L": 0}
    sub["points"] = sub["result"].map(pts)
    table = sub.groupby("team_api_id")["points"].sum().sort_values(ascending=False)
    order = list(table.index)
    return order.index(tid) + 1 if tid in order else "—"


def team_elo_history(name: str) -> pd.DataFrame:
    rows = _team_rows(name)
    if rows.empty:
        return pd.DataFrame({"date": [], "elo": []})
    return rows[["date", "elo_pre"]].rename(columns={"elo_pre": "elo"}).reset_index(drop=True)


def team_dna(name: str) -> dict:
    rows = _team_rows(name)
    tf = _team_features()
    if rows.empty:
        return {k: 50 for k in ["Attack", "Defense", "Possession",
                                "Build-up Speed", "Pressing"]}
    latest = rows.iloc[-1]
    gf = rows["goals_for"].mean()
    ga = rows["goals_against"].mean()
    # Attack/Defense: percentile-ranked scoring / concession across all teams.
    all_gf = tf.groupby("team_api_id")["goals_for"].mean()
    all_ga = tf.groupby("team_api_id")["goals_against"].mean()
    return {
        "Attack": _scale01(all_gf, gf),
        "Defense": 100 - _scale01(all_ga, ga),  # fewer conceded = better
        "Possession": int(np.nan_to_num(latest.get("buildup_passing"), nan=50)),
        "Build-up Speed": int(np.nan_to_num(latest.get("buildup_speed"), nan=50)),
        "Pressing": int(np.nan_to_num(latest.get("defence_pressure"), nan=50)),
    }


def team_home_away(name: str) -> pd.DataFrame:
    rows = _team_rows(name)
    out = []
    for venue, is_home in [("Home", True), ("Away", False)]:
        sub = rows[rows["is_home"] == is_home]
        out.append({"venue": venue,
                    "goals_for": round(sub["goals_for"].mean(), 2) if len(sub) else 0.0,
                    "goals_against": round(sub["goals_against"].mean(), 2) if len(sub) else 0.0})
    return pd.DataFrame(out)


def team_attack_defense(name: str) -> dict:
    dna = team_dna(name)
    return {"attack": dna["Attack"], "defense": dna["Defense"]}


def team_insight(name: str) -> dict:
    hdr = team_header(name)
    dna = team_dna(name)
    ha = team_home_away(name)
    strong = max(dna, key=dna.get)
    weak = min(dna, key=dna.get)
    trend = "rising" if hdr["elo_delta"] >= 0 else "declining"
    away_ga = ha[ha["venue"] == "Away"]["goals_against"].iloc[0]
    home_ga = ha[ha["venue"] == "Home"]["goals_against"].iloc[0]
    venue_note = ("Defensive stability drops away from home "
                  f"({away_ga:.2f} vs {home_ga:.2f} conceded per game)."
                  if away_ga > home_ga + 0.2 else
                  "Performance is balanced between home and away.")
    return {
        "headline": (f"{name} rates as an elite **{strong.lower()}** side with a "
                     f"{trend} strength trajectory (Elo {hdr['elo']})."),
        "bullets": [
            f"Elo {'+' if hdr['elo_delta'] >= 0 else ''}{hdr['elo_delta']} over the last "
            f"season — form is {trend}.",
            f"Strongest dimension: **{strong}** ({dna[strong]}/100); "
            f"weakest: **{weak}** ({dna[weak]}/100).",
            venue_note,
        ],
        "recommendation": (f"Prioritize {weak.lower()} to convert strong {strong.lower()} "
                           f"output into more consistent results."),
    }


# ==============================================================================
# MODULE 2 — PLAYER
# ==============================================================================
def list_players(top: int = 320) -> list[str]:
    """Most recognizable players (top by overall rating), sorted alphabetically."""
    pv = _player_vectors()
    top_players = pv.nlargest(top, "overall_rating")["player_name"].dropna().unique()
    return sorted(top_players.tolist())


def _skill_axes(row: pd.Series) -> dict:
    return {axis: int(round(np.nanmean([row.get(c, np.nan) for c in cols])))
            for axis, cols in RADAR_AXES.items()}


def player_profile(name: str) -> dict:
    pv = _player_vectors()
    match = pv[pv["player_name"] == name]
    if match.empty:
        return {"name": name, "club": "—", "position": "—", "age": 0,
                "archetype": "—", "skills": {a: 50 for a in RADAR_AXES}}
    r = match.iloc[0]
    return {
        "name": name, "club": r.get("club", "—"),
        "position": r.get("position_group", "—"),
        "age": int(r["age"]) if pd.notna(r.get("age")) else 0,
        "archetype": r.get("archetype", "—"),
        "skills": _skill_axes(r),
    }


def similar_players(name: str, max_age: int | None = None, k: int = 6) -> pd.DataFrame:
    pv = _player_vectors()
    z_cols = [c for c in pv.columns if c.endswith("_z")]
    target = pv[pv["player_name"] == name]
    if target.empty:
        return pd.DataFrame(columns=["name", "club", "position", "age",
                                     "similarity", "archetype"])
    tvec = target.iloc[0][z_cols].to_numpy(dtype=float)
    mat = pv[z_cols].to_numpy(dtype=float)
    norms = np.linalg.norm(mat, axis=1) * np.linalg.norm(tvec)
    norms[norms == 0] = 1
    cos = (mat @ tvec) / norms
    out = pv[["player_name", "club", "position_group", "age", "archetype"]].copy()
    out["similarity"] = cos
    out = out[out["player_name"] != name]
    if max_age is not None:
        out = out[out["age"] <= max_age]
    out = out.sort_values("similarity", ascending=False).head(k)
    return out.rename(columns={"player_name": "name", "position_group": "position"}) \
        .assign(age=lambda d: d["age"].round(0).astype(int),
                similarity=lambda d: d["similarity"].round(4)).reset_index(drop=True)


def player_map(per_archetype: int = 45, highlight: str | None = None) -> pd.DataFrame:
    """A readable PCA sample: a cap per archetype, plus the highlighted player."""
    pv = _player_vectors()
    sample = (pv.sort_values("overall_rating", ascending=False)
              .groupby("archetype", group_keys=False).head(per_archetype))
    if highlight is not None and highlight not in set(sample["player_name"]):
        extra = pv[pv["player_name"] == highlight]
        sample = pd.concat([sample, extra], ignore_index=True)
    out = sample[["player_name", "archetype", "age", "club", "pca_x", "pca_y"]].copy()
    return out.rename(columns={"player_name": "name", "pca_x": "x", "pca_y": "y"}) \
        .assign(age=lambda d: d["age"].round(0).astype("Int64"))


def scouting_insight(name: str, max_age: int | None) -> dict:
    prof = player_profile(name)
    sim = similar_players(name, max_age=max_age, k=3)
    bullets = [
        f"Profile classified as **{prof['archetype']}** from clustering of "
        f"style attributes.",
    ]
    if len(sim):
        top = sim.iloc[0]
        bullets.append(f"Closest stylistic match: **{top['name']}** ({top['club']}, "
                       f"{top['similarity']*100:.0f}% similar).")
        younger = sim[sim["age"] < prof["age"]]
        alt = younger.iloc[0] if len(younger) else None
        if alt is not None:
            bullets.append(f"Scouting angle: **{alt['name']}** ({alt['club']}, age "
                           f"{int(alt['age'])}) — similar style, younger.")
    else:
        bullets.append("No comparable profiles within the current filter.")
    return {
        "headline": f"{name}'s profile is closest to {prof['archetype'].lower()}s.",
        "bullets": bullets,
        "recommendation": "Use the age filter to surface cheaper, younger alternatives "
                          "that match the same tactical style.",
    }


# ==============================================================================
# MODULE 3 — MATCH PREDICTOR
# ==============================================================================
# Readable labels for the model's feature columns (for the SHAP-style explanation).
_FEATURE_LABELS = {
    "elo_diff": "Elo rating advantage",
    "form_ppg_diff": "Recent form (points/game)",
    "gf_diff": "Attacking output (goals for)",
    "ga_diff": "Defensive solidity (goals against)",
    "lineup_rating_diff": "Squad quality",
    "attack_rating_diff": "Attacking line rating",
    "defense_rating_diff": "Defensive line rating",
    "buildup_speed_diff": "Build-up speed",
    "buildup_passing_diff": "Build-up passing",
    "chance_shooting_diff": "Chance creation (shooting)",
    "defence_pressure_diff": "Defensive pressure",
    "defence_width_diff": "Defensive width",
    "home_advantage": "Home advantage",
}


def _softmax(v: np.ndarray) -> np.ndarray:
    e = np.exp(v - v.max())
    return e / e.sum()


def _team_latest_features(name: str) -> dict:
    """Most recent per-team feature snapshot for building a hypothetical fixture."""
    rows = _team_rows(name)
    mf = _match_features()
    tid = _team_id(name)
    # Recent lineup/attack/defense ratings: mean of this team's last 10 appearances.
    home_l = mf[mf["home_team_api_id"] == tid].tail(10)
    away_l = mf[mf["away_team_api_id"] == tid].tail(10)
    lineup = pd.concat([home_l["home_lineup_rating"], away_l["away_lineup_rating"]]).mean()
    attack = pd.concat([home_l["home_attack_rating"], away_l["away_attack_rating"]]).mean()
    defense = pd.concat([home_l["home_defense_rating"], away_l["away_defense_rating"]]).mean()
    if rows.empty:
        latest = {}
    else:
        latest = rows.iloc[-1].to_dict()
    return {
        "elo_pre": latest.get("elo_pre", 1500.0),
        "form_ppg_5": latest.get("form_ppg_5", 1.3),
        "gf_5": latest.get("gf_5", 1.3), "ga_5": latest.get("ga_5", 1.3),
        "buildup_speed": latest.get("buildup_speed", 50),
        "buildup_passing": latest.get("buildup_passing", 50),
        "chance_shooting": latest.get("chance_shooting", 50),
        "defence_pressure": latest.get("defence_pressure", 50),
        "defence_width": latest.get("defence_width", 50),
        "lineup_rating": lineup, "attack_rating": attack, "defense_rating": defense,
    }


def _build_feature_row(home: str, away: str, feature_cols: list[str]) -> dict:
    h, a = _team_latest_features(home), _team_latest_features(away)
    raw = {
        "elo_diff": h["elo_pre"] - a["elo_pre"],
        "form_ppg_diff": h["form_ppg_5"] - a["form_ppg_5"],
        "gf_diff": h["gf_5"] - a["gf_5"],
        "ga_diff": h["ga_5"] - a["ga_5"],
        "lineup_rating_diff": h["lineup_rating"] - a["lineup_rating"],
        "attack_rating_diff": h["attack_rating"] - a["attack_rating"],
        "defense_rating_diff": h["defense_rating"] - a["defense_rating"],
        "buildup_speed_diff": h["buildup_speed"] - a["buildup_speed"],
        "buildup_passing_diff": h["buildup_passing"] - a["buildup_passing"],
        "chance_shooting_diff": h["chance_shooting"] - a["chance_shooting"],
        "defence_pressure_diff": h["defence_pressure"] - a["defence_pressure"],
        "defence_width_diff": h["defence_width"] - a["defence_width"],
        "home_advantage": 1.0,
    }
    return {c: float(np.nan_to_num(raw.get(c, 0.0))) for c in feature_cols}


def _bookmaker_for(home: str, away: str) -> dict | None:
    """Average de-margined historical odds for this exact fixture, if it occurred."""
    mf = _match_features()
    hid, aid = _team_id(home), _team_id(away)
    sub = mf[(mf["home_team_api_id"] == hid) & (mf["away_team_api_id"] == aid)]
    cols = ["p_home_odds", "p_draw_odds", "p_away_odds"]
    sub = sub.dropna(subset=cols)
    if sub.empty:
        return None
    m = sub[cols].mean()
    return {"home": float(m["p_home_odds"]), "draw": float(m["p_draw_odds"]),
            "away": float(m["p_away_odds"])}


def predict_match(home: str, away: str) -> dict:
    model = _model()
    fcols = model["feature_cols"]
    classes = model["classes"]  # ["H","D","A"]
    row = _build_feature_row(home, away, fcols)
    x = np.array([row[c] for c in fcols], dtype=float)
    mean = np.array(model["mean"]); scale = np.array(model["scale"])
    z = (x - mean) / scale
    W = np.array(model["weights"])  # (features, classes)
    b = np.array(model["bias"])
    probs = _softmax(z @ W + b)
    p = {cls: float(probs[i]) for i, cls in enumerate(classes)}

    # Exact additive explanation for this linear model: per-feature contribution to
    # the home-vs-away logit gap. This IS SHAP for a linear model.
    hi, ai = classes.index("H"), classes.index("A")
    contrib = z * (W[:, hi] - W[:, ai])
    drivers = sorted(
        [(_FEATURE_LABELS.get(c, c), round(float(contrib[i]), 2))
         for i, c in enumerate(fcols)],
        key=lambda t: abs(t[1]), reverse=True,
    )[:6]

    return {
        "home": home, "away": away,
        "p_home": p["H"], "p_draw": p["D"], "p_away": p["A"],
        "drivers": drivers,
        "bookmaker": _bookmaker_for(home, away),
    }


def match_insight(pred: dict) -> dict:
    home, away = pred["home"], pred["away"]
    outcome = {"home": pred["p_home"], "draw": pred["p_draw"], "away": pred["p_away"]}
    fav = max(outcome, key=outcome.get)
    fav_txt = {"home": home, "draw": "a draw", "away": away}[fav]
    pos = [d for d in pred["drivers"] if d[1] > 0][:3]
    m = _model()["metrics"]
    return {
        "headline": f"The model favors **{fav_txt}** at **{outcome[fav]*100:.0f}%**.",
        "bullets": [f"{'+' if v > 0 else ''}{v} · {label}" for label, v in pos] or
                   ["Evenly matched on the modelled factors."],
        "recommendation": (
            f"Model trained on {m['train_rows']:,} matches (pre-{m['test_start_date'][:4]}), "
            f"tested on later seasons: {m['accuracy']*100:.1f}% accuracy vs "
            f"{(m['bookmaker_accuracy'] or 0)*100:.1f}% for the bookmaker — "
            f"and it never sees the odds."),
    }


def model_metrics() -> dict:
    return _model()["metrics"]
