"""Startup warm-up: who pays for the model load, and what may be memoised.

The API used to bind its port holding nothing, so the first request after a
start or a daily refresh paid the whole load: measured 25-55 s with the joblib
fit cache warm and 119 s without it, against a web client that gives up after
20 s and renders the timeout as a 404. Two changes fixed that — a lifespan that
loads the models before uvicorn reports ready, and a disk memo for the market
level, which is 28 s of the 35 and deliberately cannot live in the joblib.

What is pinned here is the part that could serve wrong numbers: the memo's key
has to move when anything it reads moves, and warming must not turn the models
into process-lifetime state, because the daily refresh reaches the site through
`data_version()`.

Run:  .venv/Scripts/python.exe -m pytest tests/test_cold_start_warmup.py -q
"""
from __future__ import annotations

import asyncio
import sys
import threading
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

pytest.importorskip("fastapi")

from fastapi import HTTPException  # noqa: E402

from api import engine as eng  # noqa: E402

DETAIL = {"LaLiga": (87, 1.0516), "Premier League": (69, 1.0394)}


def _frame() -> pd.DataFrame:
    return pd.DataFrame({"date": pd.to_datetime(["2026-10-18", "2026-10-19"])})


@pytest.fixture
def memo(tmp_path, monkeypatch):
    """The level memo in a temporary directory, with a counted estimator."""
    from mundialytics.features import market_level as ml

    calls = []
    monkeypatch.setattr(eng, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(ml, "market_level_detail",
                        lambda df, asof, k=70.0: calls.append(k) or dict(DETAIL))
    lam = tmp_path / "served_lambdas_current.csv"
    lam.write_text("fecha,home,away,lh,la\n", encoding="utf-8")
    monkeypatch.setattr(eng, "LEVEL_INPUTS", (lam,))
    monkeypatch.setattr(eng, "FOOTBALL_DATA", tmp_path / "football_data")
    return calls, lam


def test_the_memo_returns_the_same_numbers_it_computed(memo):
    calls, _ = memo
    fresh = eng._market_levels(_frame(), 70.0)
    cached = eng._market_levels(_frame(), 70.0)
    assert fresh == DETAIL
    assert cached == DETAIL, "the memo must not round-trip the multiplier away"
    assert len(calls) == 1, "the second call recomputed"


def test_a_new_logged_lambda_recomputes_the_level(memo):
    """The level is measured from the lambdas we served; a new row changes it."""
    calls, lam = memo
    eng._market_levels(_frame(), 70.0)
    lam.write_text("fecha,home,away,lh,la\n2026-10-19,valencia,betis,1.4,1.1\n",
                   encoding="utf-8")
    eng._market_levels(_frame(), 70.0)
    assert len(calls) == 2


def test_new_data_recomputes_the_level(memo):
    calls, _ = memo
    eng._market_levels(_frame(), 70.0)
    more = pd.DataFrame({"date": pd.to_datetime(["2026-10-18", "2026-10-19", "2026-10-26"])})
    eng._market_levels(more, 70.0)
    assert len(calls) == 2


def test_a_different_k_recomputes_the_level(memo):
    calls, _ = memo
    eng._market_levels(_frame(), 70.0)
    eng._market_levels(_frame(), 120.0)
    assert len(calls) == 2


def test_an_odds_file_landing_recomputes_the_level(memo):
    """`book_over25` reads data/raw/football_data; a new download changes the
    market side of the comparison without touching the foundation."""
    calls, _ = memo
    fd = eng.FOOTBALL_DATA
    fd.mkdir(parents=True, exist_ok=True)
    (fd / "2627_SP1.csv").write_text("Date,HomeTeam,AwayTeam\n", encoding="utf-8")
    eng._market_levels(_frame(), 70.0)
    (fd / "2627_E0.csv").write_text("Date,HomeTeam,AwayTeam\n", encoding="utf-8")
    eng._market_levels(_frame(), 70.0)
    assert len(calls) == 2


def test_the_memo_keeps_one_file(memo):
    _, lam = memo
    eng._market_levels(_frame(), 70.0)
    lam.write_text("fecha,home,away,lh,la\n2026-10-19,valencia,betis,1.4,1.1\n",
                   encoding="utf-8")
    eng._market_levels(_frame(), 70.0)
    assert len(list(eng.CACHE_DIR.glob("market_level_*.json"))) == 1


def test_the_memo_does_not_delete_other_fingerprints(memo):
    """Two worktrees sharing data/processed/cache with different code fingerprints
    must not delete each other's memos (finding #2)."""
    eng._market_levels(_frame(), 70.0)
    other = eng.CACHE_DIR / "market_level_OTHER_FP_k70_99_2026-10-18.json"
    other.write_text("{}", encoding="utf-8")
    eng._market_levels(
        pd.DataFrame({"date": pd.to_datetime(["2026-10-20"])}),
        70.0,
    )
    assert other.exists(), "a memo from another fingerprint was deleted"


# ── readiness ────────────────────────────────────────────────────────────────
@pytest.fixture
def ready(monkeypatch):
    """api.main's readiness state, reset, with the model loads stubbed out."""
    import api.main as m

    loads = []
    frame = pd.DataFrame({"date": pd.to_datetime(["2026-10-18", "2026-10-19"])})
    monkeypatch.setattr(m, "_READY", None, raising=False)
    monkeypatch.setattr(m, "_READY_INFO", {}, raising=False)
    monkeypatch.setattr(m, "_LOAD", threading.Lock())
    monkeypatch.setattr(m, "data_version", lambda: 1.0)
    monkeypatch.setattr(m, "club_engine",
                        lambda: loads.append("engine") or (1, 2, frame))
    monkeypatch.setattr(m, "props_models", lambda: loads.append("props") or (4, 5))
    monkeypatch.setattr(m, "_RETRY_AT", 0.0)
    monkeypatch.setattr(eng, "_SERVING", None)
    # A reload re-warms the payloads from a thread. Stubbed, so that no test
    # reaches the real endpoints from a thread that outlives its monkeypatches.
    monkeypatch.setattr(m, "_warm_payloads", lambda: None)
    return m, loads


def test_the_models_load_once_and_then_cost_nothing(ready):
    m, loads = ready
    m._ready()
    m._ready()
    m._ready()
    assert loads == ["engine", "props"]


def test_a_request_arriving_mid_load_gets_a_503_not_a_queue(ready):
    """Four tabs opened on a cold API used to wait four times for the same
    load, every one of them past the client's 20 s abort."""
    m, _ = ready
    m._LOAD.acquire()
    try:
        with pytest.raises(HTTPException) as caught:
            m._ready()
    finally:
        m._LOAD.release()
    assert caught.value.status_code == 503
    assert caught.value.headers["Retry-After"] == "5"


def test_a_refresh_reloads_rather_than_serving_the_old_fit(ready, monkeypatch):
    """Warming at startup must not become process-lifetime state: the daily
    refresh moves the foundation's mtime and that is how it reaches the site."""
    m, loads = ready
    m._ready()
    monkeypatch.setattr(m, "data_version", lambda: 2.0)       # a refresh landed
    m._ready()
    assert _wait_for(lambda: m._READY == 2.0), "the new data never reached the site"
    assert loads == ["engine", "props", "engine", "props"]


def test_the_old_models_answer_while_the_new_ones_load(ready, monkeypatch):
    """A reload used to answer 503 to everybody until it ended: six minutes on
    2027-01-02, with the refresh still using the machine."""
    m, _ = ready
    old = m._models()
    go = threading.Event()
    new = ("new", [], old[2])
    fits = []
    monkeypatch.setattr(m, "club_engine", lambda: fits.append(1) or go.wait(5) and new)
    monkeypatch.setattr(m, "data_version", lambda: 2.0)
    assert m._models() is old
    assert m._models() is old, "a second visitor waited, or got a 503"
    assert m._props() == (4, 5)
    go.set()
    assert _wait_for(lambda: m._READY == 2.0)
    assert m._models() is new
    assert fits == [1], "more than one thread loaded the same data"


def test_a_visitor_who_checked_just_before_the_switch_does_not_load_again(ready, monkeypatch):
    """It saw the old version, and got the lock when the reload had just ended."""
    m, loads = ready
    m._ready()
    monkeypatch.setattr(m, "data_version", lambda: 2.0)

    class JustReleased:
        released = False

        def acquire(self, blocking=True):
            m._READY = 2.0                # the other thread finished in between
            return True

        def release(self):
            self.released = True

    lock = JustReleased()
    monkeypatch.setattr(m, "_LOAD", lock)
    assert m._ready() == 2.0
    assert _wait_for(lambda: lock.released), "the lock was never given back"
    assert loads == ["engine", "props"], "the same data was loaded twice"


def test_a_reload_gives_back_the_lock_it_took(ready, monkeypatch):
    """A thread outliving its test released the next one's lock (CI, 2027-01-02)."""
    m, _ = ready
    m._ready()
    monkeypatch.setattr(m, "data_version", lambda: 2.0)
    go, taken, other = threading.Event(), m._LOAD, threading.Lock()
    engine = m.club_engine
    monkeypatch.setattr(m, "club_engine", lambda: go.wait(5) and engine())
    m._ready()
    other.acquire()
    monkeypatch.setattr(m, "_LOAD", other)
    go.set()
    assert _wait_for(lambda: not taken.locked())
    assert other.locked()


def test_a_failed_reload_keeps_the_old_models_and_waits_to_retry(ready, monkeypatch):
    m, _ = ready
    old = m._models()
    tries = []

    def broken():
        tries.append(1)
        raise RuntimeError("half-written file")

    monkeypatch.setattr(m, "club_engine", broken)
    monkeypatch.setattr(m, "data_version", lambda: 2.0)
    assert m._models() is old
    assert _wait_for(lambda: m._RETRY_AT > 0 and not m._LOAD.locked())
    assert m._models() is old
    assert tries == [1], "every visitor started another fit of several minutes"


def test_a_player_model_that_fails_does_not_replace_one_that_works(monkeypatch):
    monkeypatch.setattr(eng, "_SERVING", None)
    eng.serve(("club 1",), ("team 1", "players 1"))
    eng.serve(("club 2",), ("team 2", None))
    assert eng.served_club() == ("club 2",)
    assert eng.served_props() == ("team 2", "players 1")


def test_a_reload_warms_the_payloads_again_but_the_first_load_does_not(ready, monkeypatch):
    """New data means new cache keys: without a second warm-up, the first
    visitors after each daily refresh paid every cold build the start-up had
    already paid once. The first load is the lifespan's to warm."""
    m, _ = ready
    warmed = threading.Event()
    monkeypatch.setattr(m, "_warm_payloads", warmed.set)
    m._ready()
    assert not warmed.wait(0.2), "the first load warmed; that is the lifespan's job"
    monkeypatch.setattr(m, "data_version", lambda: 2.0)
    m._ready()
    assert warmed.wait(5), "a reload did not warm the payloads"


def test_the_lifespan_loads_the_models_before_it_yields(monkeypatch):
    import api.main as m

    order = []
    monkeypatch.setattr(m, "_ready", lambda: order.append("ready"))
    monkeypatch.setattr(m, "_warm_payloads", lambda: order.append("payloads"))

    async def run():
        async with m.lifespan(m.app):
            order.append("serving")

    asyncio.run(run())
    assert order[0] == "ready", "the port opened before the models were loaded"
    assert "serving" in order


# ── /health is a probe, not a loader ─────────────────────────────────────────
def test_health_answers_while_the_models_are_loading(ready):
    """It must not go through `_models()`. That made the probe do the loading:
    503 for the two minutes of a cache-miss fit, and a container HEALTHCHECK on
    this route would kill the container mid-fit and restart the fit from zero."""
    m, loads = ready
    m._LOAD.acquire()
    try:
        out = m.health()
    finally:
        m._LOAD.release()
    assert out["status"] == "loading"
    assert out["ready"] is False
    assert loads == [], "/health triggered a model load"
    assert "matches" not in out, "it described models it has not loaded"


def test_health_answers_after_a_failed_start(ready, monkeypatch):
    """The lifespan swallows a warm-up failure so the server still starts; the
    probe has to survive it too, or there is no way to see what is wrong."""
    m, _ = ready

    def boom():
        raise RuntimeError("no foundation on disk")

    monkeypatch.setattr(m, "club_engine", boom)
    with pytest.raises(RuntimeError):
        m._ready()
    out = m.health()                       # must not raise
    assert out["status"] == "loading"
    assert out["ready"] is False


def test_health_describes_the_models_once_they_are_loaded(ready):
    m, _ = ready
    m._ready()
    out = m.health()
    assert out["status"] == "ok"
    assert out["ready"] is True
    assert out["matches"] == 2
    assert out["dataThrough"] == "2026-10-19"


def test_health_never_loads_even_when_it_could(ready):
    """A probe that loads is a probe that times out."""
    m, loads = ready
    for _ in range(3):
        m.health()
    assert loads == []


def test_a_failed_warm_up_still_lets_the_server_start(monkeypatch):
    """A start that cannot load the models must still answer /health, or there
    is no way to see what is wrong."""
    import api.main as m

    def boom():
        raise RuntimeError("no foundation on disk")

    monkeypatch.setattr(m, "_ready", boom)
    monkeypatch.setattr(m, "_warm_payloads", lambda: None)

    served = []

    async def run():
        async with m.lifespan(m.app):
            served.append(True)

    asyncio.run(run())
    assert served == [True]


# ── finding #4: a refresh landing mid-request ───────────────────────────────
def test_a_refresh_landing_mid_request_does_not_refit_in_line(ready, monkeypatch):
    """A refresh landing between _ready and club_engine used to make _ready see
    the old mtime and club_engine the new one, causing a full in-line refit."""
    m, loads = ready
    m._ready()
    monkeypatch.setattr(eng, "club_engine", lambda: pytest.fail("refitted in line"))
    assert m._models()[:2] == (1, 2)
    assert loads == ["engine", "props"]


# ── finding #7: _CACHE_LOCKS pruning ────────────────────────────────────────
def test_cache_locks_are_pruned_when_they_accumulate(monkeypatch):
    """Stale lock entries must not grow without bound."""
    import api.main as m

    monkeypatch.setattr(m, "_CACHE", {})
    monkeypatch.setattr(m, "_CACHE_LOCKS", {})
    monkeypatch.setattr(m, "_CACHE_GUARD", threading.Lock())
    monkeypatch.setattr(m, "_MAX_LOCKS", 5)

    for i in range(10):
        m._cached(("stale", i), lambda: {"v": i})

    assert len(m._CACHE_LOCKS) <= 10
    m._CACHE.clear()
    m._cached(("trigger-prune",), lambda: {"v": 99})
    assert len(m._CACHE_LOCKS) <= m._MAX_LOCKS + 1


# ── expired entries: serve the old copy while one thread rebuilds ────────────
@pytest.fixture
def cache(monkeypatch):
    """api.main's payload cache, empty, with a clock the test moves."""
    import api.main as m

    now = [1_000_000.0]
    monkeypatch.setattr(m, "_CACHE", {})
    monkeypatch.setattr(m, "_CACHE_LOCKS", {})
    monkeypatch.setattr(m, "_CACHE_GUARD", threading.Lock())
    monkeypatch.setattr(m.time, "time", lambda: now[0])
    return m, now


def _wait_for(predicate, timeout=5.0):
    import time as _t
    end = _t.monotonic() + timeout
    while _t.monotonic() < end:
        if predicate():
            return True
        _t.sleep(0.01)
    return False


def test_a_fresh_entry_is_served_without_a_build(cache):
    m, now = cache
    builds = []
    m._cached(("k",), lambda: builds.append(1) or {"v": 1})
    now[0] += m._TTL_SECONDS - 1
    assert m._cached(("k",), lambda: builds.append(2) or {"v": 2}) == {"v": 1}
    assert builds == [1]


def test_an_expired_entry_is_served_while_a_thread_rebuilds_it(cache):
    """The visitor after each ten-minute expiry used to pay the whole build,
    22 s for /track-record. Now that visitor gets the old copy at once."""
    m, now = cache
    m._cached(("k",), lambda: {"v": 1})
    now[0] += m._TTL_SECONDS + 1
    release = threading.Event()

    def slow_build():
        release.wait(5)
        return {"v": 2}

    assert m._cached(("k",), slow_build) == {"v": 1}, "the request waited for the build"
    # a second request during the rebuild neither waits nor starts another one
    assert m._cached(("k",), lambda: pytest.fail("a second rebuild started")) == {"v": 1}
    release.set()
    assert _wait_for(lambda: m._CACHE[("k",)][1] == {"v": 2}), "the rebuild never landed"


def test_a_failed_background_rebuild_keeps_the_old_copy(cache):
    m, now = cache
    m._cached(("k",), lambda: {"v": 1})
    now[0] += m._TTL_SECONDS + 1

    def broken():
        raise RuntimeError("source down")

    assert m._cached(("k",), broken) == {"v": 1}
    lock = m._cache_lock(("k",))
    assert _wait_for(lambda: not lock.locked()), "the failed rebuild kept its lock"
    assert m._CACHE[("k",)][1] == {"v": 1}


def test_an_entry_past_the_stale_limit_is_rebuilt_before_answering(cache):
    """A page nobody opened for hours must not show hours-old numbers."""
    m, now = cache
    m._cached(("k",), lambda: {"v": 1})
    now[0] += m._STALE_MAX_SECONDS + 1
    assert m._cached(("k",), lambda: {"v": 2}) == {"v": 2}
