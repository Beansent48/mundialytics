"""Shared pieces of the O5 experiments (docs/tfg/registro/2026-12-26-o5-preregistro.md)."""
import sys
import zipfile

import numpy as np
import pandas as pd

sys.path.insert(0, "src")
from mundialytics.statistical_core.schemas import canonical_name  # noqa: E402

TM = "data/external/transfermarkt/"
WORK = TM + "work/"
OUT = WORK + "o5/"
SEASONS = ["2020-2021", "2021-2022", "2022-2023", "2023-2024", "2024-2025", "2025-2026"]


def load_matches() -> pd.DataFrame:
    """Exactly the matches scripts/squad_value/wf_refit.py trains and tests on."""
    df = pd.read_csv("data/processed/enriched/understat_xg/canonical_matches_with_xg.csv", low_memory=False)
    df = df[df["xg_available"] == True].copy()  # noqa: E712
    for c in ["home_goals", "away_goals", "home_xg", "away_xg", "home_red_cards", "away_red_cards"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["home_goals", "away_goals", "home_xg", "away_xg", "date"]).sort_values("date")
    df["home_team"] = df["home_team"].map(canonical_name)
    df["away_team"] = df["away_team"].map(canonical_name)
    return df.reset_index(drop=True)


def eleven_v_eleven(df: pd.DataFrame) -> np.ndarray:
    """Share of the 90 minutes played eleven against eleven: first red / 90, at most 1.

    1.0 when our own data has no red card, or when the minute is not known.
    """
    cm = pd.read_csv(WORK + "tm_club_map.csv")
    club = {c: canonical_name(t) for c, t in zip(cm.club_id, cm.team) if isinstance(t, str)}
    g = pd.read_csv(TM + "games.csv", low_memory=False)
    g = g[g.competition_id.isin(["GB1", "ES1", "L1", "IT1", "FR1"])]
    dates = pd.to_datetime(g.date)
    key = {}
    for off in (1, -1, 0):  # exact date written last so it wins
        for d, h, a, i in zip(dates, g.home_club_id.map(club), g.away_club_id.map(club), g.game_id):
            key[(d + pd.Timedelta(days=off), h, a)] = i
    with zipfile.ZipFile(TM + "archive.zip") as z, z.open("game_events.csv") as f:
        e = pd.read_csv(f)
    e = e[(e.type == "Cards") & e.description.str.contains("red card|Second yellow", case=False, na=False)]
    first = e.groupby("game_id").minute.min()
    gid = pd.Series([key.get(k) for k in zip(df.date, df.home_team, df.away_team)], index=df.index)
    minute = gid.map(first)
    red = (df.home_red_cards.fillna(0) + df.away_red_cards.fillna(0)) > 0
    return np.where(red & minute.notna(), np.clip(minute / 90.0, 0.0, 1.0), 1.0)
