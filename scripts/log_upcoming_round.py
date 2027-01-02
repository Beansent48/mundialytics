from __future__ import annotations

"""Log predictions for matches that have NOT been played yet — a real track record.

WHY THIS EXISTS. The app's "Track record en vivo" was fed by a button that had to
be clicked every week, and it could only ever see matches ALREADY in the
foundation (matchdays are derived from played results). The consequence, found on
2026-08-26: all 430 logged rows were written on 2026-07-23 for matches played
2026-05-23/24 — two months late — by an engine fitted on the full foundation,
i.e. trained on the very matches it was "predicting". Retroactive AND in-sample:
not a track record at all, on the one page whose purpose is to show reliability.

This script fixes the root cause. It pulls the FORWARD fixture list from
fixturedownload (the same source already used for the European competitions),
maps team names through data/curated/fixture_team_aliases.csv, and logs
predictions only for fixtures whose kickoff is still in the future. The engine is
fitted on the foundation, which by construction holds only played matches — so a
prediction written here is genuinely pre-match and genuinely out-of-sample.

Run weekly, before the round kicks off:
    .venv/Scripts/python.exe scripts/log_upcoming_round.py
    .venv/Scripts/python.exe scripts/log_upcoming_round.py --days 10 --dry-run
"""

import argparse
import io
import sys
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mundialytics.statistical_core.prediction_engine import (  # noqa: E402
    DEPLOYED_CLUB_ENGINE_KWARGS, PredictionEngine)
from mundialytics.statistical_core.dynamic_lines import GOAL_TOTAL_LINES, TEAM_GOAL_LINES  # noqa: E402
from mundialytics.statistical_core.distributions import (  # noqa: E402
    probability_for_count_line, scoreline_distribution)

from mundialytics.props.half_time import HalfTimeModel  # noqa: E402
from mundialytics.utils import atomic_to_csv  # noqa: E402
from mundialytics.ratings.elo import EloConfig, EloRater  # noqa: E402

FOUND = ROOT / "data/processed/foundation_big5_multi_season.csv"
ALIASES = ROOT / "data/curated/fixture_team_aliases.csv"
PRED_LOG = ROOT / "data/processed/logs/predictions_log.csv"
LOG_KEYS = ["season", "jornada", "partido", "mercado", "ambito", "linea"]
COVERAGE_JSON = ROOT / "data/processed/logs/coverage_last.json"

# Every fixture this run was responsible for, as (partido, fecha). Filled while
# the window is built -- BEFORE any skipping -- so a fixture dropped for any
# reason (unknown team, unresolved club, a predict error, a source outage) is
# still owed a prediction and the coverage check at the end catches it.
EXPECTED: list[tuple[str, str]] = []
# Leagues whose calendar could not be fetched this run.
MISSING_SOURCES: list[str] = []
# Exit codes (update_season treats any non-zero as a failed step):
EXIT_UNCOVERED = 3     # a fixture in the window has no pre-kickoff prediction
EXIT_NO_CALENDAR = 4   # a league's calendar was unavailable in season
SLUGS = {"epl": "Premier League", "la-liga": "LaLiga", "serie-a": "Serie A",
         "bundesliga": "Bundesliga", "ligue-1": "Ligue 1"}


def fetch_fixtures_espn(year: int) -> pd.DataFrame:
    """Forward fixtures from ESPN, in the shape fetch_fixtures returns.

    fixturedownload stopped answering for all five leagues on 2026-09-04, which
    silently took the whole pre-kickoff log with it: no fixtures, no
    predictions, and the track record simply stops growing without anything
    looking broken. ESPN answers the season in one request per league.

    It publishes no round number, so `jornada` is each club's own count of
    fixtures -- see providers/espn_fixtures. That can sit one off the official
    round when a match has been rearranged; it is a grouping label, and the
    fixtures themselves are exact.
    """
    from mundialytics.providers.espn_fixtures import fetch_season_fixtures

    season = f"{year}-{year + 1}"
    rows = []
    for comp in SLUGS.values():
        fx = fetch_season_fixtures(comp, season, root=ROOT)
        if fx.empty:
            print(f"  {comp}: ESPN sin datos")
            MISSING_SOURCES.append(comp)
            continue
        out = pd.DataFrame({
            "date": fx["date"], "competition": comp,
            "jornada": fx["matchday"], "home": fx["home_team"],
            "away": fx["away_team"], "played": fx["completed"].astype(bool),
            "kickoff": fx["kickoff_utc"],
            "event_id": fx["match_id"].astype(str).str.replace("espn_", "", regex=False),
        })
        print(f"  {comp}: {len(out)} partidos ({int(out.played.sum())} jugados)")
        rows.append(out)
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


REFEREE_HORIZON_DAYS = 4


def espn_referee(r) -> str | None:
    """The referee ESPN lists for an upcoming fixture, or None.

    Leagues name referees a few days out and ESPN's summary carries them in
    gameInfo.officials, so only fixtures inside REFEREE_HORIZON_DAYS are asked.
    In practice it fills them only after the match (0 of 69 upcoming fixtures on
    2027-01-01), so the team props price a league-typical referee. Before wiring
    another source read docs/tfg/registro/2027-01-01-arbitro-premier.md: in the
    EPL the referee made the served cards model worse."""
    eid = getattr(r, "event_id", None)
    kick = getattr(r, "kickoff", None)
    if not eid or pd.isna(eid) or kick is None or pd.isna(kick):
        return None
    if pd.Timestamp(kick) - pd.Timestamp.now(tz="UTC") > timedelta(days=REFEREE_HORIZON_DAYS):
        return None
    try:
        from mundialytics.providers.espn_fixtures import ESPN_LEAGUE_CODES, espn_json
        code = ESPN_LEAGUE_CODES.get(r.competition)
        if not code:
            return None
        s = espn_json(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{code}/summary?event={eid}",
                      timeout=20, tries=2)
    except Exception:
        return None
    for o in (s.get("gameInfo", {}) or {}).get("officials", []) or []:
        if str((o.get("position") or {}).get("name", "")).lower() == "referee" or o.get("order") == 1:
            return str(o.get("fullName") or o.get("displayName") or "").strip() or None
    return None


ESPN_UEFA_CODES = {"champions": "uefa.champions", "europa": "uefa.europa",
                   "conference": "uefa.europa.conf"}


def _build_uefa_event_lookup(
    horizon: pd.Timestamp,
    resolver=None,
) -> dict[tuple[str, str, str], tuple[str, str]]:
    """ESPN scoreboard → {(date_str, home_lower, away_lower): (event_id, kickoff_utc)}.

    One scoreboard request per UEFA competition (cached for the year), filtered
    to matches up to *horizon*.  Keys use the same resolver as the European loop
    so the names match.  Returns an empty dict on any failure — the prediction
    still runs without a referee.
    """
    from mundialytics.providers.espn_fixtures import fetch_scoreboard_events
    from datetime import date as dt_date

    def canon(name: str) -> str:
        if resolver is not None:
            r = resolver(name)
            if r:
                return r.lower()
        return name.strip().lower()

    lookup: dict[tuple[str, str, str], tuple[str, str]] = {}
    today = dt_date.today()
    hi = horizon.date() if hasattr(horizon, "date") else today
    for comp, code in ESPN_UEFA_CODES.items():
        try:
            events = fetch_scoreboard_events(code, today, hi, timeout=30, tries=2)
        except Exception:
            continue
        for ev in events:
            eid = str(ev.get("id", ""))
            d = str(ev.get("date", ""))[:10]
            kick = str(ev.get("date", ""))
            comps = ev.get("competitions", [{}])
            c = comps[0] if comps else {}
            teams = c.get("competitors", [])
            home = next((t for t in teams if t.get("homeAway") == "home"), {})
            away = next((t for t in teams if t.get("homeAway") == "away"), {})
            h_name = canon(str(home.get("team", {}).get("displayName", "")))
            a_name = canon(str(away.get("team", {}).get("displayName", "")))
            if eid and h_name and a_name:
                lookup[(d, h_name, a_name)] = (eid, kick)
    return lookup


def _euro_referee(event_id: str, kickoff: str, comp: str) -> str | None:
    """Referee for a UEFA match, from ESPN summary API.

    Same logic as espn_referee() but takes an explicit event_id + ESPN code
    instead of needing a row with those attributes.
    """
    if not event_id:
        return None
    try:
        kick_ts = pd.Timestamp(kickoff)
    except Exception:
        return None
    if kick_ts - pd.Timestamp.now(tz="UTC") > timedelta(days=REFEREE_HORIZON_DAYS):
        return None
    code = ESPN_UEFA_CODES.get(comp)
    if not code:
        return None
    try:
        from mundialytics.providers.espn_fixtures import espn_json
        s = espn_json(
            f"https://site.api.espn.com/apis/site/v2/sports/soccer/{code}/summary?event={event_id}",
            timeout=20, tries=2)
    except Exception:
        return None
    for o in (s.get("gameInfo", {}) or {}).get("officials", []) or []:
        if str((o.get("position") or {}).get("name", "")).lower() == "referee" or o.get("order") == 1:
            return str(o.get("fullName") or o.get("displayName") or "").strip() or None
    return None


def _iso(ts) -> str:
    """A kick-off as ISO-8601 UTC, or "" when the source gave none."""
    return "" if ts is None or pd.isna(ts) else pd.Timestamp(ts).strftime("%Y-%m-%dT%H:%MZ")


def fetch_fixtures(year: int) -> pd.DataFrame:
    """Forward fixture list for the five domestic leagues.

    ESPN first, fixturedownload behind it: see fetch_fixtures_espn for why.
    """
    try:
        fx = fetch_fixtures_espn(year)
        if len(fx):
            return fx
    except Exception as exc:
        print(f"  ESPN fallo ({str(exc)[:60]}), probando fixturedownload")

    alias = dict(pd.read_csv(ALIASES).itertuples(index=False, name=None))
    rows = []
    for slug, comp in SLUGS.items():
        url = f"https://fixturedownload.com/download/{slug}-{year}-UTC.csv"
        try:
            r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
            if r.status_code != 200 or len(r.text) < 500:
                print(f"  {slug}: no publicado todavia (HTTP {r.status_code})")
                continue
            r.encoding = "utf-8"
            f = pd.read_csv(io.StringIO(r.text))
        except Exception as exc:
            print(f"  {slug}: FALLA {str(exc)[:70]}")
            continue
        f["date"] = pd.to_datetime(f["Date"], dayfirst=True, errors="coerce")
        f["kickoff"] = f["date"].dt.tz_localize("UTC")   # the file is the -UTC one
        f["competition"] = comp
        f["jornada"] = pd.to_numeric(f.get("Round Number"), errors="coerce")
        f["home"] = f["Home Team"].map(alias)
        f["away"] = f["Away Team"].map(alias)
        f["played"] = f["Result"].astype(str).str.contains(r"\d+\s*-\s*\d+", regex=True)
        miss = sorted(set(f.loc[f.home.isna(), "Home Team"])
                      | set(f.loc[f.away.isna(), "Away Team"]))
        if miss:
            print(f"  {slug}: sin alias -> {miss} (esos partidos se omiten)")
        rows.append(f.dropna(subset=["home", "away", "date"]))
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


# Player markets: the model's column -> (log market name, line). `ambito` carries
# the player, since the log's schema has no column of its own for one.
# Deliberately NOT every market the model exposes. Settled over 120 real
# matches, the average confidence per market was: 2+ goals 99.3%, shots 2.5
# 91.0%, assist 93.9%, scorer 92.4%, yellow 86.0%, shots 1.5 82.2%. The high
# ones are almost all "NO" — a given player usually does not score — so being
# right 99% of the time on "he will not score twice" is the base rate, not skill.
# Logging those would lift the track record's headline accuracy from ~65% to
# ~80% without the model being any better, which is padding. Kept: the four
# where the call carries information; dropped: 2+ goals and shots over 2.5.
PLAYER_MARKETS = {
    "p_anytime_scorer":  ("jug_goleador", ""),
    "p_2plus_goals":     ("jug_2goles", ""),
    "p_shots_over_1_5":  ("jug_tiros", 1.5),
    "p_shots_over_2_5":  ("jug_tiros", 2.5),
    "p_assist":          ("jug_asistencia", ""),
    "p_yellow":          ("jug_amarilla", ""),
}
# 2+ goals and shots over 2.5 were priced by the model and understood by the
# evaluator -- which already carries a `jug_2goles` branch and a "2+ goles"
# label -- but the logger never wrote them, so neither had ever been measured.
# That is the booking-points shape again: a number computed, shown, and never
# scored. Settling all five leagues is what made writing them worth anything.
# Only the likely XI. The model returns 26-29 players a side, and `exp_min` is
# minutes-when-featuring rather than minutes-per-fixture spread over the squad:
# 22 Barcelona players clear 45, which cannot be a starting eleven. Ranking by
# exp_min and taking the top 11 is the honest read of "who probably starts".
PLAYERS_PER_TEAM = 11


def _load_player_props():
    """The cached PlayerPropsModel — fitted on Understat history already on disk.

    Worth being precise about the dependency: PREDICTING needs no new data (the
    model is already fitted on 620k player-match rows). Only SETTLEMENT needs the
    current season's player stats, which Understat has not published yet. That is
    a temporary gap in a source that has published every season since 2014 — not
    the booking-points situation, where the data sat on disk for years and the
    evaluator simply never read it.
    """
    import glob

    import joblib
    files = sorted(glob.glob(str(ROOT / "data/processed/cache/props_models_*.joblib")))
    if not files:
        # update_season prunes the fitted-model caches right before this step, so
        # an unattended run never found one here and logged no player market at
        # all between 2026-09-05 and 2026-09-17. Fit it instead, through the same
        # function the app uses, so the cache key and the squads match what the
        # site serves (and the app then starts warm).
        print("  player props: sin cache -> ajustando como la app...", flush=True)
        try:
            if str(ROOT) not in sys.path:
                sys.path.insert(0, str(ROOT))
            from api.engine import props_models
            _, pp = props_models()
        except Exception as exc:
            print(f"  player props: no se pudo ajustar ({str(exc)[:60]})")
            return None
        print("  player props: OK (recien ajustado)" if pp is not None
              else "  player props: el ajuste no trae modelo de jugador")
        return pp
    try:
        _, pp = joblib.load(files[-1])
    except Exception as exc:
        print(f"  player props: cache ilegible ({str(exc)[:50]})")
        return None
    if pp is None:
        print("  player props: el cache no trae modelo de jugador")
        return pp

    # The cache is written by the app, not by this script, so it can predate the
    # latest squad refresh. That matters here more than anywhere: these rows are
    # the pre-kickoff track record, and a squad a transfer window out of date
    # logs markets for players who have left.
    try:
        from mundialytics.identity.current_squads import squads_fingerprint
        live = squads_fingerprint()
    except Exception:
        live = ""
    cached = getattr(pp, "_squads_fp", "")
    if not cached:
        print("  player props: OJO, el cache se ajusto SIN plantillas actuales "
              "(abre la app una vez para regenerarlo)")
    elif live and cached != live:
        print(f"  player props: OJO, plantillas del cache ({cached}) != actuales ({live}) "
              "-- abre la app una vez para regenerarlo")
    else:
        print("  player props: OK (plantillas al dia)")
    return pp


def player_rows(pp, base: dict, team: str, lam: float, ref_dev: float | None = None) -> list[dict]:
    """Per-player markets for one side of a fixture (`ref_dev`: the referee's
    card deviation when ESPN already names him -- moves the yellow card only)."""
    try:
        out = pp.team_players_for_lambda(team, float(lam), ref_dev=ref_dev)
    except Exception:
        return []
    if out is None or out.empty:
        return []
    from mundialytics.props.player_props import likely_xi
    out = likely_xi(out, PLAYERS_PER_TEAM)
    rows = []
    for r in out.itertuples(index=False):
        for col, (mk, line) in PLAYER_MARKETS.items():
            p = getattr(r, col, None)
            if p is None or pd.isna(p):
                continue
            p = float(p)
            rows.append({**base, "mercado": mk, "ambito": str(r.player),
                         "linea": line, "prob": round(p, 4),
                         "seleccion": "SI" if p >= 0.5 else "NO"})
    return rows


def european_rows(year: int, horizon: pd.Timestamp, now: pd.Timestamp,
                  stamp: str, season: str, tp=None) -> list[dict]:
    """Pre-kickoff predictions for upcoming UCL/UEL/UECL ties.

    The European layer prices off ClubElo rather than the domestic engine — it
    is the only cross-league scale, and its Elo->goals constants were calibrated
    on 1,000 real European matches. Ratings come from the locally-advanced table
    (ratings/clubelo_local.py), so this keeps working while the ClubElo API is
    down.

    Clubs the rating table cannot cover are skipped, never guessed.
    """
    from mundialytics.statistical_core.competition.european import (
        FD_SLUG, build_euro_event_context, fetch_current_elo,
        fetch_season_fixtures, load_calibration,
        load_event_calibration, make_resolver, predict_euro_events)
    from mundialytics.statistical_core.distributions import scoreline_distribution

    try:
        elo = fetch_current_elo(ROOT)
        calib = load_calibration(ROOT)
    except Exception as exc:
        # keep going: the fixtures are still owed predictions, and walking
        # them records each one as uncovered instead of silently skipping Europe
        print(f"  europa sin ratings: {str(exc)[:70]}")
        elo, calib = {}, {"c": 0.0, "hfa": 0.0, "b": 0.0}
    ev_calib = load_event_calibration(ROOT)
    resolver = make_resolver(elo.keys())
    # The European model is Elo + calibration, so that pair is its fingerprint.
    import hashlib
    import json
    euro_fp = "euro-" + hashlib.sha256(json.dumps(
        {"calib": calib, "elo": sorted(elo.items())}, default=str).encode()).hexdigest()[:8]
    local = ROOT / "data/processed/clubelo_local.csv"
    elo_asof = (str(pd.read_csv(local)["last_updated"].max())[:10]
                if local.exists() else "")
    htm = HalfTimeModel()
    c, hfa, b = calib["c"], calib["hfa"], calib["b"]

    euro_ctxs: dict[str, object] = {}
    if tp is not None:
        for comp_key in FD_SLUG:
            ctx = build_euro_event_context(ROOT, tp=tp, competition=comp_key)
            if ctx is not None:
                euro_ctxs[comp_key] = ctx
        if euro_ctxs:
            print(f"  contexto europeo enriquecido para {list(euro_ctxs)}")

    uefa_eid_lookup = _build_uefa_event_lookup(horizon, resolver=resolver)
    if uefa_eid_lookup:
        print(f"  ESPN UEFA lookup: {len(uefa_eid_lookup)} partidos mapeados")

    rows: list[dict] = []
    n_euro_refs = 0
    for comp, slug in FD_SLUG.items():
        fx = fetch_season_fixtures(ROOT, comp, year)
        if fx is None or fx.empty:
            continue
        fx = fx.copy()
        fx["date"] = pd.to_datetime(fx["Date"], dayfirst=True, errors="coerce")
        fx["played"] = fx["Result"].astype(str).str.contains(r"\d+\s*-\s*\d+", regex=True)
        up = fx[(~fx.played) & (fx.date > now) & (fx.date <= horizon)]
        if up.empty:
            continue
        skipped = []
        n_before = len(rows)
        for _, row in up.iterrows():
            # explicit column names: fixturedownload's headers contain spaces,
            # so itertuples renames them positionally (_1, _2, ...) and the
            # indices shift whenever the file's layout changes
            h_raw, a_raw = row["Home Team"], row["Away Team"]
            rnd = row.get("Round Number")
            r_date = row["date"]
            EXPECTED.append((f"{str(h_raw).lower()} vs {str(a_raw).lower()}",
                             f"{r_date:%Y-%m-%d}"))
            h, a = resolver(str(h_raw)), resolver(str(a_raw))
            if not h or not a or h not in elo or a not in elo:
                skipped.append(f"{h_raw} vs {a_raw}")
                continue
            d400 = (elo[h] - elo[a]) / 400.0
            lam_h = float(np.exp(c + hfa + b * d400))
            lam_a = float(np.exp(c - b * d400))
            dist = scoreline_distribution(lam_h, lam_a, max_goals=10, normalize=True)
            label = f"{str(h_raw).lower()} vs {str(a_raw).lower()}"
            base = dict(logged_at=stamp, season=season,
                        jornada=int(rnd) if pd.notna(rnd) else 0,
                        partido=label, fecha=f"{r_date:%Y-%m-%d}",
                        home=str(h_raw).lower(), away=str(a_raw).lower(),
                        kickoff_utc=_iso(r_date.tz_localize("UTC") if r_date.tzinfo is None
                                         else r_date.tz_convert("UTC")),
                        train_cutoff=elo_asof, model_fp=euro_fp,
                        lambda_home=round(lam_h, 6), lambda_away=round(lam_a, 6),
                        p_home=round(dist.p_home_win, 4), p_draw=round(dist.p_draw, 4),
                        p_away=round(dist.p_away_win, 4))
            trio = {"1": dist.p_home_win, "X": dist.p_draw, "2": dist.p_away_win}
            pick = max(trio, key=trio.get)
            rows.append({**base, "mercado": "1X2", "ambito": "Total", "linea": "",
                         "prob": round(trio[pick], 4), "seleccion": pick})
            for gl in GOAL_TOTAL_LINES:
                pr = float(dist.total_goals_probability(gl, "over"))
                rows.append({**base, "mercado": "Goles", "ambito": "Total", "linea": gl,
                             "prob": round(pr, 4),
                             "seleccion": "OVER" if pr >= 0.5 else "UNDER"})
            for team_lam, amb in [(lam_h, "Local"), (lam_a, "Visitante")]:
                for gl in TEAM_GOAL_LINES:
                    pr = float(probability_for_count_line(team_lam, gl, "over"))
                    rows.append({**base, "mercado": "Goles", "ambito": amb, "linea": gl,
                                 "prob": round(pr, 4),
                                 "seleccion": "OVER" if pr >= 0.5 else "UNDER"})
            paths = htm.predict_ht_ft(lam_h, lam_a)
            bestp = max(paths, key=paths.get)
            rows.append({**base, "mercado": "ht_ft", "ambito": "Total", "linea": "",
                         "prob": round(paths[bestp], 4), "seleccion": bestp})
            ht = htm.predict_half_time(lam_h, lam_a)
            ht_trio = {"1": ht["p_home"], "X": ht["p_draw"], "2": ht["p_away"]}
            hp = max(ht_trio, key=ht_trio.get)
            rows.append({**base, "mercado": "ht_1x2", "ambito": "Total", "linea": "",
                         "prob": round(ht_trio[hp], 4), "seleccion": hp})
            for ln, pr in ht["over"].items():
                rows.append({**base, "mercado": "ht_goles", "ambito": "Total", "linea": ln,
                             "prob": round(float(pr), 4),
                             "seleccion": "OVER" if pr >= 0.5 else "UNDER"})
            if ev_calib:
                e_ctx = euro_ctxs.get(comp)
                euro_ref = None
                eid_key = (f"{r_date:%Y-%m-%d}", h.lower(), a.lower())
                eid_hit = uefa_eid_lookup.get(eid_key)
                if eid_hit:
                    euro_ref = _euro_referee(eid_hit[0], eid_hit[1], comp)
                    if euro_ref:
                        n_euro_refs += 1
                for mk, dd in predict_euro_events(
                        elo[h], elo[a], ev_calib,
                        home=h, away=a, euro_ctx=e_ctx,
                        referee=euro_ref).items():
                    for ln, pr in dd.get("over", {}).items():
                        rows.append({**base, "mercado": mk, "ambito": "Total", "linea": ln,
                                     "prob": round(float(pr), 4),
                                     "seleccion": "OVER" if pr >= 0.5 else "UNDER"})
        print(f"  {comp:12s} {len(up):3d} partidos -> {len(rows)-n_before} predicciones"
              + (f"  (omitidos {len(skipped)}: {skipped[:3]})" if skipped else ""))
    if n_euro_refs:
        print(f"  arbitros UEFA identificados: {n_euro_refs}")
    return rows


def main() -> None:
    args = _parse_args()
    _log(args)
    raise SystemExit(check_coverage(args))


def _parse_args():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=8, help="ventana hacia delante")
    ap.add_argument("--dry-run", action="store_true", help="no escribe el log")
    ap.add_argument("--year", type=int, default=None, help="temporada fixturedownload")
    ap.add_argument("--skip-europe", action="store_true", help="solo ligas domesticas")
    ap.add_argument("--skip-players", action="store_true", help="omitir props de jugador")
    return ap.parse_args()


def _log(args) -> None:
    now = pd.Timestamp.now()
    year = args.year or (now.year if now.month >= 7 else now.year - 1)
    print(f"fixtures {year}/{year+1}, ventana {args.days} dias desde {now:%Y-%m-%d %H:%M}")

    season = f"{year}-{year+1}"
    stamp = now.isoformat(timespec="seconds")

    fx = fetch_fixtures(year)
    if fx.empty:
        print("Sin fixtures domesticos.")
        return _europe_only(args, year, now, stamp, season)

    horizon = now + timedelta(days=args.days)
    # Compare against the real kick-off, not the day: `date` is midnight, so a
    # match tonight looked already started and was never logged on its own day.
    now_utc = pd.Timestamp.now(tz="UTC")
    if "kickoff" in fx:
        kickoff = pd.to_datetime(fx["kickoff"], errors="coerce", utc=True)
    else:
        kickoff = pd.Series(pd.NaT, index=fx.index, dtype="datetime64[ns, UTC]")
    upcoming = (kickoff > now_utc) & (kickoff <= now_utc + timedelta(days=args.days))
    upcoming = upcoming.where(kickoff.notna(), (fx.date > now) & (fx.date <= horizon))
    fx = fx.assign(kickoff=kickoff)
    up = fx[(~fx.played) & upcoming.astype(bool)].sort_values("date")
    print(f"\npartidos por jugar en la ventana: {len(up)}")
    if up.empty:
        # An international break empties the league window but not Europe's,
        # so this must not return before the European ties are logged.
        print("Nada domestico dentro de la ventana.")
        return _europe_only(args, year, now, stamp, season)
    for c, g in up.groupby("competition"):
        js = sorted(set(g.jornada.dropna().astype(int)))
        print(f"  {c:16s} {len(g):3d} partidos  jornada(s) {js}")
    EXPECTED.extend((f"{r.home} vs {r.away}", f"{r.date:%Y-%m-%d}")
                    for r in up.itertuples(index=False))

    # engine fitted on PLAYED matches only -> predictions are genuinely pre-match
    df = pd.read_csv(FOUND, low_memory=False)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    print(f"\nmotor: ajustando sobre {len(df):,} partidos jugados "
          f"(hasta {df.date.max():%Y-%m-%d})...", flush=True)
    elo = EloRater(EloConfig(season_reset_fraction=0.40))
    elo.fit(df)
    # Single source of truth (prediction_engine.DEPLOYED_CLUB_ENGINE_KWARGS) so
    # the logged track record is built with exactly what the app serves.
    eng = PredictionEngine(**DEPLOYED_CLUB_ENGINE_KWARGS)
    eng.fit(df, elo_history=pd.DataFrame(elo.history))
    # The market level is NOT loaded by fit() (the app's fit is cached to disk and
    # would carry a stale one), so every caller sets it. The lineup and morning
    # passes get it through club_engine(); this logger fits its own engine, and
    # without this line the log would quote a different price from the site --
    # which is the one thing that would make the track record meaningless.
    if DEPLOYED_CLUB_ENGINE_KWARGS.get("market_level_shift"):
        try:
            from mundialytics.features.market_level import market_level_detail
            k = float(DEPLOYED_CLUB_ENGINE_KWARGS["market_level_shift"].get("k", 70.0))
            det = market_level_detail(df, None, k=k)
            eng.set_market_levels({c: m for c, (_, m) in det.items()})
            if det:
                # n is printed because this correction can only ever weaken
                # SILENTLY: if the log stopped carrying lambda_home/away, n would
                # fall and nothing else would complain.
                for c, (n, m) in sorted(det.items()):
                    print(f"  nivel de mercado  {c:16s} x{m:.4f}  "
                          f"(n={n}, {n / (n + k):.0%} de fuerza)")
            else:
                print("  nivel de mercado: sin datos, lambdas intactas")
        except Exception as exc:
            print(f"  nivel de mercado no disponible, lambdas intactas: {exc}")
    known = set(df.home_team) | set(df.away_team)
    # Provenance on every row: which model, trained up to when. With the lambdas
    # and the full 1X2 the whole score matrix can be rebuilt from the log, so a
    # played match can show what was actually said before kick-off.
    from mundialytics.serving.provenance import model_fingerprint, train_cutoff
    prov = dict(train_cutoff=train_cutoff(df),
                model_fp=model_fingerprint(df, DEPLOYED_CLUB_ENGINE_KWARGS))
    print(f"  huella del modelo {prov['model_fp']} (corte {prov['train_cutoff']})")

    htm = HalfTimeModel()   # stateless: a scaling of the lambdas above

    tp = None
    try:
        from mundialytics.props import TeamPropsModel
        from mundialytics.props import team_props as _tp_mod
        _saved_xf = _tp_mod.CROSS_FEAT.copy()
        _tp_mod.CROSS_FEAT = {}
        try:
            tp = TeamPropsModel().fit(df, root=ROOT)
        finally:
            _tp_mod.CROSS_FEAT = _saved_xf
        print("  team props: OK")
    except Exception as exc:
        print(f"  team props no disponibles ({str(exc)[:60]}) — solo 1X2/Goles")

    pp = None
    if not args.skip_players:
        pp = _load_player_props()

    # A club new to the Big Five has no history until its first match reaches
    # the foundation; it is priced from last season's relegated clubs instead of
    # being skipped (see serving/debutants.py and experiment_debutant_proxy.py).
    from mundialytics.serving.debutants import predict_match_or_proxy
    season_teams = {c: set(g.home) | set(g.away) for c, g in fx.groupby("competition")}

    rows, skipped = [], []
    n_referees = 0
    for r in up.itertuples(index=False):
        try:
            p, stand_in = predict_match_or_proxy(
                eng, df, r.home, r.away, r.competition, season,
                season_teams.get(r.competition, set()), known=known)
        except Exception as exc:
            skipped.append(f"{r.home} vs {r.away} ({str(exc)[:40]})")
            continue
        if stand_in:
            print(f"  debutante: {r.home} vs {r.away} -> sustituto {stand_in}")
        # Team props BEFORE the row is built, so the logged expectation can carry
        # the lambdas we actually price with (tp_*) next to the engine's (exp_*).
        # They are different models: exp_* is the engine's EventLambdaModel
        # (rolling form + Elo), tp_* is TeamPropsModel, which beats it out of
        # sample in all five markets, 5/5 seasons
        # (scripts/validate_expected_stats_source.py). exp_* is kept and
        # unchanged -- it has been logged since 2026-09-14 and rewriting its
        # meaning would break every drift series built on it.
        referee, fxp = None, None
        if tp is not None:
            try:
                referee = espn_referee(r)
                n_referees += referee is not None
                fxp = tp.predict_fixture(r.home, r.away, referee=referee,
                                         lam_home=p.lambda_home, lam_away=p.lambda_away)
            except Exception:
                fxp = None
        tp_cols = {}
        for key, market in (("shots", "shots"), ("sot", "sot"), ("corners", "corners"),
                            ("fouls", "fouls"), ("yellows", "yellows")):
            d = (fxp or {}).get(market) or {}
            for side in ("home", "away"):
                v = d.get(f"lambda_{side}")
                if v is not None:
                    tp_cols[f"tp_{key}_{side}"] = round(float(v), 3)
        base = dict(logged_at=stamp, season=season,
                    jornada=int(r.jornada) if pd.notna(r.jornada) else 0,
                    partido=f"{r.home} vs {r.away}", fecha=f"{r.date:%Y-%m-%d}",
                    home=r.home, away=r.away,
                    kickoff_utc=_iso(r.kickoff), **prov,
                    lambda_home=round(p.lambda_home, 6), lambda_away=round(p.lambda_away, 6),
                    # the level is inside the lambdas; the next level has to
                    # take it out again or it would measure itself
                    mkt_level=round(eng._market_level(r.competition), 6),
                    p_home=round(p.p_home_win, 4), p_draw=round(p.p_draw, 4),
                    p_away=round(p.p_away_win, 4),
                    stand_in="; ".join(f"{t}={'+'.join(v)}" for t, v in stand_in.items()),
                    **{f"exp_{k}_{side}": round(float(getattr(p, f"expected_{k}_{side}")), 3)
                       for k in ("shots", "sot", "corners", "fouls", "yellows")
                       for side in ("home", "away")},
                    **tp_cols)
        trio = {"1": p.p_home_win, "X": p.p_draw, "2": p.p_away_win}
        pick = max(trio, key=trio.get)
        rows.append({**base, "mercado": "1X2", "ambito": "Total", "linea": "",
                     "prob": round(trio[pick], 4), "seleccion": pick})
        dist = scoreline_distribution(p.lambda_home, p.lambda_away, max_goals=10,
                                      normalize=True)
        for gl in GOAL_TOTAL_LINES:
            pr = float(dist.total_goals_probability(gl, "over"))
            rows.append({**base, "mercado": "Goles", "ambito": "Total", "linea": gl,
                         "prob": round(pr, 4),
                         "seleccion": "OVER" if pr >= 0.5 else "UNDER"})
        for team_lam, amb in [(p.lambda_home, "Local"), (p.lambda_away, "Visitante")]:
            for gl in TEAM_GOAL_LINES:
                pr = float(probability_for_count_line(team_lam, gl, "over"))
                rows.append({**base, "mercado": "Goles", "ambito": amb, "linea": gl,
                             "prob": round(pr, 4),
                             "seleccion": "OVER" if pr >= 0.5 else "UNDER"})

        # Half-time markets, derived from the same lambdas (see props/half_time.py).
        ht = htm.predict_half_time(p.lambda_home, p.lambda_away)
        ht_trio = {"1": ht["p_home"], "X": ht["p_draw"], "2": ht["p_away"]}
        ht_pick = max(ht_trio, key=ht_trio.get)
        rows.append({**base, "mercado": "ht_1x2", "ambito": "Total", "linea": "",
                     "prob": round(ht_trio[ht_pick], 4), "seleccion": ht_pick})
        for ln, pr in ht["over"].items():
            rows.append({**base, "mercado": "ht_goles", "ambito": "Total", "linea": ln,
                         "prob": round(float(pr), 4),
                         "seleccion": "OVER" if pr >= 0.5 else "UNDER"})
        # full-time margin pinned to the logged 1X2 (validated 6/6 seasons for
        # the domestic engine; the European Elo model is not sharpened)
        paths = htm.predict_ht_ft(p.lambda_home, p.lambda_away,
                                  ft_trio=(p.p_home_win, p.p_draw, p.p_away_win))
        best = max(paths, key=paths.get)
        rows.append({**base, "mercado": "ht_ft", "ambito": "Total", "linea": "",
                     "prob": round(paths[best], 4), "seleccion": best})

        if fxp is None:      # no props models, or this fixture failed to price
            continue
        if pp is not None:
            rd = tp.referee_deviation("yellows", referee, r.home, r.away) if referee else None
            rows += player_rows(pp, base, r.home, p.lambda_home, rd)
            rows += player_rows(pp, base, r.away, p.lambda_away, rd)
        for mk, dd in fxp.items():
            if not isinstance(dd, dict):
                continue
            for ln, pr in dd.get("over", {}).items():
                rows.append({**base, "mercado": mk, "ambito": "Total", "linea": ln,
                             "prob": round(float(pr), 4),
                             "seleccion": "OVER" if pr >= 0.5 else "UNDER"})
            for skey, amb in [("over_home", "Local"), ("over_away", "Visitante")]:
                for ln, pr in dd.get(skey, {}).items():
                    rows.append({**base, "mercado": mk, "ambito": amb, "linea": ln,
                                 "prob": round(float(pr), 4),
                                 "seleccion": "OVER" if pr >= 0.5 else "UNDER"})
    if tp is not None:
        print(f"  arbitro de ESPN en {n_referees}/{len(up)} partidos (tarjetas/faltas con arbitro)")

    if not args.skip_europe:
        print("\ncompeticiones europeas:")
        rows += european_rows(year, horizon, now, stamp, season, tp=tp)
    _write(rows, skipped, args)


def _europe_only(args, year: int, now: pd.Timestamp, stamp: str, season: str) -> None:
    if args.skip_europe:
        return
    print("\ncompeticiones europeas:")
    horizon = now + timedelta(days=args.days)
    _write(european_rows(year, horizon, now, stamp, season), [], args)


def _write(rows: list[dict], skipped: list[str], args) -> None:
    if skipped:
        print(f"\nomitidos: {len(skipped)} -> {skipped[:6]}")
    new = pd.DataFrame(rows)
    n_matches = new.partido.nunique() if len(new) else 0
    print(f"predicciones generadas: {len(new):,} filas sobre {n_matches} partidos")
    if new.empty:
        return
    _write.last = new   # the coverage check reads it on a dry run

    if args.dry_run:
        print("\n--dry-run: no se escribe nada. Muestra:")
        print(new.head(8).to_string(index=False))
        return

    PRED_LOG.parent.mkdir(parents=True, exist_ok=True)
    old = pd.read_csv(PRED_LOG) if PRED_LOG.exists() else pd.DataFrame()

    # `jornada` is part of the dedupe key but is now DERIVED (ESPN publishes no
    # round number), and a derived round can move: a postponement changes a
    # club's running count, so the same fixture could come back a round later
    # and slip past the key, duplicating every row for it. A fixture already in
    # the log therefore keeps the round it was logged with. Same failure shape
    # as the linea=""/NaN bug below, caught before it could happen: four LaLiga
    # fixtures already disagreed by one.
    #
    # Only for the SAME match, though: same season and a date within four days.
    # Matching on the team pair alone also caught a fixture postponed by two
    # months (vallecano vs ath bilbao, 2026-10-10 -> 12-09). Its new rows took the
    # October round, collided with the October rows on the dedupe key and were
    # dropped, so the December match was never predicted and the coverage check
    # failed every day.
    if len(old) and {"partido", "jornada", "season", "fecha"} <= set(old.columns):
        prev = old.dropna(subset=["partido"]).drop_duplicates(["season", "partido", "fecha"])
        prev_day = pd.to_datetime(prev["fecha"], errors="coerce")
        seen: dict[tuple, list] = {}
        for s, p, d, j in zip(prev["season"], prev["partido"], prev_day, prev["jornada"]):
            seen.setdefault((str(s), p), []).append((d, j))

        def carried(s, p, fecha, j):
            day = pd.Timestamp(fecha)
            for d, oj in seen.get((str(s), p), []):
                if pd.notna(d) and abs((d - day).days) <= 4:
                    return oj
            return j

        keep = [carried(s, p, f, j) for s, p, f, j
                in zip(new["season"], new["partido"], new["fecha"], new["jornada"])]
        moved = {p for p, j, k in zip(new["partido"], new["jornada"], keep) if j != k}
        if moved:
            print(f"  {len(moved)} partidos ya registrados con otra jornada; "
                  "se conserva la original para no duplicar")
        new["jornada"] = keep

    comb = pd.concat([old, new], ignore_index=True) if len(old) else new
    # 1X2 rows carry linea="", which round-trips through CSV as NaN. Casting
    # straight to str would turn those into "nan" for the stored rows and "" for
    # the fresh ones, so they never matched and every re-run appended one
    # duplicate per fixture. Normalise the missing value BEFORE stringifying.
    comb["linea"] = comb["linea"].fillna("").astype(str).replace("nan", "")
    comb = comb.drop_duplicates(subset=LOG_KEYS, keep="first")  # NOT + seleccion:
    # including the pick in the key let the SAME line survive twice once its
    # probability crossed 0.5 between runs, logging both OVER and UNDER for it.
    atomic_to_csv(comb, PRED_LOG)
    print(f"\nREGISTRADAS {len(comb) - len(old):,} filas nuevas -> {PRED_LOG} "
          f"(total {len(comb):,})")
    print("Todas con fecha de partido en el futuro: track record honesto.")


def check_coverage(args) -> int:
    """Did every fixture in the window get a pre-kickoff prediction?

    A fixture counts as covered when the log holds a 1X2 row for it (same
    teams, a date within four days to absorb a reschedule), from this run or an
    earlier one. Anything else -- a team without history, a club the rating
    table cannot place, a predict error -- is a hole in the track record, and
    it must fail the step loudly: on 2026-09-04..14 the logger found no
    fixtures at all and reported OK for ten days.
    """
    import json

    log = pd.read_csv(PRED_LOG, low_memory=False) if PRED_LOG.exists() else pd.DataFrame()
    last = getattr(_write, "last", None)
    if args.dry_run and last is not None:
        log = pd.concat([log, last], ignore_index=True)
    have: dict[str, list[pd.Timestamp]] = {}
    if len(log):
        x = log[log["mercado"] == "1X2"]
        for partido, fecha in zip(x["partido"], pd.to_datetime(x["fecha"], errors="coerce")):
            have.setdefault(str(partido), []).append(fecha)

    missing = []
    for partido, fecha in dict.fromkeys(EXPECTED):
        day = pd.Timestamp(fecha)
        if not any(abs((d - day).days) <= 4 for d in have.get(partido, []) if pd.notna(d)):
            missing.append(f"{partido} ({fecha})")

    in_season = pd.Timestamp.now().month not in (6, 7)
    no_calendar = sorted(set(MISSING_SOURCES)) if in_season else []
    COVERAGE_JSON.parent.mkdir(parents=True, exist_ok=True)
    COVERAGE_JSON.write_text(json.dumps({
        "checked_at": pd.Timestamp.now().isoformat(timespec="seconds"),
        "window_days": args.days,
        "expected": len(dict.fromkeys(EXPECTED)),
        "missing": missing,
        "no_calendar": no_calendar,
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\ncobertura: {len(dict.fromkeys(EXPECTED)) - len(missing)}"
          f"/{len(dict.fromkeys(EXPECTED))} partidos de la ventana con prediccion previa")
    if missing:
        print(f"  SIN PREDICCION ({len(missing)}): {missing[:12]}")
        return EXIT_UNCOVERED
    if no_calendar:
        print(f"  SIN CALENDARIO en plena temporada: {no_calendar}")
        return EXIT_NO_CALENDAR
    return 0


if __name__ == "__main__":
    main()
