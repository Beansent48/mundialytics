"""
Mundialytics HTTP API.

Serves the deployed club engine over JSON, so the web front end (web/) can
render fixtures and match analysis without importing pandas.

Run it:
    .venv/Scripts/python.exe -m uvicorn api.main:app --port 8000 --reload

The models are loaded in the lifespan below, before uvicorn reports ready, so
no page load pays for them: about five seconds with the joblib fit cache warm
and about two minutes when a change to the engine code has invalidated it. The
cache key folds in the data size, its last date and a hash of the engine code,
so it survives restarts and invalidates itself on either change.
"""
from __future__ import annotations

import os
import sys
import threading
import time
from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd  # noqa: E402
from fastapi import FastAPI, HTTPException, Query  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from api import catalogue as cat  # noqa: E402
from api.team_names import display_team  # noqa: E402
from api.engine import (  # noqa: E402
    club_engine, data_version, props_models, serve, served_club, served_props,
)
from mundialytics.props.player_props import likely_xi  # noqa: E402

# ── Model readiness ───────────────────────────────────────────────────────────
# `club_engine()` and `props_models()` are lru_cached on `data_version()` -- the
# foundation's mtime -- so the daily refresh reaches a running API without a
# restart. That is deliberate and stays. What is new is WHO pays for the load:
# it used to be the first request after a start or a refresh, measured at 25-55 s
# with the fit cache warm and 119 s without it, against a web client that aborts
# at 20 s and renders the timeout as a 404.
_LOAD = threading.Lock()
_READY: float | None = None
# After a failed reload, when to try again: a fit takes minutes of every core.
_RETRY_AFTER_S = 300.0
_RETRY_AT = 0.0
# what /health reports without touching a model function; set when a load lands
_READY_INFO: dict = {}


def _ready(version: float | None = None) -> float:
    """Make sure there are models to answer with. Returns their version.

    The first load blocks, and is normally the lifespan's. After that, new data
    never takes the site down: the models in use keep answering while one thread
    loads the new ones. Until 2027-01-02 a reload answered 503 to everybody, six
    minutes of it that morning, because the refresh was still using the machine.

    During the first load only one caller does the loading. Everyone who arrives while it is working
    gets a 503 with a Retry-After instead of a held connection: the old
    behaviour queued them all behind the same lru_cache lock, and a browser
    with four tabs open waited four times for nothing.
    """
    if version is None:
        version = data_version()
    if _READY == version:
        return version
    lock = _LOAD
    if _READY is not None:
        if time.monotonic() >= _RETRY_AT and lock.acquire(blocking=False):
            # Checked again under the lock: a reload that ended between the check
            # above and here has already loaded this, and a fit is not free.
            if _READY == version:
                lock.release()
            else:
                threading.Thread(target=_reload, args=(version, lock), daemon=True,
                                 name="reload-models").start()
        return _READY
    if not lock.acquire(blocking=False):
        raise HTTPException(
            503, "The model is still loading. Try again in a few seconds.",
            headers={"Retry-After": "5"},
        )
    try:
        if _READY != version:
            _load(version)
    finally:
        lock.release()
    return version


def _load(version: float) -> None:
    """Fit or fetch the models and switch to them. The caller holds `_LOAD`."""
    global _READY, _READY_INFO
    club = club_engine()
    serve(club, props_models())
    df = club[2]
    _READY_INFO = {"matches": int(len(df)), "dataThrough": str(df["date"].max())[:10]}
    _READY = version


def _reload(version: float, lock: threading.Lock) -> None:
    """Load new data in its own thread while the old models keep answering.

    The caller took `lock`; this gives back that one.
    """
    global _RETRY_AT
    t0 = time.perf_counter()
    try:
        _load(version)
        print(f"models reloaded in {time.perf_counter() - t0:.1f}s", flush=True)
    except Exception as exc:
        _RETRY_AT = time.monotonic() + _RETRY_AFTER_S
        print(f"reload failed, still serving the previous models: "
              f"{type(exc).__name__}: {str(exc)[:160]}", flush=True)
        return
    finally:
        lock.release()
    # New data means new cache keys, so every payload the start-up warmed is
    # cold again. Warm them once more instead of leaving that to the next
    # visitors. The first load is warmed by the lifespan.
    _warm_payloads()


def _models():
    """The club engine, teams and foundation — once the models are ready.

    They come from what was loaded, never from a cache keyed on the file: a
    refresh landing in between would mean a full in-line refit (finding #4).
    """
    _ready()
    return served_club()


def _props():
    """The team and player prop models — once the models are ready."""
    _ready()
    return served_props()


def _warm_payloads() -> None:
    """Prime the payload caches the matchday screen opens with.

    Not a model load: this is the pricing of every fixture in the next three
    weeks, the European Elo state and the track record — 12-15 s on a cold
    process, and fetched from the BROWSER by the matchday screen, where the
    client's 20 s abort applies. Runs in a thread once the server is ready, so
    nothing waits for it, and a failure is shrugged off: a cold cache is slow,
    not broken. SquadLab goes last: only its simulations need it.
    """
    from api import squadlab as sl

    today = date.today().isoformat()
    for name, call in (("calendar", lambda: fixtures_calendar(days_back=14, days_forward=21)),
                       ("day", lambda: fixtures_day(day=today)),
                       ("upcoming", lambda: upcoming(days=21)),
                       ("track record", track_record),
                       ("squadlab", sl.warm)):
        t0 = time.perf_counter()
        try:
            call()
            print(f"warmed {name} in {time.perf_counter() - t0:.1f}s", flush=True)
        except Exception as exc:
            print(f"could not warm {name}: {type(exc).__name__}: {str(exc)[:120]}", flush=True)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Load the models before uvicorn binds its port.

    Uvicorn runs the lifespan first and only then creates the listening socket,
    so everything paid here is paid by whoever started the server instead of by
    whoever opened the first page -- and on a joblib cache miss that is a
    two-minute fit, which belongs in a startup log line rather than in a page
    load the browser gives up on.
    """
    t0 = time.perf_counter()
    try:
        _ready()
        print(f"models ready in {time.perf_counter() - t0:.1f}s", flush=True)
    except Exception as exc:                 # a broken start must still serve /health
        print(f"warm-up failed ({type(exc).__name__}: {str(exc)[:160]}); "
              "the first request will pay it", flush=True)
    threading.Thread(target=_warm_payloads, daemon=True, name="warm-payloads").start()
    yield


app = FastAPI(
    title="Mundialytics API",
    version="0.1.0",
    description="Probabilistic football markets for the Big Five leagues.",
    lifespan=lifespan,
)

# Who may call this API from a browser.
#
# Development: the web front end runs on its own origin, and not always on 3000
# — a second session holding it pushes Next.js onto 3001 and every browser call
# then failed CORS while server-side calls kept working, which looks like a
# broken app rather than a busy port. Hence the regex over any local port; it
# echoes the caller's own origin, so allow_credentials still holds (a bare "*"
# would not).
#
# Deployment: that regex must not ship, and MUNDIALYTICS_CORS_ORIGINS is how it
# does not. The variable distinguishes three cases on purpose:
#
#   unset          development — localhost:3000 plus the any-local-port regex
#   set and empty  no cross-origin call is allowed at all. This is what the
#                  container sets, because the deployed site is ONE origin:
#                  Caddy serves the app and hands /engine/* to this API, so the
#                  browser never makes a cross-origin request to it.
#   a list         exactly those origins, comma-separated, and no regex. For a
#                  deployment that does end up calling the API from elsewhere.
def cors_config(value: str | None) -> tuple[list[str], str | None]:
    """(allowed origins, allowed-origin regex) for a MUNDIALYTICS_CORS_ORIGINS value."""
    if value is None:
        return (["http://localhost:3000", "http://127.0.0.1:3000"],
                r"http://(localhost|127\.0\.0\.1):\d+")
    return [o.strip() for o in value.split(",") if o.strip()], None


_cors_origins, _cors_regex = cors_config(os.environ.get("MUNDIALYTICS_CORS_ORIGINS"))

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_origin_regex=_cors_regex,
    allow_credentials=True,
    # POST is here for /squadlab/season, which carries the user's chosen eleven
    # in its body. Listing only GET silently blocked it in the browser while
    # every server-side call kept working, because CORS is a browser rule.
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


def _predict(home: str, away: str, competition: str):
    """The engine's prediction, or a stand-in price for a club it has never seen.

    An unknown name used to go straight to predict_match, which quietly prices
    it as team index 0 -- another club. Debutants are priced from last season's
    relegated clubs instead, the same as the pre-kickoff log does.
    """
    from mundialytics.serving.debutants import predict_match_or_proxy

    engine, teams, df = _models()
    try:
        # by the date, not the foundation: on matchday one it holds no match of
        # the new season, and the new season's clubs are what matters here.
        # `cat.serving_season` is the only definition of that, and whatever
        # writes the calendar snapshots reads it too -- this arithmetic used to
        # live here, where nothing else could agree with it.
        season = cat.serving_season()
        cal = cat.season_calendar(competition, season)
        current = (set(cal["home_team"]) | set(cal["away_team"])) if len(cal) else set()
        pred, _ = predict_match_or_proxy(engine, df, home, away, competition, season,
                                         current, known=set(teams))
        return pred
    except Exception:
        return None


def _fixture_payload(row, comp_slug: str, season: str, with_probs: bool) -> dict:
    """One fixture, in the shape the list screen renders.

    `probabilities` is null for a match already played: quoting a pre-match price
    next to a final score invites reading one as the other, and the settled
    prediction belongs on the match page where it can be compared properly.
    """
    played = pd.notna(row.home_goals) and pd.notna(row.away_goals)
    comp = cat.COMPETITIONS[comp_slug]
    payload = {
        "slug": cat.fixture_slug(row.home_team, row.away_team),
        "competition": comp_slug,
        "competitionName": comp["name"],
        "season": season,
        "matchday": int(row.matchday) if pd.notna(row.matchday) else None,
        "kickoff": row.date.date().isoformat() if pd.notna(row.date) else None,
        "home": display_team(row.home_team),
        "away": display_team(row.away_team),
        "homeSlug": cat.slugify(row.home_team),
        "awaySlug": cat.slugify(row.away_team),
        "played": bool(played),
        "score": (
            {"home": int(row.home_goals), "away": int(row.away_goals)} if played else None
        ),
        "probabilities": None,
    }
    if with_probs and not played:
        pred = _predict(row.home_team, row.away_team, comp["id"])
        if pred is not None:
            payload["probabilities"] = {
                "home": round(pred.p_home_win, 4),
                "draw": round(pred.p_draw, 4),
                "away": round(pred.p_away_win, 4),
            }
    return payload


@app.get("/health")
def health() -> dict:
    """Is this process alive, and are its models loaded?

    Answered from process state alone. It must never call `_models()`: that
    made the probe do the loading, so it answered 503 for as long as a load
    took and raised outright after a failed start — the opposite of what the
    lifespan promises ("a broken start must still serve /health"), and useless
    to the container HEALTHCHECK A2 plans to point here.

    The cases this really covers are the live ones, since during a *startup*
    fit the port is not bound at all (uvicorn runs the lifespan first, so a
    probe then gets a refused connection and A2 needs a healthcheck
    `start_period` regardless): a reload triggered by the daily refresh, a
    request arriving while another caller holds the load, and a start whose
    warm-up failed.

    So: 200 whenever the process is up. `ready` says whether the models are
    loaded, and `matches`/`dataThrough` describe them only once they are.
    Anything that needs real data out of this API — the web build guard in
    `web/scripts/require-api.mjs` — has to check `ready`, not just the status.
    """
    ready = _READY is not None
    return {
        "status": "ok" if ready else "loading",
        "ready": ready,
        "today": date.today().isoformat(),
        **_READY_INFO,
    }


@app.get("/catalogue")
def catalogue() -> list[dict]:
    """The domestic leagues the matchday browser offers.

    Named `/catalogue` rather than `/competitions`: that path belongs to the
    UEFA competitions, which is what the word means everywhere in the product.
    """
    _, _, df = _models()
    out = []
    for slug, meta in cat.COMPETITIONS.items():
        out.append(
            {
                "slug": slug,
                "name": meta["name"],
                "country": meta["country"],
                "type": meta["type"],
                "seasons": cat.seasons_for(df, meta["id"]),
                "currentSeason": cat.current_season(df, meta["id"]),
            }
        )
    return out



# Ninety fixtures priced on every page load is thirteen seconds of work for an
# answer that only changes when a match kicks off or new results land. The key
# carries the dataset's last date, so a refresh invalidates it without a deploy.
_CACHE: dict[tuple, tuple[float, dict]] = {}
_TTL_SECONDS = 600
# Past the TTL and up to this age, an entry is still served while a background
# thread rebuilds it. Without that, whoever arrived first after each ten-minute
# expiry paid the whole build: 22 s for /track-record, and 61 s while ClubElo was
# timing out. Older than this, the request waits for a fresh build as before, so
# a page nobody opened for hours does not show hours-old numbers.
_STALE_MAX_SECONDS = 3600
_CACHE_LOCKS: dict[tuple, threading.Lock] = {}
_CACHE_GUARD = threading.Lock()
_MAX_LOCKS = 128


def _cache_lock(key: tuple) -> threading.Lock:
    with _CACHE_GUARD:
        if len(_CACHE_LOCKS) > _MAX_LOCKS:
            live = set(_CACHE)
            for k in list(_CACHE_LOCKS):
                if k not in live:
                    del _CACHE_LOCKS[k]
        return _CACHE_LOCKS.setdefault(key, threading.Lock())


def _refresh_in_background(key: tuple, build, lock: threading.Lock) -> None:
    """Rebuild one entry off the request path; the caller already holds `lock`."""
    def run() -> None:
        try:
            _CACHE[key] = (time.time(), build())
        except Exception as exc:     # the stale entry stays; the next expiry tries again
            print(f"background refresh of {key[0]} failed: {type(exc).__name__}: "
                  f"{str(exc)[:120]}", flush=True)
        finally:
            lock.release()

    threading.Thread(target=run, daemon=True, name=f"refresh-{key[0]}").start()


def _cached(key: tuple, build):
    hit = _CACHE.get(key)
    if hit:
        age = time.time() - hit[0]
        if age < _TTL_SECONDS:
            return hit[1]
        if age < _STALE_MAX_SECONDS:
            lock = _cache_lock(key)
            # Busy means a rebuild is already running: serve the stale copy too.
            if lock.acquire(blocking=False):
                _refresh_in_background(key, build, lock)
            return hit[1]
    lock = _cache_lock(key)
    with lock:
        hit = _CACHE.get(key)
        if hit and time.time() - hit[0] < _TTL_SECONDS:
            return hit[1]
        value = build()
        _CACHE[key] = (time.time(), value)
        return value


@app.get("/fixtures/upcoming")
def upcoming(days: int = Query(8, ge=1, le=30)) -> dict:
    """What is about to be played across every covered league and UEFA, by day."""
    from api import european as eu

    _, _, df = _models()
    key = ("upcoming", days, str(df["date"].max())[:10], date.today().isoformat(),
           eu.fixtures_fingerprint())
    return _cached(key, lambda: _build_upcoming(df, days))


def _build_upcoming(df, days: int) -> dict:
    from api import european as eu

    window = cat.upcoming_window(df, days=days)
    fixtures = [
        _fixture_payload(r, r.competition, r.season, with_probs=True)
        for r in window.itertuples()
    ] if not window.empty else []

    today = date.today()
    for d in range(-1, days):
        fixtures.extend(eu.day_fixtures(today + timedelta(days=d)))

    if not fixtures:
        return {"days": [], "count": 0}

    by_day: dict[str, list[dict]] = {}
    for f in fixtures:
        by_day.setdefault(f["kickoff"] or "", []).append(f)

    return {
        "days": [
            {"date": d, "fixtures": items} for d, items in sorted(by_day.items()) if d
        ],
        "count": len(fixtures),
    }


@app.get("/match/{competition}/{fixture}")
def match(competition: str, fixture: str) -> dict:
    """Full analysis of one fixture, addressed the way its URL spells it."""
    meta = cat.COMPETITIONS.get(competition)
    if meta is None:
        raise HTTPException(404, f"Unknown competition: {competition}")
    _, _, df = _models()
    season = cat.current_season(df, meta["id"])
    cal = cat.trusted_calendar(meta["id"], season, df)
    if cal is None or cal.empty:
        raise HTTPException(404, "No calendar available")

    rows = [r for r in cal.itertuples()
            if cat.fixture_slug(r.home_team, r.away_team) == fixture]
    if not rows:
        raise HTTPException(404, f"Unknown fixture: {fixture}")
    row = rows[0]

    # the morning and lineup passes land on matchday: their logs' mtimes are in the
    # key so the page switches to the new price at once, not after the TTL
    from mundialytics.serving.logged_prediction import LINEUP_LOG, MORNING_LOG
    pass_v = tuple(int(f.stat().st_mtime) if f.exists() else 0 for f in (LINEUP_LOG, MORNING_LOG))
    key = ("match", competition, fixture, str(df["date"].max())[:10], pass_v)
    return _cached(key, lambda: _build_match(row, competition, meta, season, df))


def _scorers(pp, home: str, away: str, pred, n: int = 3) -> dict | None:
    """The likeliest scorers per side.

    Ranked, never as a yes/no: over 6,327 settled player-matches the model never
    once put anyone above 50%, so a yes/no read just returns the base rate. The
    ordering is where the skill is — the top pick scores 28.8% of the time,
    3.4x a starter drawn at random from the same eleven.
    """
    if pp is None:
        return None
    try:
        players = pp.predict_fixture(
            home, away, lam_home=pred.lambda_home, lam_away=pred.lambda_away
        )
    except Exception:
        return None
    if players is None or players.empty or "p_anytime_scorer" not in players.columns:
        return None

    out: dict[str, list[dict]] = {}
    for side in ("home", "away"):
        sub = players[players["side"] == side] if "side" in players else players.iloc[0:0]
        if sub.empty:
            continue
        # the likely eleven first (recent starts, then exp_min): exp_min is
        # minutes-when-featuring, not minutes
        # spread across the squad, so most of a 26-man list clears any threshold
        top = likely_xi(sub, 11).nlargest(n, "p_anytime_scorer")
        out[side] = [
            {
                "player": str(r.player),
                "p": round(float(r.p_anytime_scorer), 4),
                "minutes": int(r.exp_min),
            }
            for r in top.itertuples()
        ]
    return out or None


# Markets in the order the match page shows them: the ones a reader recognises
# lead, the long tail follows.
_MARKET_ORDER = ["corners", "yellows", "shots", "sot", "fouls", "booking_pts"]


def _stat_range(lam, disp, target: float = 0.5) -> dict | None:
    """The tightest integer band around the mode holding >= `target` of the mass.

    Built from the same Negative-Binomial (mean lam, variance disp*lam) the
    over/under prices use, so the headline range and the line breakdown tell one
    story rather than two. Returns {lo, hi, p} — the range and the probability
    the count lands inside it. `disp` <= ~1.1 falls back to Poisson.
    """
    import numpy as np
    from scipy.stats import nbinom, poisson

    if lam is None:
        return None
    lam = float(np.clip(float(lam), 0.2, 40.0))
    disp = float(disp) if disp and float(disp) > 0 else 1.0
    sd = (lam * max(disp, 1.0)) ** 0.5
    cap = int(lam + 8 * sd + 12)
    n = np.arange(cap + 1)
    if disp > 1.1:
        r = lam / (disp - 1.0)
        pmf = nbinom.pmf(n, r, 1.0 / disp)
    else:
        pmf = poisson.pmf(n, lam)
    s = float(pmf.sum())
    if s <= 0:
        return None
    pmf = pmf / s
    mode = int(pmf.argmax())
    lo = hi = mode
    total = float(pmf[mode])
    while total < target and (lo > 0 or hi < cap):
        left = float(pmf[lo - 1]) if lo > 0 else -1.0
        right = float(pmf[hi + 1]) if hi < cap else -1.0
        if right >= left:
            hi += 1
            total += right
        else:
            lo -= 1
            total += left
    return {"lo": int(lo), "hi": int(hi), "p": round(total, 4)}


# advanced-stat key (what the UI shows) -> team-props market (where dispersion lives)
_STAT_MARKET = {
    "shots": "shots", "shotsOnTarget": "sot", "corners": "corners",
    "fouls": "fouls", "yellows": "yellows",
}


def _expected_stats(pred, fx: dict | None) -> list[dict]:
    """Per-side expected shots/SoT/corners/fouls/cards, each with a most-probable
    range, read from the SAME source as the team-props card below it.

    The point estimate is the team-props lambda when that market is available:
    TeamPropsModel is the validated recipe we actually serve (rolling windows +
    EWMA, ASYM supremacy on the engine's lambdas, MLE-strengths prior, league
    level, running residual, referee), while the engine's own EventLambdaModel is
    rolling form + Elo and never sees the squad-value / lineup tilts. Taking the
    engine's number here showed one quantity twice with two different values on
    the same page. The engine's lambdas stay as the fallback (no props cache, or
    a market the props model dropped).

    EXCEPT where the number was logged before kick-off (`expected_from_log`, set
    by logged_prediction.as_prediction). Those stay exactly as logged: `fx` is
    recomputed today, so on a played match it has already seen the result, and
    substituting it would turn the record into hindsight. This is the same rule
    the 1X2 and O/U follow.

    The range wraps the point estimate with the team-props dispersion, so it
    reads as "≈13, most likely 10–15" rather than a bare number the eye can't
    calibrate.
    """
    vals = {
        "shots": (pred.expected_shots_home, pred.expected_shots_away),
        "shotsOnTarget": (pred.expected_sot_home, pred.expected_sot_away),
        "corners": (pred.expected_corners_home, pred.expected_corners_away),
        "fouls": (pred.expected_fouls_home, pred.expected_fouls_away),
        "yellows": (pred.expected_yellows_home, pred.expected_yellows_away),
    }
    logged = getattr(pred, "expected_from_log", frozenset())
    out = []
    for key, (h, a) in vals.items():
        market = _STAT_MARKET[key]
        mk = ((fx or {}).get(market) or {})
        disp = float(mk.get("dispersion") or 1.0)
        lh, la = mk.get("lambda_home"), mk.get("lambda_away")
        if {f"{market}_home", f"{market}_away"} <= logged:
            source = "logged"
        elif lh is not None and la is not None:
            h, a = float(lh), float(la)
            source = "team_props"
        else:
            source = "engine"
        out.append({
            "key": key, "source": source,
            "home": round(float(h), 1), "away": round(float(a), 1),
            "homeRange": _stat_range(h, disp), "awayRange": _stat_range(a, disp),
        })
    return out


def _team_props(fx: dict | None) -> list[dict] | None:
    if not fx:
        return None
    markets = []
    for key in _MARKET_ORDER:
        d = fx.get(key)
        if not d or "over" not in d:
            continue
        markets.append(
            {
                "key": key,
                "lambdaHome": d.get("lambda_home"),
                "lambdaAway": d.get("lambda_away"),
                "lambdaTotal": d.get("lambda_total"),
                # the headline: the range the match total most likely lands in
                "range": _stat_range(d.get("lambda_total"), d.get("dispersion") or 1.0),
                # each line carries its dominant side: a 26% over is a 74% under,
                # and showing only the over hides half the information
                "lines": [
                    {
                        "line": float(ln),
                        "over": round(float(p), 4),
                        "side": "over" if p >= 0.5 else "under",
                        "p": round(float(p if p >= 0.5 else 1 - p), 4),
                    }
                    for ln, p in d["over"].items()
                ],
            }
        )
    return markets or None


# The ESPN team boxscore, loaded once per data version like the timeline feed.
_TEAM_STATS: dict[str, pd.DataFrame] = {}


def _team_stats(df) -> pd.DataFrame:
    key = str(df["date"].max())[:10]
    cached = _TEAM_STATS.get(key)
    if cached is not None:
        return cached
    f = ROOT / "data/external/advanced/espn/espn_team_match_current.csv"
    ts = pd.DataFrame()
    if f.exists():
        try:
            ts = pd.read_csv(f, low_memory=False)
        except Exception:
            ts = pd.DataFrame()
    if len(ts) and {"date", "team"} <= set(ts.columns):
        ts = ts.copy()
        ts["fecha"] = pd.to_datetime(ts["date"], errors="coerce").dt.strftime("%Y-%m-%d")
        ts["eq"] = ts["team"].astype(str).str.lower()
    else:
        ts = pd.DataFrame()  # missing or old-schema file
    _TEAM_STATS.clear()  # only the current data version is ever needed
    _TEAM_STATS[key] = ts
    return ts


# (UI key, CSV column). Possession leads: it is the stat everyone reads first and
# the only one with no model counterpart, so it shows real-only, no range.
_ESPN_STAT_KEYS = [
    ("possession", "possession"), ("shots", "shots"), ("shotsOnTarget", "sot"),
    ("corners", "corners"), ("fouls", "fouls"), ("yellows", "yellows"),
]


def _actual_from_espn(row, df) -> dict | None:
    """Real team stats for a current-season match from the ESPN boxscore.

    Preferred over the foundation for matches ESPN covers: it is as fresh as the
    timeline (so the newest round shows stats the foundation has not ingested yet)
    and carries possession, which football-data never had. Keyed on date + team,
    exactly like the timeline, so the canonical names line up.
    """
    ts = _team_stats(df)
    if not len(ts):
        return None
    match_date = pd.to_datetime(getattr(row, "date", None), errors="coerce")
    if pd.isna(match_date):
        return None
    date_str = match_date.strftime("%Y-%m-%d")
    home_l, away_l = str(row.home_team).lower(), str(row.away_team).lower()
    day = ts[(ts["fecha"] == date_str) & (ts["eq"].isin([home_l, away_l]))]
    h, a = day[day["eq"] == home_l], day[day["eq"] == away_l]
    if h.empty or a.empty:
        return None
    hr, ar = h.iloc[0], a.iloc[0]
    stats = []
    for ui_key, col in _ESPN_STAT_KEYS:
        hv, av = hr.get(col), ar.get(col)
        if pd.isna(hv) or pd.isna(av):
            continue
        if ui_key == "possession":  # a percentage, not a count
            stats.append({"key": ui_key, "home": round(float(hv)), "away": round(float(av))})
        else:
            stats.append({"key": ui_key, "home": float(hv), "away": float(av)})
    if not stats:
        return None
    hg = int(row.home_goals) if pd.notna(row.home_goals) else 0
    ag = int(row.away_goals) if pd.notna(row.away_goals) else 0
    return {"goals": {"home": hg, "away": ag}, "stats": stats}


def _actual(row, meta: dict, season: str, df) -> dict | None:
    """The real match stats, when the foundation has ingested them.

    Kept separate from the score: the calendar settles a result the night it is
    played, but shots and cards arrive with the next data refresh, and inventing
    zeros in that window would grade the model against numbers nobody measured.
    ESPN's boxscore is tried first for the current season (fresher and with
    possession); the foundation covers older seasons ESPN's current file does not.
    """
    espn = _actual_from_espn(row, df)
    if espn is not None:
        return espn

    played = df[
        (df["competition"] == meta["id"])
        & (df["season"] == season)
        & (df["home_team"] == row.home_team)
        & (df["away_team"] == row.away_team)
    ]
    if played.empty:
        return None
    r = played.iloc[0]

    def pair(h, a):
        if pd.isna(r.get(h)) or pd.isna(r.get(a)):
            return None
        return {"home": float(r[h]), "away": float(r[a])}

    stats = {
        "shots": pair("home_shots", "away_shots"),
        "shotsOnTarget": pair("home_sot", "away_sot"),
        "corners": pair("home_corners", "away_corners"),
        "fouls": pair("home_fouls", "away_fouls"),
        "yellows": pair("home_yellow_cards", "away_yellow_cards"),
    }
    if all(v is None for v in stats.values()):
        return None
    return {
        "goals": {"home": int(r["home_goals"]), "away": int(r["away_goals"])},
        "stats": [
            {"key": k, "home": v["home"], "away": v["away"]}
            for k, v in stats.items()
            if v is not None
        ],
    }


# The player-match file is ~600k rows and reads from disk; load it once per data
# version, not once per match page. Keyed on the dataset's last date so a refresh
# rebuilds it without a deploy, exactly like the fixture cache above.
_PLAYER_ACTUALS: dict[str, pd.DataFrame] = {}


def _player_actuals(df) -> pd.DataFrame:
    key = str(df["date"].max())[:10]
    cached = _PLAYER_ACTUALS.get(key)
    if cached is not None:
        return cached
    from mundialytics.serving.track_record import _player_match_actuals

    pa = _player_match_actuals()
    if len(pa):
        pa = pa.copy()
        pa["fecha"] = pd.to_datetime(pa["fecha"], errors="coerce").dt.strftime(
            "%Y-%m-%d"
        )
        pa["eq"] = pa["equipo"].astype(str).str.lower()
    _PLAYER_ACTUALS.clear()  # only the current data version is ever needed
    _PLAYER_ACTUALS[key] = pa
    return pa


# The per-event timeline (minute, scorer, assist, card) lives in a separate ESPN
# file from the aggregated player-match one; load it once per data version too.
_MATCH_TIMELINE: dict[str, pd.DataFrame] = {}


def _timeline_events(df) -> pd.DataFrame:
    key = str(df["date"].max())[:10]
    cached = _MATCH_TIMELINE.get(key)
    if cached is not None:
        return cached
    f = ROOT / "data/external/advanced/espn/espn_player_events_current.csv"
    ev = pd.DataFrame()
    if f.exists():
        try:
            ev = pd.read_csv(f, low_memory=False)
        except Exception:
            ev = pd.DataFrame()
    if len(ev) and {"date", "team", "type_code", "minute_num"} <= set(ev.columns):
        ev = ev.copy()
        ev["fecha"] = pd.to_datetime(ev["date"], errors="coerce").dt.strftime("%Y-%m-%d")
        ev["eq"] = ev["team"].astype(str).str.lower()
    else:
        ev = pd.DataFrame()  # old-schema file has no minute-level source
    _MATCH_TIMELINE.clear()  # only the current data version is ever needed
    _MATCH_TIMELINE[key] = ev
    return ev


def _timeline(row, date_str: str, df) -> list[dict] | None:
    """Minute-ordered events for one match, when ESPN supplied the clock.

    Returns None when there is no per-event feed for this match, so the caller
    can fall back to the grouped summary. Own goals are credited to the side that
    benefited (so the running score reads true) and flagged, exactly as SofaScore
    shows them; the scorer named is the opponent who put it in.
    """
    ev = _timeline_events(df)
    if not len(ev):
        return None
    home_l, away_l = str(row.home_team).lower(), str(row.away_team).lower()
    day = ev[(ev["fecha"] == date_str) & (ev["eq"].isin([home_l, away_l]))]
    if day.empty:
        return None
    out = []
    for e in day.sort_values("minute_num", kind="stable").itertuples():
        side = "home" if str(e.eq) == home_l else "away"
        raw_assist = getattr(e, "assist", None)
        assist = "" if pd.isna(raw_assist) else str(raw_assist).strip()
        raw_min = getattr(e, "minute", None)
        out.append({
            "minute": "" if pd.isna(raw_min) else str(raw_min),
            "side": side,
            "type": str(e.type_code),
            "player": str(e.player),
            "assist": assist or None,
        })
    return out or None


def _events(row, meta: dict, season: str, df) -> dict | None:
    """Who scored, assisted and was booked.

    Two views of the same match. The grouped per-side summary is built from the
    settled player-match file the track record scores itself on, so it never
    claims an event the evaluator would not also count; that file has no event
    minutes and no per-player reds, so on its own it reads as a summary, not a
    clock. When it can, this also attaches a minute-ordered `timeline` from
    ESPN's per-event feed (goals, assists, penalties, own goals, cards), which
    the front end renders SofaScore-style; the grouped summary stays as the
    fallback for any match with no such feed. Goals with no attributed scorer —
    an own goal, or a name the source never mapped — are surfaced honestly as
    `unattributed` rather than hidden.
    """
    # Read date and score from the calendar row, not the foundation. The
    # foundation (football-data) lags ESPN by a matchday or two, so keying off it
    # left the freshest matches -- the ones most likely to be opened -- with
    # neither summary nor timeline even though ESPN already had every event.
    match_date = pd.to_datetime(getattr(row, "date", None), errors="coerce")
    if pd.isna(match_date):
        return None
    date_str = match_date.strftime("%Y-%m-%d")
    home_l, away_l = str(row.home_team).lower(), str(row.away_team).lower()
    home_goals = int(row.home_goals) if pd.notna(row.home_goals) else 0
    away_goals = int(row.away_goals) if pd.notna(row.away_goals) else 0

    pa = _player_actuals(df)
    day = (pa[(pa["fecha"] == date_str) & (pa["eq"].isin([home_l, away_l]))]
           if len(pa) else pa)

    def side(team_l: str, goals_scored: int) -> dict:
        s = day[day["eq"] == team_l] if len(day) else day
        if s.empty:
            # no per-player rows for this side (aggregate not ingested yet): stay
            # empty rather than fabricate `goals_scored` unattributed goals
            return {"goals": [], "assists": [], "yellows": [], "unattributed": 0}
        goals = sorted(
            (
                {"player": str(p.player), "count": int(p.goals)}
                for p in s[s["goals"] > 0].itertuples()
            ),
            key=lambda g: -g["count"],
        )
        assists = sorted(
            (
                {"player": str(p.player), "count": int(p.assists)}
                for p in s[s["assists"] > 0].itertuples()
            ),
            key=lambda a: -a["count"],
        )
        yellows = [str(p.player) for p in s[s["yellow_cards"] > 0].itertuples()]
        attributed = sum(g["count"] for g in goals)
        return {
            "goals": goals,
            "assists": assists,
            "yellows": yellows,
            "unattributed": max(0, int(goals_scored) - attributed),
        }

    home = side(home_l, home_goals)
    away = side(away_l, away_goals)
    timeline = _timeline(row, date_str, df)
    empty = (
        not any(home[k] or away[k] for k in ("goals", "assists", "yellows"))
        and not (home["unattributed"] or away["unattributed"])
        and not timeline
    )
    if empty:
        return None
    return {"home": home, "away": away, "timeline": timeline}


def _build_match(row, competition: str, meta: dict, season: str, df) -> dict:
    base = _fixture_payload(row, competition, season, with_probs=False)
    pred = _predict(row.home_team, row.away_team, meta["id"])
    if pred is None:
        raise HTTPException(503, "The model could not price this fixture")

    # A played match is graded against what was LOGGED before kick-off. The
    # engine in memory has been fitted on this match, so re-running it would
    # grade the model on its own homework. When the log holds the lambdas the
    # whole prediction is rebuilt from them; when it holds only the pick, that
    # pick is what gets graded and the page says the rest is recomputed.
    source = None
    if base["played"]:
        from mundialytics.serving.logged_prediction import as_prediction, find_logged

        logged = find_logged(row.home_team, row.away_team, row.date)
        if logged is None:
            source = {"kind": "recomputed"}
        else:
            source = logged.source()
            if logged.full:
                pred = as_prediction(logged, fallback=pred)

    # On matchday morning the morning pass (scripts/log_morning_pass.py) re-prices a
    # team's next match with the regulars likely still injured; in the last hour the
    # lineup pass (scripts/log_lineup_pass.py) re-prices it with the confirmed squads.
    # Upcoming pages show the latest of the two; played ones stay graded against the
    # first logged prediction above.
    lineup_pass = morning_pass = None
    if not base["played"]:
        from mundialytics.serving.logged_prediction import (
            as_prediction, find_lineup_pass, find_morning_pass)

        found = find_lineup_pass(row.home_team, row.away_team, row.date)
        if found is not None:
            lp, lineup_pass = found
            pred = as_prediction(lp, fallback=pred)
        else:
            found = find_morning_pass(row.home_team, row.away_team, row.date)
            if found is not None:
                mp, morning_pass = found
                pred = as_prediction(mp, fallback=pred)

    # Team-stat distributions once: they feed both the expected-stat ranges below
    # and the team-props card, so they must be ready before the payload is built.
    tp, pp = _props()
    fx = None
    if tp is not None:
        try:
            fx = tp.predict_fixture(
                row.home_team, row.away_team,
                lam_home=pred.lambda_home, lam_away=pred.lambda_away,
            )
        except Exception:
            fx = None

    # The score matrix is the object every other market is read from; sending it
    # whole lets the client show the correct-score grid without a second call.
    matrix = pred.score_matrix.iloc[:7, :7]

    # Headline that does NOT collapse to "1-1" for every fixture. The global modal
    # exact score is a true-but-useless number (product-Poisson always peaks on a
    # low draw); lead instead with the modal 1X2 outcome, the expected score, and
    # the most likely score *conditional on each outcome*. See
    # ScoreDistribution.most_likely_by_outcome.
    from mundialytics.statistical_core.distributions import ScoreDistribution
    _dist = ScoreDistribution(lambda_home=pred.lambda_home,
                              lambda_away=pred.lambda_away,
                              matrix=pred.score_matrix)
    _by_outcome = _dist.most_likely_by_outcome()
    _probs = {"home": pred.p_home_win, "draw": pred.p_draw, "away": pred.p_away_win}
    _modal = max(_probs, key=_probs.get)
    headline = {
        "modalOutcome": _modal,
        "modalOutcomeProbability": round(_probs[_modal], 4),
        "expectedScore": f"{round(pred.lambda_home)}-{round(pred.lambda_away)}",
        "likelyScore": _by_outcome[_modal]["score"],
        "byOutcome": {
            k: {"score": v["score"],
                "outcomeProbability": round(float(v["p_outcome"]), 4),
                "conditionalProbability": round(float(v["p_conditional"]), 4)}
            for k, v in _by_outcome.items()
        },
    }

    base["prediction"] = {
        "headline": headline,
        "probabilities": {
            "home": round(pred.p_home_win, 4),
            "draw": round(pred.p_draw, 4),
            "away": round(pred.p_away_win, 4),
        },
        "expectedGoals": {
            "home": round(pred.lambda_home, 2),
            "away": round(pred.lambda_away, 2),
        },
        "goals": {
            "over15": round(pred.p_over_15, 4),
            "over25": round(pred.p_over_25, 4),
            "over35": round(pred.p_over_35, 4),
            "under25": round(pred.p_under_25, 4),
            "btts": round(pred.p_btts, 4),
        },
        "scorelines": [
            {"score": i["score"], "p": round(i["probability"], 4)}
            for i in pred.top_scorelines[:8]
        ],
        "scoreMatrix": [[round(float(v), 5) for v in r] for r in matrix.values],
        "expectedStats": _expected_stats(pred, fx),
        "source": source,
        "lineupPass": lineup_pass,
        "morningPass": morning_pass,
    }

    base["scorers"] = _scorers(pp, row.home_team, row.away_team, pred)
    base["teamProps"] = _team_props(fx)
    base["actual"] = _actual(row, meta, season, df) if base["played"] else None
    base["events"] = _events(row, meta, season, df) if base["played"] else None
    return base


@app.get("/fixtures")
def fixtures(
    competition: str,
    season: str | None = None,
    matchday: int | None = None,
) -> dict:
    """One matchday of one competition."""
    meta = cat.COMPETITIONS.get(competition)
    if meta is None:
        raise HTTPException(404, f"Unknown competition: {competition}")
    _, _, df = _models()
    season = season or cat.current_season(df, meta["id"])

    cal = cat.trusted_calendar(meta["id"], season, df)
    if cal is None or cal.empty:
        raise HTTPException(404, f"No calendar for {meta['name']} {season}")

    rounds = sorted(int(m) for m in cal["matchday"].dropna().unique())
    if matchday is None:
        today = pd.Timestamp(date.today())
        pending = cal.loc[cal["date"] >= today, "matchday"]
        matchday = int(pending.min()) if len(pending) else rounds[-1]

    rows = cal[cal["matchday"] == matchday].sort_values("date")
    return {
        "competition": competition,
        "competitionName": meta["name"],
        "season": season,
        "matchday": matchday,
        "rounds": rounds,
        "fixtures": [
            _fixture_payload(r, competition, season, with_probs=True)
            for r in rows.itertuples()
        ],
    }

# ── Track record ───────────────────────────────────────────────────────────────
# The RPS ladder is a fixed measurement, written by scripts/benchmark_vs_bet365.py
# to a versioned file next to the code (with the hash of the predictions it
# scored). It changes when the model does, not when someone reloads the page, and
# it is never typed in by hand: the constant that used to live here said 0.2025
# for months after the deployed engine reached 0.2008.
BENCHMARK_JSON = ROOT / "web/data/benchmark_vs_bet365.json"


def _benchmark() -> dict | None:
    import json

    try:
        b = json.loads(BENCHMARK_JSON.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return {k: b[k] for k in ("sample", "window", "rows", "byLeague", "provenance") if k in b}


def _calibration() -> list[dict] | None:
    """Announced probability against observed frequency, from the walk-forward cache.

    Read from the deployed chain's own predictions rather than recomputed here:
    a calibration curve produced by different code than the one being graded is
    not a check, it is a second opinion.
    """
    p = ROOT / "data/processed/enriched/understat_xg/walkforward_preds_deployed.csv"
    if not p.exists():
        return None
    import numpy as np

    w = pd.read_csv(p)
    outcome = np.where(w.hg > w.ag, "home", np.where(w.hg < w.ag, "away", "draw"))
    y = np.concatenate([
        (outcome == "home").astype(float),
        (outcome == "draw").astype(float),
        (outcome == "away").astype(float),
    ])
    pr = np.concatenate([
        w["ph"].to_numpy(float), w["pd"].to_numpy(float), w["pa"].to_numpy(float)
    ])
    bins = []
    for lo in np.linspace(0, 0.9, 10):
        mask = (pr >= lo) & (pr < lo + 0.1)
        if mask.sum() > 200:
            bins.append({
                "announced": round(float(pr[mask].mean()), 4),
                "observed": round(float(y[mask].mean()), 4),
                "n": int(mask.sum()),
            })
    return bins or None


def _enhanced_cal() -> dict | None:
    from api.analytics import enhanced_calibration
    return enhanced_calibration()


@app.get("/track-record")
def track_record() -> dict:
    """Benchmark, calibration and the settled live log."""
    from mundialytics.serving.track_record import evaluate_log

    _, _, df = _models()
    key = ("track", str(df["date"].max())[:10])

    def build() -> dict:
        ev = evaluate_log(df)
        # Player markets are left out of this page on purpose: their accuracy is
        # dominated by the base rate (only 8.6% of starters score), so pooling
        # them would lift the headline without the model being any better.
        team = ev[~ev["es_jugador"]] if len(ev) and "es_jugador" in ev else ev
        live = None
        if len(team):
            by_market = (
                team.groupby("mercado_id")
                .agg(n=("acierto", "size"), hit=("acierto", "mean"),
                     announced=("confianza", "mean"))
                .reset_index()
                .sort_values("n", ascending=False)
            )
            live = {
                "count": int(len(team)),
                "matches": int(team["partido"].nunique()),
                "hitRate": round(float(team["acierto"].mean()), 4),
                "announced": round(float(team["confianza"].mean()), 4),
                "byMarket": [
                    {
                        "key": str(r.mercado_id),
                        "n": int(r.n),
                        "hitRate": round(float(r.hit), 4),
                        "announced": round(float(r.announced), 4),
                    }
                    for r in by_market.itertuples()
                ],
            }
        return {
            "benchmark": _benchmark(),
            "calibration": _calibration(),
            "live": live,
            "dataThrough": str(df["date"].max())[:10],
            "calibrationDetail": _enhanced_cal(),
        }

    return _cached(key, build)


# ── Analytics ─────────────────────────────────────────────────────────────────

@app.get("/analytics/decomposition")
def analytics_decomposition(team: str = Query(...)) -> dict:
    from api.analytics import decomposition
    _, _, df = _models()
    return decomposition(team, df)


@app.get("/analytics/errors")
def analytics_errors() -> dict:
    from api.analytics import prediction_errors
    _, _, df = _models()
    return prediction_errors(df)


@app.get("/analytics/team-profile")
def analytics_team_profile(team: str = Query(...)) -> dict:
    from api.analytics import team_profile
    engine, _, df = _models()
    # the Elo cache must be keyed on the data it is built from
    return team_profile(team, engine, df, _READY)


@app.get("/analytics/calibration")
def analytics_calibration() -> dict:
    from api.analytics import enhanced_calibration
    result = enhanced_calibration()
    if result is None:
        raise HTTPException(404, "Walk-forward predictions not available")
    return result


@app.get("/analytics/teams")
def analytics_teams() -> list[str]:
    """This season's teams, for the team selector.

    Every club since 2000 (Aachen first) made the selector open on a team
    with nothing to show. Older teams still answer through ?team= links.
    """
    _, teams, df = _models()
    cur = df[df["season"] == df["season"].max()]
    playing = set(cur["home_team"]) | set(cur["away_team"])
    return [t for t in teams if t in playing] or teams


# ── League forecast ────────────────────────────────────────────────────────────
def _league_cache_path(comp_id: str, season: str) -> Path:
    slug = f"{comp_id}_{season}".lower().replace(" ", "-").replace("/", "-")
    return ROOT / "data/processed/competition_cache" / f"live_{slug}.json"


@app.get("/league/{competition}")
def league(competition: str) -> dict:
    """Where the season stands and how it is likely to finish.

    The simulation costs ~20 seconds, so it is written to disk and keyed on how
    many matches the season has played: a page that only recomputes when a
    matchday lands opens instantly for everyone who is not the first visitor
    after a round, and is never stale for anyone.
    """
    import json

    meta = cat.COMPETITIONS.get(competition)
    if meta is None:
        raise HTTPException(404, f"Unknown competition: {competition}")

    _, _, df = _models()
    season = cat.current_season(df, meta["id"])
    played = int(((df["competition"] == meta["id"]) & (df["season"] == season)).sum())
    path = _league_cache_path(meta["id"], season)

    snap = None
    if path.exists():
        try:
            cached = json.loads(path.read_text(encoding="utf-8"))
            if cached.get("_n_played") == played:
                snap = cached
        except Exception:
            snap = None

    if snap is None:
        from mundialytics.statistical_core.competition import forecast_cache as fc

        try:
            snap = fc.build_live_snapshot(meta["id"], season, df, n_sims=10_000, root=ROOT)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
        except Exception as exc:
            raise HTTPException(503, f"Could not forecast: {str(exc)[:140]}") from exc
        snap["_n_played"] = played
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(snap, default=str), encoding="utf-8")
        except OSError:
            pass

    return _shape_league(snap, competition, meta, season)


def _shape_league(snap: dict, competition: str, meta: dict, season: str) -> dict:
    """Turn the engine's snapshot into the shape the page renders.

    Team names are title-cased here rather than in the client: the foundation
    stores them lower-case, and leaving that to the front end means every screen
    that forgets is the one that ships "real madrid".
    """
    probs = {p["team"]: p for p in snap["forecast"]["team_probs"]}
    standings = []
    for row in snap["standings"]:
        team = row["team"]
        p = probs.get(team, {})
        standings.append({
            "rank": int(row["rank"]),
            "team": display_team(team),
            "played": int(row["played"]),
            "won": int(row["won"]),
            "drawn": int(row["drawn"]),
            "lost": int(row["lost"]),
            "goalsFor": int(row["goals_for"]),
            "goalsAgainst": int(row["goals_against"]),
            "points": int(row["points"]),
            "pTitle": p.get("p_champion"),
            "pTop4": p.get("p_top4"),
            "pRelegation": p.get("p_relegation"),
            "expectedPoints": p.get("exp_points"),
        })

    pm = snap["forecast"]["position_matrix"]
    remaining = snap.get("fixtures", {}).get("remaining", []) or []

    return {
        "competition": competition,
        "competitionName": meta["name"],
        "season": season,
        "matchday": snap.get("matchday"),
        "remaining": snap.get("n_remaining", 0),
        "standings": standings,
        "positionMatrix": {
            "teams": [display_team(t) for t in pm["teams"]],
            "positions": pm["positions"],
            "values": pm["values"],
        },
        "upcoming": [
            {
                "home": display_team(f["home_team"]),
                "away": display_team(f["away_team"]),
                "date": str(f.get("date", ""))[:10],
                "pHome": f.get("p_home"),
                "pDraw": f.get("p_draw"),
                "pAway": f.get("p_away"),
                "slug": cat.fixture_slug(f["home_team"], f["away_team"]),
            }
            for f in remaining[:10]
        ],
    }

@app.get("/leagues")
def leagues() -> list[dict]:
    """One card per competition for the index page.

    Standings come straight from the foundation, which is instant. The title
    odds are read from the forecast cache only — never computed here. Five
    leagues at twenty seconds each would make an index page cost a minute and a
    half, so a league nobody has opened yet shows its table and fills in its
    probabilities the first time someone visits it.
    """
    import json

    _, _, df = _models()
    out = []
    for slug, meta in cat.COMPETITIONS.items():
        season = cat.current_season(df, meta["id"])
        rows = df[(df["competition"] == meta["id"]) & (df["season"] == season)]
        leader, favourite, p_title = None, None, None

        if len(rows):
            # points, then goal difference, then goals for — the same order the
            # forecast's standings use. Ranking on points alone broke ties
            # arbitrarily, and the index named a different leader than the
            # league page it linked to.
            table: dict[str, list[int]] = {}
            for r in rows.itertuples():
                if pd.isna(r.home_goals) or pd.isna(r.away_goals):
                    continue
                h, a = int(r.home_goals), int(r.away_goals)
                for team, gf, ga in ((r.home_team, h, a), (r.away_team, a, h)):
                    e = table.setdefault(team, [0, 0, 0])
                    e[0] += 3 if gf > ga else 1 if gf == ga else 0
                    e[1] += gf - ga
                    e[2] += gf
            if table:
                best = max(table.items(), key=lambda kv: tuple(kv[1]))
                leader = {"team": display_team(best[0]), "points": best[1][0]}

        cached = _league_cache_path(meta["id"], season)
        if cached.exists():
            try:
                snap = json.loads(cached.read_text(encoding="utf-8"))
                probs = snap.get("forecast", {}).get("team_probs", [])
                if probs:
                    top = max(probs, key=lambda p: p.get("p_champion", 0))
                    favourite = display_team(top["team"])
                    p_title = top.get("p_champion")
            except Exception:
                pass

        out.append({
            "slug": slug,
            "name": meta["name"],
            "country": meta["country"],
            "season": season,
            "played": int(len(rows)),
            "leader": leader,
            "favourite": favourite,
            "pTitle": p_title,
        })
    return out

# ── UEFA club competitions ─────────────────────────────────────────────────────
@app.get("/competitions")
def competitions_index() -> list[dict]:
    """The three UEFA competitions, with the favourite when one is on disk."""
    from api import european as eu

    out = []
    for slug, meta in eu.COMPETITIONS.items():
        year = eu.current_year()
        cached = eu._cache_path(meta["id"], year)
        favourite, p_champion, teams, played = None, None, None, None
        if cached.exists():
            try:
                import json

                snap = json.loads(cached.read_text(encoding="utf-8"))
                rows = [r for r in snap.get("standings", []) if r.get("champion")]
                if rows:
                    top = max(rows, key=lambda r: r["champion"])
                    favourite, p_champion = top["team"], top["champion"]
                teams, played = snap.get("teams"), snap.get("played")
            except Exception:
                pass
        out.append({
            "slug": slug,
            "name": meta["name"],
            "season": f"{year}/{str(year + 1)[2:]}",
            "favourite": favourite,
            "pChampion": p_champion,
            "teams": teams,
            "played": played,
        })
    return out


@app.get("/competition/{slug}")
def competition(slug: str, matchday: int | None = None) -> dict:
    """Round-by-round probabilities plus one matchday of the league phase."""
    from api import european as eu

    meta = eu.COMPETITIONS.get(slug)
    if meta is None:
        raise HTTPException(404, f"Unknown competition: {slug}")
    year = eu.current_year()

    try:
        fc = eu.forecast(meta["id"], year)
        phase = eu.league_phase_round(meta["id"], year, matchday)
    except Exception as exc:
        raise HTTPException(503, f"European layer unavailable: {str(exc)[:140]}") from exc

    return {
        "slug": slug,
        "name": meta["name"],
        "season": f"{year}/{str(year + 1)[2:]}",
        "teams": fc["teams"],
        "played": fc["played"],
        "leaguePhaseTotal": fc["leaguePhaseTotal"],
        "preDraw": fc["preDraw"],
        "simulations": fc["simulations"],
        "standings": fc["standings"],
        "phase": phase,
    }

# ── Awards ─────────────────────────────────────────────────────────────────────
def _award_cache_path(comp_id: str, season: str) -> Path:
    slug = f"{comp_id}_{season}".lower().replace(" ", "-").replace("/", "-")
    return ROOT / "data/processed/competition_cache" / f"scorers_{slug}.json"


@app.get("/awards/{competition}")
def awards(competition: str) -> dict:
    """The top-scorer race: who finishes as the league's leading scorer.

    Written to disk and keyed on how many matches the season has played, because
    walking ~350 remaining fixtures through the player model costs about half a
    minute. It recomputes when a matchday lands, and only then.
    """
    import json

    meta = cat.COMPETITIONS.get(competition)
    if meta is None:
        raise HTTPException(404, f"Unknown competition: {competition}")

    _, _, df = _models()
    season = cat.current_season(df, meta["id"])
    rows = df[(df["competition"] == meta["id"]) & (df["season"] == season)]
    n_played = int(len(rows))

    path = _award_cache_path(meta["id"], season)
    if path.exists():
        try:
            cached = json.loads(path.read_text(encoding="utf-8"))
            if cached.get("_nPlayed") == n_played:
                return cached
        except Exception:
            pass

    from mundialytics.serving import scorer_race as sr
    from mundialytics.serving.track_record import _player_match_actuals

    cal = cat.season_calendar(meta["id"], season)
    if cal.empty or rows.empty:
        raise HTTPException(404, "No calendar or results for this season")
    remaining = cal[~cal["completed"].astype(bool)]

    engine, _, _ = _models()
    _, pp = _props()
    if pp is None:
        raise HTTPException(503, "The player model is not available")

    def predict(home: str, away: str):
        try:
            return engine.predict_match(home, away, competition=meta["id"], neutral=False)
        except Exception:
            return None

    teams = set(rows["home_team"]) | set(rows["away_team"])
    goals = sr.goals_so_far(
        _player_match_actuals(), teams,
        since=str(rows["date"].min())[:10],
        until=str(pd.Timestamp.today())[:10],
    )
    rates = sr.remaining_rates(remaining, predict, pp.team_players_for_lambda)
    race = sr.simulate(goals, rates)

    leader = None
    if not race.empty:
        top_now = race.sort_values("goals", ascending=False).iloc[0]
        leader = {"player": str(top_now["player"]), "goals": int(top_now["goals"])}

    out = {
        "_nPlayed": n_played,
        "competition": competition,
        "competitionName": meta["name"],
        "season": season,
        "leader": leader,
        "inTheRace": int((race["pTopScorer"] > 0.005).sum()) if not race.empty else 0,
        "players": [
            {
                "player": str(r.player),
                "team": display_team(r.team),
                "goals": int(r.goals),
                "expected": float(r.expected),
                "p": float(r.pTopScorer),
            }
            for r in race.head(25).itertuples()
        ],
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(out, default=str), encoding="utf-8")
    except OSError:
        pass
    return out

# ── SquadLab ───────────────────────────────────────────────────────────────────


class DealRequest(BaseModel):
    """One slot's worth of candidates. Everything the deal depends on is here:
    the server keeps no draft state, so the same body always deals the same
    five cards and a different draft seed deals different ones."""

    seed: int = Field(ge=0, lt=2 ** 53)
    position: str
    # 0-10 the eleven, 11-17 the bench (the index only seeds the deal)
    index: int = Field(default=0, ge=0, le=17)
    reroll: int = Field(default=0, ge=0)
    # card ids already drafted; a man is removed with ALL of his cards
    taken: list[str] = Field(default_factory=list, max_length=18)
    competition: str | None = None


class SeasonRequest(BaseModel):
    squad: list[str] = Field(min_length=11, max_length=11)
    # the reserves: who replaces the banned, the injured and the tired. Optional
    # so an old client with no bench still plays (with nobody to bring on).
    bench: list[str] = Field(default_factory=list, max_length=7)
    # Draft vs Sandbox is only a build method now — both play the Champions.
    mode: str = "draft"
    # Omit for a fresh random draw; pass one to replay the same path.
    seed: int | None = None


class LeagueRequest(BaseModel):
    squad: list[str] = Field(min_length=11, max_length=11)
    bench: list[str] = Field(default_factory=list, max_length=7)
    competition: str
    replaced: str | None = None
    mode: str = "draft"
    seed: int | None = None


@app.get("/squadlab/pool")
def squadlab_pool(competition: str | None = None) -> dict:
    """Player pool for drafting. No competition or 'champions' → pan-European.
    A domestic slug (laliga, premier-league, ...) → that league's players."""
    from api import squadlab as sl

    if competition and competition != "champions":
        comp_name = sl.LEAGUE_COMP_SLUG.get(competition)
        if comp_name is None:
            raise HTTPException(400, f"Unknown competition: {competition}")
        data = sl.pool(comp_name)
        if not any(data["players"].values()):
            raise HTTPException(503, "No player profiles available")
        return {"competition": competition, "competitionName": comp_name,
                "maxRerolls": sl.MAX_REROLLS, **data,
                "benchSlots": sl.BENCH_SLOTS, "formations": sl.FORMATIONS,
                "roleWeights": sl.ROLE_WEIGHTS, "substatLabels": sl.SUBSTAT_LABELS}

    data = sl.champions_pool()
    if not any(data["players"].values()):
        raise HTTPException(503, "No player profiles available")
    return {"competition": "champions", "competitionName": "Champions League",
            "maxRerolls": sl.MAX_REROLLS, **data}


@app.post("/squadlab/deal")
def squadlab_deal(req: DealRequest) -> dict:
    """Five candidates for one slot, rolled against the card rarities.

    Not cached, and it does not need to be: the answer is a pure function of
    the body (~6ms), so a re-render, a reload or a second tab all get the same
    five cards back without anything being stored between requests.
    """
    from api import squadlab as sl

    if req.position not in sl.POSITIONS:
        raise HTTPException(400, f"Unknown position: {req.position}")
    if req.reroll > sl.MAX_REROLLS:
        raise HTTPException(400, f"At most {sl.MAX_REROLLS} rerolls per slot")

    data = sl.deal_slot(req.seed, req.position, req.index, req.reroll, req.taken,
                        competition=req.competition)
    if not data["candidates"]:
        raise HTTPException(503, "No cards available to deal")
    return data


@app.get("/picks/upcoming")
def picks_upcoming(day: str | None = None) -> dict:
    """The prediction game's questions for the next two days with football."""
    from datetime import date as _date

    from api import picks

    _, _, df = _models()
    try:
        start = _date.fromisoformat(day) if day else pd.Timestamp.now(tz=picks.TZ).date()
    except ValueError as exc:
        raise HTTPException(400, f"Bad date: {day}") from exc
    key = ("picks", start.isoformat(), str(df["date"].max())[:10], picks.log_stamp())
    return _cached(key, lambda: {"sets": picks.questions(df, start),
                                "next": picks.next_day(start)})


@app.get("/picks/results")
def picks_results(fixture: list[str] = Query(max_length=60)) -> dict:
    """The right answers for these matches, for whatever is already known.

    Not cached: it is asked only about matches that have ended and are still
    unsettled, and a cached "not yet" would hold the points back.
    """
    from api import picks

    _, _, df = _models()
    out: dict[str, dict] = {}
    for fid in fixture:
        comp, _, rest = fid.partition("/")
        season, _, slug = rest.partition("/")
        meta = cat.COMPETITIONS.get(comp)
        if meta is None or season not in cat.seasons_for(df, meta["id"]):
            continue
        cal = cat.season_calendar(meta["id"], season)
        row = next((r for r in cal.itertuples()
                    if cat.fixture_slug(r.home_team, r.away_team) == slug), None)
        if row is not None:
            out[fid] = picks.outcome(row, _actual(row, meta, season, df))
    return {"results": out}


@app.get("/squadlab/daily")
def squadlab_daily(day: str | None = None) -> dict:
    """The daily challenge: the same eighteen hands of cards for everyone.

    Today's and yesterday's only: yesterday's so that a draft that crosses
    midnight can still be checked, and never tomorrow's.
    """
    from datetime import date as _date

    from api import picks
    from api import squadlab as sl

    today = pd.Timestamp.now(tz=picks.TZ).date()
    try:
        target = _date.fromisoformat(day) if day else today
    except ValueError as exc:
        raise HTTPException(400, f"Bad date: {day}") from exc
    if target not in (today, today - timedelta(days=1)):
        raise HTTPException(400, "Only today's challenge can be played")
    data = sl.daily_hands(target.isoformat())
    if not data["hands"]:
        raise HTTPException(503, "No cards available to deal")
    return data


@app.get("/squadlab/specials")
def squadlab_specials() -> dict:
    """Every special card, for the album to show which ones are missing."""
    from api import squadlab as sl

    return sl.special_cards()


@app.get("/squadlab/duel/hands")
def squadlab_duel_hands(seed: int) -> dict:
    """One player's hands in a duel, rerolls included. The web app keeps the seed,
    and the hands not yet asked for, to itself."""
    from api import squadlab as sl

    data = sl.duel_hands(seed)
    if not data["hands"]:
        raise HTTPException(503, "No cards available to deal")
    return data


class DuelSide(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    xi: list[str] = Field(min_length=11, max_length=11)
    bench: list[str] = Field(default_factory=list, max_length=7)


class DuelRequest(BaseModel):
    home: DuelSide
    away: DuelSide
    seed: int = Field(ge=0)


@app.post("/squadlab/duel")
def squadlab_duel(req: DuelRequest) -> dict:
    """One match between two drafted squads, played to a winner."""
    from api import squadlab as sl

    try:
        return sl.play_duel(req.home.model_dump(), req.away.model_dump(), req.seed)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.get("/squadlab/historic")
def squadlab_historic(pool: str = "campeones", seed: int = 7) -> dict:
    """A Champions League of sides from any era, rated by their real ClubElo.

    Deterministic in (pool, seed): the same link replays the same tournament.
    """
    from api import squadlab as sl

    try:
        return sl.play_historic(pool, seed)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


class CardsRequest(BaseModel):
    # a full squad: the eleven and the seven reserves
    cards: list[str] = Field(min_length=1, max_length=18)


@app.post("/squadlab/cards")
def squadlab_cards(req: CardsRequest) -> dict:
    """The catalogue's own version of these cards, by id.

    The web app scores a finished run (achievements, album) on what a card IS,
    not on what the browser says it is. An unknown id is a 400: a squad with one
    in it was not drafted here.
    """
    from api import squadlab as sl

    found = sl.resolve_cards(req.cards)
    if len(found) != len(req.cards):
        raise HTTPException(400, "The squad has a card the catalogue does not know")
    return {"cards": [sl._card_entry(c) for c in found]}


@app.post("/squadlab/season")
def squadlab_season(req: SeasonRequest) -> dict:
    """Play the whole Champions League once with the chosen eleven and bench.

    Not cached: the squad is the user's and each playthrough takes a random slot
    in the draw, so there is no key that would ever be hit twice.
    """
    from api import squadlab as sl

    try:
        return sl.play_champions(req.squad, seed=req.seed, bench_names=req.bench)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(503, f"Could not play the Champions: {str(exc)[:180]}") from exc


@app.get("/squadlab/league/teams")
def squadlab_league_teams(competition: str = Query(...)) -> dict:
    """The teams in a domestic league with their AD-model strength ranking."""
    from api import squadlab as sl

    try:
        teams = sl.league_teams(competition)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    if not teams:
        raise HTTPException(404, f"No teams found for {competition}")
    return {"competition": competition, "teams": teams}


@app.post("/squadlab/league")
def squadlab_league(req: LeagueRequest) -> dict:
    """Play a full domestic season with the chosen eleven replacing a real club."""
    from api import squadlab as sl

    try:
        return sl.play_league(
            req.squad,
            req.competition,
            replaced=req.replaced,
            seed=req.seed,
            bench_names=req.bench,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(503, f"Could not play the league: {str(exc)[:180]}") from exc


class MonteCarloRequest(BaseModel):
    squad: list[str] = Field(min_length=11, max_length=11)
    bench: list[str] = Field(default_factory=list, max_length=7)
    mode: str = "draft"
    seed: int | None = None
    n: int = Field(default=200, ge=10, le=500)
    competition: str | None = None
    replaced: str | None = None


# One Monte Carlo at a time, and no more than this long: it is pure CPU under the
# GIL, so three at once would each take three times as long and slow every other
# endpoint with them.
MC_BUDGET_S = 12.0
MC_QUEUE_S = 10.0
_MC_SLOT = threading.Semaphore(1)


@app.post("/squadlab/montecarlo")
def squadlab_montecarlo(req: MonteCarloRequest) -> dict:
    """Run up to N simulations and return probability distributions.

    `n` in the answer is how many were played before the time budget ran out.
    With another one running this waits its turn briefly, then answers 429.

    Without `competition` it runs the Champions League; with one it runs a
    domestic league season.
    """
    from api import squadlab as sl

    if not _MC_SLOT.acquire(timeout=MC_QUEUE_S):
        raise HTTPException(429, "Another simulation is running; try again shortly",
                            headers={"Retry-After": "15"})
    try:
        if req.competition:
            return sl.monte_carlo_league(
                req.squad,
                req.competition,
                bench_names=req.bench,
                replaced=req.replaced,
                n=req.n,
                narrative_seed=req.seed,
                budget_s=MC_BUDGET_S,
            )
        return sl.monte_carlo_champions(
            req.squad,
            bench_names=req.bench,
            n=req.n,
            narrative_seed=req.seed,
            budget_s=MC_BUDGET_S,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(503, f"Monte Carlo failed: {str(exc)[:180]}") from exc
    finally:
        _MC_SLOT.release()


@app.get("/fixtures/day")
def fixtures_day(day: str | None = None) -> dict:
    """One calendar day, grouped by competition.

    Grouping happens here rather than in the client so every screen that shows a
    day shows it in the same order — the catalogue's order, which is the one the
    rest of the product uses.
    """
    from datetime import date as _date

    _, _, df = _models()
    try:
        target = _date.fromisoformat(day) if day else _date.today()
    except ValueError as exc:
        raise HTTPException(400, f"Bad date: {day}") from exc

    # The European fixtures live in their own files, so their freshness has to
    # be in the key too: without it a result that landed in Europe would never
    # push the cached day aside.
    from api import european as eu

    key = ("day", target.isoformat(), str(df["date"].max())[:10], eu.fixtures_fingerprint())
    return _cached(key, lambda: _build_day(df, target))


def _build_day(df, target) -> dict:
    from api import european as eu

    rows = cat.window(df, target, target)
    groups: dict[str, list[dict]] = {}
    for r in rows.itertuples():
        payload = _fixture_payload(r, r.competition, r.season, with_probs=True)
        groups.setdefault(r.competition, []).append(payload)

    # Europe is kept in its own catalogue rather than merged into cat.COMPETITIONS:
    # ten places in this file read that dict and assume a big-five foundation, a
    # trusted calendar and a match page, none of which hold for a UEFA tie.
    euro: dict[str, list[dict]] = {}
    for item in eu.day_fixtures(target):
        euro.setdefault(item["competition"], []).append(item)

    return {
        "date": target.isoformat(),
        "count": sum(len(v) for v in groups.values()) + sum(len(v) for v in euro.values()),
        # catalogue order, not dictionary order: the leagues always line up the
        # same way whichever day you land on, with Europe after them
        "competitions": [
            {
                "slug": slug,
                "name": cat.COMPETITIONS[slug]["name"],
                "country": cat.COMPETITIONS[slug]["country"],
                "fixtures": groups[slug],
            }
            for slug in cat.COMPETITIONS
            if slug in groups
        ] + [
            {
                "slug": slug,
                "name": eu.COMPETITIONS[slug]["name"],
                "country": "EU",
                "fixtures": euro[slug],
            }
            for slug in eu.COMPETITIONS
            if slug in euro
        ],
    }



def _merge_counts(*sources: dict) -> dict:
    """Add up per-day fixture counts. The strip counts matches, not leagues."""
    out: dict[str, int] = {}
    for src in sources:
        for day, n in (src or {}).items():
            out[str(day)] = out.get(str(day), 0) + int(n)
    return dict(sorted(out.items()))


@app.get("/fixtures/calendar")
def fixtures_calendar(days_back: int = Query(7, ge=0, le=30),
                      days_forward: int = Query(14, ge=1, le=60)) -> dict:
    """How many fixtures each nearby day holds, for the date strip."""
    from datetime import date as _date, timedelta as _td

    _, _, df = _models()
    today = _date.today()
    start, end = today - _td(days=days_back), today + _td(days=days_forward)
    from api import european as eu

    key = ("calendar", start.isoformat(), end.isoformat(), str(df["date"].max())[:10],
           eu.fixtures_fingerprint())
    return _cached(key, lambda: {
        "today": today.isoformat(),
        "from": start.isoformat(),
        "to": end.isoformat(),
        "counts": _merge_counts(cat.day_counts(df, start, end),
                                eu.day_counts(start, end)),
    })
