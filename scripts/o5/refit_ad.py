"""O5: weekly walk-forward of the attack/defence fit, one arm at a time.

    python scripts/o5/refit_ad.py SEASON base|reds|hl730|served [big5|big5_2627|second]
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

season, arm = sys.argv[1], sys.argv[2]
dataset = sys.argv[3] if len(sys.argv) > 3 else "big5"
df = load_matches(dataset)
if arm == "served":  # what api/engine.py fits on: everything since 2000, xG or not
    from mundialytics.statistical_core.engine_utils import load_clubs_data
    from mundialytics.statistical_core.schemas import canonical_name
    history = load_clubs_data()
    history["date"] = pd.to_datetime(history["date"], errors="coerce")
    for c in ("home_team", "away_team"):
        history[c] = history[c].map(canonical_name)
    history = history.dropna(subset=["date", "home_goals", "away_goals"]).sort_values("date").reset_index(drop=True)
else:
    history = df
share = pd.Series(eleven_v_eleven(df), index=df.index) if arm == "reds" else None
probe = PredictionEngine(**K)
decay = adm.recency_weights
assert probe.ad_time_decay is None, "the deployed fit now has a half-life: the red weight must multiply it"


def fit(train):
    """base: the deployed fit, every past match alike. reds: weight = share played eleven
    against eleven. served: the same fit on the history production reads. hlN: a half-life of N days, exploratory.

    The model only calls recency_weights when it has a half-life, and the deployed one has
    none, so the red-card arm needs a dummy value to reach the function it replaces.
    """
    half_life = {"base": None, "served": None, "reds": 1.0}[arm] if not arm.startswith("hl") else float(arm[2:])
    if arm == "reds":
        adm.recency_weights = lambda dates, half_life_days: share.loc[dates.index].values
    m = adm.AttackDefenseModel(dixon_coles_rho=probe.ad_rho, time_decay_half_life=half_life).fit(train)
    adm.recency_weights = decay
    return m


test = df[df.season == season]
rows, t0 = [], time.time()
for wk, blk in test.groupby(test.date.dt.to_period("W-SUN"), sort=True):
    train = history[history.date < blk.date.min()]
    models = {arm: fit(train)}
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
pd.DataFrame(rows).to_csv(OUT + ("" if dataset == "big5" else dataset + "_") + f"ad_{arm}_{season}.csv", index=False)
print(f"DONE {arm} {season} n={len(rows)} {time.time() - t0:.0f}s", flush=True)
