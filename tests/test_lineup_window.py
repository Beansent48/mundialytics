"""The cloud lineup workflow's gate (scripts/lineup_window.py), with ESPN mocked."""
import io
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import lineup_window as W  # noqa: E402

NOW = datetime(2026, 12, 5, 14, 0, tzinfo=timezone.utc)


def _board(events):
    def fake_urlopen(req, timeout=0):
        code = req.full_url.split("/soccer/")[1].split("/")[0]
        return io.BytesIO(json.dumps({"events": events.get(code, [])}).encode())
    return fake_urlopen


def _ev(eid, ko, state="pre"):
    return {"id": eid, "date": ko, "shortName": eid, "status": {"type": {"state": state}}}


def test_due_only_inside_the_window_and_not_started(monkeypatch, tmp_path):
    monkeypatch.setattr(W, "LOG", tmp_path / "none.csv")
    monkeypatch.setattr(W.urllib.request, "urlopen", _board({
        "eng.1": [_ev("in", "2026-12-05T15:00Z"),            # 60 min ahead: due
                  _ev("later", "2026-12-05T17:30Z"),         # beyond 75 min
                  _ev("live", "2026-12-05T13:30Z", "in")],   # already started
    }))
    assert [t.split()[1] for t in W.due(NOW, 75)] == ["in"]


def test_a_match_already_in_the_log_is_not_due(monkeypatch, tmp_path):
    log = tmp_path / "lineup_pass_log.csv"
    log.write_text("logged_at_utc,event_id\n2026-12-05T14:00:00,in\n", encoding="utf-8")
    monkeypatch.setattr(W, "LOG", log)
    monkeypatch.setattr(W.urllib.request, "urlopen", _board({"esp.1": [_ev("in", "2026-12-05T15:00Z")]}))
    assert W.due(NOW, 75) == []


def test_a_broken_gate_runs_the_pass_anyway(monkeypatch, capsys):
    def boom(*a, **k):
        raise OSError("espn down")
    monkeypatch.setattr(W.urllib.request, "urlopen", boom)
    monkeypatch.setattr(sys, "argv", ["lineup_window.py"])
    W.main()
    assert capsys.readouterr().out.strip() == "due=true"


def test_a_match_played_without_a_pass_is_reported(monkeypatch, tmp_path):
    log = tmp_path / "lineup_pass_log.csv"
    log.write_text("logged_at_utc,event_id\n2026-12-05T11:00:00,done\n", encoding="utf-8")
    monkeypatch.setattr(W, "LOG", log)
    monkeypatch.setattr(W.urllib.request, "urlopen", _board({"ita.1": [
        _ev("done", "2026-12-05T11:30Z", "post"), _ev("lost", "2026-12-04T19:45Z", "post"),
        _ev("next", "2026-12-05T15:00Z")]}))
    assert [t.split()[1] for t in W.missed(NOW, 24)] == ["lost"]
