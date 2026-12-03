"""Export a small, recent slice of the track record for downstream readers.

The full prediction log is 25 MB+, too big for light consumers. This writes
the ±3-day window of the headline markets (1X2, Goles, corners, yellows)
together with the actual results, so a consumer can settle them without
re-deriving the foundation:

- ``results``: the window, from the foundation CSVs, ESPN's current-season
  files (preferred: fresher, and the only source for the second divisions)
  and the UEFA fixture files plus ESPN's UEFA stats.
- ``results_season``: every played match since the log started, from the
  foundation and ESPN's current-season files, keyed ``date|home|away``.
  The date is in the key on purpose: ``home|away`` alone repeats (other
  seasons, cups), and a consumer settling by name alone would score a match
  that has not been played yet against an old result.

Output: data/processed/logs/predictions_latest.json
Format: {"predictions": [...], "results": {...}, "results_season": {...}}
"""
import argparse
import csv
import json
import pathlib
import re
import unicodedata
from datetime import date, timedelta

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOG = ROOT / "data" / "processed" / "logs" / "predictions_log.csv"
OUT = ROOT / "data" / "processed" / "logs" / "predictions_latest.json"
ESPN = ROOT / "data" / "external" / "advanced" / "espn"

KEEP = {
    "fecha", "home", "away", "mercado", "linea", "prob", "seleccion",
    "lambda_home", "lambda_away", "p_home", "p_draw", "p_away", "ambito",
}
MKTS = {"1X2", "Goles", "corners", "yellows"}

_SCORE_RE = re.compile(r"(\d+)\s*-\s*(\d+)")

_TRANSLIT = {"æ": "ae", "ø": "oe", "å": "aa", "ß": "ss", "ð": "d", "þ": "th",
             "ł": "l", "đ": "d", "ı": "i", "œ": "oe",
             "Æ": "ae", "Ø": "oe", "Å": "aa", "Ð": "d", "Þ": "th",
             "Ł": "l", "Đ": "d", "Œ": "oe"}


def _norm(name: str) -> str:
    """Normalize a team name for matching: transliterate, strip accents, lowercase."""
    for k, v in _TRANSLIT.items():
        name = name.replace(k, v)
    name = "".join(ch for ch in unicodedata.normalize("NFKD", name) if not unicodedata.combining(ch))
    return name.lower().strip()


def _name_overlap(a: str, b: str) -> bool:
    na, nb = _norm(a), _norm(b)
    if na == nb:
        return True
    wa = set(na.replace("/", " ").split())
    wb = set(nb.replace("/", " ").split())
    if wa & wb:
        return True
    return na in nb or nb in na


def _result(hg, ag, hc="", ac="", hy="", ay="") -> dict:
    return {"hg": int(float(hg)), "ag": int(float(ag)),
            "hc": hc, "ac": ac, "hy": hy, "ay": ay}


def _foundation_results(keep_date, dated: bool = False) -> dict:
    out = {}
    for fn in ("foundation_big5_multi_season.csv", "foundation_second_divisions.csv"):
        fp = ROOT / "data" / "processed" / fn
        if not fp.exists():
            continue
        with open(fp, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if keep_date(r.get("date", "")) and r.get("home_goals", ""):
                    key = r["home_team"].lower() + "|" + r["away_team"].lower()
                    if dated:
                        key = r["date"] + "|" + key
                    out[key] = _result(r["home_goals"], r["away_goals"],
                                       r.get("home_corners", ""), r.get("away_corners", ""),
                                       r.get("home_yellow_cards", ""), r.get("away_yellow_cards", ""))
    return out


def _espn_current_results(keep_date, dated: bool = False) -> dict:
    """ESPN current-season domestic results + team stats -- the same source the
    web API prefers (api/main.py's _actual_from_espn). Callers let these
    overwrite foundation entries, matching the web's priority."""
    stats: dict[tuple, dict] = {}
    team_f = ESPN / "espn_team_match_current.csv"
    match_f = ESPN / "espn_matches_current.csv"
    if team_f.exists():
        with open(team_f, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                stats[(r["date"], r["team"].lower())] = r
    out = {}
    if match_f.exists():
        with open(match_f, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                d = r.get("date", "")
                if not keep_date(d) or not r.get("home_goals", ""):
                    continue
                h, a = r["home_team"].lower(), r["away_team"].lower()
                sh, sa = stats.get((d, h), {}), stats.get((d, a), {})
                out[(d + "|" if dated else "") + h + "|" + a] = _result(r["home_goals"], r["away_goals"],
                                           sh.get("corners", ""), sa.get("corners", ""),
                                           sh.get("yellows", ""), sa.get("yellows", ""))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=pathlib.Path, default=OUT)
    args = ap.parse_args()

    if not LOG.exists():
        print("no prediction log yet")
        return

    today = date.today()
    window = {str(today + timedelta(d)) for d in range(-3, 4)}
    window_dd_mm = {f"{dt.day:02d}/{dt.month:02d}/{dt.year}"
                    for dt in (today + timedelta(d) for d in range(-3, 4))}

    rows = []
    log_start = None
    with open(LOG, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            d = r.get("fecha", "")
            if d and (log_start is None or d < log_start):
                log_start = d
            if d in window and r.get("mercado") in MKTS:
                rows.append({k: r[k] for k in KEEP if k in r})

    # ── Window results ──
    results = _foundation_results(lambda d: d in window)
    results.update(_espn_current_results(lambda d: d in window))

    # ESPN UEFA: match by (date, score) -> event_id, then team stats by event_id
    espn_uefa_stats: dict[tuple, dict] = {}
    espn_by_score: dict[tuple, str] = {}
    espn_match_f = ESPN / "espn_matches_uefa.csv"
    espn_team_f = ESPN / "espn_team_match_uefa.csv"
    if espn_match_f.exists() and espn_team_f.exists():
        with open(espn_team_f, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                espn_uefa_stats[(r["event_id"], r["team"].lower())] = r
        with open(espn_match_f, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                espn_by_score[(r["date"], r["home_goals"], r["away_goals"],
                               r["home_team"].lower(), r["away_team"].lower())] = r["event_id"]

    def _espn_enrich(date_iso: str, hg: int, ag: int, home_uefa: str) -> tuple:
        """Find the ESPN event matching a UEFA result -> (hc, ac, hy, ay)."""
        for (d, ehg, eag, eh, ea), eid in espn_by_score.items():
            if d != date_iso or int(ehg) != hg or int(eag) != ag:
                continue
            if _name_overlap(home_uefa, eh):
                sh = espn_uefa_stats.get((eid, eh), {})
                sa = espn_uefa_stats.get((eid, ea), {})
                return (sh.get("corners", ""), sa.get("corners", ""),
                        sh.get("yellows", ""), sa.get("yellows", ""))
        return ("", "", "", "")

    uefa_dir = ROOT / "data" / "external" / "uefa"
    if uefa_dir.is_dir():
        for fp in uefa_dir.glob("raw_*_2026.csv"):
            with open(fp, encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    raw_date = r.get("Date", "")
                    dd_mm = raw_date.split(" ")[0] if raw_date else ""
                    if dd_mm not in window_dd_mm:
                        continue
                    m = _SCORE_RE.match(r.get("Result", "").strip())
                    if not m:
                        continue
                    hg, ag = int(m.group(1)), int(m.group(2))
                    parts = dd_mm.split("/")
                    date_iso = f"{parts[2]}-{parts[1]}-{parts[0]}" if len(parts) == 3 else ""
                    hc, ac, hy, ay = _espn_enrich(date_iso, hg, ag, r["Home Team"])
                    key = r["Home Team"].lower() + "|" + r["Away Team"].lower()
                    if key not in results:
                        results[key] = _result(hg, ag, hc, ac, hy, ay)

    # ESPN UEFA matches as a direct result source (the UEFA CSVs often lack the
    # Result field for recent matchdays). Match ESPN names to the log's names
    # by date + word overlap.
    pred_teams_by_date: dict[str, list[tuple[str, str]]] = {}
    for r in rows:
        d, h, a = r.get("fecha", ""), r.get("home", ""), r.get("away", "")
        if d and h and a and (h, a) not in pred_teams_by_date.setdefault(d, []):
            pred_teams_by_date[d].append((h, a))

    for (d, ehg, eag, eh, ea), eid in espn_by_score.items():
        if d not in window or not ehg or not eag:
            continue
        matched_key = None
        for ph, pa in pred_teams_by_date.get(d, []):
            if _name_overlap(eh, ph) and _name_overlap(ea, pa):
                matched_key = ph.lower() + "|" + pa.lower()
                break
        matched_key = matched_key or (eh + "|" + ea)
        if matched_key not in results:
            sh = espn_uefa_stats.get((eid, eh), {})
            sa = espn_uefa_stats.get((eid, ea), {})
            results[matched_key] = _result(ehg, eag, sh.get("corners", ""), sa.get("corners", ""),
                                           sh.get("yellows", ""), sa.get("yellows", ""))

    # ── Season results (since the log started), keyed date|home|away ──
    in_season = (lambda d: bool(d) and d >= log_start) if log_start else (lambda d: False)
    results_season = _foundation_results(in_season, dated=True)
    results_season.update(_espn_current_results(in_season, dated=True))

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps({"predictions": rows, "results": results,
                    "results_season": results_season}, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"{len(rows)} preds, {len(results)} results (window), "
          f"{len(results_season)} results (season since {log_start}) -> {args.out} "
          f"({args.out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
