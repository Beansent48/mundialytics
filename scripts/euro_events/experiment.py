"""Does levelling European shots, shots on target and corners on European matches help?

The deployed Elo -> events mapping is fitted on the five leagues only. The
candidate multiplies its expected count by one factor per market,

    k = (counts seen in earlier European seasons) / (counts the mapping expected),

and changes nothing else. Criterion fixed beforehand in
docs/tfg/registro/2026-12-28-nivel-eventos-europa.md. Reads local files only.

    python scripts/euro_events/experiment.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.stats import nbinom, poisson

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src")]
from mundialytics.serving import track_record  # noqa: E402
from mundialytics.statistical_core.competition.european import (  # noqa: E402
    fetch_current_elo, load_event_calibration, make_resolver)

MARKETS = ["shots", "sot", "corners"]
TEST = ["2023-2024", "2024-2025", "2025-2026"]
LIVE = "2026-2027"
CALIB = load_event_calibration(ROOT)["markets"]


def p_over(lam, line, disp):
    k, lam = int(np.floor(line)), np.clip(lam, 0.2, 60.0)
    if disp <= 1.05:
        return 1.0 - poisson.cdf(k, lam)
    return 1.0 - nbinom.cdf(k, lam / (disp - 1.0), 1.0 / disp)


def loss(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def history() -> tuple[pd.DataFrame, dict]:
    """One row per past European match with both pre-match Elo ratings on disk."""
    h = pd.read_csv(ROOT / "data/external/advanced/espn/espn_uefa_history.csv", dtype={"event_id": str})
    sides = {s: h[h.team == h[f"{s}_team"]].drop_duplicates("event_id").set_index("event_id") for s in ("home", "away")}
    m = sides["home"][["season", "competition", "date", "home_team", "away_team"]].copy()
    for mk in MARKETS:
        m[mk] = sides["home"][mk] + sides["away"][mk]
    total = len(m)
    resolve = make_resolver(list(fetch_current_elo(ROOT)))
    norm = lambda s: "".join(c for c in str(s).lower() if c.isalnum())  # noqa: E731
    files = {norm(f.stem): f for f in (ROOT / "data/external/clubelo/teams").glob("*.csv")}
    cache: dict = {}

    def elo(team, day):
        name = resolve(team)
        f = files.get(norm(name)) if name else None
        if f is None:
            return np.nan
        if f not in cache:
            cache[f] = pd.read_csv(f)[["From", "To", "Elo"]]
        d = cache[f]
        hit = d[(d.From.astype(str) <= day) & (d.To.astype(str) >= day)]
        return float(hit.Elo.iloc[0]) if len(hit) else np.nan

    m["d400"] = [(elo(a, str(d)[:10]) - elo(b, str(d)[:10])) / 400 for a, b, d in zip(m.home_team, m.away_team, m.date)]
    m = m.dropna(subset=["d400"])
    for mk in MARKETS:
        v = CALIB[mk]
        m[f"lam_{mk}"] = np.exp(v["c"] + v["hfa"] + v["b"] * m.d400) + np.exp(v["c"] - v["b"] * m.d400)
    # No match before February goes to extra time; from then on the history cannot tell.
    m["league_phase"] = pd.to_datetime(m.date).dt.month >= 7
    m["league_phase"] |= pd.to_datetime(m.date).dt.month == 1
    return m, {"matches": total, "with_elo": len(m)}


def live() -> pd.DataFrame:
    """What was published this season, with the expected count read back from it."""
    ev = track_record.evaluate_log(pd.read_csv(ROOT / "data/processed/foundation_big5_multi_season.csv", low_memory=False))
    ev = ev[(ev.season == LIVE) & ev.europeo & ev.mercado_id.isin(MARKETS) & (ev.ambito == "Total")].copy()
    ev["line"] = ev.linea.astype(float)
    ev["y"] = np.where(ev.lado == "OVER", ev.acierto, 1 - ev.acierto)
    ev["lam"] = [brentq(lambda x: p_over(x, ln, CALIB[mk]["disp_total"]) - p, 0.3, 59)
                 for mk, ln, p in zip(ev.mercado_id, ev.line, ev.prob)]
    return ev


def interval(per_match: np.ndarray) -> list[float]:
    draws = np.random.default_rng(0).choice(per_match, (4000, len(per_match))).mean(axis=1)
    return [round(float(x), 5) for x in (per_match.mean(), *np.percentile(draws, [2.5, 97.5]))]


def past(m: pd.DataFrame, mk: str) -> dict:
    v, out, every = CALIB[mk], {}, []
    for s in TEST:
        tr, te = m[m.season < s], m[m.season == s]
        k = float(tr[mk].sum() / tr[f"lam_{mk}"].sum())
        d = np.mean([loss(y := (te[mk] > ln).to_numpy(float), p_over(k * te[f"lam_{mk}"], ln, v["disp_total"]))
                     - loss(y, p_over(te[f"lam_{mk}"], ln, v["disp_total"])) for ln in v["lines"]], axis=0)
        every.append(d)
        out[s] = {"n": len(te), "k": round(k, 3), "expected": round(float(te[f"lam_{mk}"].mean()), 2),
                  "seen": round(float(te[mk].mean()), 2), "delta": round(float(d.mean()), 5)}
    out["pooled"] = interval(np.concatenate(every))
    return out


def main() -> None:
    m, coverage = history()
    phase, ev, result = m[m.league_phase], live(), {"coverage": coverage}
    for mk in MARKETS:
        v, main_line = CALIB[mk], CALIB[mk]["lines"][len(CALIB[mk]["lines"]) // 2]
        r = {"past": past(phase, mk), "past_with_knockouts": past(m, mk)}
        k = float(phase[mk].sum() / phase[f"lam_{mk}"].sum())
        g = ev[ev.mercado_id == mk].copy()
        g["new"] = [p_over(k * lam, ln, v["disp_total"]) for lam, ln in zip(g.lam, g.line)]
        g["d"] = loss(g.y, g.new) - loss(g.y, g.prob)
        at = g[g.line == main_line]
        r["live"] = {"matches": int(g.partido.nunique()), "k": round(k, 3), "delta": interval(g.groupby("partido").d.mean().to_numpy()),
                     "line": main_line, "published": round(float(at.prob.mean()), 3),
                     "candidate": round(float(at.new.mean()), 3), "seen": round(float(at.y.mean()), 3)}
        folds = [r["past"][s]["delta"] for s in TEST]
        r["conditions"] = {
            "1_past_improves": r["past"]["pooled"][2] < 0,
            "2_stable": sum(d < 0 for d in folds) >= 2 and max(folds) <= 0.002,
            "3_live_not_worse": r["live"]["delta"][0] <= 0
            and abs(r["live"]["candidate"] - r["live"]["seen"]) < abs(r["live"]["published"] - r["live"]["seen"])}
        r["candidate"] = all(r["conditions"].values())
        result[mk] = r
    (Path(__file__).parent / "experiment.json").write_text(json.dumps(result, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
