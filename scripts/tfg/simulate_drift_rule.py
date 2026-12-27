"""How often does the drift rule cry wolf, and how fast does it see a real bias?

The rule and both targets were fixed first, in
docs/tfg/registro/2026-12-27-criterio-reajuste.md. This season's settled
predictions keep their probabilities and dates; only the results are redrawn:

  false alarms  every result drawn from the probability we published, so the
                model is perfectly calibrated and any alert is a mistake
  detection     one total line of a match is truly 8 points likelier than
                published, the size of September's shots bias

One uniform per match, market and scope decides all its lines together, as one
real count does. The report is read once a week and the whole season counts as
one deployment, which gives the rule the most chances to be wrong. Per-match
counts (goals, shots...) are not simulated: the log holds their mean, not their
distribution.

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

SIMS, SEED, BIAS = 1000, 0, 0.08


def fires(y: np.ndarray, p: np.ndarray, v: np.ndarray, n: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Alert and refit flags for cumulative sums shaped (rows, looks)."""
    z = (y - p) / np.sqrt(np.maximum(v, 1e-12))
    alert = (np.abs(z) >= rmd.Z_ALERT) & (n >= rmd.MIN_N)
    refit = np.zeros_like(alert)
    for r, w in zip(*np.nonzero(alert)):
        half = int(np.argmin(np.abs(n[r, :w + 1] - n[r, w] / 2)))    # the split nearest the middle
        d1, v1 = y[r, half] - p[r, half], v[r, half]
        d2, v2 = (y[r, w] - p[r, w]) - d1, v[r, w] - v1
        side = np.sign(z[r, w])
        refit[r, w] = (v1 > 0 and v2 > 0 and side * d1 / np.sqrt(v1) >= rmd.Z_HALF
                       and side * d2 / np.sqrt(v2) >= rmd.Z_HALF
                       and abs(y[r, w] - p[r, w]) / n[r, w] >= rmd.MIN_PP)
    return alert, refit


def main() -> int:
    log = pd.read_csv(rmd.PRED_LOG, low_memory=False)
    log = log[log["season"] == log["season"].dropna().max()]
    ev = rmd.evaluate_log(pd.read_csv(rmd.FOUND, low_memory=False))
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
    seasons = {"alert": 0, "refit": 0}
    for _ in range(SIMS):
        u = rng.random(draw.max() + 1)[draw]
        alert, refit = fires(cum((u < p).astype(float)), P, V, N)
        seasons["alert"] += bool(alert.any())
        seasons["refit"] += bool(refit.any())

    # Detection: the match total lines we publish nearest an even chance, read after every ten matches.
    found, looks = {}, np.arange(10, 501, 10)
    for base in (0.5, 0.75):
        y = (rng.random((SIMS, looks[-1])) < base + BIAS).cumsum(axis=1)[:, looks - 1].astype(float)
        n = np.tile(looks.astype(float), (SIMS, 1))
        _, refit = fires(y, base * n, base * (1 - base) * n, n)
        seen = np.maximum.accumulate(refit, axis=1).mean(axis=0)
        found[f"{base:g}"] = {int(k): round(float(s), 3) for k, s in zip(looks, seen) if k % 50 == 0}

    out = {"sims": SIMS, "rows": R, "weeks": W, "predictions": len(e), "matches": int(e["partido"].nunique()),
           "from": e["fecha"].min(), "to": e["fecha"].max(), "bias": BIAS,
           "false_alarm_seasons": {k: v / SIMS for k, v in seasons.items()},
           "detected_by_matches": found}
    (Path(__file__).with_name("drift_rule.json")).write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
