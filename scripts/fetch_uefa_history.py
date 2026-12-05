from __future__ import annotations

"""Fetch historical UEFA team-level match stats from ESPN for walk-forward
validation of the European yellow card model.

Writes data/external/advanced/espn/espn_uefa_history.csv with per-side stats
(yellows, fouls, corners, shots, sot, possession) for CL/EL/Conference from
the 2022-23 season onward.

    python scripts/fetch_uefa_history.py
"""

import sys
import time
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mundialytics.identity.normalization import canonical_team_name, transliterate  # noqa: E402
from mundialytics.providers.espn_fixtures import espn_json, fetch_scoreboard_events  # noqa: E402

OUT = ROOT / "data/external/advanced/espn/espn_uefa_history.csv"
OUT_REF = ROOT / "data/external/advanced/espn/espn_uefa_referees.csv"
BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer/{code}/summary?event={eid}"
ALIASES_PATH = ROOT / "data/curated/fixture_team_aliases.csv"

LEAGUES = {
    "uefa.champions": "Champions League",
    "uefa.europa": "Europa League",
    "uefa.europa.conf": "Conference League",
}

TEAM_STATS = {
    "possessionPct": "possession", "totalShots": "shots",
    "shotsOnTarget": "sot", "wonCorners": "corners",
    "foulsCommitted": "fouls", "yellowCards": "yellows", "redCards": "reds",
}

SEASONS = [
    (2022, date(2022, 7, 1), date(2023, 7, 1)),
    (2023, date(2023, 7, 1), date(2024, 7, 1)),
    (2024, date(2024, 7, 1), date(2025, 7, 1)),
    (2025, date(2025, 7, 1), date(2026, 7, 1)),
]


def _aliases() -> dict[str, str]:
    if not ALIASES_PATH.exists():
        return {}
    df = pd.read_csv(ALIASES_PATH)
    return dict(zip(df.iloc[:, 0].astype(str), df.iloc[:, 1].astype(str)))


def canon(name: str, alias: dict) -> str:
    return alias.get(name, canonical_team_name(transliterate(name)))


def referee_from_summary(s: dict) -> str:
    for o in (s.get("gameInfo", {}) or {}).get("officials", []) or []:
        pos = str((o.get("position") or {}).get("name", "")).lower()
        if pos == "referee" or o.get("order") == 1:
            return str(o.get("fullName") or o.get("displayName") or "").strip()
    return ""


def main():
    alias = _aliases()

    old = pd.read_csv(OUT, dtype={"event_id": str}) if OUT.exists() else pd.DataFrame()
    have = set(old["event_id"].astype(str)) if "event_id" in old.columns else set()

    old_ref = pd.read_csv(OUT_REF, dtype={"event_id": str}) if OUT_REF.exists() else pd.DataFrame()
    have_ref = set(old_ref["event_id"].astype(str)) if "event_id" in old_ref.columns else set()

    new_rows = []
    new_refs = []

    for year, lo, hi in SEASONS:
        season = f"{year}-{year + 1}"
        for code, comp in LEAGUES.items():
            events = fetch_scoreboard_events(code, lo, hi, timeout=45, tries=3)
            completed = []
            for ev in events:
                c = (ev.get("competitions") or [{}])[0]
                if not c.get("status", {}).get("type", {}).get("completed"):
                    continue
                home = next((x for x in c.get("competitors", [])
                            if x.get("homeAway") == "home"), None)
                away = next((x for x in c.get("competitors", [])
                            if x.get("homeAway") == "away"), None)
                if home is None or away is None:
                    continue
                completed.append({
                    "event_id": str(ev["id"]),
                    "season": season,
                    "competition": comp,
                    "date": str(ev.get("date", ""))[:10],
                    "home_team": canon(home["team"]["displayName"], alias),
                    "away_team": canon(away["team"]["displayName"], alias),
                    "home_goals": int(home.get("score") or 0),
                    "away_goals": int(away.get("score") or 0),
                })

            todo = [g for g in completed if g["event_id"] not in have]
            n_ok = 0
            for g in todo:
                try:
                    s = espn_json(BASE.format(code=code, eid=g["event_id"]),
                                  timeout=30, tries=3)
                except Exception:
                    continue
                for tm in (s.get("boxscore") or {}).get("teams", []) or []:
                    team = canon((tm.get("team") or {}).get("displayName", ""), alias)
                    raw: dict = {}
                    for st in tm.get("statistics", []) or []:
                        if isinstance(st, dict) and "stats" in st:
                            for x in st.get("stats") or []:
                                raw[x.get("name")] = x.get("value", x.get("displayValue"))
                        else:
                            raw[st.get("name")] = st.get("value", st.get("displayValue"))
                    if not raw:
                        continue
                    row = {"event_id": g["event_id"], "season": g["season"],
                           "competition": g["competition"], "date": g["date"],
                           "home_team": g["home_team"], "away_team": g["away_team"],
                           "team": team}
                    for k, col in TEAM_STATS.items():
                        v = raw.get(k)
                        row[col] = pd.to_numeric(v, errors="coerce") if v is not None else pd.NA
                    new_rows.append(row)
                # referee
                if g["event_id"] not in have_ref:
                    ref = referee_from_summary(s)
                    new_refs.append({
                        "event_id": g["event_id"], "season": g["season"],
                        "competition": g["competition"], "date": g["date"],
                        "home_team": g["home_team"], "away_team": g["away_team"],
                        "referee": ref,
                    })
                n_ok += 1
                time.sleep(0.2)

            cached = len(completed) - len(todo)
            print(f"  {season} {comp:25s} {len(completed):3d} matches "
                  f"({cached} cached, {n_ok} fetched)")

    if new_rows:
        df = pd.DataFrame(new_rows)
        if len(old):
            df = pd.concat([old, df], ignore_index=True)
        df = df.drop_duplicates(subset=["event_id", "team"], keep="last")
        OUT.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(OUT, index=False)
        print(f"\nWrote {len(df)} rows to {OUT.name}")
    else:
        print("\nAll cached, nothing new to write.")

    if new_refs:
        rdf = pd.DataFrame(new_refs)
        if len(old_ref):
            rdf = pd.concat([old_ref, rdf], ignore_index=True)
        rdf = rdf.drop_duplicates(subset=["event_id"], keep="last")
        rdf.to_csv(OUT_REF, index=False)
        print(f"Wrote {len(rdf)} referee rows to {OUT_REF.name}")


if __name__ == "__main__":
    main()
