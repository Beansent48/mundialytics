"""O5: score an arm against the deployed chain with the registered criterion.

    python scripts/o5/score.py reds|dynamic|hl730
"""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

arm = sys.argv[1]
sys.argv = ["x"]
exec(open("scripts/squad_value/fit_shift.py").read().split("r0 = rps_of")[0])  # d, trio, LH, LA, dv, has, S, Y, over, w, ls
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import OUT  # noqa: E402

SV = K["squad_value_shift"]


def fits(name):
    x = pd.concat(map(pd.read_csv, sorted(glob.glob(OUT + f"ad_{name}_*.csv")))).set_index("match_id")
    assert len(x) == len(d) and x.index.is_unique, (name, len(x), len(d))
    return x.loc[d.match_id]


base = fits("base")
gap = np.abs(np.log(base.lh_base.values / d.lh_ad.values))
print(f"baseline refit vs stored components: median |log ratio| {np.median(gap):.6f}, max {gap.max():.4f}")
new = pd.read_csv(OUT + "dynamic.csv").set_index("match_id").loc[d.match_id] if arm == "dynamic" else fits(arm)
tag = "dyn" if arm == "dynamic" else arm
new_h, new_a = new[f"lh_{tag}"].values, new[f"la_{tag}"].values
moved = np.abs(np.log(new_h / base.lh_base.values))
assert moved.max() > 1e-6, "this arm is the baseline: its change never reached the fit"
print(f"arm vs baseline, attack/defence layer: median |log ratio| {np.median(moved):.4f}")


def chain(ad_h, ad_a):
    lh = np.clip((w * d.xr_h.values + (1 - w) * ad_h) * ls, 0.05, 6.0)
    la = np.clip((w * d.xr_a.values + (1 - w) * ad_a) * ls, 0.05, 6.0)
    s = np.where(has, SV["beta"] * dv + SV["kappa"] * np.log(lh / la), 0.0)
    return trio(lh * np.exp(s / 2), la * np.exp(-s / 2))


ALL = np.ones(len(d), bool)
(P0, O0), (P1, O1) = chain(base.lh_base.values, base.la_base.values), chain(new_h, new_a)
rps0, rps1 = rps_of(P0, ALL), rps_of(P1, ALL)
delta = rps1 - rps0
ll = lambda p: -(over * np.log(p) + (1 - over) * np.log(1 - p))  # noqa: E731
ou = ll(O1) - ll(O0)
per = pd.DataFrame({"season": S, "n": 1, "rps_base": rps0, "rps_arm": rps1, "d_rps": delta, "d_ou": ou}).groupby("season").agg(
    {"n": "sum", "rps_base": "mean", "rps_arm": "mean", "d_rps": "mean", "d_ou": "mean"})
# matches of one week share their fits and rounds, so weeks are resampled, not matches
g = pd.DataFrame({"w": d.date.dt.to_period("W-SUN").astype(str), "x": delta}).groupby("w").x.agg(["sum", "size"]).values
rng = np.random.default_rng(20261226)
idx = rng.integers(0, len(g), (10_000, len(g)))
boot = g[idx, 0].sum(1) / g[idx, 1].sum(1)
lo, hi = np.percentile(boot, [2.5, 97.5])
better = int((per.d_rps < 0).sum())
checks = {"mean <= -0.0005": delta.mean() <= -0.0005, "5 of 6 seasons": better >= 5,
          "95% interval below 0": hi < 0, "O/U 2.5 not worse than +0.0005": ou.mean() <= 0.0005}
print(per.round(5).to_string())
print(f"\n{arm}: RPS {rps0.mean():.5f} -> {rps1.mean():.5f}  d {delta.mean():+.5f}  95% [{lo:+.5f}, {hi:+.5f}]  "
      f"better {better}/6  O/U dLL {ou.mean():+.5f}  sd {delta.std():.4f}  n={len(d)}")
for c, v in checks.items():
    print(f"  {'PASS' if v else 'FAIL'}  {c}")
json.dump({"arm": arm, "n": len(d), "rps_base": rps0.mean(), "rps_arm": rps1.mean(), "d_rps": delta.mean(),
           "ci95": [lo, hi], "seasons_better": better, "d_ou25_ll": ou.mean(),
           "checks": {k: bool(v) for k, v in checks.items()}, "per_season": per.reset_index().to_dict("records")},
          open(f"scripts/o5/result_{arm}.json", "w"), indent=1)
