"""Is a lineup pass due now? Standard library only, so it runs before any install.

The cloud lineup workflow (.github/workflows/lineup_pass.yml) fires every 15
minutes through the match window; installing the dependencies and restoring
the 530 MB data cache costs a couple of minutes, and most firings have nothing
to do. This asks ESPN's scoreboard which Big Five matches kick off within the
lookahead and have no row in the lineup pass log yet, and prints
`due=true|false` for $GITHUB_OUTPUT.

    python -I scripts/lineup_window.py [--lookahead 75]

It never fails the run: on any error it says due=true and lets the pass itself
decide (scripts/log_lineup_pass.py checks the same window properly).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "data/processed/logs/lineup_pass_log.csv"
LEAGUES = ("eng.1", "esp.1", "ger.1", "ita.1", "fra.1")   # as in log_lineup_pass.LEAGUES
URL = "https://site.api.espn.com/apis/site/v2/sports/soccer/{code}/scoreboard?dates={day}"


def logged() -> set[str]:
    if not LOG.exists():
        return set()
    with LOG.open(encoding="utf-8", newline="") as f:
        return {row.get("event_id", "") for row in csv.DictReader(f)}


def due(now: datetime, lookahead_min: int) -> list[str]:
    end = now + timedelta(minutes=lookahead_min)
    days = sorted({now.strftime("%Y%m%d"), end.strftime("%Y%m%d")})
    done = logged()
    out = []
    for code in LEAGUES:
        for day in days:
            req = urllib.request.Request(URL.format(code=code, day=day),
                                         headers={"User-Agent": "Mundialytics/1.0"})
            with urllib.request.urlopen(req, timeout=20) as r:
                data = json.load(r)
            for ev in data.get("events", []):
                state = ev.get("status", {}).get("type", {}).get("state")
                ko = datetime.strptime(ev["date"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=timezone.utc)
                if state == "pre" and now <= ko <= end and str(ev.get("id")) not in done:
                    out.append(f"{code} {ev.get('shortName', ev.get('id'))} {ko:%H:%M}")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lookahead", type=int, default=75)   # log_lineup_pass.LOOKAHEAD_MIN
    args = ap.parse_args()
    now = datetime.now(timezone.utc)
    try:
        todo = due(now, args.lookahead)
    except Exception as exc:  # never skip a pass because the gate itself broke
        print(f"gate failed ({type(exc).__name__}: {exc}); running the pass anyway", file=sys.stderr)
        print("due=true")
        return 0
    for t in todo:
        print(f"  {t}", file=sys.stderr)
    if not todo:
        print(f"{now:%H:%M} UTC: no Big Five kick-off without a lineup pass in the next "
              f"{args.lookahead} min", file=sys.stderr)
    print(f"due={'true' if todo else 'false'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
