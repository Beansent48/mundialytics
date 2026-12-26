"""
The day's prediction game: which matches are asked about, and one question each.

Nobody chooses the matches. They are drawn from the day's fixtures with a
generator seeded by the date, so the draw is the same for everyone and can be
repeated from the date alone; the big derbies skip the draw and are always in.
Each match asks ONE thing (result, goals, corners or yellow cards).

The model plays too, with the number it LOGGED before kick-off
(`predictions_log.csv`), never one computed now: a rival that has seen the
result is not a rival. The same file carries the kick-off time that closes the
question, which the calendars do not have.

No money, no odds and no bookmaker anywhere in here: points only.
"""
from __future__ import annotations

import hashlib
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from api import catalogue as cat
from api.team_names import display_team

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "data/processed/logs/predictions_log.csv"

# The day a match belongs to is the reader's, not UTC's.
TZ = "Europe/Madrid"
PER_DAY = 5
MARKETS = ("result", "goals", "corners", "cards")

# Always asked about when they are played, in the engine's own team names.
FEATURED = {
    frozenset(pair) for pair in (
        # Spain
        ("barcelona", "real madrid"), ("ath madrid", "real madrid"),
        ("ath madrid", "barcelona"), ("betis", "sevilla"),
        ("ath bilbao", "sociedad"), ("barcelona", "espanol"),
        ("levante", "valencia"), ("celta", "la coruna"),
        # England
        ("arsenal", "tottenham"), ("man city", "man united"),
        ("everton", "liverpool"), ("liverpool", "man united"),
        ("arsenal", "chelsea"), ("chelsea", "tottenham"),
        ("newcastle", "sunderland"), ("leeds", "man united"),
        ("brighton", "crystal palace"),
        # Italy
        ("inter", "milan"), ("lazio", "roma"), ("inter", "juventus"),
        ("juventus", "torino"), ("juventus", "milan"), ("juventus", "napoli"),
        # Germany
        ("bayern munich", "dortmund"), ("dortmund", "schalke 04"),
        ("fc koln", "m gladbach"), ("hamburg", "werder bremen"),
        # France
        ("marseille", "paris sg"), ("lyon", "marseille"),
        ("lens", "lille"), ("paris fc", "paris sg"), ("monaco", "nice"),
    )
}

_COLUMNS = ["logged_at", "home", "away", "kickoff_utc", "p_home", "p_draw", "p_away",
            "lambda_home", "lambda_away",
            "exp_corners_home", "exp_corners_away", "tp_corners_home", "tp_corners_away",
            "exp_yellows_home", "exp_yellows_away", "tp_yellows_home", "tp_yellows_away"]


def log_stamp() -> int:
    """Changes when a new batch of predictions lands; 0 when there is no log."""
    try:
        return LOG.stat().st_mtime_ns
    except OSError:
        return 0


@lru_cache(maxsize=1)
def _logged(_stamp: int) -> pd.DataFrame:
    """The last pre-kick-off row per match: its time and the model's numbers."""
    if not _stamp:
        return pd.DataFrame(columns=[*_COLUMNS, "kickoff", "day"])
    df = pd.read_csv(LOG, usecols=lambda c: c in _COLUMNS, low_memory=False)
    df = df.reindex(columns=_COLUMNS)
    df["kickoff"] = pd.to_datetime(df["kickoff_utc"], errors="coerce", utc=True)
    df = df.dropna(subset=["kickoff", "home", "away"]).sort_values("logged_at", kind="stable")
    df = df.drop_duplicates(["home", "away"], keep="last")
    df["day"] = df["kickoff"].dt.tz_convert(TZ).dt.date
    return df.reset_index(drop=True)


def _total(row, *stems: str) -> float | None:
    """Home plus away from the first pair of columns that has both."""
    for stem in stems:
        h, a = getattr(row, f"{stem}_home"), getattr(row, f"{stem}_away")
        if pd.notna(h) and pd.notna(a):
            return float(h) + float(a)
    return None


def model_answers(row) -> dict[str, dict]:
    """What the model would answer to each question it can be asked.

    `tp_*` (the team-props model) before `exp_*` (the engine's own): it is the
    number the match page shows.
    """
    out: dict[str, dict] = {}
    p = {"home": row.p_home, "draw": row.p_draw, "away": row.p_away}
    if all(pd.notna(v) for v in p.values()):
        best = max(p, key=lambda k: p[k])
        out["result"] = {"answer": best, "expected": round(float(p[best]), 4)}
    for market, total in (
        ("goals", _total(row, "lambda")),
        ("corners", _total(row, "tp_corners", "exp_corners")),
        ("cards", _total(row, "tp_yellows", "exp_yellows")),
    ):
        if total is not None:
            out[market] = {"answer": str(int(np.floor(total + 0.5))), "expected": round(total, 2)}
    return out


def _rng(day: date) -> np.random.Generator:
    key = f"daily-picks|{day.isoformat()}".encode()
    return np.random.default_rng(
        int.from_bytes(hashlib.blake2b(key, digest_size=8).digest(), "big"))


def is_featured(home: str, away: str) -> bool:
    return frozenset((home, away)) in FEATURED


def draw(day: date, candidates: list[dict], n: int = PER_DAY) -> list[dict]:
    """The day's questions, out of every match that can be asked about.

    `candidates` carry `id`, `home`, `away`, `kickoff` and `answers`. Derbies go
    in first and the rest of the places are drawn; a day with more than `n`
    derbies asks about all of them. The questions are dealt from a shuffled deck
    of markets so that a day does not ask for corners five times.
    """
    rng = _rng(day)
    # A fixed order first: the draw must not depend on how the log is sorted.
    pool = sorted((c for c in candidates if c["answers"]), key=lambda c: c["id"])
    chosen = [c for c in pool if is_featured(c["home"], c["away"])]
    rest = [c for c in pool if not is_featured(c["home"], c["away"])]
    room = max(0, n - len(chosen))
    chosen += [rest[i] for i in rng.permutation(len(rest))[:room]]

    deck: list[str] = []
    out = []
    for c in sorted(chosen, key=lambda c: c["id"]):
        if not any(m in c["answers"] for m in deck):
            deck += [MARKETS[i] for i in rng.permutation(len(MARKETS))]
        market = next(m for m in deck if m in c["answers"])
        deck.remove(market)
        out.append({**c, "market": market, "featured": is_featured(c["home"], c["away"])})
    return sorted(out, key=lambda c: (c["kickoff"], c["id"]))


def fixture_id(comp: str, season: str, home: str, away: str) -> str:
    return f"{comp}/{season}/{cat.fixture_slug(home, away)}"


def next_day(start: date) -> str | None:
    """The next day with a logged match, for when there is nothing to ask yet."""
    days = _logged(log_stamp())["day"]
    days = days[days >= start]
    return None if days.empty else min(days).isoformat()


def questions(df: pd.DataFrame, start: date, days: int = 3, sets: int = 2) -> list[dict]:
    """The next `sets` days that have football, from `start`, with their questions.

    No further than `days` ahead: matches are logged about a week before they
    are played, league by league, and the web freezes the draw the first time it
    sees it. Asked too early, a day would be drawn from half its matches.
    """
    logged = _logged(log_stamp())
    end = start + timedelta(days=days)
    logged = logged[(logged["day"] >= start) & (logged["day"] <= end)]
    if logged.empty:
        return []
    # The calendar says which league a match is in and that it is still on. A
    # day either side: its dates are UTC's or the venue's, never Madrid's.
    cal = cat.window(df, start - timedelta(days=1), end + timedelta(days=1))
    if cal.empty:
        return []
    known = {(r.home_team, r.away_team): r for r in cal.itertuples()}

    by_day: dict[date, list[dict]] = {}
    for row in logged.itertuples():
        fx = known.get((row.home, row.away))
        if fx is None or abs((fx.date.date() - row.day).days) > 1:
            continue  # not one of the five leagues, or moved since it was logged
        by_day.setdefault(row.day, []).append({
            "id": fixture_id(fx.competition, fx.season, row.home, row.away),
            "home": row.home, "away": row.away,
            "competition": fx.competition,
            "kickoff": row.kickoff.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "answers": model_answers(row),
        })

    out = []
    for day in sorted(by_day):
        drawn = draw(day, by_day[day])
        if not drawn:
            continue
        out.append({"day": day.isoformat(), "questions": [{
            "fixture": q["id"],
            "slug": cat.fixture_slug(q["home"], q["away"]),
            "competition": q["competition"],
            "competitionName": cat.COMPETITIONS[q["competition"]]["name"],
            "home": display_team(q["home"]), "away": display_team(q["away"]),
            "kickoff": q["kickoff"], "market": q["market"], "featured": q["featured"],
            "model": q["answers"][q["market"]],
        } for q in drawn]})
        if len(out) == sets:
            break
    return out


def outcome(row, actual: dict | None) -> dict[str, str]:
    """The right answer to each question, for the ones already known.

    The score arrives with the calendar the night of the match; corners and
    cards only with the next data refresh, so a match can be half known.
    """
    out: dict[str, str] = {}
    if bool(row.completed) and pd.notna(row.home_goals) and pd.notna(row.away_goals):
        h, a = int(row.home_goals), int(row.away_goals)
        out["result"] = "home" if h > a else "away" if a > h else "draw"
        out["goals"] = str(h + a)
        stats = {s["key"]: s for s in (actual or {}).get("stats", [])}
        for market, key in (("corners", "corners"), ("cards", "yellows")):
            s = stats.get(key)
            if s is not None:
                out[market] = str(int(round(s["home"] + s["away"])))
    return out
