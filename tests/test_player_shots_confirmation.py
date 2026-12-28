"""The confirmation runs once, on time, and with the code it was fixed with."""
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/player_shots"))
import confirm  # noqa: E402


def result():
    return {m: {"n": 5000, "dif": -0.001, "ic": [-0.002, -0.0001], "razon": 1.0} for m in confirm.ex.MARKETS}


def test_it_runs_only_after_the_window_and_only_once(tmp_path, monkeypatch):
    monkeypatch.setattr(confirm, "changed", lambda: [])
    out = tmp_path / "confirmation.json"
    assert confirm.blockers(date(2027, 3, 2), "2027-03-01", out) == []
    assert len(confirm.blockers(date(2027, 2, 28), "2027-02-27", out)) == 2
    out.write_text("{}")
    assert "una vez" in confirm.blockers(date(2027, 3, 2), "2027-03-01", out)[0]


def test_a_changed_model_blocks_it(tmp_path, monkeypatch):
    monkeypatch.setattr(confirm, "changed", lambda: ["player_props.py"])
    assert "ha cambiado" in confirm.blockers(date(2027, 3, 2), "2027-03-01", tmp_path / "x")[0]


@pytest.mark.parametrize("over, word", [
    ({}, "confirmada"),
    ({"tiros_1.5": {"ic": [-0.002, 0.0001]}}, "rechazada"),
    ({"tiros_2.5": {"dif": 0.0001}}, "rechazada"),
    ({"tiros_1.5": {"razon": 1.06}}, "rechazada"),
    ({"asistencia": {"dif": 0.0006}}, "rechazada"),
    ({"tiros_1.5": {"n": 1999}}, "no concluyente"),
])
def test_verdict(over, word):
    r = result()
    for m, v in over.items():
        r[m].update(v)
    assert confirm.verdict(r)["veredicto"] == word
