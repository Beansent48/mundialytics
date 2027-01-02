"""Does the market level weaken itself once it is deployed?

The level m was validated on lambdas that had never been corrected: s is the
multiplier that makes OUR lambda price the book's over/under 2.5, averaged over
the matches already played. In production the lambda read back from the
pre-kickoff log already carries m, so from the second round on the average mixes
"what is missing" with "what is still missing after correcting".

Arms, same K, same clip, same matches, earlier dates only:
  none       no level
  validated  s measured on the raw lambda (what was scored before deploying)
  deployed   s measured on the lambda as served, m included (what runs today)

implied_scale(lam * m) = implied_scale(lam) / m, so `deployed` needs no second
inversion: the level in force on a date divides that date's s.

CRITERION, written before the `deployed` arm was ever run (2027-01-02). The
`validated` arm's history was already known (-0.00047 O/U, 5/6). Un-correcting
the log is worth deploying only if, against `deployed`:
  1. O/U 2.5 log loss improves on average over the six closed seasons, and in at
     least 4 of the 6;
  2. 1X2 RPS does not worsen by more than 0.0001 on that average.
2026/27 is reported apart and decides nothing. If either fails, production stays
as it is and the result is written up just the same.

    python scripts/market_level/score_feedback.py [--k 70] [--root PATH]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve()
CLIP = (0.90, 1.10)


def levels(d: pd.DataFrame, k: float, feedback: bool) -> np.ndarray:
    """Level in force for each match, from strictly earlier dates of its league-season."""
    m = np.ones(len(d))
    for _, g in d.groupby(["season", "comp"], sort=False):
        total, n = 0.0, 0
        for _, day in g.groupby("date", sort=True):
            level = float(np.clip((total + k) / (n + k), *CLIP))
            idx = day.index.to_numpy()
            m[idx] = level
            s = day["s_book"].to_numpy(float)
            total += float((s / level if feedback else s).sum())
            n += len(day)
    return m


def load(root: Path) -> pd.DataFrame:
    sys.path.insert(0, str(HERE.parent))
    import score_market_level as base
    base.DUMPS, base.FD = root / "outputs/goals_level", root / "data/raw/football_data"
    d = pd.concat([pd.read_csv(p) for p in sorted(base.DUMPS.glob("wf_*.csv"))],
                  ignore_index=True)
    d["date"] = pd.to_datetime(d["date"])
    d["fecha"] = d["date"].dt.strftime("%Y-%m-%d")
    f = pd.read_csv(root / "data/processed/foundation_big5_multi_season.csv",
                    usecols=["date", "home_team", "away_team", "home_team_raw",
                             "away_team_raw"], low_memory=False)
    f["fecha"] = f["date"].astype(str).str[:10]
    f = f.drop(columns="date").rename(columns={"home_team": "home", "away_team": "away"})
    d = (d.merge(f, on=["fecha", "home", "away"], how="left")
          .merge(base.book_prices(), on=["fecha", "home_team_raw", "away_team_raw"], how="left")
          .dropna(subset=["p_book"]).sort_values("date").reset_index(drop=True))
    d["s_book"] = base.implied_scale(d.lh.values, d.la.values, d.p_book.values)
    return d


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=float, default=70.0)
    ap.add_argument("--root", type=Path, default=HERE.parents[2])
    a = ap.parse_args()
    d = load(a.root)
    from score_level import chain

    y = np.eye(3)[np.where(d.hg > d.ag, 0, np.where(d.hg == d.ag, 1, 2))]
    over = ((d.hg + d.ag) > 2.5).astype(float).to_numpy()

    def score(m):
        p, o = chain(d.lh.values * m, d.la.values * m)
        o = np.clip(o, 1e-9, 1 - 1e-9)
        return ((((p.cumsum(1) - y.cumsum(1))[:, :2] ** 2).sum(1) / 2),
                -(over * np.log(o) + (1 - over) * np.log(1 - o)))

    lev = {"none": np.ones(len(d)), "validated": levels(d, a.k, False),
           "deployed": levels(d, a.k, True)}
    for name, m in lev.items():
        d[f"rps_{name}"], d[f"ou_{name}"] = score(m)
        d[f"m_{name}"] = m
        d[f"left_{name}"] = d.s_book / m - 1   # what the market still asks for
    hist = d[~d.season.astype(str).str.startswith("2026")]
    print(f"K={a.k:g}  {len(hist)} matches in closed seasons, {len(d) - len(hist)} in 2026/27\n")
    per = d.groupby("season")[["m_validated", "m_deployed", "left_validated",
                               "left_deployed"]].mean()
    per.insert(0, "n", d.groupby("season").size())
    print(per.round(4).to_string(), "\n")
    for a_, b_ in (("validated", "none"), ("deployed", "none"), ("validated", "deployed")):
        for met in ("ou", "rps"):
            diff = d[f"{met}_{a_}"] - d[f"{met}_{b_}"]
            h = diff[hist.index]
            f = diff.groupby(d.season).mean()
            fh = f[~f.index.astype(str).str.startswith("2026")]
            print(f"{a_:>9} - {b_:<8} {met:3}  hist {h.mean():+.6f} "
                  f"+/- {h.std(ddof=1) / np.sqrt(len(h)):.6f}  {(fh < 0).sum()}/{len(fh)}  "
                  f"2026/27 {f[f.index.astype(str).str.startswith('2026')].mean():+.6f}  "
                  + " ".join(f"{v:+.5f}" for v in fh))


if __name__ == "__main__":
    main()
