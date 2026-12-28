"""Goal markets settle on the goals of the side they were asked about.

Until 2026-12 a team's own goals were settled on the match total, so the drift
report showed well-calibrated predictions as badly wrong (z of 9 instead of 1).

Run:  .venv/Scripts/python.exe -m pytest tests/test_track_record_settlement.py -q
"""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mundialytics.serving import track_record  # noqa: E402


@pytest.mark.parametrize("scope, line, went_over", [
    ("Total", 2.5, True),       # three goals in a 2-1
    ("Total", 3.5, False),
    ("Local", 1.5, True),       # two of them the home side's
    ("Local", 2.5, False),      # the match total is over this line, the side is not
    ("Visitante", 0.5, True),   # and one the away side's
    ("Visitante", 1.5, False),  # the same, and the home side's two are over it too
])
def test_goals_settle_on_their_own_scope(tmp_path, monkeypatch, scope, line, went_over):
    log = tmp_path / "predictions_log.csv"
    pd.DataFrame([{
        "season": "2026-2027", "jornada": 1, "partido": "a vs b", "fecha": "2026-08-15",
        "home": "a", "away": "b", "mercado": "Goles", "ambito": scope, "linea": line,
        "prob": 0.5, "seleccion": pick,
    } for pick in ("OVER", "UNDER")]).to_csv(log, index=False)
    monkeypatch.setattr(track_record, "PRED_LOG", log)
    # The result itself: finding it is another function's job.
    monkeypatch.setattr(track_record, "attach_results",
                        lambda rows, _: rows.assign(home_goals=2.0, away_goals=1.0))
    monkeypatch.setattr(track_record, "_player_match_actuals", pd.DataFrame)

    hits = track_record.evaluate_log(pd.DataFrame()).set_index("lado")["acierto"]

    assert hits.to_dict() == {"OVER": float(went_over), "UNDER": float(not went_over)}


NAMES = {"ac milan": "Milan", "milan": "Milan", "benfica": "Benfica", "lens": "Lens", "porto": "Porto"}


@pytest.fixture
def europe(tmp_path, monkeypatch):
    """One tie under two spellings, one that went to extra time, ESPN's files for both."""
    base = {"season": "2026-2027", "jornada": 1, "linea": 24.5, "ambito": "Total", "mercado": "shots",
            "seleccion": "OVER"}
    log = pd.DataFrame([
        {**base, "partido": "ac milan vs benfica", "home": "ac milan", "away": "benfica", "fecha": "2026-09-16",
         "logged_at": "2026-09-14T19:30:36", "prob": 0.45},
        {**base, "partido": "milan vs benfica", "home": "milan", "away": "benfica", "fecha": "2026-09-16",
         "logged_at": "2026-09-16T14:26:57", "prob": 0.55},
        {**base, "partido": "lens vs porto", "home": "lens", "away": "porto", "fecha": "2027-03-10",
         "logged_at": "2027-03-08T09:00:00", "prob": 0.5},
    ])
    log.to_csv(tmp_path / "log.csv", index=False)
    pd.DataFrame([[1, "2026-09-16", "milan", "benfica", 2, 0], [2, "2027-03-10", "lens", "porto", 1, 1]],
                 columns=["event_id", "date", "home_team", "away_team", "home_goals", "away_goals"]
                 ).to_csv(tmp_path / "espn_matches_uefa.csv", index=False)
    pd.DataFrame([[e, t, n, 5, 6, 10, 2] for e, t, n in
                  [(1, "milan", 17), (1, "benfica", 9), (2, "lens", 20), (2, "porto", 20)]],
                 columns=["event_id", "team", "shots", "sot", "corners", "fouls", "yellows"]
                 ).to_csv(tmp_path / "espn_team_match_uefa.csv", index=False)
    pd.DataFrame({"event_id": [1, 2], "period": [1, 3]}).to_csv(tmp_path / "espn_player_events_uefa.csv", index=False)
    monkeypatch.setattr(track_record, "PRED_LOG", tmp_path / "log.csv")
    monkeypatch.setattr(track_record, "ESPN_DIR", tmp_path)
    monkeypatch.setattr(track_record, "CALENDAR_DIR", tmp_path / "none")
    monkeypatch.setattr(track_record, "_player_match_actuals", pd.DataFrame)
    monkeypatch.setattr(track_record, "_elo_resolver", lambda: NAMES.get)
    monkeypatch.setattr(track_record, "_european_results", lambda: pd.DataFrame(
        [["2026-09-16", "Milan", "Benfica", 2, 0], ["2027-03-10", "Lens", "Porto", 1, 1]],
        columns=["fecha", "home", "away", "home_goals", "away_goals"]))
    cols = ["home_team", "away_team", "date", "home_goals", "away_goals"]
    return pd.DataFrame(columns=cols + [c for cc in track_record.EVENT_COLS.values() for c in cc])


def test_a_european_tie_settles_its_shots_once(europe):
    ev = track_record.evaluate_log(europe)

    assert ev["partido"].tolist() == ["ac milan vs benfica"]    # the first logged, and no extra-time tie
    assert ev["acierto"].tolist() == [1.0]                      # 17 + 9 is over 24.5
    assert ev["europeo"].tolist() == [True]
