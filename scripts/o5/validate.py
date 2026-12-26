"""O5-B on matches it has never seen, with the criterion of 2026-12-26-o5-validacion-b.md.

    python scripts/o5/validate.py second                              # strength layer alone
    python scripts/o5/validate.py big5_2627 2026-08-01 2026-12-27     # full chain, already played
    python scripts/o5/validate.py big5_2627 2026-12-28 2027-06-30     # the registered confirmation
"""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from common import OUT, SEASONS, interval, load_matches, over_ll, rps, trio  # noqa: E402

from mundialytics.features.squad_value import MAX_AGE_DAYS  # noqa: E402
from mundialytics.statistical_core.prediction_engine import DEPLOYED_CLUB_ENGINE_KWARGS as K  # noqa: E402

# as long as the engine itself accepts a squad value; 10 days reproduces the first run of V2
MAX_AGE = 10 if "--age10" in sys.argv else MAX_AGE_DAYS
dataset = sys.argv[1]
df = load_matches(dataset)
if dataset == "second":
    d, label = df[df.season.isin(SEASONS)], "second"
else:
    lo, hi = pd.Timestamp(sys.argv[2]), pd.Timestamp(sys.argv[3])
    if lo >= pd.Timestamp("2026-12-28") and pd.Timestamp.now() < hi:
        raise SystemExit("the confirmation is scored once, when the season is over")
    d = df[(df.season == "2026-2027") & df.date.between(lo, hi)]
    label = f"big5_{lo:%Y%m%d}_{hi:%Y%m%d}" + ("_age10" if MAX_AGE == 10 else "")
d = d.reset_index(drop=True)
assert d.match_id.is_unique


def lambdas(arm):
    files = [OUT + f"{dataset}_dynamic.csv"] if arm == "dyn" else sorted(glob.glob(OUT + f"{dataset}_ad_{arm}_*.csv"))
    x = pd.concat(map(pd.read_csv, files)).set_index("match_id").loc[d.match_id]
    return x[f"lh_{arm}"].values, x[f"la_{arm}"].values


if dataset == "second":
    def chain(h, a):
        return trio(np.clip(h, 0.05, 6.0), np.clip(a, 0.05, 6.0))
else:
    c = pd.read_csv(OUT + "big5_2627_components.csv").set_index("match_id").loc[d.match_id]
    v = pd.read_csv("data/processed/squad_values.csv", parse_dates=["snap"]).rename(columns={"snap": "date"}).sort_values("date")
    val = [d.match_id.map(pd.merge_asof(d[["match_id", "date", s]].rename(columns={s: "team"}).sort_values("date"), v, on="date",
                                        by="team", allow_exact_matches=False, tolerance=pd.Timedelta(days=MAX_AGE))
                          .set_index("match_id").v18).values for s in ("home_team", "away_team")]
    dv = np.log(val[0] / val[1])
    print(f"squad value on both sides: {np.isfinite(dv).mean():.1%}")
    SV = K["squad_value_shift"]

    def chain(h, a):
        lh = np.clip((c.w * c.xr_h + (1 - c.w) * h) * c.ls, 0.05, 6.0).values
        la = np.clip((c.w * c.xr_a + (1 - c.w) * a) * c.ls, 0.05, 6.0).values
        s = np.where(np.isfinite(dv), SV["beta"] * np.nan_to_num(dv) + SV["kappa"] * np.log(lh / la), 0.0)
        return trio(lh * np.exp(s / 2), la * np.exp(-s / 2))

res = {}
for arm in ("base", "hl730", "dyn"):
    p, o = chain(*lambdas(arm))
    res[arm] = (rps(p, d.home_goals.values, d.away_goals.values), over_ll(o, d.home_goals.values, d.away_goals.values))
group = d.season if dataset == "second" else d.competition
out = {"dataset": label, "n": len(d), "rps": {a: r[0].mean() for a, r in res.items()}, "pairs": {}}
print(f"{label}: n={len(d)}  " + "  ".join(f"{a} {r[0].mean():.5f}" for a, r in res.items()))
for a, b in (("dyn", "base"), ("hl730", "base"), ("dyn", "hl730")):
    x = res[a][0] - res[b][0]
    lo95, hi95 = interval(x, d.date)
    by = {k: g.mean() for k, g in pd.Series(x).groupby(group.values)}
    ou = (res[a][1] - res[b][1]).mean()
    out["pairs"][f"{a}-{b}"] = {"d_rps": x.mean(), "ci95": [lo95, hi95], "by_group": by, "d_ou25_ll": ou, "sd": x.std()}
    print(f"  {a} - {b}: {x.mean():+.5f}  95% [{lo95:+.5f}, {hi95:+.5f}]  better {sum(v < 0 for v in by.values())}/{len(by)}  O/U dLL {ou:+.5f}")
    print("     " + "  ".join(f"{k} {v:+.5f}" for k, v in by.items()))
if dataset == "second":
    by = {k: g.mean() for k, g in pd.Series(res["dyn"][0] - res["base"][0]).groupby(d.competition.values)}
    out["pairs"]["dyn-base"]["by_league"] = by
    print("  by league: " + "  ".join(f"{k} {v:+.5f}" for k, v in by.items()))
json.dump(out, open(f"scripts/o5/validation_{label}.json", "w"), indent=1, default=float)
