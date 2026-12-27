"""How often does the drift rule cry wolf, and how fast does it see a real bias?

The rule and both targets were fixed first, in
docs/tfg/registro/2026-12-27-criterio-reajuste.md. This season's settled
predictions keep their probabilities and dates; only the results are redrawn:

  false alarms  every result drawn from the probability we published, so the
                model is perfectly calibrated and any alert is a mistake
                Per-match counts redraw the season's own misses, centred on zero
  detection     the team model is 2.2 shots per match short, September's bias

One uniform per match, market and scope decides all its lines together, as one
real count does. The report is read once a week and the whole season counts as
one deployment, which gives the rule the most chances to be wrong. The first
version of the rule (commit before this one) missed both targets.

    python scripts/tfg/simulate_drift_rule.py      # writes drift_rule.json next to it
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

import report_market_drift as rmd  # noqa: E402

SIMS, SEED, BIAS = 1000, 0, 2.2


def flags(z: np.ndarray, off: np.ndarray, n: np.ndarray, size: float | np.ndarray) -> tuple[bool, bool]:
    alert = (np.abs(z) >= rmd.Z_ALERT) & (n >= rmd.MIN_N)
    return alert.any(), (alert & (np.abs(z) >= rmd.Z_REFIT) & (np.abs(off) >= size)).any()


def count_misses(log: pd.DataFrame, found: pd.DataFrame) -> dict:
    """(misses centred on zero, week, mean expected) for every count row the report has."""
    one = (log[log["mercado"] == "1X2"].sort_values("logged_at")
           .drop_duplicates(["home", "away", "fecha"], keep="last"))
    f = found.assign(fecha=found["date"].astype(str).str[:10])
    m = one.merge(f.rename(columns={"home_team": "home", "away_team": "away"}), on=["home", "away", "fecha"])
    m["week"] = (pd.to_datetime(m["fecha"]) - pd.to_datetime(m["fecha"]).min()).dt.days // 7
    out = {}
    for name, ((h, a), (ah, aa)) in rmd.COUNTS.items():
        exp = rmd._coalesce(m, h) + rmd._coalesce(m, a)
        d = m.assign(exp=exp, miss=m[ah] + m[aa] - exp).dropna(subset=["miss"])
        for league, g in [("all", d)] + list(d.groupby("competition")):
            out[name, league] = ((g["miss"] - g["miss"].mean()).to_numpy(), g["week"].to_numpy(), g["exp"].mean())
    return out


def running(x: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """n, mean and z of every prefix of `x` (last axis)."""
    n = np.arange(1, x.shape[-1] + 1)
    mean = x.cumsum(-1) / n
    var = np.maximum((x ** 2).cumsum(-1) / n - mean ** 2, 1e-9) * n / np.maximum(n - 1, 1)
    return n, mean, mean / np.sqrt(var / n)


def main() -> int:
    log = pd.read_csv(rmd.PRED_LOG, low_memory=False)
    log = log[log["season"] == log["season"].dropna().max()]
    found = pd.read_csv(rmd.FOUND, low_memory=False)
    ev = rmd.evaluate_log(found)
    counts = count_misses(log, found)
    e = rmd.attach_era(ev[ev["season"] == log["season"].iloc[0]], log)
    e = e[~e["mercado_id"].isin(rmd.PICK_ONE)].dropna(subset=["fecha"]).reset_index(drop=True)
    scope = np.where(e["es_jugador"], "players", e["ambito"].astype(str))
    row, names = pd.factorize(e["mercado_id"].astype(str) + "|" + scope + "|" + e["linea"].astype(str))
    draw, _ = pd.factorize(e["partido"].astype(str) + "|" + e["fecha"] + "|" + e["mercado_id"].astype(str)
                           + "|" + e["ambito"].astype(str))
    day = pd.to_datetime(e["fecha"])
    week = ((day - day.min()).dt.days // 7).to_numpy()
    p = e["prob"].clip(1e-4, 1 - 1e-4).to_numpy()
    R, W = len(names), int(week.max()) + 1
    cell = row * W + week

    def cum(x: np.ndarray) -> np.ndarray:
        return np.bincount(cell, weights=x, minlength=R * W).reshape(R, W).cumsum(axis=1)

    P, V, N = cum(p), cum(p * (1 - p)), cum(np.ones(len(p)))
    rng = np.random.default_rng(SEED)
    hits = {"lines": [0, 0], "counts": [0, 0], "both": [0, 0]}
    for _ in range(SIMS):
        u = rng.random(draw.max() + 1)[draw]
        d = cum((u < p).astype(float)) - P
        lines = flags(d / np.sqrt(np.maximum(V, 1e-12)), d / np.maximum(N, 1), N, rmd.MIN_PP)
        cnt = [False, False]
        for x, wk, exp in counts.values():
            n, mean, z = running(rng.choice(x, len(x)))
            last = np.append(np.flatnonzero(np.diff(wk[np.argsort(wk)])), len(x) - 1)     # one look a week
            f = flags(z[last], mean[last], n[last], rmd.MIN_REL * exp)
            cnt = [cnt[0] or f[0], cnt[1] or f[1]]
        for key, got in (("lines", lines), ("counts", cnt), ("both", (lines[0] or cnt[0], lines[1] or cnt[1]))):
            hits[key][0] += bool(got[0])
            hits[key][1] += bool(got[1])

    x, _, exp = counts["shots", "all"]
    n, mean, z = running(rng.choice(x, (SIMS, 400)) + BIAS)
    refit = (z >= rmd.Z_REFIT) & (n >= rmd.MIN_N) & (mean >= rmd.MIN_REL * exp)
    looks = np.arange(10, 401, 10) - 1
    seen = np.maximum.accumulate(refit[:, looks], axis=1).mean(axis=0)
    out = {"sims": SIMS, "line_rows": R, "count_rows": len(counts), "weeks": W, "predictions": len(e),
           "matches": int(e["partido"].nunique()), "from": e["fecha"].min(), "to": e["fecha"].max(),
           "false_alarm_seasons": {k: {"alert": a / SIMS, "refit": r / SIMS} for k, (a, r) in hits.items()},
           "shots_bias_per_match": BIAS, "shots_miss_sd": round(float(x.std(ddof=1)), 2),
           "count_matches": len(x),
           "detected_by_matches": {int(k + 1): round(float(v), 3) for k, v in zip(looks, seen) if (k + 1) % 50 == 0}}
    (Path(__file__).with_name("drift_rule.json")).write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
