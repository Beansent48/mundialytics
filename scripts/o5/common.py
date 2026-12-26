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


def load_matches(dataset: str = "big5") -> pd.DataFrame:
    """big5: exactly the matches scripts/squad_value/wf_refit.py trains and tests on.
    big5_2627: the same plus what has been played of 2026/27. second: second divisions,
    results only."""
    if dataset == "second":
        df = pd.read_csv("data/processed/foundation_second_divisions.csv", low_memory=False)
        df["match_id"] = (df.date.astype(str) + "|" + df.home_team + "|" + df.away_team)
        df["home_xg"] = df["away_xg"] = 0.0  # never read: no xG here, strength only
        return _clean(df)
    df = pd.read_csv("data/processed/enriched/understat_xg/canonical_matches_with_xg.csv", low_memory=False)
    df = df[df["xg_available"] == True].copy()  # noqa: E712
    if dataset == "big5_2627":
        f = pd.read_csv("data/processed/foundation_big5_multi_season.csv", low_memory=False)
        df = pd.concat([df, f[f.season == "2026-2027"]], ignore_index=True)
    return _clean(df)


def _clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df.assign(**{c: 0.0 for c in ("home_red_cards", "away_red_cards") if c not in df})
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


def trio(lh, la):
    """1X2 and P(over 2.5) of the served chain, vectorised (same maths as squad_value/lofo.py)."""
    from scipy.stats import poisson

    from mundialytics.statistical_core.prediction_engine import DEPLOYED_CLUB_ENGINE_KWARGS as K, sharpen_trio
    rho, temper, g = K["outcome_rho"], K["goal_temper"], np.arange(11)
    lh, la = np.clip(lh, 0.01, 8.0)[:, None], np.clip(la, 0.01, 8.0)[:, None]
    ph, pa = poisson.pmf(g[None], lh) ** temper, poisson.pmf(g[None], la) ** temper
    m = (ph / ph.sum(1, keepdims=True))[:, :, None] * (pa / pa.sum(1, keepdims=True))[:, None, :]
    m[:, 0, 0] *= 1 - lh[:, 0] * la[:, 0] * rho
    m[:, 0, 1] *= 1 + lh[:, 0] * rho
    m[:, 1, 0] *= 1 + la[:, 0] * rho
    m[:, 1, 1] *= 1 - rho
    m /= m.sum((1, 2), keepdims=True)
    i, j = np.indices((11, 11))
    p = np.stack([(m * c).sum((1, 2)) for c in (i > j, i == j, i < j)], 1)
    return sharpen_trio(p, K["sharpen_gamma_1x2"], bool(K.get("sharpen_contrast_only"))), (m * (i + j > 2.5)).sum((1, 2))


def rps(p, hg, ag):
    y = np.eye(3)[np.where(hg > ag, 0, np.where(hg == ag, 1, 2))]
    return (((np.cumsum(p, 1) - np.cumsum(y, 1)) ** 2)[:, :2].sum(1)) / 2


def over_ll(p, hg, ag):
    y = (hg + ag) > 2.5
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def interval(delta, dates, seed=20261226, reps=10_000):
    """95% bootstrap interval of the mean, resampling whole weeks."""
    w = pd.to_datetime(pd.Series(np.asarray(dates))).dt.to_period("W-SUN").astype(str)
    g = pd.DataFrame({"w": w, "x": np.asarray(delta)}).groupby("w").x.agg(["sum", "size"]).values
    idx = np.random.default_rng(seed).integers(0, len(g), (reps, len(g)))
    return np.percentile(g[idx, 0].sum(1) / g[idx, 1].sum(1), [2.5, 97.5])
