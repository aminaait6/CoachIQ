"""Filesystem paths for CoachIQ data sources.

One place to point the app at your local datasets. Override with an environment
variable if your paths differ, otherwise the defaults below are used.
"""
from __future__ import annotations

import os
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = APP_DIR / "data"
FEATURE_STORE_DIR = DATA_DIR / "feature_store"
MODEL_DIR = DATA_DIR / "models"

# StatsBomb open-data JSON folder (event + match-list files).
_STATSBOMB_ENV = os.environ.get("COACHIQ_STATSBOMB_DIR")
_STATSBOMB_DOWNLOADS = Path(r"C:\Users\dell\Downloads\archive")
_STATSBOMB_BUNDLED = APP_DIR

if _STATSBOMB_ENV:
    STATSBOMB_DIR = Path(_STATSBOMB_ENV)
elif _STATSBOMB_DOWNLOADS.exists():
    STATSBOMB_DIR = _STATSBOMB_DOWNLOADS
else:
    STATSBOMB_DIR = _STATSBOMB_BUNDLED

def _first_existing_nonempty(paths: list[Path]) -> Path:
    for path in paths:
        if path.exists() and path.stat().st_size > 0:
            return path
    return paths[0]


# European Soccer Database (SQLite). Set COACHIQ_SQLITE_PATH to override.
_SQLITE_ENV = os.environ.get("COACHIQ_SQLITE_PATH")
_SQLITE_DOWNLOADS = Path(r"C:\Users\dell\Downloads\database.sqlite")
_SQLITE_BUNDLED = APP_DIR / "database.sqlite"
SQLITE_PATH = Path(_SQLITE_ENV) if _SQLITE_ENV else _first_existing_nonempty([
    _SQLITE_DOWNLOADS,
    _SQLITE_BUNDLED,
])

# Default tactical showcase match (2018 FIFA World Cup Final: France 4-2 Croatia).
DEFAULT_SHOWCASE_MATCH = 8658


def statsbomb_available() -> bool:
    return STATSBOMB_DIR.exists() and any(STATSBOMB_DIR.glob("*.json"))


def sqlite_available() -> bool:
    return SQLITE_PATH.exists()
