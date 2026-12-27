"""O5-B must never learn from a match before predicting it."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "o5"))
from dynamic import run  # noqa: E402


def _league(seed=0):
    rng, teams, rows = np.random.default_rng(seed), [f"t{i}" for i in range(6)], []
    for day in range(40):
        order = rng.permutation(teams)
        for i in range(0, 6, 2):
            rows.append({"date": pd.Timestamp("2021-01-01") + pd.Timedelta(days=day), "season": "S", "competition": "L",
                         "home_team": order[i], "away_team": order[i + 1], "match_id": f"{day}-{i}",
                         "home_goals": int(rng.poisson(1.5)), "away_goals": int(rng.poisson(1.1))})
    return pd.DataFrame(rows)


def test_results_from_a_day_on_do_not_change_that_days_predictions():
    a = _league()
    cut = a.date.unique()[20]
    b = a.copy()
    b.loc[b.date >= cut, ["home_goals", "away_goals"]] = 9
    pa, pb = (run(x, ["S"], 0.02, 0.0, {}).set_index("match_id") for x in (a, b))
    until = a.loc[a.date <= cut, "match_id"]
    after = a.loc[a.date > cut, "match_id"]
    pd.testing.assert_frame_equal(pa.loc[until, ["lh", "la"]], pb.loc[until, ["lh", "la"]])
    assert not np.allclose(pa.loc[after, "lh"], pb.loc[after, "lh"])  # and they do matter afterwards
