"""Build CoachIQ's Parquet feature store from the European Soccer SQLite DB.

Run from the repository root:
    python -m coachiq.pipeline.build_feature_store

The pipeline follows PIPELINE.md:
SQLite -> dimension tables -> temporal team/player features -> match matrix
-> lightweight multinomial logistic model artifact.
"""
from __future__ import annotations

import json
import math
import sqlite3
import sys
from collections import defaultdict, deque
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

from utils.config import FEATURE_STORE_DIR, MODEL_DIR, SQLITE_PATH  # noqa: E402

OUTFIELD_SKILLS = [
    "crossing", "finishing", "heading_accuracy", "short_passing", "volleys",
    "dribbling", "curve", "free_kick_accuracy", "long_passing", "ball_control",
    "acceleration", "sprint_speed", "agility", "reactions", "balance",
    "shot_power", "jumping", "stamina", "strength", "long_shots",
    "aggression", "interceptions", "positioning", "vision", "penalties",
    "marking", "standing_tackle", "sliding_tackle",
]
GK_SKILLS = ["gk_diving", "gk_handling", "gk_kicking", "gk_positioning", "gk_reflexes"]
TEAM_STYLE_COLS = {
    "buildUpPlaySpeed": "buildup_speed",
    "buildUpPlayPassing": "buildup_passing",
    "chanceCreationPassing": "chance_passing",
    "chanceCreationCrossing": "chance_crossing",
    "chanceCreationShooting": "chance_shooting",
    "defencePressure": "defence_pressure",
    "defenceAggression": "defence_aggression",
    "defenceTeamWidth": "defence_width",
}
BOOKMAKERS = ["B365", "BW", "IW", "LB", "PS", "WH", "SJ", "VC", "GB", "BS"]
MODEL_FEATURE_COLS = [
    "elo_diff", "form_ppg_diff", "gf_diff", "ga_diff", "lineup_rating_diff",
    "attack_rating_diff", "defense_rating_diff", "buildup_speed_diff",
    "buildup_passing_diff", "chance_shooting_diff", "defence_pressure_diff",
    "defence_width_diff", "home_advantage",
]
MODEL_CLASSES = ["H", "D", "A"]


def read_table(con: sqlite3.Connection, table: str) -> pd.DataFrame:
    return pd.read_sql_query(f"SELECT * FROM {table}", con)


def assert_schema(tables: dict[str, pd.DataFrame]) -> None:
    required = {
        "Country", "League", "Match", "Player", "Player_Attributes", "Team",
        "Team_Attributes",
    }
    missing = required.difference(tables)
    if missing:
        raise RuntimeError(f"Missing required tables: {sorted(missing)}")
    required_match_cols = {
        "match_api_id", "date", "league_id", "home_team_api_id",
        "away_team_api_id", "home_team_goal", "away_team_goal",
    }
    missing_cols = required_match_cols.difference(tables["Match"].columns)
    if missing_cols:
        raise RuntimeError(f"Match table missing columns: {sorted(missing_cols)}")


def build_dim_team(tables: dict[str, pd.DataFrame], matches: pd.DataFrame) -> pd.DataFrame:
    teams = tables["Team"].copy()
    leagues = tables["League"].merge(
        tables["Country"].rename(columns={"id": "country_id", "name": "country_name"}),
        on="country_id",
        how="left",
    ).rename(columns={"id": "league_id", "name": "league_name"})

    home = matches[["date", "league_id", "home_team_api_id"]].rename(
        columns={"home_team_api_id": "team_api_id"}
    )
    away = matches[["date", "league_id", "away_team_api_id"]].rename(
        columns={"away_team_api_id": "team_api_id"}
    )
    latest_league = (
        pd.concat([home, away], ignore_index=True)
        .sort_values("date")
        .dropna(subset=["team_api_id"])
        .groupby("team_api_id", as_index=False)
        .tail(1)[["team_api_id", "league_id"]]
    )
    dim = teams.merge(latest_league, on="team_api_id", how="left")
    dim = dim.merge(leagues[["league_id", "league_name", "country_name"]], on="league_id", how="left")
    return dim[[
        "team_api_id", "team_fifa_api_id", "team_long_name", "team_short_name",
        "league_id", "league_name", "country_name",
    ]]


def build_dim_player_and_vectors(tables: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    players = tables["Player"].copy()
    attrs = tables["Player_Attributes"].copy()
    attrs["date"] = pd.to_datetime(attrs["date"])
    players["birthday"] = pd.to_datetime(players["birthday"])
    latest = (
        attrs.dropna(subset=["player_api_id", "overall_rating"])
        .sort_values("date")
        .groupby("player_api_id", as_index=False)
        .tail(1)
    )
    merged = players.merge(latest, on=["player_api_id", "player_fifa_api_id"], how="inner")
    merged["age"] = ((merged["date"] - merged["birthday"]).dt.days / 365.25).round(1)
    outfield_mean = merged[OUTFIELD_SKILLS].mean(axis=1)
    gk_mean = merged[GK_SKILLS].mean(axis=1)
    merged["is_goalkeeper"] = (gk_mean >= 45) & (gk_mean > outfield_mean)
    merged["performance_score"] = (
        merged["overall_rating"] * 0.45
        + merged["potential"] * 0.15
        + merged[["reactions", "ball_control", "stamina", "vision"]].mean(axis=1) * 0.25
        + merged[["acceleration", "sprint_speed", "strength"]].mean(axis=1) * 0.15
    ).round(2)
    merged["position_group"] = np.select(
        [
            merged["is_goalkeeper"],
            merged[["marking", "standing_tackle", "interceptions"]].mean(axis=1) >= 68,
            merged[["finishing", "positioning", "shot_power"]].mean(axis=1) >= 70,
            merged[["dribbling", "crossing", "sprint_speed"]].mean(axis=1) >= 72,
        ],
        ["Goalkeeper", "Defender", "Forward", "Winger"],
        default="Midfielder",
    )
    dim_player = merged[[
        "player_api_id", "player_fifa_api_id", "player_name", "age", "height", "weight",
        "preferred_foot", "is_goalkeeper", "position_group", "overall_rating",
        "potential", "performance_score",
    ]].copy()

    outfield = merged[~merged["is_goalkeeper"]].copy()
    player_vectors = build_player_vectors(outfield, OUTFIELD_SKILLS, k=5)
    keep_gk_cols = [
        "player_api_id", "player_name", "age", "height", "weight", "preferred_foot",
        "overall_rating", "potential", "performance_score",
    ] + GK_SKILLS
    gk_vectors = merged[merged["is_goalkeeper"]][keep_gk_cols].copy()
    return dim_player, player_vectors, gk_vectors


def build_player_vectors(players: pd.DataFrame, skills: list[str], k: int) -> pd.DataFrame:
    vectors = players[[
        "player_api_id", "player_name", "age", "height", "weight", "preferred_foot",
        "overall_rating", "potential", "performance_score",
    ] + skills].copy()
    skill_values = vectors[skills].astype(float)
    medians = skill_values.median()
    skill_values = skill_values.fillna(medians)
    means = skill_values.mean()
    stds = skill_values.std(ddof=0).replace(0, 1)
    z = (skill_values - means) / stds
    z_cols = [f"{c}_z" for c in skills]
    vectors[z_cols] = z

    _, _, vt = np.linalg.svd(z.to_numpy(), full_matrices=False)
    coords = z.to_numpy() @ vt[:2].T
    vectors["pca_x"] = coords[:, 0]
    vectors["pca_y"] = coords[:, 1]

    labels = kmeans(z.to_numpy(), k=k)
    vectors["archetype_cluster"] = labels
    vectors["archetype"] = name_clusters(vectors, skills, labels)
    return vectors


def kmeans(values: np.ndarray, k: int, max_iter: int = 60) -> np.ndarray:
    rng = np.random.default_rng(42)
    if len(values) < k:
        return np.zeros(len(values), dtype=int)
    centers = values[rng.choice(len(values), size=k, replace=False)].copy()
    labels = np.zeros(len(values), dtype=int)
    for _ in range(max_iter):
        distances = ((values[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)
        new_labels = distances.argmin(axis=1)
        if np.array_equal(labels, new_labels):
            break
        labels = new_labels
        for idx in range(k):
            members = values[labels == idx]
            if len(members):
                centers[idx] = members.mean(axis=0)
    return labels


def name_clusters(vectors: pd.DataFrame, skills: list[str], labels: np.ndarray) -> list[str]:
    """Name each cluster with a DISTINCT football archetype.

    Each cluster independently picking its best-matching role causes collisions
    (several clusters land on the same name). Instead we score every cluster
    against every role, then greedily assign clusters to roles so each archetype
    is used at most once — guaranteeing a diverse, interpretable set of labels.
    Scoring uses z-scored skills, so a role score is "how far above average this
    cluster is on that role's defining skills".
    """
    role_skills = {
        "Goal Poacher": ["finishing", "positioning", "shot_power", "volleys"],
        "Ball-Playing Defender": ["interceptions", "marking", "standing_tackle", "long_passing"],
        "Creative Winger": ["dribbling", "crossing", "sprint_speed", "acceleration"],
        "Deep-Lying Playmaker": ["short_passing", "long_passing", "vision", "ball_control"],
        "Box-to-Box Engine": ["stamina", "strength", "aggression", "reactions"],
    }
    clusters = sorted(set(int(c) for c in labels))
    # Score matrix: cluster -> {role: mean z on that role's skills}.
    scores = {
        c: {role: float(vectors.loc[labels == c, cols].mean().mean())
            for role, cols in role_skills.items()}
        for c in clusters
    }
    # Greedy bijective assignment: repeatedly take the best remaining (cluster, role).
    assigned: dict[int, str] = {}
    used_roles: set[str] = set()
    candidates = sorted(
        ((s, c, role) for c in clusters for role, s in scores[c].items()),
        key=lambda t: t[0], reverse=True,
    )
    for _s, c, role in candidates:
        if c in assigned or role in used_roles:
            continue
        assigned[c] = role
        used_roles.add(role)
    # Any leftover clusters (if k > number of roles) fall back to their argmax.
    for c in clusters:
        if c not in assigned:
            assigned[c] = max(scores[c], key=scores[c].get)
    return [assigned[int(label)] for label in labels]


def form_snapshot(history: deque[tuple[int, int, int]]) -> dict[str, float]:
    if not history:
        return {"form_ppg_5": np.nan, "gf_5": np.nan, "ga_5": np.nan, "win_5": np.nan}
    games = list(history)[-5:]
    return {
        "form_ppg_5": round(sum(g[0] for g in games) / len(games), 3),
        "gf_5": round(sum(g[1] for g in games) / len(games), 3),
        "ga_5": round(sum(g[2] for g in games) / len(games), 3),
        "win_5": round(sum(1 for g in games if g[0] == 3) / len(games), 3),
    }


def build_team_features(matches: pd.DataFrame, team_attrs: pd.DataFrame) -> pd.DataFrame:
    elos: defaultdict[int, float] = defaultdict(lambda: 1500.0)
    histories: defaultdict[int, deque] = defaultdict(lambda: deque(maxlen=5))
    rows = []
    ordered = matches.sort_values(["date", "match_api_id"]).reset_index(drop=True)

    for m in ordered.itertuples(index=False):
        home = int(m.home_team_api_id)
        away = int(m.away_team_api_id)
        hg = int(m.home_team_goal)
        ag = int(m.away_team_goal)
        home_points = 3 if hg > ag else 1 if hg == ag else 0
        away_points = 3 if ag > hg else 1 if hg == ag else 0
        for team_id, is_home, gf, ga, points, opp_id in [
            (home, True, hg, ag, home_points, away),
            (away, False, ag, hg, away_points, home),
        ]:
            row = {
                "match_api_id": m.match_api_id,
                "date": m.date,
                "season": m.season,
                "league_id": m.league_id,
                "team_api_id": team_id,
                "opponent_team_api_id": opp_id,
                "is_home": is_home,
                "goals_for": gf,
                "goals_against": ga,
                "result": "W" if points == 3 else "D" if points == 1 else "L",
                "elo_pre": round(elos[team_id], 2),
            }
            row.update(form_snapshot(histories[team_id]))
            rows.append(row)

        elo_home = elos[home]
        elo_away = elos[away]
        expected_home = 1 / (1 + 10 ** ((elo_away - (elo_home + 65)) / 400))
        actual_home = 1.0 if hg > ag else 0.5 if hg == ag else 0.0
        mov = max(abs(hg - ag), 1)
        multiplier = math.log(mov + 1) * (2.2 / (0.001 * abs(elo_home - elo_away) + 2.2))
        change = 24 * multiplier * (actual_home - expected_home)
        elos[home] += change
        elos[away] -= change
        histories[home].append((home_points, hg, ag))
        histories[away].append((away_points, ag, hg))

    features = pd.DataFrame(rows)
    return merge_team_attributes(features, team_attrs)


def merge_team_attributes(features: pd.DataFrame, team_attrs: pd.DataFrame) -> pd.DataFrame:
    attrs = team_attrs[["team_api_id", "date"] + list(TEAM_STYLE_COLS)].rename(columns=TEAM_STYLE_COLS)
    attrs["date"] = pd.to_datetime(attrs["date"])
    attrs = attrs.sort_values(["date", "team_api_id"])
    parts = []
    style_cols = list(TEAM_STYLE_COLS.values())
    for team_id, group in features.groupby("team_api_id", sort=False):
        group = group.sort_values("date").copy()
        team_style = attrs[attrs["team_api_id"] == team_id].drop(columns=["team_api_id"])
        if team_style.empty:
            for col in style_cols:
                group[col] = np.nan
            parts.append(group)
            continue
        parts.append(pd.merge_asof(group, team_style.sort_values("date"), on="date", direction="backward"))
    return pd.concat(parts, ignore_index=True)


def build_player_clubs(matches: pd.DataFrame, dim_team: pd.DataFrame) -> pd.DataFrame:
    """Best-effort player -> club map: the team a player most recently appeared for.

    The European DB has no direct player-club link, so we recover it from match
    lineups (each match lists 11 home + 11 away player_api_ids and the team ids).
    Returns columns: player_api_id, club.
    """
    parts = []
    for side in ["home", "away"]:
        team_col = f"{side}_team_api_id"
        player_cols = [f"{side}_player_{i}" for i in range(1, 12)]
        keep = ["match_api_id", "date", team_col] + player_cols
        melted = matches[keep].melt(
            id_vars=["match_api_id", "date", team_col],
            value_vars=player_cols, value_name="player_api_id",
        ).rename(columns={team_col: "team_api_id"})
        parts.append(melted.dropna(subset=["player_api_id"]))
    appearances = pd.concat(parts, ignore_index=True)
    appearances["player_api_id"] = appearances["player_api_id"].astype(int)
    # Most recent appearance per player -> that team is their "current" club.
    latest = appearances.sort_values("date").groupby("player_api_id", as_index=False).tail(1)
    latest = latest.merge(
        dim_team[["team_api_id", "team_long_name"]], on="team_api_id", how="left")
    return latest[["player_api_id", "team_long_name"]].rename(
        columns={"team_long_name": "club"})


def build_lineup_strength(matches: pd.DataFrame, player_attrs: pd.DataFrame) -> pd.DataFrame:
    cols = ["player_api_id", "date", "overall_rating"] + OUTFIELD_SKILLS
    attrs = player_attrs[cols].dropna(subset=["player_api_id", "date", "overall_rating"]).copy()
    attrs["date"] = pd.to_datetime(attrs["date"])
    attrs["attack_rating"] = attrs[["finishing", "positioning", "shot_power", "dribbling"]].mean(axis=1)
    attrs["defense_rating"] = attrs[["interceptions", "marking", "standing_tackle", "sliding_tackle"]].mean(axis=1)
    attrs = attrs[["player_api_id", "date", "overall_rating", "attack_rating", "defense_rating"]]

    long_parts = []
    for side in ["home", "away"]:
        player_cols = [f"{side}_player_{i}" for i in range(1, 12)]
        melted = matches[["match_api_id", "date"] + player_cols].melt(
            id_vars=["match_api_id", "date"],
            value_vars=player_cols,
            var_name="slot",
            value_name="player_api_id",
        )
        melted["side"] = side
        melted["slot"] = melted["slot"].str.extract(r"_(\d+)$").astype(int)
        long_parts.append(melted.dropna(subset=["player_api_id"]))
    lineup = pd.concat(long_parts, ignore_index=True)
    lineup["player_api_id"] = lineup["player_api_id"].astype(int)
    lineup = lineup.sort_values(["date", "player_api_id"])
    attrs = attrs.sort_values(["date", "player_api_id"])
    merged = pd.merge_asof(
        lineup,
        attrs,
        by="player_api_id",
        on="date",
        direction="backward",
    )
    agg = (
        merged.groupby(["match_api_id", "side"])
        .agg(
            lineup_rating=("overall_rating", "mean"),
            attack_rating=("attack_rating", "mean"),
            defense_rating=("defense_rating", "mean"),
            players_matched=("overall_rating", "count"),
        )
        .reset_index()
    )
    wide = agg.pivot(index="match_api_id", columns="side")
    wide.columns = [f"{side}_{metric}" for metric, side in wide.columns]
    return wide.reset_index()


def odds_probabilities(matches: pd.DataFrame) -> pd.DataFrame:
    probs = []
    for bookmaker in BOOKMAKERS:
        cols = [f"{bookmaker}H", f"{bookmaker}D", f"{bookmaker}A"]
        if not set(cols).issubset(matches.columns):
            continue
        odds = matches[cols].astype(float)
        valid = odds.gt(1).all(axis=1)
        raw = 1 / odds.where(valid)
        normalized = raw.div(raw.sum(axis=1), axis=0)
        normalized.columns = ["home", "draw", "away"]
        probs.append(normalized)
    if not probs:
        return pd.DataFrame(index=matches.index, columns=["p_home_odds", "p_draw_odds", "p_away_odds"])
    stacked = pd.concat(probs, keys=range(len(probs)), names=["bookmaker", "row"])
    mean_probs = stacked.groupby("row").mean()
    return mean_probs.rename(columns={
        "home": "p_home_odds",
        "draw": "p_draw_odds",
        "away": "p_away_odds",
    }).reset_index(drop=True)


def build_match_features(matches: pd.DataFrame, team_features: pd.DataFrame, lineup: pd.DataFrame) -> pd.DataFrame:
    base = matches[[
        "match_api_id", "date", "season", "league_id", "home_team_api_id",
        "away_team_api_id", "home_team_goal", "away_team_goal",
    ]].copy()
    base["result"] = np.select(
        [base["home_team_goal"] > base["away_team_goal"], base["home_team_goal"] == base["away_team_goal"]],
        ["H", "D"],
        default="A",
    )
    home_tf = team_features[team_features["is_home"]].copy()
    away_tf = team_features[~team_features["is_home"]].copy()
    tf_cols = [
        "match_api_id", "elo_pre", "form_ppg_5", "gf_5", "ga_5",
        "buildup_speed", "buildup_passing", "chance_shooting",
        "defence_pressure", "defence_width",
    ]
    base = base.merge(home_tf[tf_cols].add_prefix("home_"), left_on="match_api_id", right_on="home_match_api_id", how="left")
    base = base.merge(away_tf[tf_cols].add_prefix("away_"), left_on="match_api_id", right_on="away_match_api_id", how="left")
    base = base.merge(lineup, on="match_api_id", how="left")
    for col in ["elo", "form_ppg", "gf", "ga"]:
        base[f"{col}_diff"] = base[f"home_{col}_5" if col != "elo" else "home_elo_pre"] - base[f"away_{col}_5" if col != "elo" else "away_elo_pre"]
    for col in ["lineup_rating", "attack_rating", "defense_rating"]:
        base[f"{col}_diff"] = base[f"home_{col}"] - base[f"away_{col}"]
    for col in ["buildup_speed", "buildup_passing", "chance_shooting", "defence_pressure", "defence_width"]:
        base[f"{col}_diff"] = base[f"home_{col}"] - base[f"away_{col}"]
    base["home_advantage"] = 1.0
    odds = odds_probabilities(matches)
    base = pd.concat([base, odds], axis=1)
    drop_cols = ["home_match_api_id", "away_match_api_id"]
    return base.drop(columns=[c for c in drop_cols if c in base.columns])


def train_match_model(match_features: pd.DataFrame) -> dict:
    df = match_features.dropna(subset=MODEL_FEATURE_COLS + ["result"]).sort_values("date").copy()
    split_idx = int(len(df) * 0.8)
    train = df.iloc[:split_idx]
    test = df.iloc[split_idx:]
    x_train = train[MODEL_FEATURE_COLS].to_numpy(dtype=float)
    x_test = test[MODEL_FEATURE_COLS].to_numpy(dtype=float)
    mean = x_train.mean(axis=0)
    scale = x_train.std(axis=0)
    scale[scale == 0] = 1
    x_train = (x_train - mean) / scale
    x_test = (x_test - mean) / scale
    y_train = np.array([MODEL_CLASSES.index(v) for v in train["result"]])
    y_test = np.array([MODEL_CLASSES.index(v) for v in test["result"]])

    weights = np.zeros((len(MODEL_FEATURE_COLS), len(MODEL_CLASSES)))
    priors = np.bincount(y_train, minlength=len(MODEL_CLASSES)) / len(y_train)
    bias = np.log(priors + 1e-9)
    targets = np.eye(len(MODEL_CLASSES))[y_train]
    learning_rate = 0.08
    l2 = 0.002
    for _ in range(450):
        probs = softmax(x_train @ weights + bias)
        error = probs - targets
        weights -= learning_rate * ((x_train.T @ error) / len(x_train) + l2 * weights)
        bias -= learning_rate * error.mean(axis=0)

    test_probs = softmax(x_test @ weights + bias)
    pred = test_probs.argmax(axis=1)
    accuracy = float((pred == y_test).mean())
    log_loss = float(-np.log(test_probs[np.arange(len(y_test)), y_test] + 1e-12).mean())
    odds_cols = ["p_home_odds", "p_draw_odds", "p_away_odds"]
    odds_eval = test.dropna(subset=odds_cols)
    bookmaker_accuracy = None
    if len(odds_eval):
        odds_pred = odds_eval[odds_cols].to_numpy().argmax(axis=1)
        odds_y = np.array([MODEL_CLASSES.index(v) for v in odds_eval["result"]])
        bookmaker_accuracy = float((odds_pred == odds_y).mean())

    return {
        "type": "numpy_multinomial_logistic",
        "classes": MODEL_CLASSES,
        "feature_cols": MODEL_FEATURE_COLS,
        "mean": mean.tolist(),
        "scale": scale.tolist(),
        "weights": weights.tolist(),
        "bias": bias.tolist(),
        "metrics": {
            "train_rows": int(len(train)),
            "test_rows": int(len(test)),
            "test_start_date": str(test["date"].min().date()),
            "accuracy": round(accuracy, 4),
            "log_loss": round(log_loss, 4),
            "bookmaker_accuracy": None if bookmaker_accuracy is None else round(bookmaker_accuracy, 4),
        },
    }


def softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - logits.max(axis=1, keepdims=True)
    exp = np.exp(shifted)
    return exp / exp.sum(axis=1, keepdims=True)


def write_outputs(
    dim_team: pd.DataFrame,
    dim_player: pd.DataFrame,
    team_features: pd.DataFrame,
    player_vectors: pd.DataFrame,
    gk_vectors: pd.DataFrame,
    match_features: pd.DataFrame,
    model: dict,
) -> None:
    FEATURE_STORE_DIR.mkdir(parents=True, exist_ok=True)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    artifacts = {
        "dim_team.parquet": dim_team,
        "dim_player.parquet": dim_player,
        "team_features.parquet": team_features,
        "player_vectors.parquet": player_vectors,
        "gk_vectors.parquet": gk_vectors,
        "match_features.parquet": match_features,
    }
    for name, df in artifacts.items():
        df.to_parquet(FEATURE_STORE_DIR / name, index=False)
    (MODEL_DIR / "match_model.json").write_text(json.dumps(model, indent=2), encoding="utf-8")


def main() -> None:
    if not SQLITE_PATH.exists() or SQLITE_PATH.stat().st_size == 0:
        raise FileNotFoundError(f"SQLite database not found or empty: {SQLITE_PATH}")
    print(f"Reading SQLite: {SQLITE_PATH}")
    with sqlite3.connect(SQLITE_PATH) as con:
        tables = {name: read_table(con, name) for name in [
            "Country", "League", "Match", "Player", "Player_Attributes", "Team",
            "Team_Attributes",
        ]}
    assert_schema(tables)
    matches = tables["Match"].copy()
    matches["date"] = pd.to_datetime(matches["date"])
    matches = matches.dropna(subset=[
        "match_api_id", "date", "home_team_api_id", "away_team_api_id",
        "home_team_goal", "away_team_goal",
    ])
    print("Building dimensions...")
    dim_team = build_dim_team(tables, matches)
    dim_player, player_vectors, gk_vectors = build_dim_player_and_vectors(tables)
    print("Deriving player clubs from lineups...")
    clubs = build_player_clubs(matches, dim_team)
    dim_player = dim_player.merge(clubs, on="player_api_id", how="left")
    player_vectors = player_vectors.merge(clubs, on="player_api_id", how="left")
    gk_vectors = gk_vectors.merge(clubs, on="player_api_id", how="left")
    print("Building team features...")
    team_features = build_team_features(matches, tables["Team_Attributes"])
    print("Building lineup strengths...")
    lineup = build_lineup_strength(matches, tables["Player_Attributes"])
    print("Building match features...")
    match_features = build_match_features(matches, team_features, lineup)
    print("Training lightweight match model...")
    model = train_match_model(match_features)
    print("Writing artifacts...")
    write_outputs(dim_team, dim_player, team_features, player_vectors, gk_vectors, match_features, model)
    print("Done.")
    print(json.dumps(model["metrics"], indent=2))


if __name__ == "__main__":
    main()
