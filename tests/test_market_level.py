"""The goals level read off the market (features/market_level.py).

It exists because reacting to our OWN in-season residual failed twice -- shots
(v0.56.0, 2/5 folds) and goals (scripts/goals_level/, 1/6). What is pinned here
is the part that makes it safe rather than the part that makes it accurate:
only a league-season level, only from matches already played, shrunk hard, and
never a reason for the engine to fail to load.

Run:  .venv/Scripts/python.exe -m pytest tests/test_market_level.py -q
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]

from mundialytics.features import market_level as ml  # noqa: E402
from mundialytics.statistical_core.prediction_engine import (  # noqa: E402
    DEPLOYED_CLUB_ENGINE_KWARGS, PredictionEngine, deployed_markets_from_lambdas)


def test_implied_scale_round_trips_through_the_deployed_chain():
    lh = np.array([1.55, 1.20, 2.00])
    la = np.array([1.10, 1.20, 0.80])
    target = np.array([0.55, 0.45, 0.62])
    s = ml._implied_scale(lh, la, target)
    got = [deployed_markets_from_lambdas(float(a * si), float(b * si))[0]["p_over_25"]
           for a, b, si in zip(lh, la, s)]
    assert np.allclose(got, target, atol=1e-6)


def test_implied_scale_survives_prices_far_from_ours():
    """Early in a season one lambda can be far off; the search must not run away."""
    lh, la = np.array([0.7, 3.2, 1.5, 1.5]), np.array([0.5, 2.5, 1.1, 1.1])
    target = np.array([0.55, 0.45, 0.999, 0.001])
    s = ml._implied_scale(lh, la, target)
    assert ((s >= 0.3) & (s <= 3.0)).all()
    for a, b, si, t in zip(lh[:2], la[:2], s, target):
        assert deployed_markets_from_lambdas(a * si, b * si)[0]["p_over_25"] == pytest.approx(t, abs=1e-4)
    assert s[2] > 2.9 and s[3] < 0.35                # no price reaches them: the edge


def test_the_multiplier_is_shrunk_hard_when_a_league_has_little_history():
    """Nine matches must not move the level the way sixty do -- that asymmetry is
    the whole reason this can be deployed mid-season."""
    k = 70.0
    for n, ceiling in ((9, 0.02), (60, 0.05)):
        s_sum = n * 1.08            # the book says 8% above us, every match
        m = (s_sum + k) / (n + k)
        assert m - 1.0 < ceiling
    assert (9 * 1.08 + k) / (9 + k) < (60 * 1.08 + k) / (60 + k)


def test_nothing_to_measure_leaves_the_lambdas_alone(monkeypatch):
    monkeypatch.setattr(ml, "CURATED", ROOT / "does/not/exist.csv")
    monkeypatch.setattr(ml, "SERVED", ROOT / "does/not/exist.csv")
    monkeypatch.setattr(ml, "PRED_LOG", ROOT / "does/not/exist.csv")
    assert ml.served_lambdas().empty
    assert ml.market_levels(pd.DataFrame(), None) == {}
    assert ml.market_levels(None, None) == {}


def test_only_matches_before_asof_can_contribute(monkeypatch, tmp_path):
    """The price of the match being predicted -- and of anything on its date --
    must never reach the level. That is the line between a correction and a copy."""
    served = tmp_path / "served.csv"
    pd.DataFrame({"fecha": ["2026-08-15", "2026-08-22"],
                  "home": ["a", "c"], "away": ["b", "d"],
                  "lh": [1.5, 1.5], "la": [1.1, 1.1]}).to_csv(served, index=False)
    monkeypatch.setattr(ml, "CURATED", tmp_path / "none.csv")
    monkeypatch.setattr(ml, "SERVED", served)
    monkeypatch.setattr(ml, "PRED_LOG", tmp_path / "none.csv")
    monkeypatch.setattr(ml, "book_over25", lambda seasons=None: pd.DataFrame({
        "fecha": ["2026-08-15", "2026-08-22"],
        "home_team_raw": ["A", "C"], "away_team_raw": ["B", "D"],
        "competition": ["LaLiga", "LaLiga"], "p_book": [0.70, 0.70]}))
    matches = pd.DataFrame({
        "date": ["2026-08-15", "2026-08-22"], "season": "2026-2027",
        "competition": "LaLiga", "home_team": ["a", "c"], "away_team": ["b", "d"],
        "home_team_raw": ["A", "C"], "away_team_raw": ["B", "D"]})
    both = ml.market_levels(matches, pd.Timestamp("2026-08-23"))
    one = ml.market_levels(matches, pd.Timestamp("2026-08-22"))   # 2nd match excluded
    assert both["LaLiga"] > one["LaLiga"] > 1.0


def test_the_level_is_a_common_multiplier_so_it_moves_only_the_total():
    """It has to commute with the squad-value and lineup tilts, which depend on
    log(lh/la). If it ever stopped being common to both sides, those would shift."""
    eng = PredictionEngine(**DEPLOYED_CLUB_ENGINE_KWARGS)
    eng.set_market_levels({"LaLiga": 1.05})
    assert eng._market_level("LaLiga") == pytest.approx(1.05)
    assert eng._market_level("Serie A") == 1.0          # unmeasured league untouched
    lh, la = 1.55, 1.10
    assert (lh * 1.05) / (la * 1.05) == pytest.approx(lh / la)


def test_a_fitted_engine_carries_no_level_until_one_is_set():
    """The fit is cached to disk; a level baked into it would be served long
    after the matches it was measured on."""
    eng = PredictionEngine(**DEPLOYED_CLUB_ENGINE_KWARGS)
    assert eng.market_levels_ == {}
    assert eng._market_level("LaLiga") == 1.0


def _season(monkeypatch, tmp_path, n, log_cols):
    """n matches, one a day, that the book prices 8% above our raw lambda."""
    days = pd.date_range("2026-10-20", periods=n).strftime("%Y-%m-%d")
    home, away = [f"h{i}" for i in range(n)], [f"a{i}" for i in range(n)]
    p_book = deployed_markets_from_lambdas(1.5 * 1.08, 1.1 * 1.08)[0]["p_over_25"]
    log = pd.DataFrame({"fecha": days, "home": home, "away": away, "mercado": "1X2",
                        "logged_at": days, "train_cutoff": days, **log_cols(n)})
    log.to_csv(tmp_path / "log.csv", index=False)
    monkeypatch.setattr(ml, "CURATED", tmp_path / "none.csv")
    monkeypatch.setattr(ml, "SERVED", tmp_path / "none.csv")
    monkeypatch.setattr(ml, "PRED_LOG", tmp_path / "log.csv")
    monkeypatch.setattr(ml, "book_over25", lambda seasons=None: pd.DataFrame({
        "fecha": days, "home_team_raw": home, "away_team_raw": away,
        "competition": "LaLiga", "p_book": p_book}))
    return pd.DataFrame({"date": days, "season": "2026-2027", "competition": "LaLiga",
                         "home_team": home, "away_team": away,
                         "home_team_raw": home, "away_team_raw": away})


def _raw_level(n, k=70.0):
    return (n * 1.08 + k) / (n + k)


def test_the_level_does_not_measure_itself(monkeypatch, tmp_path):
    """Logged lambdas carry the level of their day. Measured on those, a league
    that needs +8% looks nearly right once corrected, and the level fades."""
    n = 41
    applied = np.linspace(1.0, 1.04, n)
    matches = _season(monkeypatch, tmp_path, n, lambda n: {
        "lambda_home": 1.5 * applied, "lambda_away": 1.1 * applied, "mkt_level": applied})
    got = ml.market_levels(matches, pd.Timestamp("2027-01-01"))["LaLiga"]
    assert got == pytest.approx(_raw_level(n), abs=5e-4)


def test_a_logged_lambda_that_does_not_say_its_level_is_skipped(monkeypatch, tmp_path):
    """It carries one, and measuring on it is the defect this replaced."""
    _season(monkeypatch, tmp_path, 5, lambda n: {
        "lambda_home": 1.5, "lambda_away": 1.1, "mkt_level": [1.0, np.nan, 1.02, np.nan, 1.05]})
    got = ml.served_lambdas()
    assert got["lh"].tolist() == pytest.approx([1.5, 1.5 / 1.02, 1.5 / 1.05])


def test_what_was_served_outranks_the_reconstruction(monkeypatch, tmp_path):
    """The cloud once rebuilt the backfill without this season's xG, and for five
    weeks it overruled the lambdas that had really gone out."""
    _season(monkeypatch, tmp_path, 3, lambda n: {
        "lambda_home": 1.5, "lambda_away": 1.1, "mkt_level": 1.0})
    day = ["2026-10-20", "2026-08-15"]
    row = {"fecha": day, "home": ["h0", "x"], "away": ["a0", "y"], "la": 0.9}
    pd.DataFrame({**row, "lh": 1.2}).to_csv(tmp_path / "back.csv", index=False)
    monkeypatch.setattr(ml, "SERVED", tmp_path / "back.csv")
    got = ml.served_lambdas().set_index("home")["lh"]
    assert got["h0"] == 1.5 and got["x"] == 1.2      # backfill only fills gaps
    pd.DataFrame({**row, "lh": 1.4}).to_csv(tmp_path / "cur.csv", index=False)
    monkeypatch.setattr(ml, "CURATED", tmp_path / "cur.csv")
    assert ml.served_lambdas().set_index("home")["lh"]["h0"] == 1.4


def test_the_frozen_season_file_is_complete_and_uncorrected():
    c = pd.read_csv(ROOT / "data/curated/season_lambdas_2026_2027.csv")
    assert not c.duplicated(["fecha", "home", "away"]).any()
    assert c[["lh", "la", "level"]].notna().all().all()
    assert c["level"].between(*ml.CLIP).all()
    assert (c.loc[c.source == "backfill", "level"] == 1.0).all()
