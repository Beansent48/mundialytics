"""Premier League cards and fouls in the deployed class, with and without the referee.

Knowing the referee switches an EPL fixture to a model of its own inside
TeamPropsModel. That switch was validated on stand-alone models
(scripts/experiment_referee_epl.py), never in the class that is served. Criterion
fixed beforehand in docs/tfg/registro/2027-01-01-arbitro-premier.md.

    python scripts/referee/experiment.py run 2023 --root .     # one season
    python scripts/referee/experiment.py summary
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[2] / "src"))
from mundialytics.props import team_props as tp  # noqa: E402

OUT = HERE.parent / "experiment.json"
PAST, LIVE = [2021, 2022, 2023, 2024, 2025], 2026
COLS = {"yellows": ("home_yellow_cards", "away_yellow_cards"), "fouls": ("home_fouls", "away_fouls")}


def loss(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def run(year: int, root: Path, parts: Path) -> None:
    """Refit at each cut on earlier matches only; price the matches up to the next cut."""
    tp.MARKETS = {k: v for k, v in tp.MARKETS.items() if k in COLS}   # the rest play no part
    f = pd.read_csv(root / "data/processed/foundation_big5_multi_season.csv", low_memory=False)
    f["date"] = pd.to_datetime(f["date"])
    refs = tp.load_referee_rates(root)
    refs["date"] = pd.to_datetime(refs["date"])
    goals = pd.concat([pd.read_csv(p)[["match_id", "lh", "la"]] for p in
                       sorted((root / "data/processed/enriched/understat_xg").glob("walkforward_preds*.csv"))
                       if p.name in ("walkforward_preds.csv", "walkforward_preds_hist.csv")]).drop_duplicates("match_id")
    cuts = [pd.Timestamp(x) for x in (f"{year}-08-01", f"{year}-10-15", f"{year}-12-15", f"{year + 1}-02-15", f"{year + 1}-07-01")]
    epl = f[f["competition"] == "Premier League"].merge(goals, on="match_id", how="left")
    epl = epl.merge(refs[["date", "home_team", "away_team", "ref"]], on=["date", "home_team", "away_team"], how="left")
    rows = []
    for a, b in zip(cuts, cuts[1:]):
        te = epl[(epl["date"] >= a) & (epl["date"] < b) & epl["ref"].notna()]
        if te.empty:
            continue
        m = tp.TeamPropsModel().fit(f[f["date"] < a], referee_data=refs[refs["date"] < a], root=root)
        for r in te.itertuples(index=False):
            lam = dict(lam_home=None, lam_away=None) if pd.isna(r.lh) else dict(lam_home=r.lh, lam_away=r.la)
            off = m.predict_fixture(r.home_team, r.away_team, **lam)
            on = m.predict_fixture(r.home_team, r.away_team, referee=r.ref, **lam)
            for mk, (h, w) in COLS.items():
                total = getattr(r, h) + getattr(r, w)
                if mk not in off or pd.isna(total) or not on[mk]["referee_used"]:
                    continue
                for ln, p in off[mk]["over"].items():
                    rows.append([year, r.match_id, mk, ln, float(total > ln), p, on[mk]["over"][ln]])
    parts.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows, columns=["year", "match", "market", "line", "y", "without", "with"]).to_csv(parts / f"{year}.csv", index=False)
    print(year, len(rows), flush=True)


def summary(parts: Path) -> None:
    d = pd.concat([pd.read_csv(parts / f"{y}.csv") for y in [*PAST, LIVE]])
    d["d"] = loss(d["y"], d["with"]) - loss(d["y"], d["without"])
    out = {}
    for mk, g in d.groupby("market"):
        per = g.groupby(["year", "match"])["d"].mean().reset_index()
        past = per[per["year"] != LIVE]["d"].to_numpy()
        boot = np.random.default_rng(0).choice(past, (4000, len(past))).mean(axis=1)
        years = per.groupby("year")["d"].agg(["size", "mean"])
        lo, hi = np.percentile(boot, [2.5, 97.5])
        cond = {"1_improves": bool(hi < 0), "2_stable": bool(sum(years.loc[y, "mean"] < 0 for y in PAST) >= 4),
                "3_live_not_worse": bool(years.loc[LIVE, "mean"] <= 0.002)}
        out[mk] = {"seasons": {int(y): {"n": int(r["size"]), "delta": round(float(r["mean"]), 5)} for y, r in years.iterrows()},
                   "pooled": [round(float(x), 5) for x in (past.mean(), lo, hi)], "conditions": cond, "passes": all(cond.values())}
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["run", "summary"])
    ap.add_argument("year", type=int, nargs="?")
    ap.add_argument("--root", type=Path, default=HERE.parents[2], help="checkout that holds data/")
    a = ap.parse_args()
    folder = a.root / "data/processed/cache/referee_experiment"
    run(a.year, a.root, folder) if a.step == "run" else summary(folder)
