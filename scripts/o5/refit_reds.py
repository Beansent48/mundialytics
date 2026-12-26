"""O5-A: weekly walk-forward of the attack/defence fit, with and without the red-card weight.

    python scripts/o5/refit_reds.py SEASON
"""
import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from common import OUT, eleven_v_eleven, load_matches  # noqa: E402

from mundialytics.serving.debutants import relegated_last_season  # noqa: E402
from mundialytics.statistical_core import attack_defense_model as adm  # noqa: E402
from mundialytics.statistical_core.prediction_engine import DEPLOYED_CLUB_ENGINE_KWARGS as K, PredictionEngine  # noqa: E402

season = sys.argv[1]
df = load_matches()
share = pd.Series(eleven_v_eleven(df), index=df.index)
probe = PredictionEngine(**K)
decay = adm.recency_weights


def fit(train, weighted):
    # the model reads its weights through this name; the frame keeps our index
    adm.recency_weights = ((lambda dates, half_life_days: decay(dates, half_life_days) * share.loc[dates.index].values)
                           if weighted else decay)
    try:
        return adm.AttackDefenseModel(dixon_coles_rho=probe.ad_rho, time_decay_half_life=probe.ad_time_decay).fit(train)
    finally:
        adm.recency_weights = decay


test = df[df.season == season]
rows, t0 = [], time.time()
for wk, blk in test.groupby(test.date.dt.to_period("W-SUN"), sort=True):
    train = df[df.date < blk.date.min()]
    models = {"base": fit(train, False), "reds": fit(train, True)}
    known = set(train.home_team) | set(train.away_team)
    for r in blk.itertuples(index=False):
        cur = set(test.loc[test.competition == r.competition, "home_team"])
        sides = [[t] if t in known else [x for x in relegated_last_season(train, r.competition, season, cur) if x in known]
                 for t in (r.home_team, r.away_team)]
        row = {"match_id": r.match_id}
        for name, m in models.items():
            ls = [m.expected_goals(h, a, neutral=0, competition=r.competition)[:2]
                  for h in sides[0] for a in sides[1] if h != a]
            row[f"lh_{name}"], row[f"la_{name}"] = np.mean(np.array(ls), axis=0)
        rows.append(row)
os.makedirs(OUT, exist_ok=True)
pd.DataFrame(rows).to_csv(OUT + f"reds_{season}.csv", index=False)
print(f"DONE {season} n={len(rows)} {time.time() - t0:.0f}s", flush=True)
