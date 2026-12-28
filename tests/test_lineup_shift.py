"""The lineup shift (scripts/lineup_shift.py) on a fake clock."""
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import lineup_shift as S  # noqa: E402

T0 = datetime(2026, 12, 28, 10, 0, tzinfo=timezone.utc)


class World:
    """Matches whose lineups come out 55 minutes before kick-off."""

    def __init__(self, *kickoffs_min, broken_until=0):
        self.t, self.passed = T0, {}
        self.kos = [T0 + timedelta(minutes=m) for m in kickoffs_min]
        self.broken_until = T0 + timedelta(minutes=broken_until)

    def now(self):
        return self.t

    def sleep(self, s):
        assert s > 0
        self.t += timedelta(seconds=s)

    def pending(self, now, lookahead):
        if now < self.broken_until:
            raise OSError("espn down")
        return [(k, "x") for k in self.kos if k not in self.passed and now <= k <= now + timedelta(minutes=lookahead)]

    def work(self):
        for k in self.kos:
            if k not in self.passed and self.t >= k - timedelta(minutes=55) and self.t < k:
                self.passed[k] = k - self.t

    def run(self):
        return S.shift(self.pending, self.work, now=self.now, sleep=self.sleep)


def test_every_match_of_the_shift_is_passed_before_kick_off():
    w = World(120, 120, 240, 300)
    assert w.run() is False
    assert set(w.passed) == set(w.kos)
    assert min(w.passed.values()) >= timedelta(minutes=45)


def test_it_hands_over_when_matches_remain():
    w = World(100, 320, 395)
    assert w.run() is True          # the last one's lineups come out as the shift ends
    assert w.kos[1] in w.passed


def test_no_match_ends_at_once():
    w = World()
    assert w.run() is False and w.t == T0


def test_espn_down_for_a_while_loses_nothing():
    w = World(120, broken_until=70)
    assert w.run() is False and w.passed


def test_a_failing_pass_is_retried():
    w, calls = World(60), []

    def work():
        calls.append(1)
        if len(calls) < 3:
            raise RuntimeError("boom")
        w.work()
    assert S.shift(w.pending, work, now=w.now, sleep=w.sleep) is False
    assert w.passed


def test_publish_survives_a_race_and_never_duplicates(monkeypatch, tmp_path):
    def git(cwd, *a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True,
                              capture_output=True, text=True).stdout.strip()
    git(tmp_path, "init", "-q", "--bare", "-b", "master", "hub.git")
    for name in ("shift", "daily"):
        git(tmp_path, "clone", "-q", "hub.git", name)
        for k in ("name", "email"):
            git(tmp_path / name, "config", f"user.{k}", "t")
    ours, daily = tmp_path / "shift", tmp_path / "daily"
    git(daily, "checkout", "-q", "-B", "master")
    log = Path(S.LOGS[0])
    (daily / log).parent.mkdir(parents=True)
    (daily / log).write_text("event_id\n")
    git(daily, "add", ".")
    git(daily, "commit", "-qm", "start")
    git(daily, "push", "-q", "origin", "master")
    git(ours, "pull", "-q", "origin", "master")
    git(ours, "checkout", "-q", "-B", "master", "origin/master")

    (daily / "track.csv").write_text("1")       # the daily run pushes first
    git(daily, "add", ".")
    git(daily, "commit", "-qm", "track record")
    git(daily, "push", "-q", "origin", "master")
    monkeypatch.setattr(S, "ROOT", ours)
    monkeypatch.setattr(S.time, "sleep", lambda s: None)
    (ours / log).write_text("event_id\n1\n")
    assert S.publish() and S.publish()          # the second has nothing to add
    git(daily, "pull", "-q", "origin", "master")
    assert (daily / log).read_text() == "event_id\n1\n" and (daily / "track.csv").exists()
    assert git(daily, "rev-list", "--count", "HEAD") == "3"


@pytest.mark.parametrize("name", ["lineup_pass.yml", "daily_refresh.yml"])
def test_the_workflows_can_start_a_shift(name):
    import yaml
    text = (S.ROOT / ".github/workflows" / name).read_text(encoding="utf-8")
    assert yaml.safe_load(text)["permissions"]["actions"] == "write"
    assert "gh workflow run lineup_pass.yml --ref master" in text
