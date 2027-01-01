from __future__ import annotations

"""Would event data add 1X2 information the engine's own inputs do not have?

THE QUESTION. The engine has never seen event data. Paid feeds are
enterprise-only, but one free release covers all five big leagues for 2017/18
(scripts/event_data/build_wyscout_features.py), and that season is already in
the foundation -- so event features can be joined to matches the engine already
predicts and scored with this project's own walk-forward discipline. What it
cannot do is serve: there is no free live event feed, so a win here buys a
reason to pay for data, not a deployable feature.

THE TEST. One model class, one feature added at a time, same folds. The
baseline is what the chain already sees as rolling form -- goals, shots, shots
on target, corners AND Understat xG, npxG and open-play xG. xG is in the
baseline on purpose: leaving it out would let an event feature win on
information the engine already has. Features enter as home-minus-away
differentials of each team's last-5 rolling mean, shifted, so every prediction
uses only prior matches.

Two design choices that turned out to decide the answer:
  * ONE feature at a time. All seven at once make it WORSE in 0 of 4 splits --
    seven new coefficients on ~800 training matches overfit -- while in sample
    `pass_into_f3` draws the largest weight of all fourteen. That gap is
    dimensionality, not absence of information, so the arms are scored one by
    one at the baseline's own best regularization.
  * A NOISE CONTROL. A standard normal column is scored like any other feature.
    It costs +0.00002, which is the floor a useless feature pays here; without
    it, a gain of 0.0016 could not be told from the cost of a free parameter.

RESULT (2026-10-19, 1,499 modellable matches of 1,826 after warm-up).
Progression carries real signal and pressing does not:
    pass_into_f3      -0.00164  3/4        touch_f3_share    +0.00039  0/4
    deep_completion   -0.00102  3/4        pass_acc_opp_half +0.00217  2/4
    prog_dist         -0.00062  3/4        def_act_high      +0.00027  2/4
    all seven         +0.00345  1/4        ppda              +0.00002  1/4
    noise control     +0.00002  2/4
The three that help are 30-80x the noise floor; `ppda` is the noise floor to
five decimals. NOT a deployment: one season, four within-season splits against
this project's six-fold bar, and the baseline here is a logistic at log loss
1.00 where the deployed engine is at 0.9846 -- a feature can add information to
a weak model and nothing to a strong one. See scripts/event_data/README.md.

    .venv/Scripts/python.exe scripts/experiment_event_value.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

DATA = ROOT / "data/external/wyscout_2017_18"
FOUND = ROOT / "data/processed/foundation_big5_multi_season.csv"
SEASON = "2017-2018"
EVENT_F = ["pass_into_f3", "deep_completion", "prog_dist", "touch_f3_share",
           "pass_acc_opp_half", "def_act_high", "ppda"]
BASE_F = ["goals", "shots", "sot", "corners", "xg", "npxg", "xg_op"]
WINDOW, WARMUP = 5, 6
QUANTILES = (0.55, 0.65, 0.75, 0.85)


def build() -> pd.DataFrame:
    feat = DATA / "team_match_events.csv"
    if not feat.exists():
        raise SystemExit(
            f"falta {feat}: corre scripts/event_data/build_wyscout_features.py")
    ev = pd.read_csv(feat)
    fd = pd.read_csv(FOUND, low_memory=False)
    fd = fd[fd.season == SEASON].copy()
    fd["date"] = pd.to_datetime(fd["date"], errors="coerce")

    long = []
    for r in fd.itertuples(index=False):
        for s, t in (("home", r.home_team), ("away", r.away_team)):
            row = {"match_id": r.match_id, "date": r.date, "team": t, "side": s}
            for c in BASE_F:
                row[c] = getattr(r, f"{s}_{c}")
            long.append(row)
    lf = pd.DataFrame(long).merge(ev[["match_id", "side"] + EVENT_F],
                                  on=["match_id", "side"], how="left")
    lf = lf.sort_values(["team", "date"]).reset_index(drop=True)
    for c in BASE_F + EVENT_F:   # strictly prior: shift, then roll
        lf[f"r_{c}"] = (lf.groupby("team")[c]
                        .transform(lambda s: s.shift(1)
                                   .rolling(WINDOW, min_periods=3).mean()))
    lf["played"] = lf.groupby("team").cumcount()

    h = lf[lf.side == "home"].set_index("match_id").sort_index()
    a = lf[lf.side == "away"].set_index("match_id").reindex(h.index)
    X = pd.DataFrame(index=h.index)
    for c in BASE_F + EVENT_F:
        X[f"d_{c}"] = h[f"r_{c}"] - a[f"r_{c}"]
    X["min_played"] = np.minimum(h["played"], a["played"])
    X["date"] = h["date"]
    X["y"] = np.where(h["goals"] > a["goals"], 0,
                      np.where(h["goals"] == a["goals"], 1, 2))
    X = X.dropna()
    return X[X.min_played >= WARMUP].sort_values("date")


def folds(X: pd.DataFrame, cols: list[str], C: float) -> np.ndarray:
    out = []
    for q in QUANTILES:
        cut = X.date.quantile(q)
        tr, te = X[X.date <= cut], X[X.date > cut]
        if len(te) < 80:
            continue
        sc = StandardScaler().fit(tr[cols])
        m = LogisticRegression(max_iter=4000, C=C).fit(sc.transform(tr[cols]), tr.y)
        P = m.predict_proba(sc.transform(te[cols]))
        yy = te.y.to_numpy()
        out.append(float(-np.mean(np.log(np.clip(P[np.arange(len(yy)), yy],
                                                 1e-12, 1)))))
    return np.array(out)


def main() -> None:
    X = build()
    base_cols = [f"d_{c}" for c in BASE_F]
    print(f"{len(X)} partidos modelables (de 1826, tras calentamiento de "
          f"{WARMUP} jornadas)\n")

    print("regularizacion del baseline (log loss medio de los splits):")
    best_C, best = None, np.inf
    for C in (0.02, 0.05, 0.1, 0.25, 0.5, 1.0):
        v = float(folds(X, base_cols, C).mean())
        print(f"  C={C:<5} {v:.5f}")
        if v < best:
            best, best_C = v, C
    print(f"  -> C={best_C}, baseline {best:.5f}\n")

    ref = folds(X, base_cols, best_C)
    rng = np.random.default_rng(0)
    X = X.copy()
    X["d_noise"] = rng.normal(size=len(X))

    print("una feature a la vez (negativo = aporta informacion):")
    rows = []
    for f in EVENT_F + ["noise"]:
        d = folds(X, base_cols + [f"d_{f}"], best_C) - ref
        rows.append({"feature": f, "d_ll": d.mean(),
                     "mejor": int((d < 0).sum()), "de": len(d)})
        tag = "   <- control" if f == "noise" else ""
        print(f"  {f:20s} {d.mean():+.5f}   mejor en {int((d < 0).sum())}/{len(d)}{tag}")

    d7 = folds(X, base_cols + [f"d_{f}" for f in EVENT_F], best_C) - ref
    rows.append({"feature": "todas", "d_ll": d7.mean(),
                 "mejor": int((d7 < 0).sum()), "de": len(d7)})
    print(f"  {'todas juntas':20s} {d7.mean():+.5f}   mejor en {int((d7 < 0).sum())}/{len(d7)}")

    out = ROOT / "scripts/event_data/event_value.csv"
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\n{out}")
    print("\nRecuerda: 4 splits de UNA temporada contra la barra de 6 folds de "
          "este repo, y sin fuente en vivo no hay despliegue posible.")


if __name__ == "__main__":
    main()
