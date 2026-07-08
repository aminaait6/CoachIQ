"""StatsBomb open-data loader for CoachIQ's Tactical Analysis module.

Turns raw event JSON (one file per match, named <match_id>.json) into the tidy
DataFrames the Tactical page consumes: shot map, passing network, and a match
summary with real xG. This is REAL measured data — true StatsBomb xG, true event
locations — not placeholders.

Pitch coordinates follow the StatsBomb convention: x in [0,120], y in [0,80],
attacking left -> right.
"""
from __future__ import annotations

import json
from functools import lru_cache

import pandas as pd

from utils.config import STATSBOMB_DIR


# ---------------------------------------------------------------- file discovery
@lru_cache(maxsize=1)
def _match_catalog() -> pd.DataFrame:
    """Scan the small match-list files -> one row per match with metadata.

    Returns columns: match_id, date, competition, season, home, away,
    home_score, away_score, stage, label.
    """
    rows = []
    for f in STATSBOMB_DIR.glob("*.json"):
        if f.stat().st_size > 1_000_000:  # skip large event files
            continue
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if not isinstance(data, list) or not data or "match_id" not in data[0]:
            continue
        for m in data:
            rows.append({
                "match_id": m["match_id"],
                "date": m.get("match_date"),
                "competition": m["competition"]["competition_name"],
                "season": m["season"]["season_name"],
                "home": m["home_team"]["home_team_name"],
                "away": m["away_team"]["away_team_name"],
                "home_score": m.get("home_score"),
                "away_score": m.get("away_score"),
                "stage": (m.get("competition_stage") or {}).get("name", ""),
            })
    df = pd.DataFrame(rows).drop_duplicates("match_id")
    df["label"] = (df["home"] + " " + df["home_score"].astype("Int64").astype(str)
                   + "–" + df["away_score"].astype("Int64").astype(str) + " " + df["away"]
                   + "  ·  " + df["competition"] + " " + df["season"])
    return df


def _has_events(match_id: int) -> bool:
    return (STATSBOMB_DIR / f"{match_id}.json").exists() and \
        (STATSBOMB_DIR / f"{match_id}.json").stat().st_size > 1_000_000


def available_matches() -> pd.DataFrame:
    """Matches that have a full event file, best (latest-stage) first."""
    cat = _match_catalog()
    cat = cat[cat["match_id"].map(_has_events)].copy()
    stage_rank = {"Final": 0, "3rd Place Final": 1, "Semi-finals": 2,
                  "Quarter-finals": 3, "Round of 16": 4, "Group Stage": 5}
    cat["rank"] = cat["stage"].map(lambda s: stage_rank.get(s, 9))
    return cat.sort_values(["rank", "date"]).reset_index(drop=True)


@lru_cache(maxsize=8)
def _events(match_id: int) -> tuple:
    """Load and cache raw events for a match (tuple so it's hashable/cacheable)."""
    path = STATSBOMB_DIR / f"{match_id}.json"
    return tuple(json.loads(path.read_text(encoding="utf-8")))


# ---------------------------------------------------------------- providers
def match_meta(match_id: int) -> dict:
    cat = _match_catalog()
    row = cat[cat["match_id"] == match_id]
    if row.empty:
        return {"match_id": match_id, "label": f"Match {match_id}"}
    return row.iloc[0].to_dict()


def shots(match_id: int) -> pd.DataFrame:
    """Shot map. Columns: x, y, xg, team, player, outcome (Goal/No goal)."""
    ev = _events(match_id)
    rows = []
    for e in ev:
        if e["type"]["name"] != "Shot":
            continue
        loc = e.get("location") or [None, None]
        sh = e["shot"]
        rows.append({
            "x": loc[0], "y": loc[1],
            "xg": round(float(sh.get("statsbomb_xg", 0.0)), 3),
            "team": e["team"]["name"],
            "player": e.get("player", {}).get("name", ""),
            "outcome": "Goal" if sh.get("outcome", {}).get("name") == "Goal" else "No goal",
        })
    return pd.DataFrame(rows)


def passing_network(match_id: int, team: str | None = None) -> pd.DataFrame:
    """Average passer position + volume per player for one team.

    Columns: player, x, y, passes. Node position = mean origin location of that
    player's completed passes (the standard way passing networks are built).
    """
    ev = _events(match_id)
    if team is None:
        team = _events_home_team(match_id)
    agg: dict[str, list] = {}
    for e in ev:
        if e["type"]["name"] != "Pass" or e["team"]["name"] != team:
            continue
        # A pass is completed unless it has an 'outcome' (incomplete/out/etc.).
        if e["pass"].get("outcome") is not None:
            continue
        loc = e.get("location")
        player = e.get("player", {}).get("name")
        if not loc or not player:
            continue
        agg.setdefault(player, [0, 0.0, 0.0])
        agg[player][0] += 1
        agg[player][1] += loc[0]
        agg[player][2] += loc[1]
    rows = [{"player": _short_name(p), "passes": n,
             "x": sx / n, "y": sy / n} for p, (n, sx, sy) in agg.items()]
    df = pd.DataFrame(rows).sort_values("passes", ascending=False)
    # Keep the 11 highest-volume players (the on-pitch core) for a clean network.
    return df.head(11).reset_index(drop=True)


def summary(match_id: int) -> dict:
    """Headline match stats with real xG and possession."""
    ev = _events(match_id)
    meta = match_meta(match_id)
    home = meta.get("home"); away = meta.get("away")
    xg = {home: 0.0, away: 0.0}
    shots_n = {home: 0, away: 0}
    poss = {home: 0, away: 0}
    for e in ev:
        t = e.get("team", {}).get("name")
        if e["type"]["name"] == "Shot" and t in xg:
            xg[t] += float(e["shot"].get("statsbomb_xg", 0.0))
            shots_n[t] += 1
        pt = e.get("possession_team", {}).get("name")
        if pt in poss:
            poss[pt] += 1
    total_poss = poss[home] + poss[away] or 1
    return {
        "match": meta.get("label", f"Match {match_id}"),
        "home": home, "away": away,
        "xg_home": round(xg[home], 2), "xg_away": round(xg[away], 2),
        "shots_home": shots_n[home], "shots_away": shots_n[away],
        "possession_home": round(poss[home] / total_poss * 100),
        "score_home": meta.get("home_score"), "score_away": meta.get("away_score"),
    }


def insight(match_id: int) -> dict:
    """Data-driven tactical insight from the real numbers (deterministic NLG)."""
    s = summary(match_id)
    home, away = s["home"], s["away"]
    xg_lead = home if s["xg_home"] >= s["xg_away"] else away
    other = away if xg_lead == home else home
    xg_hi = max(s["xg_home"], s["xg_away"]); xg_lo = min(s["xg_home"], s["xg_away"])
    # Did the scoreline match the xG story?
    won = home if (s["score_home"] or 0) > (s["score_away"] or 0) else (
        away if (s["score_away"] or 0) > (s["score_home"] or 0) else None)
    twist = ""
    if won and won != xg_lead:
        twist = (f" Despite trailing on expected goals, **{won}** took the result — "
                 f"a sign of clinical finishing or defensive resilience.")
    return {
        "headline": f"{xg_lead} created the better chances (xG {xg_hi:.2f} vs {xg_lo:.2f}).",
        "bullets": [
            f"{xg_lead} generated {xg_hi:.2f} xG from {s['shots_home'] if xg_lead==home else s['shots_away']} shots.",
            f"{other} was limited to {xg_lo:.2f} xG.",
            f"Possession share: {home} {s['possession_home']}% vs {away} {100-s['possession_home']}%.",
        ],
        "recommendation": (
            f"The xG margin quantifies territorial and chance-quality control."
            + twist
        ),
    }


# ---------------------------------------------------------------- helpers
def _events_home_team(match_id: int) -> str:
    return match_meta(match_id).get("home", "")


def _short_name(name: str) -> str:
    """Trim StatsBomb full names for readable network labels."""
    parts = name.split()
    return parts[-1] if len(parts) > 1 else name
