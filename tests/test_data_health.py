"""scripts/check_data_health.py against the three defects it exists for."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_data_health as h  # noqa: E402


def _matches(xg):
    days = pd.date_range("2026-08-15", periods=len(xg)).strftime("%Y-%m-%d")
    old = pd.DataFrame({"date": ["2026-05-01"] * 50, "season": "2025-2026", "home_xg": 1.2})
    return pd.concat([old, pd.DataFrame({"date": days, "season": "2026-2027", "home_xg": xg})])


def test_a_season_without_xg_is_an_error_even_if_the_history_has_it():
    assert h.check_xg(_matches([1.1] * 100)) == []
    (level, what), = h.check_xg(_matches([np.nan] * 100))
    assert level == "error" and "2026-2027" in what
    assert h.check_xg(_matches([np.nan] * 5)) == []        # the season is starting


def test_rows_without_a_season_are_an_error():
    rows = pd.DataFrame({"season": ["2026-2027"] * 300 + [np.nan] * 700})
    assert h.check_seasons("players", rows)[0][0] == "error"
    assert h.check_seasons("players", rows.head(300)) == []


def test_only_known_optional_failures_stay_quiet():
    def step(name, ok=False, optional=True):
        return {"step": name, "ok": ok, "optional": optional}
    assert h.check_steps({"steps": [step("3b/8 Sofascore xG"), step("4/8 x", ok=True)]}) == []
    got = h.check_steps({"steps": [step("7m/8 warm caches"), step("7b/8 log", optional=False)]})
    assert [g[0] for g in got] == ["warning", "error"]


@pytest.mark.parametrize("served, cutoff, expected", [
    (1.060, "2026-12-30", []),
    (1.093, "2026-12-30", ["error"]),          # LaLiga on 2027-01-02, cloud and PC
    (1.093, "2026-12-28", []),                 # the log had seen fewer matches
    (np.nan, "2026-12-30", ["error"]),
])
def test_the_two_sites_must_apply_the_same_level(served, cutoff, expected):
    log = pd.DataFrame({"mercado": "1X2", "lambda_home": 1.5, "model_fp": ["old", "abc", "euro-1"],
                        "logged_at": ["2026-12-01", "2027-01-02", "2027-01-02"],
                        "train_cutoff": ["2026-11-29", cutoff, ""],
                        "mkt_level": [np.nan, served, np.nan], "competition": "LaLiga"})
    got = h.check_levels(log, {"LaLiga": 1.061}, "2026-12-30", (0.9, 1.1))
    assert [g[0] for g in got] == expected


def test_a_level_at_its_limit_is_worth_a_look():
    log = pd.DataFrame(columns=["mercado", "lambda_home", "model_fp", "logged_at"])
    assert h.check_levels(log, {"LaLiga": 1.1}, "2026-12-30", (0.9, 1.1))[0][0] == "warning"


def test_announce_fails_only_on_errors(tmp_path, monkeypatch, capsys):
    out = tmp_path / h.OUT
    out.parent.mkdir(parents=True)
    monkeypatch.setattr(sys, "argv", ["x", "--announce", "--root", str(tmp_path)])
    for level, code in (("warning", 0), ("error", 1)):
        out.write_text(json.dumps({"problems": [{"level": level, "what": "w"}]}), encoding="utf-8")
        assert h.main() == code
        assert f"::{level} title=Salud de los datos::w" in capsys.readouterr().out
