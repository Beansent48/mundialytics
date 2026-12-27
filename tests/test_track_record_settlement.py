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
