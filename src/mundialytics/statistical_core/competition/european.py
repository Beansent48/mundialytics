from __future__ import annotations

"""European tournament simulator: Champions / Europa / Conference (2024+ format).

Swiss league phase (36 teams; 8 games UCL/UEL, 6 UECL) -> top 8 straight to
R16, 9-24 to a seeded playoff round, fixed seeded bracket, two-legged ties
(extra time + penalties), single-leg neutral final. Monte Carlo from any
point of the season.

Strengths: ClubElo ratings (single cross-league scale, all UEFA clubs) mapped
to goal expectations with constants CALIBRATED on our own big-5 foundation
(scripts/calibrate_elo_lambda.py):

    log lam_h = c + hfa + b*(eloH - eloA)/400     (hfa dropped when neutral)

Two modes:
  - fixtures known (post-draw): pass the league-phase fixture list, played
    results included -> simulates only what remains.
  - PRE-DRAW: no fixtures yet -> each Monte Carlo iteration samples a valid
    pot-based draw (pots by Elo quartiles, 2 opponents per pot, 4 home /
    4 away), so probabilities integrate over the draw itself.
"""

import json
import re
import unicodedata
import warnings
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

FORMATS = {
    "champions": {"n": 36, "games": 8, "label": "Champions League"},
    "europa": {"n": 36, "games": 8, "label": "Europa League"},
    "conference": {"n": 36, "games": 6, "label": "Conference League"},
}
ROUND_LABELS = ["top24", "top8", "playoff", "r16", "qf", "sf", "final", "champion"]


def load_calibration(root: str | Path) -> dict:
    """European constants preferred (validated on 1,000 real UCL/UEL/UECL
    matches — European home advantage measured HIGHER than domestic, hfa 0.28
    vs 0.21, and slightly higher scoring); big-5 domestic fit as fallback."""
    euro = Path(root) / "data/processed/elo_lambda_calibration_euro.json"
    if euro.exists():
        return json.loads(euro.read_text())
    p = Path(root) / "data/processed/elo_lambda_calibration.json"
    return json.loads(p.read_text())


def load_event_calibration(root: str | Path) -> dict | None:
    p = Path(root) / "data/processed/elo_event_calibration.json"
    return json.loads(p.read_text()) if p.exists() else None


@dataclass
class EuroEventContext:
    """Pre-computed European context for enriching markets where Elo has no
    predictive power (yellows, fouls: b=0).  Built once per logging run from
    espn_uefa_history.csv; passed into predict_euro_events.

    comp_means: {market: {"home": float, "away": float}} per competition
    fouls_slope: OLS slope of total_fouls -> total_yellows in prior UEFA data
    fouls_mean: mean total fouls in prior UEFA data (the intercept reference)
    ref_devs: {referee_key: shrunk_total_yellows_deviation} from prior UEFA data
    ref_alpha: weight for the post-model referee adjustment (0.8 validated 2/2)
    """
    tp: object                              # fitted TeamPropsModel (or None)
    comp_means: dict[str, dict]             # {market: {"home": h, "away": a}}
    fouls_slope: float = 0.0
    fouls_mean: float = 23.0
    blend_w: float = 0.5
    fouls_alpha: float = 0.7
    ref_devs: dict[str, float] = field(default_factory=dict)
    ref_alpha: float = 0.8

    def _dom_rate(self, team: str, market: str = "yellows") -> float | None:
        if self.tp is None:
            return None
        mf = getattr(self.tp, "_team_feats", {}).get(market, {})
        st = mf.get(team) or mf.get(team.lower())
        return float(st["for_ewm"]) if st else None

    @staticmethod
    def _ref_key(name: str) -> str:
        s = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode()
        return " ".join(s.lower().replace(".", " ").split())

    def enrich_side(self, home: str, away: str, market: str,
                    referee: str | None = None) -> tuple[float, float] | None:
        """Return (lam_h, lam_a) for a market with b=0, or None to fall back."""
        cm = self.comp_means.get(market)
        if cm is None:
            return None
        mean_h, mean_a = cm["home"], cm["away"]

        if self.tp is not None:
            res = self.tp.predict_fixture(home, away)
            mk_res = res.get(market)
            if mk_res and mk_res.get("lambda_home") is not None:
                lh = self.blend_w * mk_res["lambda_home"] + (1 - self.blend_w) * mean_h
                la = self.blend_w * mk_res["lambda_away"] + (1 - self.blend_w) * mean_a
                return self._referee_adjust(
                    *self._fouls_adjust(home, away, lh, la, market),
                    market, referee)

        rh = self._dom_rate(home, market)
        ra = self._dom_rate(away, market)
        lh = self.blend_w * rh + (1 - self.blend_w) * mean_h if rh is not None else mean_h
        la = self.blend_w * ra + (1 - self.blend_w) * mean_a if ra is not None else mean_a
        return self._referee_adjust(
            *self._fouls_adjust(home, away, lh, la, market),
            market, referee)

    def _fouls_adjust(self, home: str, away: str,
                      lh: float, la: float, market: str) -> tuple[float, float]:
        if market != "yellows" or abs(self.fouls_slope) < 1e-6:
            return (lh, la)
        cm_f = self.comp_means.get("fouls")
        if cm_f is None:
            return (lh, la)
        rh_f = self._dom_rate(home, "fouls")
        ra_f = self._dom_rate(away, "fouls")
        mean_hf, mean_af = cm_f["home"], cm_f["away"]
        pred_hf = self.blend_w * rh_f + (1 - self.blend_w) * mean_hf if rh_f is not None else mean_hf
        pred_af = self.blend_w * ra_f + (1 - self.blend_w) * mean_af if ra_f is not None else mean_af
        fouls_dev = (pred_hf + pred_af) - self.fouls_mean
        adj = self.fouls_alpha * self.fouls_slope * fouls_dev / 2
        return (max(0.3, lh + adj), max(0.3, la + adj))

    def _referee_adjust(self, lh: float, la: float,
                        market: str, referee: str | None) -> tuple[float, float]:
        if market != "yellows" or not referee or not self.ref_devs:
            return (lh, la)
        rd = self.ref_devs.get(self._ref_key(referee))
        if rd is None:
            return (lh, la)
        adj = self.ref_alpha * rd / 2
        return (max(0.3, lh + adj), max(0.3, la + adj))


def build_euro_event_context(root: str | Path, tp=None,
                             competition: str | None = None) -> EuroEventContext | None:
    """Build the European event context from historical UEFA data on disk."""
    hist_path = Path(root) / "data/external/advanced/espn/espn_uefa_history.csv"
    if not hist_path.exists():
        return None

    hist = pd.read_csv(hist_path, dtype={"event_id": str})
    hist["date"] = pd.to_datetime(hist["date"], errors="coerce")

    comp_label = {"champions": "Champions League", "europa": "Europa League",
                  "conference": "Conference League"}.get(competition, competition)

    comp_means: dict[str, dict] = {}
    for market, col in [("yellows", "yellows"), ("fouls", "fouls")]:
        if col not in hist.columns:
            continue
        sub = hist if comp_label is None else hist[hist.competition == comp_label]
        if len(sub) < 20:
            sub = hist
        home = sub[sub.team.str.lower() == sub.home_team.str.lower()]
        away = sub[sub.team.str.lower() == sub.away_team.str.lower()]
        mh = home[col].dropna().mean()
        ma = away[col].dropna().mean()
        if pd.notna(mh) and pd.notna(ma):
            comp_means[market] = {"home": float(mh), "away": float(ma)}

    fouls_slope, fouls_mean = 0.0, 23.0
    if "fouls" in hist.columns and "yellows" in hist.columns:
        home_f = hist[hist.team.str.lower() == hist.home_team.str.lower()][["event_id", "fouls", "yellows"]]
        away_f = hist[hist.team.str.lower() == hist.away_team.str.lower()][["event_id", "fouls", "yellows"]]
        home_f = home_f.rename(columns={"fouls": "hf", "yellows": "hy"})
        away_f = away_f.rename(columns={"fouls": "af", "yellows": "ay"})
        both = home_f.merge(away_f, on="event_id")
        both["tf"] = both.hf + both.af
        both["ty"] = both.hy + both.ay
        both = both.dropna(subset=["tf", "ty"])
        if len(both) > 50:
            from numpy.polynomial.polynomial import polyfit
            coefs = polyfit(both.tf.to_numpy(), both.ty.to_numpy(), 1)
            fouls_slope = float(coefs[1])
            fouls_mean = float(both.tf.mean())

    # Referee expanding-mean deviation from competition mean (yellows)
    ref_devs: dict[str, float] = {}
    ref_path = Path(root) / "data/external/advanced/espn/espn_uefa_referees.csv"
    if ref_path.exists() and "yellows" in hist.columns:
        try:
            ref_df = pd.read_csv(ref_path, dtype={"event_id": str})
            home_y = hist[hist.team.str.lower() == hist.home_team.str.lower()][["event_id", "yellows"]]
            away_y = hist[hist.team.str.lower() == hist.away_team.str.lower()][["event_id", "yellows"]]
            hy = home_y.rename(columns={"yellows": "hy"})
            ay = away_y.rename(columns={"yellows": "ay"})
            match_y = hy.merge(ay, on="event_id")
            match_y["total_yellows"] = match_y.hy + match_y.ay
            meta = hist.drop_duplicates("event_id")[["event_id", "competition"]]
            match_y = match_y.merge(meta, on="event_id")
            match_y = match_y.merge(ref_df[["event_id", "referee"]], on="event_id", how="left")
            match_y = match_y[match_y.referee.notna()]
            if len(match_y) > 50:
                comp_mean_y = match_y.groupby("competition")["total_yellows"].mean()
                match_y["cm"] = match_y["competition"].map(comp_mean_y)
                match_y["dev"] = match_y["total_yellows"] - match_y["cm"]
                shrink_k = 20.0
                for ref, g in match_y.groupby("referee"):
                    n = len(g)
                    ref_devs[EuroEventContext._ref_key(ref)] = float(
                        g["dev"].mean() * n / (n + shrink_k))
        except Exception:
            pass

    return EuroEventContext(
        tp=tp, comp_means=comp_means,
        fouls_slope=fouls_slope, fouls_mean=fouls_mean,
        ref_devs=ref_devs)


def predict_euro_events(elo_h: float, elo_a: float, events_calib: dict,
                        side_lines: dict[str, list[float]] | None = None,
                        home: str = "", away: str = "",
                        euro_ctx: EuroEventContext | None = None,
                        referee: str | None = None) -> dict:
    """Team-event markets for ANY European pair from the Elo->events mapping
    (calibrated walk-forward on the big-5 foundation). Same output shape as
    TeamPropsModel.predict_fixture (lambda_home/away/total + over ladders).

    When *euro_ctx* is passed, markets with b=0 (yellows, fouls) are enriched
    with domestic team profiles blended with per-competition European means and
    a fouls cross-signal. Markets where Elo IS predictive (corners, shots, sot)
    keep their Elo-based lambdas.  Validated walk-forward 3/3 folds, -0.0069
    pooled BLL vs flat baseline (scripts/experiment_euro_yellows_wf.py).
    """
    from scipy.stats import nbinom, poisson

    def p_over(lam, line, disp):
        k = int(np.floor(line))
        lam = float(np.clip(lam, 0.2, 60.0))
        if disp <= 1.05:
            return float(1.0 - poisson.cdf(k, lam))
        r = lam / (disp - 1.0)
        return float(1.0 - nbinom.cdf(k, r, 1.0 / disp))

    d400 = (elo_h - elo_a) / 400.0
    out: dict = {}
    for mk, v in events_calib["markets"].items():
        enriched = None
        if euro_ctx is not None and home and away and abs(v["b"]) < 1e-6:
            enriched = euro_ctx.enrich_side(home, away, mk, referee=referee)

        if enriched is not None:
            lh, la = enriched
        else:
            lh = float(np.exp(v["c"] + v["hfa"] + v["b"] * d400))
            la = float(np.exp(v["c"] - v["b"] * d400))

        entry = {
            "lambda_home": round(lh, 2), "lambda_away": round(la, 2),
            "lambda_total": round(lh + la, 2), "dispersion": round(v["disp_total"], 2),
            "over": {ln: round(p_over(lh + la, ln, v["disp_total"]), 4) for ln in v["lines"]},
        }
        sl = (side_lines or {}).get(mk)
        if sl:
            entry["over_home"] = {ln: round(p_over(lh, ln, v["disp_side"]), 4) for ln in sl}
            entry["over_away"] = {ln: round(p_over(la, ln, v["disp_side"]), 4) for ln in sl}
        out[mk] = entry
    return out


# When the ClubElo API last failed, by the day asked for: a monotonic timestamp.
# Kept in the process so a failure is paid once and not on every call.
_CLUBELO_FAILED: dict[str, float] = {}
# How long a failure is trusted before the API is asked again.
CLUBELO_RETRY_AFTER_S = 3600.0
# Connect, read. The connect half is what an unreachable host costs: with a
# single 30 s timeout Windows gave up on the SYN after 21 s, and a cold
# /fixtures/day paid that three times (63 of its 70 s) while the API was down.
CLUBELO_TIMEOUT = (4, 30)


def fetch_current_elo(root: str | Path, date_str: str | None = None) -> dict[str, float]:
    """Full ClubElo snapshot for one day ({Club: Elo}, all UEFA clubs), disk-cached.

    A failed download is remembered for CLUBELO_RETRY_AFTER_S, and calls in that
    window go straight to the fallback below -- the same table they would have
    reached after the timeout, so the ratings returned do not change, only how
    long it takes to return them.
    """
    import datetime
    import time

    from io import StringIO

    import requests

    d = date_str or datetime.date.today().isoformat()
    daily_dir = Path(root) / "data/external/clubelo/daily"
    cache = daily_dir / f"{d}.csv"
    df = None
    if cache.exists() and cache.stat().st_size > 5000:
        df = pd.read_csv(cache)
    else:
        try:
            failed = _CLUBELO_FAILED.get(d)
            if failed is not None and time.monotonic() - failed < CLUBELO_RETRY_AFTER_S:
                raise ConnectionError(f"ClubElo failed for {d} recently; not retrying yet")
            try:
                r = requests.get(f"http://api.clubelo.com/{d}", timeout=CLUBELO_TIMEOUT)
                r.raise_for_status()
                df = pd.read_csv(StringIO(r.text))
            except Exception:
                _CLUBELO_FAILED[d] = time.monotonic()
                raise
            _CLUBELO_FAILED.pop(d, None)
            cache.parent.mkdir(parents=True, exist_ok=True)
            df.to_csv(cache, index=False)
        except Exception:
            # network down / API hiccup. Prefer the LOCALLY ADVANCED table over
            # the raw snapshot: same seed, but carried forward with the results
            # we hold (see ratings/clubelo_local.py). The API returned 502 for
            # three days running with the Champions League five days away, and
            # the newest snapshot was six weeks old — a rating frozen before the
            # transfer window is not an honest input.
            local = Path(root) / "data/processed/clubelo_local.csv"
            if local.exists():
                loc = pd.read_csv(local).dropna(subset=["club", "elo"])
                if len(loc):
                    return _with_manual_seeds(
                        root, dict(zip(loc["club"].astype(str), loc["elo"].astype(float))))
            # otherwise the most recent cached snapshot, so the layer still works
            snaps = sorted(daily_dir.glob("*.csv")) if daily_dir.exists() else []
            if not snaps:
                raise
            df = pd.read_csv(snaps[-1])
    df = df.dropna(subset=["Club", "Elo"])
    return _with_manual_seeds(root, dict(zip(df["Club"].astype(str), df["Elo"].astype(float))))


def _with_manual_seeds(root, elo: dict[str, float]) -> dict[str, float]:
    """Add the participants ClubElo never rated (data/curated/clubelo_manual_seeds.csv).

    Only fills gaps: a real rating always wins.
    """
    from mundialytics.ratings.clubelo_local import load_manual_seeds

    by_norm = {normalize_club(k) for k in elo}
    for club, value in load_manual_seeds(root).items():
        if normalize_club(club) not in by_norm:
            elo[club] = value
    return elo


KO_ROUNDS = ["playoff", "r16", "qf", "sf", "final"]
KO_LABELS = {"Play-off": "playoff", "R16": "r16", "QF": "qf", "SF": "sf", "Final": "final"}
FD_SLUG = {"champions": "champions-league", "europa": "europa-league",
           "conference": "conference-league"}


# ClubElo transliterates rather than strips: Mjällby is "Mjaellby", Nordsjælland
# is "Nordsjaelland", Köln is "Koeln". Dropping the diacritic instead ("mjllby")
# matches none of them, so expand these before the generic accent strip.
_TRANSLIT = {"ä": "ae", "ö": "oe", "ü": "ue", "æ": "ae", "ø": "oe", "å": "aa",
             "ß": "ss", "Ä": "ae", "Ö": "oe", "Ü": "ue", "Æ": "ae", "Ø": "oe", "Å": "aa"}


def normalize_club(s: str) -> str:
    t = str(s)
    for k, v in _TRANSLIT.items():
        t = t.replace(k, v)
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z]", "", t.lower())


def _word_runs(name: str) -> set[str]:
    """Every run of consecutive whole words of a club name, normalised.

    "FC Bayern Munich" -> {"fc", "bayern", "munich", "fcbayern", "bayernmunich", ...}
    """
    words = [normalize_club(w) for w in re.split(r"[\s\-./&]+", str(name))]
    words = [w for w in words if w]
    return {"".join(words[i:j]) for i in range(len(words))
            for j in range(i + 1, len(words) + 1)}


def make_resolver(elo_names) -> "callable":
    """fixturedownload club name -> ClubElo name (aliases + normalized + substring)."""
    from mundialytics.statistical_core.competition.club_aliases import CLUB_ALIASES
    # `dict.fromkeys` rather than a set: two clubs can normalise onto the SAME
    # key, and a dict comprehension over a set hands the key to whichever of
    # them the set iterated last — the string hash seed. Exactly one pair in
    # the ClubElo table does it, and it is a pair that matters: `normalize_club`
    # deletes digits, so "CSKA Sofia" (Elo 1355) and "CSKA 1948 Sofia" (1311)
    # both become "cskasofia", and the Conference League's CSKA Sofia was
    # priced off a club 44 Elo points away on about half the hash seeds. In the
    # SquadLab catalogue that moved 227 cards from rebuild to rebuild — its 25
    # own cards outright, everyone else's through the median club Elo the
    # projection falls back on.
    #
    # On a collision the SHORTER spelling wins, which is the rule rather than
    # an accident of ordering: the query that collides is the one the short
    # name spells exactly, while the long one only reaches the same key because
    # normalisation threw away the very token that tells them apart. Equal
    # lengths keep the first name the caller listed.
    names = dict.fromkeys(elo_names)
    by_norm: dict[str, str] = {}
    for n in names:
        k = normalize_club(n)
        if k not in by_norm or len(str(n)) < len(str(by_norm[k])):
            by_norm[k] = n
    word_runs = {n: _word_runs(n) for n in names}

    def resolver(name: str):
        # A name the table lists verbatim is that club, before any folding gets
        # a chance to send it somewhere else. It only decides anything for the
        # colliding pair above — everywhere else the normalised key is unique
        # and leads straight back here — and it is what keeps the loser of that
        # collision reachable under its own full spelling.
        if name in names:
            return name
        low = str(name).lower().strip()
        alias = CLUB_ALIASES.get(low)
        # An alias is only useful if it names a club the table actually has.
        # 53 of the 121 entries point at concatenated forms ("ManCity",
        # "UnionBerlin") that this snapshot spells with spaces, and returning
        # them blind silently dropped those matches from the roll-forward --
        # Bayern, Man City, Leipzig and Union Berlin among them. Fall through
        # to matching instead of trusting a dead alias.
        if alias and alias in names:
            return alias
        n = normalize_club(name)
        if n in by_norm:
            return by_norm[n]
        if alias:
            an = normalize_club(alias)
            if an in by_norm:
                return by_norm[an]
        # The known name inside the queried one ("Roma" in "AS Roma") matches
        # anywhere. The other way round it must be whole words: "Bayern" is a
        # word of "Bayern Munich", but "Iberia 1999" (Georgia) normalises to
        # "iberia", which only sits INSIDE "Tiberias" -- and plain substring
        # matching handed it Ironi Tiberias (Israel).
        cands = {v for k, v in by_norm.items() if k and k in n}
        cands |= {v for v, runs in word_runs.items() if n in runs}
        return next(iter(cands)) if len(cands) == 1 else None

    return resolver


ESPN_UEFA_CODES = {"champions": "uefa.champions", "europa": "uefa.europa",
                   "conference": "uefa.europa.conf"}
# ESPN names the stage on each event (season.slug); these are the fragments that
# map onto the labels parse_fixturedownload already understands
_ESPN_KO_STAGES = [("play-off", "Play-off"), ("playoff", "Play-off"),
                   ("round-of-16", "R16"), ("round of 16", "R16"),
                   ("quarter", "QF"), ("semi", "SF"), ("final", "Final")]


def fetch_espn_uefa(competition: str, year: int) -> pd.DataFrame | None:
    """UEFA fixtures from ESPN, written in fixturedownload's own CSV shape.

    Deliberately not a new format: emitting the same four columns means
    parse_fixturedownload, the app and the simulator stay untouched, and the
    only thing that changed is where the rows came from.

    ESPN gives no round number, so the league phase is numbered by counting each
    club's own fixtures (8 in the Champions and Europa, 6 in the Conference).
    The knockout stage is named from `season.slug`, which ESPN does provide.
    """
    from datetime import date

    from mundialytics.providers.espn_fixtures import fetch_scoreboard_events

    code = ESPN_UEFA_CODES.get(competition)
    if not code:
        return None
    # one July-June season across two calendar-year requests (see the helper)
    try:
        events = fetch_scoreboard_events(code, date(year, 7, 1), date(year + 1, 6, 30))
    except Exception as exc:
        # Say WHY before falling back. A silent return is how ESPN's 403 went
        # unnoticed from 2026-09-17: the page kept serving a cached bracket that
        # looked perfectly healthy while the source had stopped answering.
        warnings.warn(f"ESPN {code} {year}: {type(exc).__name__}: {exc}",
                      RuntimeWarning, stacklevel=2)
        return None

    rows = []
    for ev in events:
        try:
            c = ev["competitions"][0]
        except (KeyError, IndexError):
            continue
        home = next((x for x in c.get("competitors", []) if x.get("homeAway") == "home"), None)
        away = next((x for x in c.get("competitors", []) if x.get("homeAway") == "away"), None)
        if home is None or away is None:
            continue
        done = bool(c.get("status", {}).get("type", {}).get("completed"))
        slug = str((ev.get("season") or {}).get("slug", "")).lower()
        stage = next((lab for frag, lab in _ESPN_KO_STAGES if frag in slug), None)
        rows.append({
            "date": pd.to_datetime(ev.get("date"), errors="coerce", utc=True),
            "stage": stage,                       # None => league phase
            "Home Team": home["team"]["displayName"],
            "Away Team": away["team"]["displayName"],
            "Result": (f"{home.get('score')} - {away.get('score')}"
                       if done and home.get("score") is not None else ""),
        })
    if not rows:
        return None

    return shape_uefa_rows(rows)


def shape_uefa_rows(rows: list[dict]) -> pd.DataFrame | None:
    """Turn raw ESPN events into fixturedownload's CSV shape.

    Kept separate from the fetch so the round numbering, the leg numbering and
    above all the date FORMAT can be tested without a network call -- the date
    is where this quietly went wrong once.

    Each row wants: date (datetime), stage (None for the league phase),
    Home Team, Away Team, Result.
    """
    if not rows:
        return None
    df = pd.DataFrame(rows).dropna(subset=["date"]).sort_values("date")
    df = df.reset_index(drop=True)
    if df.empty:
        return None
    lg, ko = df["stage"].isna(), df["stage"].notna()
    # object dtype up front: this column holds round NUMBERS for the league phase
    # and round LABELS ("QF Game 2") for the knockout. Letting the numeric side
    # create it first makes it float64, and assigning the labels then raises --
    # which real data never showed, because the bracket is not drawn until
    # February and that branch simply never ran.
    df["Round Number"] = pd.Series([pd.NA] * len(df), dtype="object")

    # league phase: a club's nth match of the Swiss stage
    seen: dict[str, int] = {}
    nums = []
    for h, a in zip(df.loc[lg, "Home Team"], df.loc[lg, "Away Team"]):
        nh = seen[h] = seen.get(h, 0) + 1
        na = seen[a] = seen.get(a, 0) + 1
        nums.append(min(nh, na))
    df.loc[lg, "Round Number"] = nums

    # knockout: the same pairing appears twice, earlier date first
    if ko.any():
        legs: dict[tuple, int] = {}
        out = []
        sub = df[ko]
        for stage, h, a in zip(sub["stage"], sub["Home Team"], sub["Away Team"]):
            key = (stage, *sorted((str(h), str(a))))   # tie, regardless of who is home
            legs[key] = legs.get(key, 0) + 1
            out.append(f"{stage} Game {legs[key]}")
        df.loc[ko, "Round Number"] = out

    # DD/MM/YYYY HH:MM, exactly as fixturedownload writes it. Every consumer
    # parses this column with dayfirst=True, so emitting ISO here silently
    # reinterprets any date whose day is 12 or under: the December matchday
    # (09/12) came back as 9 September and was logged as an upcoming fixture,
    # while the real matchday 1 on 08/09 was read as 8 August and dropped for
    # being in the past. Matching the source's format is what makes this a
    # drop-in rather than an almost-drop-in.
    df["Date"] = df["date"].dt.strftime("%d/%m/%Y %H:%M")
    return df[["Round Number", "Date", "Home Team", "Away Team", "Result"]]


def fetch_season_fixtures(root: str | Path, competition: str, year: int) -> pd.DataFrame | None:
    """Current-season fixture/result CSV for one UEFA competition.

    ESPN first, then fixturedownload, then whatever is on disk. The cache used to
    come first, which was the wrong order once fixturedownload went dark on
    2026-09-04: results stop arriving and the page keeps serving a stale bracket
    that looks perfectly healthy. A cache is a fallback, not a source.
    """
    import requests

    from io import StringIO

    slug = FD_SLUG[competition]
    cache = Path(root) / f"data/external/uefa/raw_{slug}_{year}.csv"

    espn = fetch_espn_uefa(competition, year)
    if espn is not None and len(espn):
        try:
            cache.parent.mkdir(parents=True, exist_ok=True)
            espn.to_csv(cache, index=False, encoding="utf-8")
        except Exception:
            pass       # serving the data matters more than caching it
        return espn

    try:
        r = requests.get(f"https://fixturedownload.com/download/{slug}-{year}-UTC.csv",
                         timeout=30, headers={"User-Agent": "Mozilla/5.0"})
        r.encoding = "utf-8"
        if r.status_code == 200 and len(r.text) >= 500:
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(r.text, encoding="utf-8")
            return pd.read_csv(StringIO(r.text))
    except Exception:
        pass

    if cache.exists() and cache.stat().st_size > 500:
        return pd.read_csv(cache)
    return None


def parse_fixturedownload(raw: pd.DataFrame, resolver) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split a fixturedownload frame into (league_fixtures, knockout_legs).

    league:   home, away, home_goals, away_goals (NaN = pending)
    knockout: round, leg, home, away, hg, ag (NaN = pending) — real pairings.
    """
    df = raw.copy()
    res = df["Result"].astype(str).str.extract(r"(\d+)\s*-\s*(\d+)")
    df["hg"] = pd.to_numeric(res[0], errors="coerce")
    df["ag"] = pd.to_numeric(res[1], errors="coerce")
    df["home"] = df["Home Team"].astype(str).map(resolver)
    df["away"] = df["Away Team"].astype(str).map(resolver)
    df = df.dropna(subset=["home", "away"])
    rn = df["Round Number"].astype(str)
    is_league = pd.to_numeric(rn, errors="coerce").notna()
    league = df[is_league].rename(columns={"hg": "home_goals", "ag": "away_goals"})[
        ["home", "away", "home_goals", "away_goals"]]
    ko = df[~is_league].copy()
    if len(ko):
        ko["round"] = (ko["Round Number"].astype(str).str.split(" Game").str[0]
                       .map(KO_LABELS).fillna("final"))
        ko["leg"] = pd.to_numeric(ko["Round Number"].astype(str).str.extract(r"Game (\d)")[0],
                                  errors="coerce").fillna(1).astype(int)
        ko = ko[["round", "leg", "home", "away", "hg", "ag"]]
    else:
        ko = pd.DataFrame(columns=["round", "leg", "home", "away", "hg", "ag"])
    return league, ko


@dataclass
class EuropeanTournament:
    competition: str                   # champions | europa | conference
    elo: dict[str, float]              # team -> Elo (ClubElo names)
    calib: dict                        # c, hfa, b
    fixtures: pd.DataFrame | None = None   # cols: home, away, home_goals, away_goals (NaN=pending)
    knockout: pd.DataFrame | None = None   # cols: round, leg, home, away, hg, ag — real bracket state
    rng: np.random.Generator = field(default_factory=lambda: np.random.default_rng(7))

    def __post_init__(self) -> None:
        self.teams = sorted(self.elo, key=self.elo.get, reverse=True)[:FORMATS[self.competition]["n"]]
        self.idx = {t: i for i, t in enumerate(self.teams)}
        self.n = len(self.teams)
        e = np.array([self.elo[t] for t in self.teams])
        self.d400 = (e[:, None] - e[None, :]) / 400.0
        c, hfa, b = self.calib["c"], self.calib["hfa"], self.calib["b"]
        self.lam_h = np.exp(c + hfa + b * self.d400)     # [home, away] grids
        self.lam_a = np.exp(c - b * self.d400)
        self.lam_h_neutral = np.exp(c + b * self.d400)
        self.lam_a_neutral = np.exp(c - b * self.d400)

    # ── match simulation ───────────────────────────────────────────────────────
    def _sim_goals(self, lam: np.ndarray) -> np.ndarray:
        return self.rng.poisson(np.clip(lam, 0.05, 6.0))

    def _pots(self) -> list[list[int]]:
        order = list(range(self.n))     # already Elo-sorted
        q = self.n // 4
        return [order[:q], order[q:2 * q], order[2 * q:3 * q], order[3 * q:]]

    def _sample_draw(self) -> list[tuple[int, int]]:
        """Random valid-ish league-phase draw: per team, 2 opponents per pot,
        half at home — relaxed constraints (no country checks), enough for MC."""
        games = FORMATS[self.competition]["games"]
        per_pot = games // 4
        pots = self._pots()
        pairs: set[tuple[int, int]] = set()
        for pot in pots:
            for team in range(self.n):
                have = sum(1 for a, b in pairs if (a == team and b in pot) or (b == team and a in pot))
                cands = [o for o in pot if o != team]
                self.rng.shuffle(cands)
                for o in cands:
                    if have >= per_pot:
                        break
                    key = (min(team, o), max(team, o))
                    if key in pairs:
                        continue
                    opp_have = sum(1 for a, b in pairs
                                   if (a == o and self._pot_of(b) == self._pot_of(team) and b != o)
                                   or (b == o and self._pot_of(a) == self._pot_of(team) and a != o))
                    if opp_have >= per_pot:
                        continue
                    pairs.add(key)
                    have += 1
        out = []
        for a, b in pairs:
            if self.rng.random() < 0.5:
                out.append((a, b))
            else:
                out.append((b, a))
        return out

    def _pot_of(self, i: int) -> int:
        return min(3, i // (self.n // 4))

    # ── league phase ───────────────────────────────────────────────────────────
    def _league_tables(self, n_sims: int) -> np.ndarray:
        """(n_sims, n) final league-phase points+gd/1000 score for ranking."""
        pts0 = np.zeros(self.n)
        gd0 = np.zeros(self.n)
        fixed: list[tuple[int, int]] = []
        if self.fixtures is not None and len(self.fixtures):
            for r in self.fixtures.itertuples(index=False):
                h, a = self.idx.get(r.home), self.idx.get(r.away)
                if h is None or a is None:
                    continue
                if pd.notna(r.home_goals):
                    hg, ag = int(r.home_goals), int(r.away_goals)
                    pts0[h] += 3 if hg > ag else (1 if hg == ag else 0)
                    pts0[a] += 3 if ag > hg else (1 if hg == ag else 0)
                    gd0[h] += hg - ag
                    gd0[a] += ag - hg
                else:
                    fixed.append((h, a))
        scores = np.zeros((n_sims, self.n))
        for s in range(n_sims):
            pts = pts0.copy()
            gd = gd0.copy()
            pend = fixed if (self.fixtures is not None and len(self.fixtures)) else self._sample_draw()
            for h, a in pend:
                hg = self._sim_goals(self.lam_h[h, a])
                ag = self._sim_goals(self.lam_a[h, a])
                pts[h] += 3 if hg > ag else (1 if hg == ag else 0)
                pts[a] += 3 if ag > hg else (1 if hg == ag else 0)
                gd[h] += hg - ag
                gd[a] += ag - hg
            scores[s] = pts + gd / 1000.0 + self.rng.random(self.n) / 1e6
        return scores

    # ── knockout ───────────────────────────────────────────────────────────────
    def _two_leg(self, i: int, j: int) -> int:
        """Aggregate two-legged tie, first leg at j (lower seed hosts leg 1)."""
        g1a = self._sim_goals(self.lam_h[j, i])
        g1b = self._sim_goals(self.lam_a[j, i])
        g2a = self._sim_goals(self.lam_h[i, j])
        g2b = self._sim_goals(self.lam_a[i, j])
        agg_i = g1b + g2a
        agg_j = g1a + g2b
        if agg_i != agg_j:
            return i if agg_i > agg_j else j
        # extra time at the second leg (~1/3 of a match), then penalties 50/50
        et_i = self._sim_goals(self.lam_h[i, j] / 3.0)
        et_j = self._sim_goals(self.lam_a[i, j] / 3.0)
        if et_i != et_j:
            return i if et_i > et_j else j
        return i if self.rng.random() < 0.5 else j

    def _single_neutral(self, i: int, j: int) -> int:
        gi = self._sim_goals(self.lam_h_neutral[i, j])
        gj = self._sim_goals(self.lam_a_neutral[i, j])
        if gi != gj:
            return i if gi > gj else j
        et_i = self._sim_goals(self.lam_h_neutral[i, j] / 3.0)
        et_j = self._sim_goals(self.lam_a_neutral[i, j] / 3.0)
        if et_i != et_j:
            return i if et_i > et_j else j
        return i if self.rng.random() < 0.5 else j

    # ── knockout-state resume ──────────────────────────────────────────────────
    def _parse_ties(self, ko: pd.DataFrame) -> dict[str, list[dict]]:
        """Per round: [{a, b, agg_a, agg_b, leg2_home, done, winner}] from real rows."""
        out: dict[str, list[dict]] = {}
        for rnd in KO_ROUNDS:
            rows = ko[ko["round"] == rnd]
            if rows.empty:
                continue
            ties: dict[frozenset, dict] = {}
            for r in rows.itertuples(index=False):
                a, b = self.idx.get(r.home), self.idx.get(r.away)
                if a is None or b is None:
                    continue
                key = frozenset((a, b))
                t = ties.setdefault(key, {"a": a, "b": b, "agg_a": 0, "agg_b": 0,
                                          "legs_played": 0, "legs_seen": 0, "leg2_home": None})
                t["legs_seen"] += 1
                if r.leg == 1:
                    t["a"], t["b"] = a, b            # leg-1 home defines orientation
                    t["leg2_home"] = b
                else:
                    t["leg2_home"] = a
                if pd.notna(r.hg):
                    t["legs_played"] += 1
                    ha = a
                    t["agg_a" if ha == t["a"] else "agg_b"] += int(r.hg)
                    t["agg_b" if ha == t["a"] else "agg_a"] += int(r.ag)
            expected_legs = 1 if rnd == "final" else 2
            for t in ties.values():
                t["done"] = t["legs_played"] >= expected_legs
                t["winner"] = None
                if t["done"]:
                    if t["agg_a"] != t["agg_b"]:
                        t["winner"] = t["a"] if t["agg_a"] > t["agg_b"] else t["b"]
                    else:
                        nxt_rounds = KO_ROUNDS[KO_ROUNDS.index(rnd) + 1:]
                        nxt = ko[ko["round"].isin(nxt_rounds)]
                        names = set(nxt["home"]) | set(nxt["away"])
                        for cand in (t["a"], t["b"]):
                            if self.teams[cand] in names:
                                t["winner"] = cand
                                break
            out[rnd] = list(ties.values())
        return out

    def _resume_tie(self, t: dict) -> int:
        """Winner of a tie from its real partial state (simulating what's left)."""
        if t["winner"] is not None:
            return t["winner"]
        a, b = t["a"], t["b"]
        agg_a, agg_b = t["agg_a"], t["agg_b"]
        if t["done"]:   # real tie ended level and next round can't tell us -> pens
            return a if self.rng.random() < 0.5 else b
        if t["legs_played"] == 0:
            return self._two_leg(b, a)   # _two_leg: first arg plays leg1 AWAY
        # leg 1 played -> simulate leg 2 at its real venue
        h = t["leg2_home"] if t["leg2_home"] is not None else b
        o = a if h == b else b
        hg = self._sim_goals(self.lam_h[h, o])
        og = self._sim_goals(self.lam_a[h, o])
        agg_a += hg if h == a else og
        agg_b += hg if h == b else og
        if agg_a != agg_b:
            return a if agg_a > agg_b else b
        et_h = self._sim_goals(self.lam_h[h, o] / 3.0)
        et_o = self._sim_goals(self.lam_a[h, o] / 3.0)
        if et_h != et_o:
            return h if et_h > et_o else o
        return a if self.rng.random() < 0.5 else b

    def _simulate_from_knockout(self, n_sims: int, ko: pd.DataFrame) -> pd.DataFrame:
        counts = {k: np.zeros(self.n) for k in ROUND_LABELS}
        ties_by_round = self._parse_ties(ko)
        # league phase is over: real standings give deterministic top24/top8/playoff
        if self.fixtures is not None and len(self.fixtures):
            pts = np.zeros(self.n)
            gd = np.zeros(self.n)
            for r in self.fixtures.itertuples(index=False):
                h, a = self.idx.get(r.home), self.idx.get(r.away)
                if h is None or a is None or pd.isna(r.home_goals):
                    continue
                hg, ag = int(r.home_goals), int(r.away_goals)
                pts[h] += 3 if hg > ag else (1 if hg == ag else 0)
                pts[a] += 3 if ag > hg else (1 if hg == ag else 0)
                gd[h] += hg - ag
                gd[a] += ag - hg
            rank = np.argsort(-(pts + gd / 1000.0))
            counts["top24"][rank[:24]] = n_sims
            counts["top8"][rank[:8]] = n_sims
            counts["playoff"][rank[8:24]] = n_sims
        # real pairings are only usable up to the FIRST round with pending ties;
        # later rounds' rows name teams that leak the real outcomes we're simulating
        cursor = next((r for r in KO_ROUNDS if r in ties_by_round
                       and any(not t["done"] for t in ties_by_round[r])), None)
        cutoff = KO_ROUNDS.index(cursor) if cursor is not None else len(KO_ROUNDS)
        for s in range(n_sims):
            alive: list[int] = []
            champ = None
            for ri, rnd in enumerate(KO_ROUNDS):
                if rnd in ties_by_round and ri <= cutoff:
                    ties = ties_by_round[rnd]
                    parts = [x for t in ties for x in (t["a"], t["b"])]
                    if rnd == "final":
                        counts["final"][parts] += 1
                        champ = self._resume_tie(ties[0]) if len(ties) else None
                        break
                    if rnd != "playoff":
                        counts[rnd][parts] += 1
                    alive = [self._resume_tie(t) for t in ties]
                else:
                    if not alive:
                        continue
                    if rnd == "final":
                        counts["final"][alive] += 1
                        champ = self._single_neutral(alive[0], alive[1])
                        break
                    # future round, pairings unknown -> random pairing of winners
                    self.rng.shuffle(alive)
                    if rnd != "playoff":
                        counts[rnd][alive] += 1
                    alive = [self._two_leg(alive[2 * k], alive[2 * k + 1])
                             for k in range(len(alive) // 2)]
            if champ is None and len(alive) == 1:
                champ = alive[0]
            if champ is not None:
                counts["champion"][champ] += 1
        out = pd.DataFrame({"team": self.teams,
                            "elo": [round(self.elo[t], 0) for t in self.teams]})
        for k in ROUND_LABELS:
            out[f"p_{k}"] = counts[k] / n_sims
        return out.sort_values("p_champion", ascending=False).reset_index(drop=True)

    def _two_leg_scored(self, i: int, j: int) -> dict:
        """Two-legged tie returning the actual legs + winner (for playthroughs).
        Leg 1 at j, leg 2 at i (same convention as _two_leg)."""
        g1a, g1b = int(self._sim_goals(self.lam_h[j, i])), int(self._sim_goals(self.lam_a[j, i]))
        g2a, g2b = int(self._sim_goals(self.lam_h[i, j])), int(self._sim_goals(self.lam_a[i, j]))
        agg_i, agg_j = g1b + g2a, g1a + g2b
        note = ""
        if agg_i != agg_j:
            win = i if agg_i > agg_j else j
        else:
            et_i = int(self._sim_goals(self.lam_h[i, j] / 3.0))
            et_j = int(self._sim_goals(self.lam_a[i, j] / 3.0))
            if et_i != et_j:
                win, note = (i, "pró.") if et_i > et_j else (j, "pró.")
            else:
                win, note = (i if self.rng.random() < 0.5 else j), "pen."
        # Unambiguous: team_a is the higher seed (hosts leg 2), team_b hosts leg 1.
        # Every score string is written in team_a-team_b order.
        return {"team_a": self.teams[i], "team_b": self.teams[j],
                "leg1": f"{g1b}-{g1a}",          # at team_b: a's goals - b's goals
                "leg2": f"{g2a}-{g2b}",          # at team_a: a's goals - b's goals
                "agg": f"{agg_i}-{agg_j}",       # a - b
                "winner": self.teams[win], "winner_idx": win, "note": note}

    def play_single(self) -> dict:
        """Play ONE full tournament and return its actual story: final league
        table, every knockout tie with scores, and the champion."""
        scores = self._league_tables(1)[0]
        rank = list(np.argsort(-scores))
        table = pd.DataFrame({
            "pos": range(1, self.n + 1),
            "team": [self.teams[i] for i in rank],
            "pts": [int(scores[i]) for i in rank],
            "elo": [round(self.elo[self.teams[i]]) for i in rank],
        })
        top8, seeded, unseeded = rank[:8], rank[8:16], rank[16:24]
        rounds: dict[str, list] = {}
        rounds["playoff"] = [self._two_leg_scored(seeded[k], unseeded[7 - k]) for k in range(8)]
        po = [t["winner_idx"] for t in rounds["playoff"]]
        rounds["r16"] = [self._two_leg_scored(top8[k], po[7 - k]) for k in range(8)]
        alive = [t["winner_idx"] for t in rounds["r16"]]
        rounds["qf"] = [self._two_leg_scored(alive[a], alive[b])
                        for a, b in ((0, 7), (3, 4), (1, 6), (2, 5))]
        q = [t["winner_idx"] for t in rounds["qf"]]
        rounds["sf"] = [self._two_leg_scored(q[0], q[1]), self._two_leg_scored(q[2], q[3])]
        s = [t["winner_idx"] for t in rounds["sf"]]
        gi = int(self._sim_goals(self.lam_h_neutral[s[0], s[1]]))
        gj = int(self._sim_goals(self.lam_a_neutral[s[0], s[1]]))
        note = ""
        if gi == gj:
            champ = self._single_neutral(s[0], s[1])
            note = "pró./pen."
        else:
            champ = s[0] if gi > gj else s[1]
        rounds["final"] = [{"team_a": self.teams[s[0]], "team_b": self.teams[s[1]],
                            "leg1": f"{gi}-{gj}", "leg2": "", "agg": f"{gi}-{gj}",
                            "winner": self.teams[champ], "winner_idx": champ, "note": note}]
        return {"table": table, "rounds": rounds, "champion": self.teams[champ],
                "runner_up": self.teams[s[1] if champ == s[0] else s[0]]}

    def simulate(self, n_sims: int = 5000) -> pd.DataFrame:
        if self.knockout is not None and len(self.knockout):
            return self._simulate_from_knockout(n_sims, self.knockout)
        scores = self._league_tables(n_sims)
        counts = {k: np.zeros(self.n) for k in ROUND_LABELS}
        for s in range(n_sims):
            rank = np.argsort(-scores[s])          # rank[0] = 1st
            top8 = list(rank[:8])
            po_seeded = list(rank[8:16])
            po_unseeded = list(rank[16:24])
            counts["top24"][rank[:24]] += 1     # pasar la fase liga
            counts["top8"][top8] += 1
            counts["playoff"][rank[8:24]] += 1
            # playoff: seeded (9-16) vs reversed unseeded band (17-24)
            po_winners = []
            for k in range(8):
                a, b = po_seeded[k], po_unseeded[7 - k]
                po_winners.append(self._two_leg(a, b))   # seeded hosts leg 2
            # R16: seed k vs playoff-winner (official tree pairs 1-8 with bands; approx)
            r16 = []
            for k in range(8):
                r16.append((top8[k], po_winners[7 - k]))
            alive = []
            for a, b in r16:
                w = self._two_leg(a, b)
                counts["r16"][[a, b]] += 1
                alive.append(w)
            qf = [self._two_leg(alive[0], alive[7]), self._two_leg(alive[3], alive[4]),
                  self._two_leg(alive[1], alive[6]), self._two_leg(alive[2], alive[5])]
            counts["qf"][alive] += 1
            sf = [self._two_leg(qf[0], qf[1]), self._two_leg(qf[2], qf[3])]
            counts["sf"][qf] += 1
            champ = self._single_neutral(sf[0], sf[1])
            counts["final"][sf] += 1
            counts["champion"][champ] += 1
        out = pd.DataFrame({"team": self.teams,
                            "elo": [round(self.elo[t], 0) for t in self.teams]})
        for k in ROUND_LABELS:
            out[f"p_{k}"] = counts[k] / n_sims
        return out.sort_values("p_champion", ascending=False).reset_index(drop=True)
