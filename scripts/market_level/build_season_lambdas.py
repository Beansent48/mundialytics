"""One-off: the lambdas of 2026/27 as they were BEFORE the market level.

The level has to be measured on uncorrected lambdas, and until 2027-01-02 the log
did not say which level each row carried. This undoes it once, for every match
logged so far, and freezes the result in data/curated/ -- tracked, so the cloud
and the local site read the same numbers (they did not: on 2026-11-24 the cloud
rebuilt its own copy with no current-season xG and kept it).

  before the log      the week-by-week walk-forward backfill, which has no level
  logged by the PC    replay of the arithmetic of the day (see `replay`)
  logged by the cloud the level that run PRINTED, read from its GitHub log

From here on the log carries `mkt_level` and nothing has to be reconstructed.

    python scripts/market_level/build_season_lambdas.py RUN_LOGS_DIR [--root PATH]

RUN_LOGS_DIR holds one text file per daily run with its "nivel de mercado" lines:
    gh run view ID --log | cut -f3 | grep "nivel de mercado" > RUN_LOGS_DIR/ID.txt
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[2] / "src"))
sys.path.insert(0, str(HERE.parent))
from mundialytics.features import market_level as ml  # noqa: E402
from score_market_level import implied_scale  # noqa: E402  (vectorized, same chain)

K = 70.0
LIVE_SINCE = "2026-10-17"
LINE = re.compile(r"^(\S+?)Z?\s+nivel de mercado\s+(.+?)\s+x([\d.]+)")


def printed_levels(folder: Path) -> pd.DataFrame:
    rows = []
    for p in folder.glob("*.txt"):
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if m := LINE.match(line):
                rows.append((pd.Timestamp(m[1][:19]), m[2].strip(), float(m[3])))
    return pd.DataFrame(rows, columns=["at", "competition", "level"])


def replay(s: pd.Series, dates: pd.Series, comps: pd.Series, comp: str, asof: str) -> float:
    """What the old code computed: the mean s of SERVED lambdas, never undone."""
    seen = (comps == comp) & (dates < asof)
    return float(np.clip((s[seen].sum() + K) / (seen.sum() + K), *ml.CLIP))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", type=Path)
    ap.add_argument("--root", type=Path, default=HERE.parents[2])
    ap.add_argument("--out", type=Path,
                    default=HERE.parents[2] / "data/curated/season_lambdas_2026_2027.csv")
    a = ap.parse_args()
    ml.FD = a.root / "data/raw/football_data"
    back = pd.read_csv(a.root / "data/processed/served_lambdas_current.csv")
    back = back.rename(columns={"comp": "competition"}).assign(source="backfill", level=1.0)
    lg = pd.read_csv(a.root / "data/processed/logs/predictions_log.csv", low_memory=False)
    lg = lg[(lg.mercado == "1X2") & lg.lambda_home.notna()
            & ~lg.model_fp.astype(str).str.startswith("euro")]
    lg = (lg.rename(columns={"lambda_home": "lh", "lambda_away": "la"})
            .drop_duplicates(["fecha", "home", "away"]))
    keys = ["fecha", "home", "away"]
    lg = lg.merge(back[keys].assign(b=1), on=keys, how="left")
    lg = lg[lg.b.isna()].copy()
    f = pd.read_csv(a.root / "data/processed/foundation_big5_multi_season.csv",
                    low_memory=False)
    f = f[f.season.astype(str) == "2026-2027"].copy()
    f["fecha"] = f["date"].astype(str).str[:10]
    league = {t: c for c, g in f.groupby("competition") for t in set(g.home_team)}
    lg["competition"] = lg.home.map(league)
    print(f"{len(back)} backfilled, {len(lg)} logged; "
          f"{lg.competition.isna().sum()} without a league, dropped")
    lg = lg.dropna(subset=["competition"])

    both = pd.concat([back, lg])[keys + ["competition", "lh", "la"]]
    j = (f[["fecha", "home_team", "away_team", "home_team_raw", "away_team_raw", "competition"]]
         .rename(columns={"home_team": "home", "away_team": "away"})
         .merge(both, on=keys + ["competition"])
         .merge(ml.book_over25(("2627",)),
                on=["fecha", "home_team_raw", "away_team_raw", "competition"]))
    j["s"] = implied_scale(j.lh.to_numpy(float), j.la.to_numpy(float),
                           j.p_book.to_numpy(float))
    printed = printed_levels(a.runs)
    level, source, gaps = [], [], []
    for r in lg.itertuples(index=False):
        at = pd.Timestamp(str(r.logged_at)[:19])
        if str(at)[:10] < LIVE_SINCE:
            level.append(1.0), source.append("log, no level yet")
            continue
        p = printed[printed.competition == r.competition]
        near = p[(p["at"] - at).abs() <= pd.Timedelta(minutes=15)]
        old = replay(j.s, j.fecha, j.competition, r.competition, str(r.train_cutoff)[:10])
        if len(near):
            m = float(near.loc[(near["at"] - at).abs().idxmin(), "level"])
            level.append(m), source.append("log, cloud level")
            gaps.append(m - old)
        else:
            level.append(old), source.append("log, replayed level")
    lg["level"], lg["source"] = level, source
    out = pd.concat([back, lg])
    out["lh"], out["la"] = (out.lh / out.level).round(6), (out.la / out.level).round(6)
    out["level"] = out.level.round(4)
    out = out[keys + ["competition", "lh", "la", "level", "source"]].sort_values(
        ["fecha", "competition", "home"])
    out.to_csv(a.out, index=False, lineterminator="\n")
    print(out.source.value_counts().to_string())
    print(f"cloud level minus the PC's replay: mean {np.mean(gaps):+.4f}, "
          f"max {np.max(np.abs(gaps)):.4f}")
    print(f"WROTE {a.out} ({len(out)} matches, {out.fecha.min()} to {out.fecha.max()})")


if __name__ == "__main__":
    main()
