"""O5-B, exploratory: where the gain comes from. Six Big Five seasons already scored.

    python scripts/o5/explain.py     # writes scripts/o5/explain.json and docs/tfg/figuras/o5-*.png
"""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from common import OUT, SEASONS, WORK, interval, load_matches, rps, trio  # noqa: E402
from dynamic import debutants, run  # noqa: E402

from mundialytics.statistical_core.prediction_engine import DEPLOYED_CLUB_ENGINE_KWARGS as K  # noqa: E402

df = load_matches()
w = pd.concat([pd.read_csv(WORK + f"wfr_{s}.csv") for s in SEASONS]).set_index("match_id")
w["date"] = pd.to_datetime(w.date)
v = pd.read_csv("data/processed/squad_values.csv", parse_dates=["snap"]).rename(columns={"snap": "date"}).sort_values("date")
val = []
for s in ("home", "away"):
    q = w.reset_index()[["match_id", "date", s]].rename(columns={s: "team"}).sort_values("date")
    m = pd.merge_asof(q, v, on="date", by="team", allow_exact_matches=False, tolerance=pd.Timedelta(days=10))
    val.append(m.set_index("match_id").v18.loc[w.index].values)
dv, SV = np.log(val[0] / val[1]), K["squad_value_shift"]


def score(x):
    x = x.set_index("match_id").loc[w.index]
    h, a = x.iloc[:, 0].values, x.iloc[:, 1].values
    lh = np.clip((w.w * w.xr_h + (1 - w.w) * h) * w.ls, 0.05, 6.0).values
    la = np.clip((w.w * w.xr_a + (1 - w.w) * a) * w.ls, 0.05, 6.0).values
    s = np.where(np.isfinite(dv), SV["beta"] * np.nan_to_num(dv) + SV["kappa"] * np.log(lh / la), 0.0)
    return rps(trio(lh * np.exp(s / 2), la * np.exp(-s / 2))[0], w.hg.values, w.ag.values)


read = lambda a: pd.concat(map(pd.read_csv, sorted(glob.glob(OUT + f"ad_{a}_*.csv"))))  # noqa: E731
base, hl, dyn = score(read("base")), score(read("hl730")), score(pd.read_csv(OUT + "dynamic.csv"))
gain = dyn - base
out = {"check": {"base": base.mean(), "dynamic": dyn.mean()}}

# how far each club had moved: its goal difference per match over the last season, against all its past
long = pd.concat([df[["match_id", "date", "home_team"]].assign(gd=df.home_goals - df.away_goals).rename(columns={"home_team": "t"}),
                  df[["match_id", "date", "away_team"]].assign(gd=df.away_goals - df.home_goals).rename(columns={"away_team": "t"})]).sort_values("date")
g = long.groupby("t").gd
long["shift"] = (g.transform(lambda s: s.shift().rolling(38, min_periods=20).mean()) - g.transform(lambda s: s.shift().expanding(20).mean())).abs()
long["played"] = g.cumcount()
drift = long.groupby("match_id")["shift"].max().reindex(w.index)
nth = long.merge(df[["match_id", "season"]], on="match_id").sort_values("date")
nth["r"] = nth.groupby(["season", "t"]).cumcount() + 1
rnd = nth.groupby("match_id").r.max().reindex(w.index)


def cut(name, key):
    out[name] = {}
    for k, idx in pd.Series(np.arange(len(w))).groupby(pd.Series(key).astype(object).values, sort=False):
        lo, hi = interval(gain[idx], w.date.values[idx])
        out[name][str(k)] = {"n": len(idx), "d_rps": gain[idx].mean(), "ci95": [lo, hi]}


cut("by_drift", pd.qcut(drift, 4, labels=["1 least changed", "2", "3", "4 most changed"]).astype(object).fillna("too new").values)
cut("by_round", pd.cut(rnd, [0, 10, 20, 30, 40], labels=["1-10", "11-20", "21-30", "31+"]).astype(object).values)
cut("by_league", w["comp"].values)
new = debutants(df)
grid = {}
for k in (0.005, 0.010, 0.015, 0.020, 0.025, 0.030, 0.045):
    p = run(df, SEASONS, k, 0.0, new)
    grid[k] = float((score(p[["match_id", "lh", "la"]]) - base).mean())
out["by_step"] = grid
json.dump(out, open("scripts/o5/explain.json", "w"), indent=1, default=float)
print(json.dumps(out, indent=1, default=float))
