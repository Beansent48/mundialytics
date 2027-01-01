"""How much does a referee's past strictness say about his next match? No model involved.

Exploratory, run after scripts/referee/relative.py. For every Premier League match since
2005/06: his shrunk deviation over EARLIER dates against the match's own deviation from
its season. A slope of 1 means the deviation can be taken at face value, 0 that it is noise.

    python scripts/referee/strictness.py [root]
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[2] / "src"))
from mundialytics.props.team_props import load_referee_rates  # noqa: E402

root = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parents[2]
f = pd.read_csv(root / "data/processed/foundation_big5_multi_season.csv", low_memory=False)
r = load_referee_rates(root)
for d in (f, r):
    d["date"] = pd.to_datetime(d["date"])
e = f[f["competition"] == "Premier League"].merge(r[["date", "home_team", "away_team", "ref"]], on=["date", "home_team", "away_team"])
for name, h, a in (("yellows", "home_yellow_cards", "away_yellow_cards"), ("fouls", "home_fouls", "away_fouls")):
    m = e.dropna(subset=[h, a]).sort_values("date").copy()
    tot = m[h] + m[a]
    m["rel"] = tot / tot.groupby(m["season"]).transform("mean") - 1
    day = m.groupby(["ref", "date"])["rel"].agg(["sum", "size"]).groupby(level=0).cumsum()
    past = day.groupby(level=0).shift(1, fill_value=0)
    dev = (past["sum"] / (past["size"] + 20)).rename("dev")
    m = m.join(dev, on=["ref", "date"])
    m = m[m["season"] >= "2005-2006"]
    for label, g in (("2005/06-2015/16", m[m["season"] < "2016"]), ("2016/17-2026/27", m[m["season"] >= "2016"]), ("all", m)):
        x, y = g["dev"].to_numpy(), g["rel"].to_numpy()
        rng, n = np.random.default_rng(0), len(g)
        boot = [np.polyfit(x[i], y[i], 1)[0] for i in (rng.integers(0, n, n) for _ in range(1000))]
        lo, hi = np.percentile(boot, [2.5, 97.5])
        print(f"{name:8s}{label:17s} n={n:5d} slope={np.polyfit(x, y, 1)[0]:+.2f} [{lo:+.2f}, {hi:+.2f}]  "
              f"corr={np.corrcoef(x, y)[0, 1]:+.3f}  spread of dev={x.std():.3f}  of matches={y.std():.3f}")
