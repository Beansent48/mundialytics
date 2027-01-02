"""Player rows keep their season, and a failed player model is never cached.

Until 2027-01-02 a match appended to the ESPN player file had no season: the
squads dropped those rows as if they were old (Haaland had played 5 league games
in January), and that morning the API could no longer read the column, fitted no
player model and wrote that failure to its disk cache.

Run:  .venv/Scripts/python.exe -m pytest tests/test_player_rows_season.py -q
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]

from build_current_squads import NUMERIC, match_tallies  # noqa: E402
from fetch_espn_match_events import with_season  # noqa: E402


def test_a_file_without_the_column_gains_it():
    out = with_season(pd.DataFrame({"event_id": [1, 2], "date": ["2026-08-15", "2027-01-01"]}))
    assert list(out.columns) == ["event_id", "season", "date"]
    assert out["season"].tolist() == ["2026-2027", "2026-2027"]


def test_gaps_are_filled_by_date_and_labels_are_kept():
    out = with_season(pd.DataFrame({
        "event_id": [1, 2, 3, 4],
        "season": ["2026-2027", None, float("nan"), "2025-2026"],
        "date": ["2026-08-15", "2026-10-09", "2026-05-20", "2026-05-24"],
    }))
    assert out["season"].tolist() == ["2026-2027", "2026-2027", "2025-2026", "2025-2026"]


def test_the_squads_count_every_match_of_the_season(tmp_path):
    rows = pd.DataFrame([
        {**dict.fromkeys(NUMERIC, 0), "event_id": i, "season": "2026-2027" if i < 5 else None, "competition": "Premier League",
         "date": f"2026-{9 + i // 5:02d}-{10 + i:02d}", "team": "man city", "player": "Erling Haaland",
         "starter": True, "subbed_in": False, "goals": 1, "appearances": 1}
        for i in range(12)])
    f = tmp_path / "espn_player_match_current.csv"
    with_season(rows).to_csv(f, index=False)
    got = match_tallies(f).iloc[0]
    assert (got.apps, got.goals, got.team_matches) == (12, 12, 12)


def test_a_cached_failure_is_not_served_and_a_new_one_is_not_written(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    joblib = pytest.importorskip("joblib")
    import mundialytics.identity.current_squads as cs
    import mundialytics.props as props
    from api import engine as eng

    class Team:
        def fit(self, df, root=None):
            return "team"

    monkeypatch.setattr(eng, "ROOT", tmp_path)           # no player files: the fit fails
    monkeypatch.setattr(eng, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(eng, "club_engine", lambda: (
        None, [], pd.DataFrame({"date": pd.to_datetime(["2027-01-01"])})))
    monkeypatch.setattr(cs, "load_current_squads", lambda: None)
    monkeypatch.setattr(cs, "squads_fingerprint", lambda squads: "fp")
    monkeypatch.setattr(props, "TeamPropsModel", Team)

    fit = eng._props_models.__wrapped__
    assert fit(1.0) == ("team", None)
    assert not list(tmp_path.rglob("props_models_*")), "the failure was written to disk"

    stored = []
    monkeypatch.setattr(joblib, "load", lambda f: stored.append(f) or ("old", None))
    monkeypatch.setattr(Path, "exists", lambda self: self.suffix == ".joblib")
    assert fit(1.0) == ("team", None), "a stored failure was served as a model"
    assert stored


def test_the_api_reads_a_season_column_that_is_empty_in_a_later_chunk(tmp_path, monkeypatch):
    """pandas 3.0.3 reads an 18-column file in chunks of 32,768 rows and raises
    IndexError on `usecols=["season"]` when a later chunk has no season at all."""
    pytest.importorskip("fastapi")
    import mundialytics.identity.current_squads as cs
    import mundialytics.props as props
    from api import engine as eng

    class Model:
        def __init__(self, name):
            self.name = name

        def fit(self, *args, **kwargs):
            return self.name

    espn = tmp_path / "data/external/advanced/espn"
    understat = tmp_path / "data/external/advanced/understat"
    for d in (espn / "commentary", understat, tmp_path / "data/processed"):
        d.mkdir(parents=True)
    (espn / "commentary/2026-2027.jsonl").write_text("", encoding="utf-8")
    pd.DataFrame({"game_id": [1]}).to_csv(understat / "understat_player_match.csv", index=False)
    pd.DataFrame({"provider_match_id": [1], "date": ["2026-05-01"]}).to_csv(
        tmp_path / "data/processed/understat_team_match_xg.csv", index=False)
    n = 32_769
    rows = pd.DataFrame({"event_id": range(n), "season": ["2026-2027"] * 10_000 + [None] * (n - 10_000),
                         "player": "A Forward", "starter": True,
                         **{f"c{i}": 0 for i in range(14)}})
    rows.to_csv(espn / "espn_player_match_current.csv", index=False)

    monkeypatch.setattr(eng, "ROOT", tmp_path)
    monkeypatch.setattr(eng, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(eng, "club_engine", lambda: (
        None, [], pd.DataFrame({"date": pd.to_datetime(["2027-01-01"])})))
    monkeypatch.setattr(cs, "load_current_squads", lambda: None)
    monkeypatch.setattr(cs, "squads_fingerprint", lambda squads: "fp")
    monkeypatch.setattr(props, "TeamPropsModel", lambda: Model("team"))
    monkeypatch.setattr(props, "PlayerPropsModel", lambda: Model("player"))

    assert eng._props_models.__wrapped__(1.0) == ("team", "player")
