"""The served chain's other pieces for 2026/27 (xG rate, blend weight, goal scale), refitted weekly.

    python scripts/o5/components.py
"""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from common import OUT, load_matches  # noqa: E402

from mundialytics.serving.debutants import relegated_last_season  # noqa: E402
from mundialytics.statistical_core.prediction_engine import DEPLOYED_CLUB_ENGINE_KWARGS as K, PredictionEngine  # noqa: E402

SEASON = "2026-2027"
df = load_matches("big5_2627")
test, rows = df[df.season == SEASON], []
for wk, blk in test.groupby(test.date.dt.to_period("W-SUN"), sort=True):
    train = df[df.date < blk.date.min()]
    eng = PredictionEngine(**K).fit(train, squad_value_asof=blk.date.min())
    known = set(train.home_team) | set(train.away_team)
    for r in blk.itertuples(index=False):
        cur = set(test.loc[test.competition == r.competition, "home_team"])
        sides = [[t] if t in known else [x for x in relegated_last_season(train, r.competition, SEASON, cur) if x in known]
                 for t in (r.home_team, r.away_team)]
        xr = [eng.xg_rate_model_.predict_lambda(h, a, neutral=False) for h in sides[0] for a in sides[1] if h != a]
        rows.append({"match_id": r.match_id, "xr_h": sum(x[0] for x in xr) / len(xr), "xr_a": sum(x[1] for x in xr) / len(xr),
                     "w": eng.xg_rate_weight, "ls": eng.lambda_scale_})
        eng.xg_rate_model_.update_form(r.home_team, r.away_team, r.home_xg, r.away_xg)
pd.DataFrame(rows).to_csv(OUT + "big5_2627_components.csv", index=False)
print("DONE", len(rows))
