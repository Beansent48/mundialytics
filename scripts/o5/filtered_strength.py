"""Attack and defence as filtered states (the recursive form of a dynamic Poisson model)."""
import numpy as np
import pandas as pd

from mundialytics.statistical_core.distributions import outcome_probabilities
from mundialytics.statistical_core.prediction_engine import DEPLOYED_CLUB_ENGINE_KWARGS as K

RHO, TEMPER = float(K["outcome_rho"]), float(K["goal_temper"])
LAM_FLOOR, LAM_CAP = 0.05, 6.0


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
