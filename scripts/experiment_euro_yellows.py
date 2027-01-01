from __future__ import annotations

"""European yellow card differentiation: use domestic team profiles.

The problem: `predict_euro_events` uses an Elo→λ mapping for event markets.
For yellows (and fouls), b=0 because Elo has ZERO predictive power for cards
(cards are style, not strength). Result: every European match gets the same
yellow card prediction.

The fix: 58% of CL teams (35% overall) play in the big-5. The domestic
TeamPropsModel already has rich yellow card profiles per team (EWMA rollings,
opponent rates, referee adjustments). For European matches:

  - Both teams known → use domestic predict_fixture directly
  - One team known  → use the known team's domestic λ + European mean for other
  - Neither known   → recalibrated European mean (current baseline)

Validation: retrodiction on the 207 ESPN UEFA matches (2026-27 CL/EL/Conf),
comparing binary log-loss on O3.5 / O4.5 / O5.5 yellow card totals and
per-side O1.5 / O2.5 against the current flat Elo baseline.

    python scripts/experiment_euro_yellows.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import nbinom, poisson

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mundialytics.identity.normalization import canonical_team_name  # noqa: E402

LINES_TOTAL = [3.5, 4.5, 5.5]
LINES_SIDE = [1.5, 2.5]


def bll(y: np.ndarray, p: np.ndarray) -> float:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())


def p_over(lam: float, line: float, disp: float = 1.13) -> float:
    k = int(np.floor(line))
    lam = float(np.clip(lam, 0.2, 40.0))
    if disp > 1.05:
        r = lam / (disp - 1.0)
        return float(1.0 - nbinom.cdf(k, r, 1.0 / disp))
    return float(1.0 - poisson.cdf(k, lam))


def build_uefa_match_data() -> pd.DataFrame:
    """Match-level UEFA data with per-side yellow card actuals."""
    t = pd.read_csv(ROOT / "data/external/advanced/espn/espn_team_match_uefa.csv")
    m = pd.read_csv(ROOT / "data/external/advanced/espn/espn_matches_uefa.csv")

    merged = t.merge(m[["event_id", "home_team", "away_team", "date", "competition"]],
                     on="event_id")
    home = (merged[merged.team.str.lower() == merged.home_team.str.lower()]
            [["event_id", "yellows", "fouls"]]
            .rename(columns={"yellows": "hy", "fouls": "hf"}))
    away = (merged[merged.team.str.lower() == merged.away_team.str.lower()]
            [["event_id", "yellows", "fouls"]]
            .rename(columns={"yellows": "ay", "fouls": "af"}))
    both = home.merge(away, on="event_id")
    both = both.merge(m[["event_id", "home_team", "away_team", "date", "competition"]],
                      on="event_id")
    both["ty"] = both.hy + both.ay
    both["date"] = pd.to_datetime(both["date"], errors="coerce")
    return both


def fit_domestic_tp(cutoff_date: str | None = None):
    """Fit the domestic TeamPropsModel on the foundation.

    The cross-feature (fouls->yellows) has a bug where the source model's
    _feature_names includes columns (lg_lvl, ref_dev) the source long_rows
    doesn't carry. We temporarily disable cross-features to work around it.
    """
    from mundialytics.props import team_props
    from mundialytics.props.team_props import TeamPropsModel

    found = pd.read_csv(ROOT / "data/processed/foundation_big5_multi_season.csv",
                        low_memory=False)
    found["date"] = pd.to_datetime(found["date"], errors="coerce")
    if cutoff_date:
        found = found[found["date"] < cutoff_date]

    saved = team_props.CROSS_FEAT.copy()
    team_props.CROSS_FEAT = {}
    try:
        tp = TeamPropsModel()
        tp.fit(found, root=str(ROOT))
    finally:
        team_props.CROSS_FEAT = saved
    return tp


def predict_euro_yellows_domestic(tp, home: str, away: str,
                                  euro_mean_side: float = 1.85) -> dict | None:
    """Use domestic yellow card profiles for European matches.

    Returns {"lambda_home", "lambda_away", "lambda_total"} or None.
    Strategy:
      - Both known: full domestic predict_fixture (best case)
      - One known: known team's side λ + European mean for the unknown team
      - Neither: None (fall back to baseline)
    """
    # Try the full domestic model first
    res = tp.predict_fixture(home, away)
    yel = res.get("yellows")
    if yel and yel.get("lambda_home") is not None:
        return {
            "lambda_home": yel["lambda_home"],
            "lambda_away": yel["lambda_away"],
            "lambda_total": yel["lambda_total"],
            "source": "both_domestic",
        }

    # One side known: use that team's rolling average as a proxy
    mf = tp._team_feats.get("yellows", {})

    def _team_rate(team: str) -> float | None:
        st = mf.get(team) or mf.get(team.lower())
        if st is None:
            return None
        return float(st.get("for_ewm", st.get("for_r10", euro_mean_side)))

    rh = _team_rate(home)
    ra = _team_rate(away)

    if rh is not None and ra is None:
        # Home team known, away unknown
        return {
            "lambda_home": rh,
            "lambda_away": euro_mean_side,
            "lambda_total": rh + euro_mean_side,
            "source": "home_domestic",
        }
    if rh is None and ra is not None:
        return {
            "lambda_home": euro_mean_side,
            "lambda_away": ra,
            "lambda_total": euro_mean_side + ra,
            "source": "away_domestic",
        }
    return None  # neither known


def evaluate(matches: pd.DataFrame, lam_h: np.ndarray, lam_a: np.ndarray,
             disp: float, label: str) -> dict:
    """Evaluate yellow card predictions vs actuals."""
    lam_tot = lam_h + lam_a
    results = {"label": label, "n": len(matches)}

    for ln in LINES_TOTAL:
        actual = (matches["ty"].to_numpy() > ln).astype(float)
        pred = np.array([p_over(l, ln, disp) for l in lam_tot])
        results[f"bll_O{ln}"] = bll(actual, pred)

    for ln in LINES_SIDE:
        act_h = (matches["hy"].to_numpy() > ln).astype(float)
        act_a = (matches["ay"].to_numpy() > ln).astype(float)
        pred_h = np.array([p_over(l, ln, disp) for l in lam_h])
        pred_a = np.array([p_over(l, ln, disp) for l in lam_a])
        results[f"bll_side_O{ln}"] = bll(
            np.concatenate([act_h, act_a]),
            np.concatenate([pred_h, pred_a]))

    return results


def main():
    print("=" * 70)
    print("European Yellow Card Differentiation Experiment")
    print("=" * 70)

    matches = build_uefa_match_data()
    print(f"\nUEFA matches: {len(matches)}")
    print(f"Date range: {matches.date.min():%Y-%m-%d} -> {matches.date.max():%Y-%m-%d}")
    print(f"Competitions: {sorted(matches.competition.unique())}")
    print(f"Mean yellows: home={matches.hy.mean():.2f} away={matches.ay.mean():.2f} "
          f"total={matches.ty.mean():.2f}")

    # ── Baseline: current flat Elo model (b=0) ──────────────────────────────
    c = 0.7641636374112821
    hfa = -0.11430491587784967
    disp = 1.1332974580917254
    flat_lh = np.full(len(matches), np.exp(c + hfa))
    flat_la = np.full(len(matches), np.exp(c))
    baseline = evaluate(matches, flat_lh, flat_la, disp, "baseline_flat_elo")
    print(f"\n--- Baseline (flat Elo, b=0) ---")
    print(f"  Pred total: {flat_lh[0] + flat_la[0]:.3f} (same for all {len(matches)} matches)")
    for k, v in baseline.items():
        if k.startswith("bll"):
            print(f"  {k}: {v:.4f}")

    # ── Recalibrated baseline: fit c/hfa on UEFA actuals ─────────────────────
    euro_mean_h = matches.hy.mean()
    euro_mean_a = matches.ay.mean()
    recal_lh = np.full(len(matches), euro_mean_h)
    recal_la = np.full(len(matches), euro_mean_a)
    # NB dispersion on UEFA actuals
    tt = matches.ty.astype(float)
    euro_disp = float(np.clip(tt.var() / max(tt.mean(), 1e-9), 1.0, 3.0))
    recal = evaluate(matches, recal_lh, recal_la, euro_disp, "recal_euro_mean")
    print(f"\n--- Recalibrated European mean ---")
    print(f"  lam_h={euro_mean_h:.3f} lam_a={euro_mean_a:.3f} disp={euro_disp:.2f}")
    for k, v in recal.items():
        if k.startswith("bll"):
            delta = v - baseline[k]
            print(f"  {k}: {v:.4f} ({delta:+.4f})")

    # ── Domestic profiles for European matches ───────────────────────────────
    print(f"\n--- Fitting domestic TeamPropsModel... ---")
    tp = fit_domestic_tp()
    mf = tp._team_feats.get("yellows", {})
    print(f"  Teams with yellow profiles: {len(mf)}")

    # For each UEFA match, try to get domestic predictions
    dom_lh, dom_la = [], []
    sources = {"both_domestic": 0, "home_domestic": 0, "away_domestic": 0, "fallback": 0}

    for _, row in matches.iterrows():
        pred = predict_euro_yellows_domestic(tp, row.home_team, row.away_team,
                                            euro_mean_side=euro_mean_a)
        if pred is not None:
            dom_lh.append(pred["lambda_home"])
            dom_la.append(pred["lambda_away"])
            sources[pred["source"]] += 1
        else:
            # Fallback: European mean (not the biased Elo)
            dom_lh.append(euro_mean_h)
            dom_la.append(euro_mean_a)
            sources["fallback"] += 1

    dom_lh = np.array(dom_lh)
    dom_la = np.array(dom_la)
    domestic = evaluate(matches, dom_lh, dom_la, euro_disp, "domestic_profiles")
    print(f"\n  Source breakdown:")
    for src, cnt in sorted(sources.items()):
        print(f"    {src}: {cnt} ({100*cnt/len(matches):.0f}%)")
    print(f"  Unique total predictions: {len(set(np.round(dom_lh + dom_la, 2)))}")

    print(f"\n--- Domestic profiles vs flat baseline ---")
    for k, v in domestic.items():
        if k.startswith("bll"):
            delta = v - baseline[k]
            tag = "BETTER" if delta < -0.001 else "WORSE" if delta > 0.001 else "~"
            print(f"  {k}: {v:.4f} ({delta:+.4f}) {tag}")

    # ── Blended: domestic w/ shrinkage toward European mean ──────────────────
    for w in [0.6, 0.7, 0.8, 0.9]:
        bl_lh = w * dom_lh + (1 - w) * euro_mean_h
        bl_la = w * dom_la + (1 - w) * euro_mean_a
        blended = evaluate(matches, bl_lh, bl_la, euro_disp, f"blend_w{w}")
        total_bll = np.mean([blended[f"bll_O{ln}"] for ln in LINES_TOTAL])
        base_total = np.mean([baseline[f"bll_O{ln}"] for ln in LINES_TOTAL])
        delta = total_bll - base_total
        print(f"  blend w={w}: avg_bll_total={total_bll:.4f} ({delta:+.4f})")

    # ── Per-competition breakdown ────────────────────────────────────────────
    print(f"\n--- Per-competition breakdown (domestic profiles) ---")
    for comp, g in matches.groupby("competition"):
        # get positional indices for the group
        pos = np.array([matches.index.get_loc(i) for i in g.index])
        dom_sub = evaluate(g.reset_index(drop=True),
                          dom_lh[pos], dom_la[pos], euro_disp, comp)
        base_sub = evaluate(g.reset_index(drop=True),
                          flat_lh[:len(g)], flat_la[:len(g)], disp, comp)
        dom_matches = sources_per_comp(tp, g)
        d45 = dom_sub["bll_O4.5"] - base_sub["bll_O4.5"]
        print(f"  {comp:25s} n={len(g):3d}  dom_teams={dom_matches:5.1f}%  "
              f"dO4.5={d45:+.5f}")

    # ── Summary ──────────────────────────────────────────────────────────────
    total_bll_base = np.mean([baseline[f"bll_O{ln}"] for ln in LINES_TOTAL])
    total_bll_dom = np.mean([domestic[f"bll_O{ln}"] for ln in LINES_TOTAL])
    print(f"\n{'='*70}")
    print(f"SUMMARY: avg total BLL baseline={total_bll_base:.4f}  "
          f"domestic={total_bll_dom:.4f}  delta={total_bll_dom - total_bll_base:+.4f}")
    side_bll_base = np.mean([baseline[f"bll_side_O{ln}"] for ln in LINES_SIDE])
    side_bll_dom = np.mean([domestic[f"bll_side_O{ln}"] for ln in LINES_SIDE])
    print(f"       avg side  BLL baseline={side_bll_base:.4f}  "
          f"domestic={side_bll_dom:.4f}  delta={side_bll_dom - side_bll_base:+.4f}")
    print(f"  Unique predictions: {len(set(np.round(dom_lh + dom_la, 2)))} "
          f"vs 1 (baseline)")


def sources_per_comp(tp, g) -> float:
    """% of matches where at least one team has a domestic profile."""
    mf = tp._team_feats.get("yellows", {})
    n = 0
    for _, r in g.iterrows():
        h = mf.get(r.home_team) or mf.get(r.home_team.lower())
        a = mf.get(r.away_team) or mf.get(r.away_team.lower())
        if h or a:
            n += 1
    return 100.0 * n / max(len(g), 1)


if __name__ == "__main__":
    main()
