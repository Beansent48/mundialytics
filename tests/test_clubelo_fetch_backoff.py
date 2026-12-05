"""ClubElo download: an unreachable API is paid once, not on every call.

api.clubelo.com stopped answering (the last snapshot that downloaded is from
2026-07-23). A failed download writes no daily file, so every later call asked
again and waited for the connection to time out -- 21 s each on Windows --
before falling back to the locally advanced table. A cold /fixtures/day paid
that three times (63 of its 70 s) and /track-record twice.

What is pinned here: the fallback returns the same ratings as before, a failure
is remembered for a while, and the API is asked again once that while is over.

Run:  .venv/Scripts/python.exe -m pytest tests/test_clubelo_fetch_backoff.py -q
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]

requests = pytest.importorskip("requests")

from mundialytics.statistical_core.competition import european as eu  # noqa: E402

DAY = "2026-12-05"


@pytest.fixture
def offline(tmp_path, monkeypatch):
    """A root with only the local table, an API that refuses, and a clock."""
    (tmp_path / "data/processed").mkdir(parents=True)
    (tmp_path / "data/processed/clubelo_local.csv").write_text(
        "club,elo\nReal Madrid,1980\nBayern,1950\n", encoding="utf-8")
    calls: list[tuple] = []
    now = [100.0]

    def refuse(url, timeout=None):
        calls.append((url, timeout))
        raise requests.ConnectionError("unreachable")

    monkeypatch.setattr(requests, "get", refuse)
    monkeypatch.setattr(eu, "_CLUBELO_FAILED", {})
    monkeypatch.setattr(eu, "_with_manual_seeds", lambda root, elo: elo)
    import time
    monkeypatch.setattr(time, "monotonic", lambda: now[0])
    return tmp_path, calls, now


def test_an_unreachable_api_falls_back_to_the_local_table(offline):
    root, calls, _ = offline
    assert eu.fetch_current_elo(root, DAY) == {"Real Madrid": 1980.0, "Bayern": 1950.0}
    assert len(calls) == 1


def test_the_connect_timeout_is_short(offline):
    """The connect half is what an unreachable host costs."""
    root, calls, _ = offline
    eu.fetch_current_elo(root, DAY)
    connect, read = calls[0][1]
    assert connect <= 5 and read >= 10


def test_a_failure_is_remembered_and_gives_the_same_ratings(offline):
    root, calls, now = offline
    first = eu.fetch_current_elo(root, DAY)
    now[0] += 60
    second = eu.fetch_current_elo(root, DAY)
    assert second == first
    assert len(calls) == 1, "the API was asked again a minute after it failed"


def test_the_api_is_asked_again_once_the_window_is_over(offline):
    root, calls, now = offline
    eu.fetch_current_elo(root, DAY)
    now[0] += eu.CLUBELO_RETRY_AFTER_S + 1
    eu.fetch_current_elo(root, DAY)
    assert len(calls) == 2


def test_another_day_is_not_blocked_by_todays_failure(offline):
    root, calls, _ = offline
    eu.fetch_current_elo(root, DAY)
    eu.fetch_current_elo(root, "2026-12-06")
    assert len(calls) == 2


def test_a_snapshot_on_disk_never_touches_the_network(offline):
    root, calls, _ = offline
    daily = root / "data/external/clubelo/daily"
    daily.mkdir(parents=True)
    rows = "\n".join(f"{i},Club {i},ESP,1,{1500 + i},2026-12-05,2026-12-06"
                     for i in range(400))
    (daily / f"{DAY}.csv").write_text("Rank,Club,Country,Level,Elo,From,To\n" + rows,
                                      encoding="utf-8")
    elo = eu.fetch_current_elo(root, DAY)
    assert len(elo) == 400 and calls == []
