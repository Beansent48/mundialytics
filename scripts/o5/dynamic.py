"""O5-B: strength as filtered states, updated after every match day.

Same matches as the static fit, so the only difference is how strength is estimated.
    python scripts/o5/dynamic.py --tune      # picks k and the season shrink on 2017/18-2019/20
    python scripts/o5/dynamic.py K SHRINK [big5|big5_2627|second]    # writes lambdas for the six seasons
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from common import OUT, SEASONS, load_matches  # noqa: E402
from filtered_strength import DynamicStrength, score  # noqa: E402

from mundialytics.serving.debutants import relegated_last_season  # noqa: E402

TUNE = ["2017-2018", "2018-2019", "2019-2020"]
GRID = [(k, s) for k in (0.010, 0.020, 0.030, 0.045) for s in (0.0, 0.25)]


def debutants(df):
    """{(season, competition): {new team: [relegated sides it stands in for]}}"""
    out, seen = {}, set()
    for season, g in df.groupby("season", sort=True):
        past = df[df.season < season]
        for comp, h in g.groupby("competition"):
            cur = set(h.home_team) | set(h.away_team)
            new = cur - seen
            if len(past) and new:
                out[(season, comp)] = {t: relegated_last_season(past, comp, season, cur) for t in new}
        seen |= set(g.home_team) | set(g.away_team)
    return out


def run(df, seasons, k, shrink, new):
    m, out, done = DynamicStrength(k=k, season_shrink=shrink), [], set()
    for _, day in df.groupby("date", sort=True):
        for r in day.itertuples(index=False):
            key = (r.season, r.competition)
            if key not in done:
                done.add(key)
                for t, stand in new.get(key, {}).items():
                    st = [x for x in stand if x in m.att]
                    if st:
                        m.att[t] = float(np.mean([m.att[x] for x in st]))
                        m.dfn[t] = float(np.mean([m.dfn[x] for x in st]))
            if r.season in seasons:
                lh, la = m.lambdas(r.competition, r.home_team, r.away_team)
                out.append({"season": r.season, "match_id": r.match_id, "lh": lh, "la": la,
                            "home_goals": int(r.home_goals), "away_goals": int(r.away_goals)})
        for r in day.itertuples(index=False):  # a day is predicted whole before it is learned
            m.update(r)
    return pd.DataFrame(out)


if __name__ == "__main__":
    dataset = sys.argv[3] if len(sys.argv) > 3 else "big5"
    df = load_matches(dataset)
    new = debutants(df)
    if sys.argv[1] == "--tune":
        res = []
        for k, s in GRID:
            p = run(df, TUNE, k, s, new)
            ll = float(np.mean([score(g)["ll"] for _, g in p.groupby("season")]))
            res.append((ll, k, s))
            print(f"k={k:.3f} shrink={s:.2f} ll={ll:.5f}", flush=True)
        print("FROZEN", min(res))
    else:
        os.makedirs(OUT, exist_ok=True)
        p = run(df, SEASONS + ["2026-2027"], float(sys.argv[1]), float(sys.argv[2]), new)
        p[["match_id", "lh", "la"]].rename(columns={"lh": "lh_dyn", "la": "la_dyn"}).to_csv(OUT + ("" if dataset == "big5" else dataset + "_") + "dynamic.csv", index=False)
        print("DONE", len(p))
