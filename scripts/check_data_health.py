"""Does the data behind the forecasts look right, beyond "the file is there"?

Three defects ran for weeks in late 2026 with every step printing OK. Each one was
visible in the data, and nothing read it:

  2026-11-24  current-season xG coverage 0.0%, next line "integrity OK"
  2026-09-04  player rows appended without a season, until the API lost its model
  2026-11-24  the cloud and the local site applied different market goals levels

Runs at the end of update_season.py and never stops it. An `error` means forecasts
or pages are being made with wrong data; a `warning` is for a person to look at.

    python scripts/check_data_health.py              # check, print, write the JSON
    python scripts/check_data_health.py --announce   # GitHub annotations from that
                                                     # JSON; exit 1 if any error

ACCEPTANCE, written before the first run (2027-01-02). On the real files of that day
it must report nothing. With each defect above put back, it must report an error.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
OUT = "data/processed/logs/data_health.json"

MIN_XG = 0.90            # healthy days read 99.9%; the broken weeks read 0%
MIN_PLAYED = 30          # below this a season has not really started
MAX_NO_SEASON = 0.01
MAX_LEVEL_GAP = 0.01     # the two sites were 0.011 to 0.040 apart
# Optional steps that fail for a known reason. Any other failure is news.
KNOWN_FAILURES = {
    "2/8": "the cloud has no Understat reader (soccerdata)",
    "3b/8": "Sofascore answers 403 since 2026-09; 3c covers the xG",
    "7e/8": "FBref answers 403 to automated reads",
}


def check_xg(found: pd.DataFrame) -> list[tuple[str, str]]:
    """The current season's played matches must have expected goals."""
    season = found["season"].iloc[int(pd.to_datetime(found["date"], errors="coerce").argmax())]
    cur = found[found["season"] == season]
    if len(cur) < MIN_PLAYED:
        return []
    cov = float(cur["home_xg"].notna().mean()) if "home_xg" in cur else 0.0
    if cov >= MIN_XG:
        return []
    return [("error", f"xG missing: only {cov:.1%} of the {len(cur)} matches of {season} "
                      f"have it (at least {MIN_XG:.0%} expected)")]


def check_seasons(name: str, rows: pd.DataFrame) -> list[tuple[str, str]]:
    """Rows without a season are dropped by the squads and break the player model."""
    gone = float(rows["season"].isna().mean()) if len(rows) else 0.0
    if gone <= MAX_NO_SEASON:
        return []
    return [("error", f"{name}: {gone:.0%} of its {len(rows):,} rows have no season")]


def check_steps(steps: dict) -> list[tuple[str, str]]:
    out = []
    for s in steps.get("steps", []):
        if s["ok"]:
            continue
        if not s.get("optional"):
            out.append(("error", f"required step failed: {s['step']}"))
        elif s["step"].split(" ")[0] not in KNOWN_FAILURES:
            out.append(("warning", f"optional step failed: {s['step']}"))
    return out


def check_levels(log: pd.DataFrame, here: dict[str, float], last_match: str,
                 clip: tuple[float, float]) -> list[tuple[str, str]]:
    """The level the track record was written with, against the one this data gives.

    On the PC the log comes from the cloud, so this compares the two sites. Only
    when both had seen the same matches: otherwise they are supposed to differ.
    """
    out = [("warning", f"market goals level of {c} is at its limit (x{m:.2f})")
           for c, m in sorted(here.items()) if m <= clip[0] or m >= clip[1]]
    rows = log[(log["mercado"] == "1X2") & log["lambda_home"].notna()
               & ~log["model_fp"].astype(str).str.startswith("euro")]
    if rows.empty or "mkt_level" not in rows:
        return out
    rows = rows[rows["logged_at"] == rows["logged_at"].max()]
    if rows["mkt_level"].isna().any():
        return out + [("error", "the last logged forecasts do not say their market level")]
    if str(rows["train_cutoff"].iloc[0])[:10] != last_match:
        return out
    for c, m in rows.groupby("competition")["mkt_level"].first().items():
        if c in here and abs(float(m) - here[c]) > MAX_LEVEL_GAP:
            out.append(("error", f"market goals level of {c}: the track record used "
                                 f"x{float(m):.3f}, this data gives x{here[c]:.3f}"))
    return out


def run(root: Path) -> list[tuple[str, str]]:
    from mundialytics.features import market_level as ml

    found: list[tuple[str, str]] = []

    def attempt(what, fn) -> None:
        try:
            found.extend(fn())
        except Exception as exc:      # a check that cannot run is itself news
            found.append(("error", f"could not check {what}: {type(exc).__name__}: "
                                   f"{str(exc)[:120]}"))

    matches = pd.read_csv(root / "data/processed/foundation_big5_multi_season.csv",
                          low_memory=False)
    attempt("xG", lambda: check_xg(matches))
    for f in ("espn_player_match_current", "espn_player_match_uefa"):
        p = root / f"data/external/advanced/espn/{f}.csv"
        attempt(f, lambda p=p, f=f: check_seasons(
            f, pd.read_csv(p, usecols=["season"], low_memory=False)))
    attempt("steps", lambda: check_steps(json.loads(
        (root / "data/processed/logs/last_steps.json").read_text(encoding="utf-8"))))

    def levels():
        log = pd.read_csv(root / "data/processed/logs/predictions_log.csv", low_memory=False)
        league = {t: c for c, g in matches[matches["season"] == matches["season"].max()]
                  .groupby("competition") for t in set(g["home_team"])}
        log["competition"] = log["home"].map(league)
        return check_levels(log, ml.market_levels(matches, None),
                            str(pd.to_datetime(matches["date"]).max())[:10], ml.CLIP)
    attempt("market level", levels)
    return found


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--announce", action="store_true")
    ap.add_argument("--root", type=Path, default=ROOT)
    a = ap.parse_args()
    out = a.root / OUT
    if a.announce:
        if not out.exists():
            print("::warning title=Salud de los datos::no se ha comprobado")
            return 0
        found = [(x["level"], x["what"]) for x in
                 json.loads(out.read_text(encoding="utf-8"))["problems"]]
        for level, what in found:
            print(f"::{level} title=Salud de los datos::{what}")
    else:
        found = run(a.root)
        out.write_text(json.dumps({
            "checked_at": pd.Timestamp.now().isoformat(timespec="seconds"),
            "problems": [{"level": lv, "what": w} for lv, w in found]}, indent=1),
            encoding="utf-8")
        for level, what in found:
            print(f"  {'ERROR' if level == 'error' else 'AVISO'}  {what}", flush=True)
        if not found:
            print("  sin problemas", flush=True)
    return int(any(lv == "error" for lv, _ in found))


if __name__ == "__main__":
    sys.exit(main())
