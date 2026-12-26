"""The daily prediction game: the draw, the model's answers and the settlement."""
from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import pandas as pd

from api import picks

DAY = date(2026, 12, 27)


def _match(i, home=None, away=None, answers=None):
    numbers = {m: {"answer": "3", "expected": 3.0} for m in picks.MARKETS}
    return {"id": f"laliga/s/{i:02d}", "home": home or f"h{i}", "away": away or f"a{i}",
            "kickoff": f"2026-12-27T{10 + i % 10}:00:00Z",
            "answers": numbers if answers is None else answers}


def test_the_draw_is_the_same_for_everyone_and_changes_with_the_day():
    pool = [_match(i) for i in range(12)]
    a = picks.draw(DAY, pool)
    assert a == picks.draw(DAY, list(reversed(pool)))
    assert len(a) == picks.PER_DAY
    other = [{q["id"] for q in picks.draw(date(2027, 1, d), pool)} for d in range(1, 8)]
    assert any(ids != {q["id"] for q in a} for ids in other)


def test_a_derby_is_always_in():
    pool = [_match(i) for i in range(20)] + [_match(20, "real madrid", "barcelona")]
    for d in range(1, 29):
        drawn = picks.draw(date(2027, 1, d), pool)
        assert len(drawn) == picks.PER_DAY
        assert [q["home"] for q in drawn if q["featured"]] == ["real madrid"]


def test_one_question_each_and_not_the_same_one_five_times():
    for d in range(1, 29):
        markets = [q["market"] for q in picks.draw(date(2027, 1, d), [_match(i) for i in range(9)])]
        assert set(markets) == set(picks.MARKETS)


def test_a_match_without_corner_numbers_is_never_asked_about_corners():
    only = {"result": {"answer": "home", "expected": 0.5}}
    drawn = picks.draw(DAY, [_match(i, answers=only) for i in range(4)] + [_match(9, answers={})])
    assert [q["market"] for q in drawn] == ["result"] * 4


def test_featured_names_are_the_engines_own():
    cal = picks.ROOT / "data/processed/fixture_calendars"
    files = sorted(cal.glob("*.csv")) if cal.exists() else []
    if len(files) < 5:
        import pytest
        pytest.skip("no calendars on this machine")
    teams = set(pd.concat([pd.read_csv(f) for f in files])["home_team"])
    # A relegated club may drop out of the calendars; a misspelt one never was
    # in any, and its derby would silently stop being featured.
    unknown = {t for pair in picks.FEATURED for t in pair} - teams
    assert not unknown


def test_the_model_answers_with_whole_numbers():
    row = SimpleNamespace(
        p_home=.2, p_draw=.3, p_away=.5, lambda_home=1.4, lambda_away=1.1,
        exp_corners_home=5., exp_corners_away=5., tp_corners_home=6.2, tp_corners_away=4.6,
        exp_yellows_home=float("nan"), exp_yellows_away=2.,
        tp_yellows_home=float("nan"), tp_yellows_away=float("nan"))
    a = picks.model_answers(row)
    assert a["result"]["answer"] == "away"
    assert a["goals"] == {"answer": "3", "expected": 2.5}
    assert a["corners"]["answer"] == "11"  # the served model before the engine's own
    assert "cards" not in a


def test_corners_wait_for_the_data_and_the_score_does_not():
    row = SimpleNamespace(completed=True, home_goals=2.0, away_goals=1.0)
    assert picks.outcome(row, None) == {"result": "home", "goals": "3"}
    stats = {"stats": [{"key": "corners", "home": 7.0, "away": 4.0},
                       {"key": "yellows", "home": 1.0, "away": 2.0}]}
    assert picks.outcome(row, stats)["corners"] == "11"
    assert picks.outcome(row, stats)["cards"] == "3"
    unplayed = SimpleNamespace(completed=False, home_goals=float("nan"), away_goals=float("nan"))
    assert picks.outcome(unplayed, stats) == {}
