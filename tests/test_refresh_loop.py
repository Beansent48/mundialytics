"""The daily refresh as a container process (scripts/refresh_loop.py).

On Windows the schedule is Task Scheduler's problem; in the stack it is this
script's, and a clock bug here is invisible until a matchday passes unrefreshed.
So the arithmetic is pinned down: when the next run is, which day is the heavy
one, and that a malformed setting falls back instead of crashing a container
that would then restart into the same crash.

The `last_run.json` shape is tested too, because `scripts/run_update.ps1` writes
the same file on the PC and anything reading it (a person, a future monitor)
must not have to know which of the two wrote it.

Run:  .venv/Scripts/python.exe -m pytest tests/test_refresh_loop.py -q
"""
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

import refresh_loop as rl  # noqa: E402


def test_the_next_run_is_today_while_the_hour_is_still_ahead():
    assert rl.next_run(datetime(2026, 11, 3, 9, 0), "10:00") == datetime(2026, 11, 3, 10, 0)


def test_and_tomorrow_once_it_has_passed():
    # Including the minute it fires: a loop that treats "now == target" as
    # still-ahead runs twice.
    assert rl.next_run(datetime(2026, 11, 3, 11, 0), "10:00") == datetime(2026, 11, 4, 10, 0)
    assert rl.next_run(datetime(2026, 11, 3, 10, 0), "10:00") == datetime(2026, 11, 4, 10, 0)


def test_a_malformed_time_falls_back_rather_than_killing_the_container():
    # `restart: unless-stopped` would otherwise turn a typo in .env into a crash
    # loop, which is the one failure mode a scheduled container must not have.
    assert rl.next_run(datetime(2026, 11, 3, 9, 0), "ten o'clock") == datetime(2026, 11, 3, 10, 0)


def test_only_one_weekday_gets_the_heavy_refresh():
    # 2026-11-02 is a Monday; the ~15 min walk-forward regeneration behind the
    # Resultados page is weekly on purpose.
    assert rl.is_full_day(datetime(2026, 11, 2), "Monday")
    assert not rl.is_full_day(datetime(2026, 11, 3), "Monday")
    assert not rl.is_full_day(datetime(2026, 11, 2), "never")
    assert rl.is_full_day(datetime(2026, 11, 3), "daily")
    # An unknown value means no heavy run, never a crash and never "every day".
    assert not rl.is_full_day(datetime(2026, 11, 2), "Lunes")


def test_last_run_json_has_the_same_shape_the_windows_wrapper_writes(tmp_path, monkeypatch):
    monkeypatch.setattr(rl, "LAST_RUN", tmp_path / "last_run.json")
    monkeypatch.setattr(rl, "LAST_STEPS", tmp_path / "last_steps.json")
    started = datetime(2026, 11, 3, 10, 0)
    rl.write_last_run(started, full=True, code=2, log=tmp_path / "update.log", tail="SUMMARY")

    state = json.loads((tmp_path / "last_run.json").read_text(encoding="utf-8"))
    assert set(state) == {
        "finished_at", "started_at", "full", "exit_code", "ok",
        "failed_steps", "failed_optional", "log", "tail",
    }
    assert state["exit_code"] == 2 and state["ok"] is False
    assert state["full"] is True and state["tail"] == "SUMMARY"


def test_a_previous_runs_step_file_is_not_reported_as_this_runs(tmp_path, monkeypatch):
    # update_season.py writes last_steps.json itself. If it died before writing
    # one, the file on disk belongs to an earlier run and its failures are not
    # this run's -- reporting them would send somebody after a fixed problem.
    monkeypatch.setattr(rl, "LAST_STEPS", tmp_path / "last_steps.json")
    (tmp_path / "last_steps.json").write_text(json.dumps({
        "finished_at": "2026-11-01T10:12:00", "failed": ["step 4"], "failed_optional": [],
    }), encoding="utf-8")

    assert rl.read_failed_steps("2026-11-03T10:00:00") == ([], [])
    assert rl.read_failed_steps("2026-11-01T10:00:00") == (["step 4"], [])


# The cloud run owns the track record since 2026-12-04; a container that logs too
# writes a second, diverging prediction log onto the data volume.
def _clear_refresh_env(monkeypatch):
    for name in ("REFRESH_ARGS", "REFRESH_LOGGING", "REFRESH_LINEUP_WATCHER"):
        monkeypatch.delenv(name, raising=False)


def test_the_container_refresh_does_not_log_the_track_record(monkeypatch):
    _clear_refresh_env(monkeypatch)
    argv = rl.update_argv(full=False)
    assert argv[1].endswith("update_season.py")
    assert argv[2:] == ["--skip-logging"]


def test_extra_args_keep_skip_logging_and_never_repeat_it(monkeypatch):
    _clear_refresh_env(monkeypatch)
    monkeypatch.setenv("REFRESH_ARGS", "--skip-understat --skip-logging")
    assert rl.update_argv(full=True)[2:] == ["--full", "--skip-understat", "--skip-logging"]


def test_logging_comes_back_only_when_asked_for(monkeypatch):
    _clear_refresh_env(monkeypatch)
    monkeypatch.setenv("REFRESH_LOGGING", "1")
    assert "--skip-logging" not in rl.update_argv(full=False)


def test_the_lineup_watcher_is_off_unless_asked_for(monkeypatch, tmp_path):
    _clear_refresh_env(monkeypatch)
    started = []
    monkeypatch.setattr(rl, "LOG_DIR", tmp_path)
    monkeypatch.setattr(rl.subprocess, "Popen", lambda *a, **k: started.append(a))
    rl.start_lineup_watcher()
    assert started == []
    monkeypatch.setenv("REFRESH_LINEUP_WATCHER", "1")
    rl.start_lineup_watcher()
    assert len(started) == 1


# The PC no longer logs the track record, so it reads the cloud's: a sync that
# half-wrote a 30 MB log, or replaced it with an error page, would break the
# track record page instead of leaving it a day old.
def _point_root_at(tmp_path, monkeypatch):
    monkeypatch.setattr(rl, "ROOT", tmp_path)
    monkeypatch.delenv("REFRESH_TRACK_RECORD_URL", raising=False)


def _good(rel):
    return b'{"ok": true}' if rel.endswith(".json") else b"a,b\n1,2\n"


def test_the_sync_writes_every_cloud_file(tmp_path, monkeypatch):
    _point_root_at(tmp_path, monkeypatch)
    seen = []
    def fetch(url):
        seen.append(url)
        return _good(url)
    assert rl.sync_track_record(fetch) == (len(rl.TRACK_RECORD_FILES), 0)
    assert all(u.startswith(rl.TRACK_RECORD_URL) for u in seen)
    for rel in rl.TRACK_RECORD_FILES:
        assert (tmp_path / rel).read_bytes() == _good(rel)
    # a second sync with the same content changes nothing
    assert rl.sync_track_record(fetch) == (0, 0)


def test_a_bad_download_keeps_the_local_copy(tmp_path, monkeypatch):
    _point_root_at(tmp_path, monkeypatch)
    log = tmp_path / "data/processed/logs/predictions_log.csv"
    log.parent.mkdir(parents=True)
    log.write_bytes(b"a,b\n0,0\n")
    def fetch(url):
        if url.endswith("predictions_log.csv"):
            return b"a,b\n1,"            # cut mid-row
        if url.endswith("market_drift.json"):
            return b"<html>rate limited"  # not JSON
        if url.endswith("morning_pass_log.csv"):
            raise rl.urllib.error.URLError("offline")
        return _good(url)
    updated, failed = rl.sync_track_record(fetch)
    assert failed == 3 and updated == len(rl.TRACK_RECORD_FILES) - 3
    assert log.read_bytes() == b"a,b\n0,0\n"
    assert not list(log.parent.glob("*.sync-tmp"))


def test_an_empty_url_turns_the_sync_off(tmp_path, monkeypatch):
    _point_root_at(tmp_path, monkeypatch)
    monkeypatch.setenv("REFRESH_TRACK_RECORD_URL", "")
    assert rl.sync_track_record(lambda url: 1 / 0) == (0, 0)


def test_near_the_size_limit_the_log_is_rebuilt_from_its_months(tmp_path, monkeypatch):
    _point_root_at(tmp_path, monkeypatch)
    monkeypatch.setattr(rl, "WHOLE_LIMIT", 10)
    head, sep, oct_ = b"logged_at,b\n", b"2026-09-02,1\n", b"2026-10-02,2\n"
    def fetch(url):
        if "/predictions/" in url:
            month = url[-11:-4]
            if month not in ("2026-09", "2026-10"):
                raise rl.urllib.error.HTTPError(url, 404, "not found", {}, None)
            return head + (sep if month == "2026-09" else oct_)
        return head + sep if url.endswith("predictions_log.csv") else _good(url)
    assert rl.sync_track_record(fetch)[1] == 0
    assert (tmp_path / "data/processed/logs/predictions_log.csv").read_bytes() == head + sep + oct_
