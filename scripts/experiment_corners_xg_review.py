"""Does xG belong in the deployed corners model? A review of v0.73.0.

Round 5 deployed xG rollings for corners on 4/5 seasons; round 8 measured the
same idea at 3/5. Two questions:

  1. WHY THEY DISAGREE. The rounds differ in the xG memory (half-life 5 against
     20) and in whether matches without xG are dropped. Both also score each arm
     on its own surviving rows, so the two arms may not share matches.
  2. WHAT IT IS WORTH IN THE DEPLOYED MODEL. Both rounds used a copy. Here
     TeamPropsModel itself is fitted before each season with and without xG:
     attack/defence blend, per-league dispersion and Platt included. Team form is
     as of each match; coefficients are frozen at the start of the season.

Seasons: 2021-22 to 2025-26 chose the feature. 2018-19 to 2020-21 and 2026-27
did not, so they are the independent evidence.

Criterion, written before running part 2 (log loss over the total lines, paired
by match, 95% interval by bootstrap):
  supported      improves, interval below zero, and at least 4/5 choosing seasons
  harmful        interval above zero
  not measurable anything else

    python scripts/experiment_corners_xg_review.py [--root CHECKOUT_WITH_DATA]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.linear_model import PoissonRegressor

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from mundialytics.props import team_props as tp  # noqa: E402

HC, AC, LINES = tp.MARKETS["corners"]
CHOOSING = ["2021-2022", "2022-2023", "2023-2024", "2024-2025", "2025-2026"]
OTHER = ["2018-2019", "2019-2020", "2020-2021", "2026-2027"]


def load(root: Path):
    df = pd.read_csv(root / "data/processed/foundation_big5_multi_season.csv", low_memory=False)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df[df["season"] >= "2014-2015"]
    for c in [HC, AC, "home_goals", "away_goals", "home_xg", "away_xg"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=[HC, AC, "home_goals", "away_goals", "date"]).copy()
    d = root / "data/processed/enriched/understat_xg"
    lam = pd.concat([pd.read_csv(d / f)[["match_id", "lh", "la"]] for f in
                     ("walkforward_preds.csv", "walkforward_preds_hist.csv")])
    return df, lam.drop_duplicates("match_id")


def ll(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def xg_cols():
    f = [f"xg_for_r{w}" for w in tp.WINDOWS] + ["xg_for_ewm"]
    return f + [f"opp_{c}" for c in f]


# ── 1. why the two rounds disagree ───────────────────────────────────────────
def copy_fold(df, lam, hl_xg, drop, season):
    """Mean difference on each arm's own rows, and per match on shared rows."""
    m = df.merge(lam, on="match_id", how="left")
    if drop:
        m = m.dropna(subset=["home_xg", "away_xg"])
    lr = tp.TeamPropsModel._long_rows(m, HC, AC, hl=20, include_xg=True)
    if hl_xg != 5:
        lr = lr.sort_values(["team", "date", "match_id"])
        s = lr.groupby("team")["xg_for"].shift(1)
        lr["xg_for_ewm"] = (s.groupby(lr["team"]).ewm(halflife=hl_xg, min_periods=3).mean()
                            .reset_index(level=0, drop=True))
        o = lr[["match_id", "team", "xg_for_ewm"]].rename(
            columns={"team": "opp", "xg_for_ewm": "opp_xg_for_ewm"})
        lr = lr.drop(columns="opp_xg_for_ewm").merge(o, on=["match_id", "opp"], how="left")
    base = ([f"ev_for_r{w}" for w in tp.WINDOWS] + ["ev_for_ewm"]
            + [f"opp_ev_against_r{w}" for w in tp.WINDOWS] + ["opp_ev_against_ewm"]
            + ["is_home", "delta", "abs_delta", "delta_lam", "abs_delta_lam"])
    te_m = m[m.season == season].set_index("match_id")
    s0 = te_m.date.min()
    past = m[m.date < s0]
    tt = past[HC] + past[AC]
    disp = float(np.clip(tt.var() / tt.mean(), 0.8, 3.0))
    out = []
    for feats in (base, base + xg_cols()):
        tr = lr[lr.date < s0].dropna(subset=feats + ["ev_for"])
        te = lr[lr.match_id.isin(te_m.index)].dropna(subset=feats).copy()
        te["pred"] = np.clip(PoissonRegressor(alpha=0.1, max_iter=1000)
                             .fit(tr[feats], tr["ev_for"]).predict(te[feats]), 0.1, 25)
        pv = te.pivot_table(index="match_id", columns="is_home", values="pred").dropna()
        tot = pv[0] + pv[1]
        act = te_m.loc[tot.index, HC] + te_m.loc[tot.index, AC]
        out.append(pd.Series(np.mean([ll((act > ln).astype(float).to_numpy(),
                   tp._prob_over(tot.to_numpy(), ln, disp)) for ln in LINES], axis=0), tot.index))
    a, b = out
    return b.mean() - a.mean(), float((b - a).dropna().mean()), len(a), len(b)


# ── 2. the deployed model ────────────────────────────────────────────────────
def deployed_fold(df, lam, season, use_xg):
    """Per match: mean log loss over the total lines, and over the side lines."""
    tp.XG_MARKETS = {"corners"} if use_xg else set()
    tp.MARKETS = {"corners": (HC, AC, LINES)}
    s0 = df[df.season == season].date.min()
    model = tp.TeamPropsModel().fit(df[df.date < s0], lambdas=lam)
    m = df.merge(lam, on="match_id", how="left")
    lr = model._long_rows(m, HC, AC, hl=tp.EWM_HL["corners"], include_xg=use_xg)
    te = lr[lr.match_id.isin(df[df.season == season].match_id)].copy()
    # no engine lambda on file: the goals delta, which is what the model serves
    te["delta_lam"] = te["delta_lam"].fillna(te["delta"])
    te["abs_delta_lam"] = te["delta_lam"].abs()
    feats = model._feature_names("corners")
    te = te.dropna(subset=feats)
    te["pred"] = np.clip(model._models["corners"].predict(te[feats]), 0.1, 25)
    pv = te.pivot_table(index="match_id", columns="is_home", values="pred").dropna()
    info = df.set_index("match_id").loc[pv.index]
    w, rows = tp.ADM_W["corners"], []
    for mid, r, lh, la in zip(pv.index, info.itertuples(), pv[1], pv[0]):
        ah, aa, _ = model._adm["corners"].expected_goals(r.home_team, r.away_team, 0, r.competition)
        lh, la = w * ah + (1 - w) * lh, w * aa + (1 - w) * la
        hc, ac = getattr(r, HC), getattr(r, AC)
        disp = model._disp_lg["corners"].get(r.competition, model._disp["corners"])
        tot = [ll(float(hc + ac > ln), model._apply_platt("corners", ln,
               float(tp._prob_over(lh + la, ln, disp)))) for ln in LINES]
        side = []
        for ln in tp.SIDE_LINES.get("corners", []):
            a, b = model._platt.get(("side", "corners", ln), (1.0, 0.0))
            for lam_s, y in ((lh, hc), (la, ac)):
                p = float(tp._prob_over(lam_s, ln, model._disp_side["corners"]))
                side.append(ll(float(y > ln), 1 / (1 + np.exp(-(a * tp._logit(p) + b)))))
        rows.append((mid, np.mean(tot), np.mean(side) if side else np.nan))
    return pd.DataFrame(rows, columns=["match_id", "total", "side"]).set_index("match_id")


def ci(d, n=5000):
    rng, d = np.random.default_rng(0), np.asarray(d, float)
    b = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(n)]
    return np.percentile(b, [2.5, 97.5])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=REPO)
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    df, lam = load(a.root)
    run = Parallel(n_jobs=a.jobs)

    print("1. COPY OF THE MODEL: xG minus no xG, mean log loss")
    grid = [(hl, drop) for hl in (5, 20) for drop in (True, False)]
    res = run(delayed(copy_fold)(df, lam, hl, dr, s) for hl, dr in grid for s in CHOOSING)
    for i, (hl, drop) in enumerate(grid):
        part = res[i * len(CHOOSING):(i + 1) * len(CHOOSING)]
        tag = {(5, True): " <- round 5", (20, False): " <- round 8"}.get((hl, drop), "")
        print(f"\n  xG half-life {hl}, matches without xG {'dropped' if drop else 'kept'}{tag}")
        for name, k in (("own rows   ", 0), ("shared rows", 1)):
            v = [p[k] for p in part]
            print(f"    {name} " + " ".join(f"{x:+.5f}" for x in v)
                  + f"  mean {np.mean(v):+.5f}  {sum(x < 0 for x in v)}/5"
                  + f"  (beyond 0.0001: {sum(x < -1e-4 for x in v)}/5)")
        print("    rows        " + " ".join(f"{p[2]}/{p[3]}" for p in part))

    print("\n2. DEPLOYED MODEL: xG minus no xG, paired by match")
    seasons = CHOOSING + OTHER
    out = run(delayed(deployed_fold)(df, lam, s, x) for s in seasons for x in (False, True))
    diff = {s: (out[2 * i + 1] - out[2 * i]).dropna(how="all") for i, s in enumerate(seasons)}
    for col in ("total", "side"):
        print(f"\n  {col} lines")
        for s in seasons:
            d = diff[s][col]
            lo, hi = ci(d)
            print(f"    {s} n={len(d):5d} {d.mean():+.5f} [{lo:+.5f}, {hi:+.5f}]"
                  + ("" if s in CHOOSING else "  not used to choose"))
        for label, group in (("choosing", CHOOSING), ("independent", OTHER), ("all", seasons)):
            d = pd.concat([diff[s][col] for s in group])
            lo, hi = ci(d)
            print(f"    {label:11s} n={len(d):5d} {d.mean():+.5f} [{lo:+.5f}, {hi:+.5f}]  "
                  f"{sum(diff[s][col].mean() < 0 for s in group)}/{len(group)}")


if __name__ == "__main__":
    main()
