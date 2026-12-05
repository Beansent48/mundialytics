"""Settling fixtures that moved after the prediction was logged.

`_fill_near_date` was rewritten for speed (dates parsed once instead of per row
and per candidate). Its rules did not change, and these tests pin them: a move
of up to two days settles when exactly one result fits, an ambiguous or more
distant one does not, and every result column comes along while the row keeps
the date it was predicted for.

Run:  .venv/Scripts/python.exe -m pytest tests/test_fill_near_date.py -q
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]

from mundialytics.serving.track_record import _fill_near_date, _plain_strings  # noqa: E402


def _log(*rows):
    return pd.DataFrame(
        [{"home": h, "away": a, "fecha": f, "home_goals": np.nan,
          "away_goals": np.nan, "home_corners": np.nan} for h, a, f in rows])


def _results(*rows):
    return pd.DataFrame(
        [{"home": h, "away": a, "fecha": f, "date": f, "home_goals": hg,
          "away_goals": ag, "home_corners": c} for h, a, f, hg, ag, c in rows])


def test_a_fixture_moved_by_a_day_settles_with_every_column():
    m = _fill_near_date(_log(("lyon", "angers", "2026-09-20")),
                        _results(("lyon", "angers", "2026-09-21", 2, 1, 7)))
    row = m.iloc[0]
    assert (row.home_goals, row.away_goals, row.home_corners) == (2, 1, 7)
    assert row.fecha == "2026-09-20", "the row must keep the date it was predicted for"


def test_two_results_in_the_window_leave_the_row_open():
    m = _fill_near_date(_log(("lyon", "angers", "2026-09-20")),
                        _results(("lyon", "angers", "2026-09-19", 2, 1, 7),
                                 ("lyon", "angers", "2026-09-21", 0, 0, 3)))
    assert m["home_goals"].isna().all()


def test_a_result_beyond_the_tolerance_does_not_settle():
    m = _fill_near_date(_log(("lyon", "angers", "2026-09-20")),
                        _results(("lyon", "angers", "2026-09-23", 2, 1, 7)))
    assert m["home_goals"].isna().all()


def test_the_reverse_fixture_is_not_the_same_match():
    m = _fill_near_date(_log(("lyon", "angers", "2026-09-20")),
                        _results(("angers", "lyon", "2026-09-20", 2, 1, 7)))
    assert m["home_goals"].isna().all()


def test_rows_already_settled_are_left_alone():
    log = _log(("lyon", "angers", "2026-09-20"), ("nice", "rennes", "2026-09-20"))
    log.loc[0, ["home_goals", "away_goals"]] = [5, 5]
    m = _fill_near_date(log, _results(("lyon", "angers", "2026-09-21", 2, 1, 7),
                                      ("nice", "rennes", "2026-09-21", 1, 0, 4)))
    assert (m.loc[0, "home_goals"], m.loc[1, "home_goals"]) == (5, 1)


def test_plain_strings_keeps_the_values():
    frame = pd.DataFrame({"name": pd.array(["a", None, "c"], dtype="string"),
                          "n": [1, 2, 3]})
    out = _plain_strings(frame)
    assert out["name"].dtype == object
    assert out["name"].tolist()[0] == "a" and out["name"].tolist()[2] == "c"
    assert pd.isna(out["name"].tolist()[1])
    assert out["n"].tolist() == [1, 2, 3]
