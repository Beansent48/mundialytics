from __future__ import annotations

"""Walk-forward validation: European yellow card differentiation.

Uses historical UEFA team stats from ESPN (espn_uefa_history.csv) + the
domestic big-5 foundation to validate three approaches:

  A. Baseline: flat Elo calibration (current deployed, b=0 for yellows)
  B. Domestic profiles: use big-5 TeamPropsModel team profiles for UEFA teams
  C. UEFA rolling: build EWMA yellow card profiles from UEFA match history
  D. Combined: domestic + UEFA rolling (E adds the referee)
  F. Deployed: 50/50 domestic / competition mean plus the fouls signal
  G. Control: the prior competition mean, no team information at all

THE LEAK, FIXED 2027-01-01. Until then the domestic model was fitted ONCE on the
whole foundation and scored on 2024-25 and 2025-26, whose matches it had seen.
It is now refitted per fold on matches before the fold's first tie. --leaky
reproduces the old behaviour. G is there because A is a stale flat constant:
beating A can be a better average and nothing to do with the teams.
Criterion, written before running: the deployed blend F is supported if it beats
G in 3/3 folds and the pooled paired 95% interval excludes zero.

Walk-forward folds: train up to season S-1, test on season S.
Metric: binary log-loss on O/U lines (3.5, 4.5, 5.5 total; 1.5, 2.5 side).

    python scripts/experiment_euro_yellows_wf.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import nbinom, poisson

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

LINES_TOTAL = [3.5, 4.5, 5.5]
LINES_SIDE = [1.5, 2.5]
ELO_CAL = {
    "c": 0.7641636374112821,
    "hfa": -0.11430491587784967,
    "disp": 1.1332974580917254,
}


def bll(y: np.ndarray, p: np.ndarray) -> float:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())


def p_over(lam, line, disp=1.13):
    k = int(np.floor(line))
    lam = np.clip(np.asarray(lam, float), 0.2, 40.0)
    if disp > 1.05:
        r = lam / (disp - 1.0)
        return 1.0 - nbinom.cdf(k, r, 1.0 / disp)
    return 1.0 - poisson.cdf(k, lam)


def load_uefa_data() -> pd.DataFrame:
    """Load all UEFA match data: historical + current season."""
    hist_path = ROOT / "data/external/advanced/espn/espn_uefa_history.csv"
    curr_team = ROOT / "data/external/advanced/espn/espn_team_match_uefa.csv"
    curr_match = ROOT / "data/external/advanced/espn/espn_matches_uefa.csv"

    parts = []

    if hist_path.exists():
        h = pd.read_csv(hist_path, dtype={"event_id": str})
        parts.append(h)
        print(f"Historical: {len(h)} team-rows")

    if curr_team.exists() and curr_match.exists():
        t = pd.read_csv(curr_team, dtype={"event_id": str})
        m = pd.read_csv(curr_match, dtype={"event_id": str})
        # Drop date from team file if it exists (matches file has the canonical one)
        if "date" in t.columns:
            t = t.drop(columns=["date"])
        t = t.merge(m[["event_id", "season", "home_team", "away_team", "date", "competition"]],
                     on="event_id", how="left")
        if "season" not in t.columns or t["season"].isna().all():
            t["season"] = "2026-2027"
        parts.append(t)
        print(f"Current season: {len(t)} team-rows")

    if not parts:
        raise FileNotFoundError("No UEFA data found")

    df = pd.concat(parts, ignore_index=True)
    df = df.drop_duplicates(subset=["event_id", "team"], keep="last")
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    return df


def to_match_level(team_rows: pd.DataFrame) -> pd.DataFrame:
    """Convert per-side rows to match-level with hy/ay/hf/af columns."""
    home = team_rows[team_rows.team.str.lower() == team_rows.home_team.str.lower()]
    away = team_rows[team_rows.team.str.lower() == team_rows.away_team.str.lower()]

    h = home[["event_id", "yellows", "fouls"]].rename(
        columns={"yellows": "hy", "fouls": "hf"})
    a = away[["event_id", "yellows", "fouls"]].rename(
        columns={"yellows": "ay", "fouls": "af"})
    both = h.merge(a, on="event_id")

    meta = team_rows.drop_duplicates("event_id")[
        ["event_id", "season", "competition", "date", "home_team", "away_team"]]
    both = both.merge(meta, on="event_id")
    both["ty"] = both.hy + both.ay
    both["tf"] = both.hf + both.af
    return both


def load_uefa_referees() -> pd.DataFrame | None:
    p = ROOT / "data/external/advanced/espn/espn_uefa_referees.csv"
    if not p.exists():
        return None
    return pd.read_csv(p, dtype={"event_id": str})


def build_uefa_rolling(team_rows: pd.DataFrame, cutoff) -> dict[str, dict]:
    """Build per-team EWMA yellow card profiles from UEFA history before cutoff."""
    df = team_rows[team_rows.date < cutoff].copy()
    df = df.sort_values("date")
    profiles = {}
    for team, g in df.groupby("team"):
        if len(g) < 3:
            continue
        yc = g["yellows"].astype(float)
        profiles[team.lower()] = {
            "for_ewm": float(yc.ewm(halflife=5).mean().iloc[-1]),
            "for_r5": float(yc.tail(5).mean()),
            "for_r10": float(yc.tail(10).mean()),
            "n_matches": len(g),
        }
    return profiles


def build_referee_tendency(refs: pd.DataFrame, team_rows: pd.DataFrame,
                           cutoff) -> dict[str, float]:
    """Referee shrunk mean deviation from competition mean (like ref_dev domestic)."""
    if refs is None:
        return {}
    r = refs[pd.to_datetime(refs.date, errors="coerce") < cutoff].copy()
    r = r[r.referee.fillna("").astype(str).str.len() > 0]
    if len(r) < 20:
        return {}

    # match-level yellows
    mr = team_rows[team_rows.date < cutoff].copy()
    match_tot = mr.groupby("event_id")["yellows"].sum().reset_index()
    match_tot.columns = ["event_id", "total_yellows"]
    r = r.merge(match_tot, on="event_id", how="left").dropna(subset=["total_yellows"])

    # competition mean
    comp_mean = r.groupby("competition")["total_yellows"].mean()
    r["dev"] = r["total_yellows"] - r["competition"].map(comp_mean)

    out = {}
    shrink = 15.0
    for ref, g in r.groupby("referee"):
        g = g.sort_values("date")
        n = len(g)
        s = g["dev"].sum()
        out[ref.lower().strip()] = float(s / (n + shrink))
    return out


def fit_domestic_tp(cutoff=None):
    """Fit domestic TeamPropsModel (with cross-feat workaround)."""
    from mundialytics.props import team_props
    from mundialytics.props.team_props import TeamPropsModel

    found = pd.read_csv(ROOT / "data/processed/foundation_big5_multi_season.csv",
                        low_memory=False)
    found["date"] = pd.to_datetime(found["date"], errors="coerce")
    if cutoff is not None:
        found = found[found["date"] < cutoff].copy()

    saved = team_props.CROSS_FEAT.copy()
    team_props.CROSS_FEAT = {}
    try:
        tp = TeamPropsModel()
        tp.fit(found, root=str(ROOT))
    finally:
        team_props.CROSS_FEAT = saved
    return tp


def prior_context(tp, prior):
    """The deployed EuroEventContext, per competition, from PRIOR ties only."""
    from mundialytics.statistical_core.competition.european import EuroEventContext

    both = prior.dropna(subset=["tf", "ty"])
    slope = float(np.polyfit(both.tf, both.ty, 1)[0])
    out = {}
    for comp in list(prior.competition.unique()) + [None]:
        sub = prior[prior.competition == comp] if comp else prior
        sub = sub if len(sub) >= 10 else prior
        means = {"yellows": {"home": float(sub.hy.mean()), "away": float(sub.ay.mean())},
                 "fouls": {"home": float(sub.hf.mean()), "away": float(sub.af.mean())}}
        out[comp] = EuroEventContext(tp=tp, comp_means=means, fouls_slope=slope,
                                     fouls_mean=float(both.tf.mean()))
    return out


def per_match_bll(matches, lam_h, lam_a, disp):
    """Mean log loss over the three total lines, one value per match."""
    tot = np.asarray(lam_h) + np.asarray(lam_a)
    out = []
    for ln in LINES_TOTAL:
        y = (matches["ty"].to_numpy() > ln).astype(float)
        q = np.clip(p_over(tot, ln, disp), 1e-6, 1 - 1e-6)
        out.append(-(y * np.log(q) + (1 - y) * np.log(1 - q)))
    return np.mean(out, axis=0)


def evaluate(matches, lam_h, lam_a, disp, label="") -> dict:
    lam_tot = np.asarray(lam_h) + np.asarray(lam_a)
    res = {"label": label, "n": len(matches)}
    for ln in LINES_TOTAL:
        actual = (matches["ty"].to_numpy() > ln).astype(float)
        pred = p_over(lam_tot, ln, disp)
        res[f"O{ln}"] = bll(actual, pred)
    for ln in LINES_SIDE:
        act = np.concatenate([(matches["hy"].to_numpy() > ln).astype(float),
                              (matches["ay"].to_numpy() > ln).astype(float)])
        pred = np.concatenate([p_over(lam_h, ln, disp), p_over(lam_a, ln, disp)])
        res[f"side_O{ln}"] = bll(act, pred)
    return res


def predict_match(row, tp, uefa_profiles, ref_tend, referee,
                  euro_mean_h, euro_mean_a, shrink_uefa=8):
    """Predict per-side yellows for one European match.

    Priority:
    1. Both domestic -> full predict_fixture
    2. Mix domestic + UEFA rolling
    3. UEFA rolling only (shrunk to European mean)
    4. Fallback to European mean
    """
    mf = tp._team_feats.get("yellows", {}) if tp else {}

    def dom_rate(team):
        st = mf.get(team) or mf.get(team.lower())
        return float(st["for_ewm"]) if st else None

    def uefa_rate(team, default):
        p = uefa_profiles.get(team.lower())
        if p is None:
            return None
        n = p["n_matches"]
        raw = p["for_ewm"]
        return float((n * raw + shrink_uefa * default) / (n + shrink_uefa))

    # Try full domestic first
    if tp:
        res = tp.predict_fixture(row.home_team, row.away_team)
        yel = res.get("yellows")
        if yel and yel.get("lambda_home") is not None:
            lh, la = yel["lambda_home"], yel["lambda_away"]
            # Referee adjustment
            if referee and ref_tend:
                rd = ref_tend.get(referee.lower().strip(), 0.0)
                lh = max(0.3, lh + rd / 2)
                la = max(0.3, la + rd / 2)
            return lh, la, "both_dom"

    # Per-side: domestic > UEFA rolling > euro mean
    rh_dom = dom_rate(row.home_team)
    ra_dom = dom_rate(row.away_team)
    rh_uefa = uefa_rate(row.home_team, euro_mean_h)
    ra_uefa = uefa_rate(row.away_team, euro_mean_a)

    lh = rh_dom if rh_dom is not None else (rh_uefa if rh_uefa is not None else euro_mean_h)
    la = ra_dom if ra_dom is not None else (ra_uefa if ra_uefa is not None else euro_mean_a)

    source = "mix"
    if rh_dom is None and ra_dom is None:
        source = "uefa_only" if (rh_uefa is not None or ra_uefa is not None) else "fallback"

    if referee and ref_tend:
        rd = ref_tend.get(referee.lower().strip(), 0.0)
        lh = max(0.3, lh + rd / 2)
        la = max(0.3, la + rd / 2)

    return lh, la, source


def main():
    print("=" * 70)
    print("European Yellows Walk-Forward Validation")
    print("=" * 70)

    team_rows = load_uefa_data()
    matches = to_match_level(team_rows)
    refs = load_uefa_referees()

    seasons = sorted(matches.season.dropna().unique())
    print(f"\nSeasons: {seasons}")
    print(f"Total matches: {len(matches)}")
    for s in seasons:
        g = matches[matches.season == s]
        print(f"  {s}: {len(g)} matches, mean yellows={g.ty.mean():.2f}")

    # Walk-forward: test on each season, using everything before as "train"
    test_seasons = [s for s in seasons if s >= "2024-2025"]
    if len(test_seasons) < 2:
        print("Need at least 2 test seasons for walk-forward. Fetching more data...")
        return

    print(f"\nTest seasons: {test_seasons}")
    leaky = "--leaky" in sys.argv
    print("Fitting the domestic model " + ("ONCE on everything (leaky)" if leaky else "per fold"))
    if leaky:
        shared = fit_domestic_tp()
        models = {s: shared for s in test_seasons}
    else:
        from joblib import Parallel, delayed
        cuts = [matches[matches.season == s].date.min() for s in test_seasons]
        models = dict(zip(test_seasons, Parallel(n_jobs=3)(
            delayed(fit_domestic_tp)(c) for c in cuts)))
    paired = {"F-A": [], "F-G": [], "B-G": []}

    fold_results = {arm: [] for arm in ["A_flat", "B_domestic", "C_uefa_roll",
                                         "D_dom+uefa", "E_dom+uefa+ref",
                                         "F_deployed", "G_mean"]}

    for test_season in test_seasons:
        test = matches[matches.season == test_season].reset_index(drop=True)
        cutoff = test.date.dropna().min()
        tp = models[test_season]
        if len(test) < 20:
            print(f"\n  {test_season}: only {len(test)} matches, skipping")
            continue

        # UEFA rolling profiles from prior matches
        uefa_profiles = build_uefa_rolling(team_rows, cutoff)
        ref_tend = build_referee_tendency(refs, team_rows, cutoff)

        # European mean from PRIOR data
        prior = matches[matches.date < cutoff]
        if len(prior) < 20:
            euro_mean_h = 1.76
            euro_mean_a = 1.94
        else:
            euro_mean_h = prior.hy.mean()
            euro_mean_a = prior.ay.mean()
        euro_disp = float(np.clip(prior.ty.var() / max(prior.ty.mean(), 1e-9), 1.0, 3.0)) if len(prior) > 20 else 1.13

        # Referee lookup for test matches
        ref_map = {}
        if refs is not None:
            ref_lookup = refs.set_index("event_id")["referee"]
            ref_map = ref_lookup.to_dict()

        print(f"\n  {test_season}: {len(test)} matches, cutoff={cutoff:%Y-%m-%d}")
        print(f"    euro mean: h={euro_mean_h:.3f} a={euro_mean_a:.3f} disp={euro_disp:.2f}")
        print(f"    UEFA profiles: {len(uefa_profiles)} teams")
        print(f"    referee tendencies: {len(ref_tend)} refs")

        # A: flat Elo baseline (current deployed)
        flat_lh = np.full(len(test), np.exp(ELO_CAL["c"] + ELO_CAL["hfa"]))
        flat_la = np.full(len(test), np.exp(ELO_CAL["c"]))
        a_res = evaluate(test, flat_lh, flat_la, ELO_CAL["disp"], "A_flat")
        fold_results["A_flat"].append(a_res)

        # B: domestic profiles only
        b_lh, b_la = [], []
        for _, r in test.iterrows():
            lh, la, _ = predict_match(r, tp, {}, {}, None, euro_mean_h, euro_mean_a)
            b_lh.append(lh)
            b_la.append(la)
        b_res = evaluate(test, np.array(b_lh), np.array(b_la), euro_disp, "B_domestic")
        fold_results["B_domestic"].append(b_res)

        # C: UEFA rolling only (no domestic)
        c_lh, c_la = [], []
        for _, r in test.iterrows():
            lh, la, _ = predict_match(r, None, uefa_profiles, {}, None,
                                      euro_mean_h, euro_mean_a)
            c_lh.append(lh)
            c_la.append(la)
        c_res = evaluate(test, np.array(c_lh), np.array(c_la), euro_disp, "C_uefa_roll")
        fold_results["C_uefa_roll"].append(c_res)

        # D: domestic + UEFA rolling
        d_lh, d_la, d_sources = [], [], []
        for _, r in test.iterrows():
            lh, la, src = predict_match(r, tp, uefa_profiles, {}, None,
                                        euro_mean_h, euro_mean_a)
            d_lh.append(lh)
            d_la.append(la)
            d_sources.append(src)
        d_res = evaluate(test, np.array(d_lh), np.array(d_la), euro_disp, "D_dom+uefa")
        fold_results["D_dom+uefa"].append(d_res)
        from collections import Counter
        sc = Counter(d_sources)
        print(f"    D sources: {dict(sc)}")

        # E: domestic + UEFA rolling + referee
        e_lh, e_la = [], []
        for _, r in test.iterrows():
            referee = ref_map.get(str(r.event_id), "")
            lh, la, _ = predict_match(r, tp, uefa_profiles, ref_tend, referee,
                                      euro_mean_h, euro_mean_a)
            e_lh.append(lh)
            e_la.append(la)
        e_res = evaluate(test, np.array(e_lh), np.array(e_la), euro_disp, "E_dom+uefa+ref")
        fold_results["E_dom+uefa+ref"].append(e_res)

        # F: the deployed blend, G: the competition mean it blends with
        ctx = prior_context(tp, prior)
        f_lam, g_lam = [], []
        for _, r in test.iterrows():
            c = ctx.get(r.competition, ctx[None])
            f_lam.append(c.enrich_side(r.home_team, r.away_team, "yellows"))
            g_lam.append((c.comp_means["yellows"]["home"], c.comp_means["yellows"]["away"]))
        f_lam, g_lam = np.array(f_lam), np.array(g_lam)
        disp = ELO_CAL["disp"]
        fold_results["F_deployed"].append(evaluate(test, f_lam[:, 0], f_lam[:, 1], disp))
        fold_results["G_mean"].append(evaluate(test, g_lam[:, 0], g_lam[:, 1], disp))
        la_ = per_match_bll(test, flat_lh, flat_la, disp)
        lf_ = per_match_bll(test, f_lam[:, 0], f_lam[:, 1], disp)
        lg_ = per_match_bll(test, g_lam[:, 0], g_lam[:, 1], disp)
        lb_ = per_match_bll(test, np.array(b_lh), np.array(b_la), disp)
        paired["F-A"].append(lf_ - la_)
        paired["F-G"].append(lf_ - lg_)
        paired["B-G"].append(lb_ - lg_)

        # Print fold results
        lines_to_show = ["O3.5", "O4.5", "O5.5"]
        print(f"\n    {'Arm':20s}", end="")
        for ln in lines_to_show:
            print(f" {ln:>8s}", end="")
        print(f" {'avg':>8s}")
        for arm, res_list in fold_results.items():
            r = res_list[-1]
            vals = [r.get(ln, 0) for ln in lines_to_show]
            avg = np.mean(vals)
            base_avg = np.mean([fold_results["A_flat"][-1].get(ln, 0) for ln in lines_to_show])
            delta = avg - base_avg
            print(f"    {arm:20s}", end="")
            for v in vals:
                print(f" {v:8.4f}", end="")
            tag = "BETTER" if delta < -0.001 else "WORSE" if delta > 0.001 else "~"
            print(f" {avg:8.4f} ({delta:+.4f}) {tag}")

    # Summary across folds
    print(f"\n{'='*70}")
    print("SUMMARY (pooled across folds)")
    print(f"{'='*70}")
    lines_all = ["O3.5", "O4.5", "O5.5", "side_O1.5", "side_O2.5"]
    print(f"\n{'Arm':20s}", end="")
    for ln in lines_all:
        print(f" {ln:>10s}", end="")
    print(f" {'avg_total':>10s} {'wins':>5s}")

    for arm in fold_results:
        folds = fold_results[arm]
        if not folds:
            continue
        pooled = {}
        for ln in lines_all:
            vals_n = [(f[ln], f["n"]) for f in folds if ln in f]
            pooled[ln] = sum(v * n for v, n in vals_n) / max(sum(n for _, n in vals_n), 1)
        avg_total = np.mean([pooled[f"O{ln}"] for ln in [3.5, 4.5, 5.5]])
        base_pooled = {}
        for ln in lines_all:
            vals_n = [(f[ln], f["n"]) for f in fold_results["A_flat"] if ln in f]
            base_pooled[ln] = sum(v * n for v, n in vals_n) / max(sum(n for _, n in vals_n), 1)
        base_avg = np.mean([base_pooled[f"O{ln}"] for ln in [3.5, 4.5, 5.5]])
        delta = avg_total - base_avg
        # Count wins (folds where avg total BLL is better than baseline)
        wins = sum(1 for i, f in enumerate(folds)
                   if np.mean([f.get(f"O{ln}", 0) for ln in [3.5, 4.5, 5.5]])
                   < np.mean([fold_results["A_flat"][i].get(f"O{ln}", 0) for ln in [3.5, 4.5, 5.5]]))

        print(f"{arm:20s}", end="")
        for ln in lines_all:
            d = pooled[ln] - base_pooled[ln]
            print(f" {d:+10.4f}", end="")
        tag = "BETTER" if delta < -0.001 else "WORSE" if delta > 0.001 else "~"
        print(f" {delta:+10.4f} {wins}/{len(folds)} {tag}")

    print("\nPaired differences, mean log loss over the three total lines")
    rng = np.random.default_rng(0)
    for name, parts in paired.items():
        d = np.concatenate(parts)
        boot = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(5000)]
        lo, hi = np.percentile(boot, [2.5, 97.5])
        folds = "  ".join(f"{x.mean():+.4f}" for x in parts)
        print(f"  {name}: {d.mean():+.4f} [{lo:+.4f}, {hi:+.4f}]  "
              f"{sum(x.mean() < 0 for x in parts)}/{len(parts)} folds ({folds})")


if __name__ == "__main__":
    main()
