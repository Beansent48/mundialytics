"""Why the referee hurts, and a referee measured against his own season.

Four prices for every Premier League match, from the same walk-forward fits:

    none      the served model without a referee (what is published)
    served    the served model with him: an EPL-only model fed his career mean
    switch    that same EPL-only model fed the average referee: the cost of switching
    relative  the model without him, its total times (1 + dev), where dev is how far
              his matches sit from the mean of their own season, shrunk n / (n + 20)

`relative` has no fitted parameter. Criterion fixed beforehand in
docs/tfg/registro/2027-01-01-arbitro-premier.md.

    python scripts/referee/relative.py run 2023 --root .
    python scripts/referee/relative.py summary
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from experiment import COLS, loss, tp

HERE = Path(__file__).resolve()
SEASONS = list(range(2016, 2026))
LIVE, SHRINK = 2026, 20.0
ARMS = ["none", "served", "switch", "relative"]


def deviations(past: pd.DataFrame, total: str) -> dict[str, float]:
    """{referee: shrunk mean of total / season mean - 1} over the matches given."""
    rel = past[total] / past.groupby("season")[total].transform("mean") - 1
    g = rel.groupby(past["ref"])
    return (g.sum() / (g.size() + SHRINK)).to_dict()


def run(year: int, root: Path, parts: Path) -> None:
    tp.MARKETS = {k: v for k, v in tp.MARKETS.items() if k in COLS}
    f = pd.read_csv(root / "data/processed/foundation_big5_multi_season.csv", low_memory=False)
    f["date"] = pd.to_datetime(f["date"])
    refs = tp.load_referee_rates(root)
    refs["date"] = pd.to_datetime(refs["date"])
    xg = root / "data/processed/enriched/understat_xg"
    goals = pd.concat([pd.read_csv(xg / n)[["match_id", "lh", "la"]] for n in
                       ("walkforward_preds.csv", "walkforward_preds_hist.csv") if (xg / n).exists()]).drop_duplicates("match_id")
    epl = f[f["competition"] == "Premier League"].merge(goals, on="match_id", how="left")
    epl = epl.merge(refs[["date", "home_team", "away_team", "ref"]], on=["date", "home_team", "away_team"])
    for mk, (h, a) in COLS.items():
        epl[mk] = epl[h] + epl[a]
    epl = epl.dropna(subset=list(COLS))
    cuts = [pd.Timestamp(x) for x in (f"{year}-08-01", f"{year}-10-15", f"{year}-12-15", f"{year + 1}-02-15", f"{year + 1}-08-01")]
    rows = []
    for a, b in zip(cuts, cuts[1:]):
        te, before = epl[(epl["date"] >= a) & (epl["date"] < b)], epl[epl["date"] < a]
        if te.empty:
            continue
        m = tp.TeamPropsModel().fit(f[f["date"] < a], referee_data=refs[refs["date"] < a], root=root)
        dev = {mk: deviations(before, mk) for mk in COLS}
        recent = [v for k, v in m._ref_rates.items() if k in set(before[before["date"] >= a - pd.Timedelta(days=365)]["ref"])]
        m._ref_rates["(average)"] = tuple(np.mean(recent, axis=0)) if recent else None
        for r in te.itertuples(index=False):
            lam = {} if pd.isna(r.lh) else dict(lam_home=r.lh, lam_away=r.la)
            fx = {"none": m.predict_fixture(r.home_team, r.away_team, **lam),
                  "served": m.predict_fixture(r.home_team, r.away_team, referee=r.ref, **lam),
                  "switch": m.predict_fixture(r.home_team, r.away_team, referee="(average)", **lam)}
            for mk in COLS:
                if mk not in fx["none"]:
                    continue
                known = fx["served"][mk]["referee_used"]
                e = fx["none"][mk]
                for ln in e["over"]:
                    price = lambda k: m._apply_platt(mk, ln, float(tp._prob_over(e["lambda_total"] * k, ln, e["dispersion"])))  # noqa: E731, B023
                    rows.append([year, r.match_id, mk, ln, float(getattr(r, mk) > ln), price(1.0),
                                 fx["served"][mk]["over"][ln] if known else np.nan,
                                 fx["switch"][mk]["over"][ln] if known else np.nan,
                                 price(1 + dev[mk].get(r.ref, 0.0))])
    parts.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows, columns=["year", "match", "market", "line", "y", *ARMS]).to_csv(parts / f"rel{year}.csv", index=False)
    print(year, len(rows), flush=True)


def interval(x: np.ndarray) -> list[float]:
    boot = np.random.default_rng(0).choice(x, (4000, len(x))).mean(axis=1)
    return [round(float(v), 5) for v in (x.mean(), *np.percentile(boot, [2.5, 97.5]))]


def summary(parts: Path) -> None:
    d = pd.concat([pd.read_csv(parts / f"rel{y}.csv") for y in [*SEASONS, LIVE]])
    out = {}
    for mk, g in d.groupby("market"):
        g = g.copy()
        for arm in ARMS[1:]:
            g[f"d_{arm}"] = loss(g["y"], g[arm]) - loss(g["y"], g["none"])
        per = g.groupby(["year", "match"])[[f"d_{x}" for x in ARMS[1:]]].mean().reset_index()
        past, years = per[per["year"] != LIVE], per.groupby("year").mean(numeric_only=True)
        line = {"yellows": 3.5, "fouls": 21.5}[mk]
        both = g[(g["line"] == line) & g["served"].notna()]
        rel = interval(past["d_relative"].to_numpy())
        cond = {"1_improves": rel[2] < 0, "2_stable": bool(sum(years.loc[y, "d_relative"] < 0 for y in SEASONS) >= 7),
                "3_live_not_worse": bool(years.loc[LIVE, "d_relative"] <= 0.002)}
        out[mk] = {"relative": rel, "relative_by_season": {int(y): round(float(v), 5) for y, v in years["d_relative"].items()},
                   "matches": len(past), "conditions": cond, "passes": all(cond.values()),
                   "causes": {arm: interval(past.dropna()[f"d_{arm}"].to_numpy()) for arm in ARMS[1:]},
                   "causes_matches": len(past.dropna()),
                   f"over_{line}": {"seen": round(float(both["y"].mean()), 3), **{arm: round(float(both[arm].mean()), 3) for arm in ARMS}}}
    (HERE.parent / "relative.json").write_text(json.dumps(out, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["run", "summary"])
    ap.add_argument("year", type=int, nargs="?")
    ap.add_argument("--root", type=Path, default=HERE.parents[2], help="checkout that holds data/")
    args = ap.parse_args()
    folder = args.root / "data/processed/cache/referee_experiment"
    run(args.year, args.root, folder) if args.step == "run" else summary(folder)
