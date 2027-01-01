from __future__ import annotations

"""Would team strength as a latent random walk beat one static fit with decay?

THE QUESTION. `AttackDefenseModel` fits attack and defense ONCE per training
window by MLE, down-weighting old matches with a 365-day exponential half-life
(attack_defense_model.py). That is a static snapshot: "eleven months ago" and
"thirteen months ago" are treated as nearly equal, and a side that genuinely
changed is not distinguished from one that had variance. The published
alternative -- Koopman & Lit's dynamic bivariate Poisson, and dynamic
generalized linear models before it -- makes each team's attack and defense a
latent state that walks and is updated after every match. This repo has never
tested it: grepping for kalman / state-space / dynamic strength returns nothing.

THE CANDIDATE. The recursive form of that model. For a match with
    log(lam_home) = mu + ha + attack[home] - defense[away]
    log(lam_away) = mu      + attack[away] - defense[home]
the Poisson score with respect to attack[home] is exactly (y_home - lam_home),
so a filtered update is one step along it:
    attack[home] += k * (y_home - lam_home);  defense[away] -= k * (...)
mu and the home advantage are filtered the same way at their own rates, so the
whole thing is one causal pass with no refitting. Attack and defense are
re-centred per competition after each update, which is what keeps the scale
anchored (the same reason local ClubElo is zero-sum).

WHAT MAKES IT A FAIR TEST. The honest comparison is not "dynamic beats a fit
from last August" -- that would only prove that refitting helps, which is
already known. Both arms must see exactly the same past at every match, so the
static arm is refit on a cadence and the dynamic arm updates per match. Two
static cadences are scored for that reason: once per season (the protocol the
published walk-forward uses) and every 30 days.

Only the STRENGTH layer is compared. The deployed engine blends an xG-rate
predictor, squad value, a market level and walk-forward form on top of these
lambdas, and mixing those in would hide what is being asked. So both arms are
scored with the deployed rho and temper and NO sharpening: whatever wins here
is a candidate for the engine, not a replacement for it.

SUPERSEDED by scripts/o5/ (2026-12-26), which tests this inside the full engine.
Kept as the exploratory run its pre-registration cites. Two limits: folds.csv
lacks 2023-24, and the served engine does NOT decay old matches, so the
"365-day half-life" above describes this script's static arm only.

    .venv/Scripts/python.exe scripts/experiment_dynamic_strength.py --pilot
    .venv/Scripts/python.exe scripts/experiment_dynamic_strength.py
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mundialytics.statistical_core.attack_defense_model import AttackDefenseModel  # noqa: E402
from mundialytics.statistical_core.distributions import outcome_probabilities  # noqa: E402
from mundialytics.statistical_core.prediction_engine import (  # noqa: E402
    DEPLOYED_CLUB_ENGINE_KWARGS as K)

FOUND = ROOT / "data/processed/foundation_big5_multi_season.csv"
OUT = ROOT / "scripts/dynamic_strength"
COLS = ["date", "season", "competition", "home_team", "away_team",
        "home_goals", "away_goals"]
RHO = float(K["outcome_rho"])
TEMPER = float(K["goal_temper"])
ALL_SEASONS = ["2020-2021", "2021-2022", "2022-2023", "2023-2024",
               "2024-2025", "2025-2026"]
# k is picked on seasons BEFORE the benchmark window, never on a test season.
# The pilot got away with slicing them off ALL_SEASONS; the full run cannot --
# testing on all six leaves nothing held out, which is the bug that crashed it.
# The foundation reaches back to 2000, so these cost nothing to use.
TUNE_SEASONS = ["2017-2018", "2018-2019", "2019-2020"]
LAM_FLOOR, LAM_CAP = 0.05, 6.0


def load() -> pd.DataFrame:
    df = pd.read_csv(FOUND, low_memory=False, usecols=COLS)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date", "home_goals", "away_goals"])
    df = df[df["competition"].notna()].sort_values("date").reset_index(drop=True)
    df["home_goals"] = df["home_goals"].astype(int)
    df["away_goals"] = df["away_goals"].astype(int)
    return df


# -- the dynamic arm ----------------------------------------------------------
class DynamicStrength:
    """Attack and defense as filtered latent states, updated after every match.

    One causal pass: every prediction uses only matches already fed in. `k` is
    the state step, `k_mu` the step for the competition level and home
    advantage, and `season_shrink` pulls states toward zero at a season break
    (promotion and relegation change the pool, so some reversion is expected --
    the local ClubElo rater uses the same idea).
    """

    def __init__(self, k: float = 0.02, k_mu: float = 0.002,
                 season_shrink: float = 0.0):
        self.k, self.k_mu, self.season_shrink = k, k_mu, season_shrink
        self.att: dict[str, float] = {}
        self.dfn: dict[str, float] = {}
        self.mu: dict[str, float] = {}
        self.ha: dict[str, float] = {}
        self.comp_of: dict[str, str] = {}
        self._season: str | None = None

    def lambdas(self, comp: str, home: str, away: str) -> tuple[float, float]:
        mu = self.mu.get(comp, np.log(1.35))
        ha = self.ha.get(comp, 0.10)
        ah, dh = self.att.get(home, 0.0), self.dfn.get(home, 0.0)
        aa, da = self.att.get(away, 0.0), self.dfn.get(away, 0.0)
        lh = float(np.clip(np.exp(mu + ha + ah - da), LAM_FLOOR, LAM_CAP))
        la = float(np.clip(np.exp(mu + aa - dh), LAM_FLOOR, LAM_CAP))
        return lh, la

    def update(self, row) -> None:
        comp, home, away = row.competition, row.home_team, row.away_team
        if self.season_shrink and row.season != self._season:
            if self._season is not None:
                f = 1.0 - self.season_shrink
                for d in (self.att, self.dfn):
                    for t in d:
                        d[t] *= f
            self._season = row.season
        self.comp_of.setdefault(home, comp)
        self.comp_of.setdefault(away, comp)
        self.mu.setdefault(comp, float(np.log(1.35)))
        self.ha.setdefault(comp, 0.10)
        for t in (home, away):
            self.att.setdefault(t, 0.0)
            self.dfn.setdefault(t, 0.0)

        lh, la = self.lambdas(comp, home, away)
        eh, ea = row.home_goals - lh, row.away_goals - la  # Poisson scores
        k = self.k
        self.att[home] += k * eh
        self.dfn[away] -= k * eh
        self.att[away] += k * ea
        self.dfn[home] -= k * ea
        self.mu[comp] += self.k_mu * (eh + ea)
        self.ha[comp] += self.k_mu * eh
        self._recentre(comp)

    def _recentre(self, comp: str) -> None:
        """Zero-sum per competition, or the level and the states drift together."""
        teams = [t for t, c in self.comp_of.items() if c == comp]
        if len(teams) < 4:
            return
        for d in (self.att, self.dfn):
            m = float(np.mean([d[t] for t in teams]))
            for t in teams:
                d[t] -= m


# -- scoring ------------------------------------------------------------------
def trio(lh: float, la: float) -> tuple[float, float, float]:
    p = outcome_probabilities(lh, la, max_goals=10, dixon_coles_rho=RHO,
                              temper=TEMPER)
    return p["p_home_win"], p["p_draw"], p["p_away_win"]


def score(pred: pd.DataFrame) -> dict:
    """1X2 RPS and log loss from a frame carrying lh/la and the real goals."""
    P = np.array([trio(r.lh, r.la) for r in pred.itertuples(index=False)])
    truth = np.where(pred.home_goals > pred.away_goals, 0,
                     np.where(pred.home_goals == pred.away_goals, 1, 2))
    oh = np.zeros_like(P)
    oh[np.arange(len(truth)), truth] = 1.0
    rps = float(np.mean(((P.cumsum(1) - oh.cumsum(1)) ** 2).sum(1) / 2.0))
    ll = float(-np.mean(np.log(np.clip(P[np.arange(len(truth)), truth], 1e-12, 1))))
    return {"rps": rps, "ll": ll, "n": int(len(pred))}


# -- the arms -----------------------------------------------------------------
def run_static(df: pd.DataFrame, test_season: str, refit_days: int | None) -> pd.DataFrame:
    """Static MLE fit, refit every `refit_days` (None = once, at season start)."""
    test = df[df.season == test_season]
    rows = []
    cuts = ([test.date.min()] if refit_days is None
            else list(pd.date_range(test.date.min(), test.date.max(),
                                    freq=f"{refit_days}D")))
    model = None
    for i, cut in enumerate(cuts):
        train = df[df.date < cut]
        if len(train) < 3000:
            continue
        model = AttackDefenseModel(dixon_coles_rho=RHO,
                                   time_decay_half_life=365.0).fit(train)
        hi = cuts[i + 1] if i + 1 < len(cuts) else test.date.max() + pd.Timedelta(days=1)
        chunk = test[(test.date >= cut) & (test.date < hi)]
        for r in chunk.itertuples(index=False):
            lh, la, _ = model.expected_goals(r.home_team, r.away_team, 0,
                                             competition=r.competition)
            rows.append({"lh": float(lh), "la": float(la),
                         "home_goals": r.home_goals, "away_goals": r.away_goals})
    return pd.DataFrame(rows)


def run_dynamic(df: pd.DataFrame, test_seasons: list[str], **kw) -> dict[str, pd.DataFrame]:
    """One causal pass over everything; predictions collected per test season."""
    m = DynamicStrength(**kw)
    out: dict[str, list] = {s: [] for s in test_seasons}
    for r in df.itertuples(index=False):
        if r.season in out:
            lh, la = m.lambdas(r.competition, r.home_team, r.away_team)
            out[r.season].append({"lh": lh, "la": la, "home_goals": r.home_goals,
                                  "away_goals": r.away_goals})
        m.update(r)
    return {s: pd.DataFrame(v) for s, v in out.items()}


def halflife_sweep(df: pd.DataFrame, seasons: list[str], halflives, out: Path) -> None:
    """Is the dynamic gain just a shorter effective memory?

    The static arm carries the deployed 365-day half-life over the whole
    foundation; the filter at k=0.02 forgets far faster. If a shorter half-life
    closes the gap, the win is memory length and not the state-space structure.
    Season-level refits only -- one fit per season instead of ten -- because
    four half-lives at the 30-day cadence is nine hours of MLE.

    Note while building this: the fitted lambdas do NOT converge with training
    window length. Against the 26-season fit, a 6-year window differs by 0.0323
    mean / 1.19 max, and 12 years by 0.0285 / 1.17 -- it plateaus instead of
    shrinking, so the gap is the team pool and the min_matches fallback, not
    recency weighting. That is why nothing here is truncated to go faster.
    """
    rows = []
    for hl in halflives:
        for s in seasons:
            test = df[df.season == s]
            train = df[df.date < test.date.min()]
            if len(train) < 3000:
                continue
            m = AttackDefenseModel(dixon_coles_rho=RHO, time_decay_half_life=hl).fit(train)
            pred = []
            for r in test.itertuples(index=False):
                lh, la, _ = m.expected_goals(r.home_team, r.away_team, 0,
                                             competition=r.competition)
                pred.append({"lh": float(lh), "la": float(la),
                             "home_goals": r.home_goals, "away_goals": r.away_goals})
            rows.append({"half_life": hl, "season": s, **score(pd.DataFrame(pred))})
            print(f"  vida media {hl:>5}  {s}  rps {rows[-1]['rps']:.5f} "
                  f"ll {rows[-1]['ll']:.5f}", flush=True)
            pd.DataFrame(rows).to_csv(out, index=False)
    res = pd.DataFrame(rows)
    print("\nmedias por vida media del estatico (refit por temporada):")
    print(res.groupby("half_life")[["rps", "ll"]].mean().round(5).to_string(), flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot", action="store_true",
                    help="two test seasons and a short sweep, to see if there is signal")
    ap.add_argument("--refit-days", type=int, default=30)
    ap.add_argument("--halflife-sweep", action="store_true",
                    help="sweep the static arm's memory, to rule out the confound")
    a = ap.parse_args()

    df = load()
    seasons = ALL_SEASONS[-2:] if a.pilot else ALL_SEASONS

    if a.halflife_sweep:
        OUT.mkdir(parents=True, exist_ok=True)
        print(f"barrido de vida media sobre {len(seasons)} temporadas\n", flush=True)
        halflife_sweep(df, seasons, (120.0, 180.0, 365.0, 730.0),
                       OUT / "halflife_sweep.csv")
        return
    print(f"{len(df):,} partidos {df.date.min():%Y-%m-%d} -> {df.date.max():%Y-%m-%d}")
    print(f"temporadas de test: {seasons}\n")

    # the dynamic arm's k is picked on seasons BEFORE the test ones, never on them
    tune_on = [s for s in TUNE_SEASONS if s not in seasons]
    if not tune_on:
        raise SystemExit("no quedan temporadas para ajustar k fuera de las de test")
    grid = [(k, sh) for k in (0.010, 0.020, 0.030, 0.045)
            for sh in (0.0, 0.25)]
    print(f"ajustando k en {tune_on} (fuera de las de test):")
    best, best_ll = None, np.inf
    for k, sh in grid:
        preds = run_dynamic(df, tune_on, k=k, season_shrink=sh)
        ll = float(np.mean([score(p)["ll"] for p in preds.values()]))
        print(f"  k={k:.3f} shrink={sh:.2f}  ll {ll:.5f}")
        if ll < best_ll:
            best_ll, best = ll, (k, sh)
    print(f"  -> k={best[0]:.3f} shrink={best[1]:.2f}\n")

    dyn = run_dynamic(df, seasons, k=best[0], season_shrink=best[1])
    rows = []
    OUT.mkdir(parents=True, exist_ok=True)
    dest = OUT / ("pilot.csv" if a.pilot else "folds.csv")
    for s in seasons:
        rows.append({"season": s, "arm": "dynamic", **score(dyn[s])})
        for label, rd in (("static_season", None), (f"static_{a.refit_days}d", a.refit_days)):
            p = run_static(df, s, rd)
            if len(p):
                rows.append({"season": s, "arm": label, **score(p)})
        # written and flushed per season: the MLE refits make this a multi-hour
        # run, and a crash at season five should not lose seasons one to four
        pd.DataFrame(rows).to_csv(dest, index=False)
        print(f"  {s} hecho ({len(rows)} filas)", flush=True)
    res = pd.DataFrame(rows)

    print("\nmedias por brazo:")
    print(res.groupby("arm")[["rps", "ll", "n"]].mean().round(5).to_string())
    piv = res.pivot(index="season", columns="arm", values=["rps", "ll"])
    base = f"static_{a.refit_days}d"
    if base in res.arm.values:
        print(f"\ndynamic menos {base} (negativo = dinamico mejor):")
        for met in ("rps", "ll"):
            d = piv[met]["dynamic"] - piv[met][base]
            print(f"  {met:3s} media {d.mean():+.5f}  mejor en {int((d < 0).sum())}/{len(d)}")
    print(f"\n{OUT}")


if __name__ == "__main__":
    main()
