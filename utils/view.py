"""Presentation-only view helpers for CoachIQ.

These are thin, read-only aggregations over the EXISTING data providers in
utils/data.py — purely to feed the redesigned UI (dashboard KPIs, briefings).
They add NO new analytics and change no model/feature logic; they only reshape
values the backend already exposes. Kept out of utils/data.py so the analytics
boundary stays untouched.
"""
from __future__ import annotations

import numpy as np

from utils import data


def dashboard_metrics() -> dict:
    """KPI values for the dashboard, derived from existing artifacts."""
    teams = data.list_teams()
    n_teams = len(teams)

    avg_elo = "—"
    accuracy = "—"
    accuracy_sub = "Model vs market"

    if not data.IS_PLACEHOLDER:
        try:
            tf = data._parquet("team_features.parquet")
            # Latest Elo per team, averaged — a stable "league quality" gauge.
            latest = tf.sort_values("date").groupby("team_api_id").tail(1)
            avg_elo = f"{latest['elo_pre'].mean():.0f}"
        except Exception:
            pass
        try:
            m = data._match_model()["metrics"]
            acc = m.get("accuracy")
            book = m.get("bookmaker_accuracy")
            if acc is not None:
                accuracy = f"{acc*100:.1f}%"
            if acc is not None and book is not None:
                accuracy_sub = f"vs {book*100:.1f}% bookmaker"
        except Exception:
            pass

    return {
        "teams": f"{n_teams:,}",
        "avg_elo": avg_elo,
        "accuracy": accuracy,
        "accuracy_sub": accuracy_sub,
    }


def dashboard_insight() -> dict:
    """A short platform briefing built from the model metrics (read-only)."""
    if not data.IS_PLACEHOLDER:
        try:
            m = data._match_model()["metrics"]
            acc = (m.get("accuracy") or 0) * 100
            book = (m.get("bookmaker_accuracy") or 0) * 100
            gap = book - acc
            return {
                "headline": (
                    f"The match model reaches **{acc:.1f}% accuracy** on a temporal "
                    f"hold-out, within **{gap:.1f} points** of the bookmaker — without "
                    f"ever using betting odds."),
                "bullets": [
                    f"Trained on **{m.get('train_rows', 0):,} matches**, tested on later "
                    f"seasons from **{m.get('test_start_date', '—')}**.",
                    "Player scouting ranks alternatives by **playing style**, not overall "
                    "rating — surfacing younger, comparable profiles.",
                    "Team strength is tracked with **Elo trajectories** across 11 leagues.",
                ],
                "recommendation": (
                    "Start with a team to read its identity, then predict a fixture to see "
                    "the factors behind the call."),
            }
        except Exception:
            pass
    return {
        "headline": "Explainable analytics across teams, players, and matches.",
        "bullets": [
            "Team strength trajectories via Elo.",
            "Style-based player similarity scouting.",
            "Calibrated, benchmarked match prediction.",
        ],
        "recommendation": "Select a module from the sidebar to begin.",
    }
