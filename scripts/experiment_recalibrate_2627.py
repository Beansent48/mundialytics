"""Experiment: recalibrate hyperparameters for the 2026-27 season.

Three experiments, all measured out-of-sample on 26/27 against the deployed
baseline. NOTHING here changes what is served.

  A) Re-scan (gamma, rho, goal_temper) on the historical walk-forward cache
     (20/21-25/26) and score the winners on 26/27.
  B) Update market_level_shift K using 26/27 data.
  C) Rolling recalibration: re-scan gamma/rho monthly within 26/27 (each month
     trained on all prior data including earlier 26/27 months).

Usage:
    python scripts/experiment_recalibrate_2627.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import poisson
from unicodedata import normalize as uni_normalize

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data/processed/enriched/understat_xg/walkforward_preds.csv"
FD = ROOT / "data/raw/football_data"
PRED_LOG = ROOT / "data/processed/logs/predictions_log.csv"
KMAX = 12

# Current deployed values
DEPLOYED = {
    "gamma": 1.3,
    "rho": -0.06,     # outcome_rho
    "temper": 1.05,    # goal_temper
    "contrast_only": True,
    "market_level_k": 70,
}

# ── Helpers (from experiment_scoreline_calibration.py) ────────────────────────

def tempered_pmf(lam: np.ndarray, theta: float) -> np.ndarray:
    k = np.arange(KMAX + 1)
    base = poisson.pmf(k[None, :], lam[:, None]) ** theta
    return base / base.sum(axis=1, keepdims=True)


def _tau_lowcells(lh, la, rho):
    clip = lambda x: np.clip(x, 0.05, 3.0)
    return {
        (0, 0): clip(1.0 - rho * lh * la),
        (0, 1): clip(1.0 + rho * lh),
        (1, 0): clip(1.0 + rho * la),
        (1, 1): clip(1.0 - rho * np.ones_like(lh)),
    }


def _normaliser(ph, pa, tau):
    z = np.ones(ph.shape[0])
    for (i, j), t in tau.items():
        z = z + ph[:, i] * pa[:, j] * (t - 1.0)
    return z


def sharpen_contrast_only(ph_arr, pd_arr, pa_arr, gamma):
    t = np.stack([ph_arr, pd_arr, pa_arr], axis=1)
    t = np.clip(t, 1e-9, 1.0)
    u = np.log(t[:, 0] / t[:, 1])
    v = np.log(t[:, 2] / t[:, 1])
    s = (u + v) / 2.0
    d = (u - v) / 2.0
    d2 = gamma * d
    u2 = s + d2
    v2 = s - d2
    log_pd = -np.logaddexp(0.0, np.logaddexp(u2, v2))
    lpH = u2 + log_pd
    lpA = v2 + log_pd
    return np.exp(lpH), np.exp(log_pd), np.exp(lpA)


def outcome_probs_raw(lh, la, rho, temper):
    ph = tempered_pmf(lh, temper)
    pa = tempered_pmf(la, temper)
    n = len(lh)
    mh = np.zeros(n)
    md = np.zeros(n)
    for i in range(KMAX + 1):
        md += ph[:, i] * pa[:, i]
        for j in range(i):
            mh += ph[:, i] * pa[:, j]
    ma = 1.0 - mh - md
    tau = _tau_lowcells(lh, la, rho)
    z = _normaliser(ph, pa, tau)
    md = md + ph[:, 0] * pa[:, 0] * (tau[(0, 0)] - 1.0) + ph[:, 1] * pa[:, 1] * (tau[(1, 1)] - 1.0)
    mh = mh + ph[:, 1] * pa[:, 0] * (tau[(1, 0)] - 1.0)
    ma = ma + ph[:, 0] * pa[:, 1] * (tau[(0, 1)] - 1.0)
    return mh / z, md / z, ma / z


def outcome_probs_full(lh, la, rho, temper, gamma, contrast_only=True):
    mh, md, ma = outcome_probs_raw(lh, la, rho, temper)
    if abs(gamma - 1.0) > 1e-9:
        if contrast_only:
            mh, md, ma = sharpen_contrast_only(mh, md, ma, gamma)
        else:
            t = np.stack([mh, md, ma], axis=1) ** gamma
            s = t.sum(axis=1, keepdims=True)
            t = t / s
            mh, md, ma = t[:, 0], t[:, 1], t[:, 2]
    return mh, md, ma


def rps_1x2(hg, ag, mh, md, ma):
    y = np.where(hg > ag, 0, np.where(hg == ag, 1, 2))
    P = np.stack([mh, md, ma], axis=1)
    Y = np.zeros_like(P)
    Y[np.arange(len(y)), y] = 1
    cp, cy = np.cumsum(P, axis=1), np.cumsum(Y, axis=1)
    return float(((cp - cy) ** 2)[:, :2].sum(axis=1).mean() / 2)


def eval_config(hg, ag, lh, la, rho, temper, gamma, contrast_only=True):
    mh, md, ma = outcome_probs_full(lh, la, rho, temper, gamma, contrast_only)
    return rps_1x2(hg, ag, mh, md, ma)


# ── Load 26/27 predictions + results ─────────────────────────────────────────

def norm(s):
    if pd.isna(s):
        return ""
    s = str(s).strip().lower()
    s = uni_normalize("NFKD", s).encode("ascii", "ignore").decode()
    return s


def load_2627_data():
    preds = pd.read_csv(PRED_LOG, low_memory=False)
    p1x2 = preds[preds["mercado"] == "1X2"].copy()
    for c in ["p_home", "p_draw", "p_away", "lambda_home", "lambda_away"]:
        p1x2[c] = pd.to_numeric(p1x2[c], errors="coerce")
    p1x2["fecha_dt"] = pd.to_datetime(p1x2["fecha"], errors="coerce")
    p1x2["home_norm"] = p1x2["home"].apply(norm)
    p1x2["away_norm"] = p1x2["away"].apply(norm)

    results = []
    for f in sorted(FD.glob("2627_*.csv")):
        df = pd.read_csv(f, encoding="latin1")
        div = df.columns[0]
        df = df.rename(columns={div: "Div"})
        df["Div"] = df["Div"].str.strip()
        results.append(df)
    res = pd.concat(results, ignore_index=True)
    res["date_parsed"] = pd.to_datetime(res["Date"], format="%d/%m/%Y", dayfirst=True, errors="coerce")
    res["home_norm"] = res["HomeTeam"].apply(norm)
    res["away_norm"] = res["AwayTeam"].apply(norm)

    merged = p1x2.merge(
        res[["home_norm", "away_norm", "date_parsed", "FTHG", "FTAG", "FTR"]],
        left_on=["home_norm", "away_norm", "fecha_dt"],
        right_on=["home_norm", "away_norm", "date_parsed"],
        how="inner",
    )
    valid = merged.dropna(subset=["p_home", "p_draw", "p_away", "lambda_home", "lambda_away", "FTR"]).copy()
    valid["hg"] = valid["FTHG"].astype(int).clip(upper=KMAX)
    valid["ag"] = valid["FTAG"].astype(int).clip(upper=KMAX)
    valid["lh"] = valid["lambda_home"].astype(float)
    valid["la"] = valid["lambda_away"].astype(float)
    valid["month"] = valid["fecha_dt"].dt.to_period("M")
    return valid


# ── Experiment A: re-scan hyperparams on historical data, score on 26/27 ──────

def experiment_a(hist: pd.DataFrame, test: pd.DataFrame):
    print("=" * 70)
    print("EXPERIMENT A: Re-scan gamma / rho / temper on 20/21-25/26,")
    print("              score on 26/27")
    print("=" * 70)

    hg_t = test["hg"].to_numpy()
    ag_t = test["ag"].to_numpy()
    lh_t = test["lh"].to_numpy()
    la_t = test["la"].to_numpy()

    hg_h = hist["hg"].to_numpy().clip(max=KMAX)
    ag_h = hist["ag"].to_numpy().clip(max=KMAX)
    lh_h = hist["lh"].to_numpy()
    la_h = hist["la"].to_numpy()

    # Deployed baseline on 26/27
    base_rps = eval_config(hg_t, ag_t, lh_t, la_t,
                           DEPLOYED["rho"], DEPLOYED["temper"],
                           DEPLOYED["gamma"], DEPLOYED["contrast_only"])
    print(f"\nDeployed baseline on 26/27: RPS = {base_rps:.5f}")
    print(f"  (gamma={DEPLOYED['gamma']}, rho={DEPLOYED['rho']}, temper={DEPLOYED['temper']})")

    # Grid search on historical
    gammas = np.round(np.arange(1.0, 1.61, 0.05), 2)
    rhos = np.round(np.arange(-0.15, 0.03, 0.01), 2)
    tempers = np.round(np.arange(1.0, 1.21, 0.05), 2)

    print(f"\nSearching {len(gammas)}x{len(rhos)}x{len(tempers)} = {len(gammas)*len(rhos)*len(tempers)} combos on historical data...")

    best_hist_rps = float("inf")
    best_params = None
    for gamma in gammas:
        for rho in rhos:
            for temper in tempers:
                r = eval_config(hg_h, ag_h, lh_h, la_h, rho, temper, gamma, True)
                if r < best_hist_rps:
                    best_hist_rps = r
                    best_params = (gamma, rho, temper)

    g_opt, r_opt, t_opt = best_params
    print(f"\nBest on historical: gamma={g_opt}, rho={r_opt}, temper={t_opt} (hist RPS={best_hist_rps:.5f})")

    # Score on 26/27
    tuned_rps = eval_config(hg_t, ag_t, lh_t, la_t, r_opt, t_opt, g_opt, True)
    delta = tuned_rps - base_rps
    print(f"On 26/27: deployed={base_rps:.5f} -> tuned={tuned_rps:.5f} (d={delta:+.5f})")

    # Also scan individual params holding others at deployed
    print("\n--- Individual parameter sweeps (26/27 OOS) ---")
    print("Gamma sweep (rho/temper at deployed):")
    for g in gammas:
        r = eval_config(hg_t, ag_t, lh_t, la_t, DEPLOYED["rho"], DEPLOYED["temper"], g, True)
        marker = " <-- deployed" if abs(g - DEPLOYED["gamma"]) < 0.01 else ""
        marker = " <-- BEST" if abs(g - g_opt) < 0.01 else marker
        print(f"  gamma={g:.2f}: RPS={r:.5f} (d={r - base_rps:+.5f}){marker}")

    print("\nRho sweep (gamma/temper at deployed):")
    for rho in rhos:
        r = eval_config(hg_t, ag_t, lh_t, la_t, rho, DEPLOYED["temper"], DEPLOYED["gamma"], True)
        marker = " <-- deployed" if abs(rho - DEPLOYED["rho"]) < 0.005 else ""
        print(f"  rho={rho:+.2f}: RPS={r:.5f} (d={r - base_rps:+.5f}){marker}")

    print("\nTemper sweep (gamma/rho at deployed):")
    for temper in tempers:
        r = eval_config(hg_t, ag_t, lh_t, la_t, DEPLOYED["rho"], temper, DEPLOYED["gamma"], True)
        marker = " <-- deployed" if abs(temper - DEPLOYED["temper"]) < 0.01 else ""
        print(f"  temper={temper:.2f}: RPS={r:.5f} (d={r - base_rps:+.5f}){marker}")

    # Calibration check
    mh, md, ma = outcome_probs_full(lh_t, la_t, DEPLOYED["rho"], DEPLOYED["temper"],
                                     DEPLOYED["gamma"], True)
    mh2, md2, ma2 = outcome_probs_full(lh_t, la_t, r_opt, t_opt, g_opt, True)
    real_h = (hg_t > ag_t).mean()
    real_d = (hg_t == ag_t).mean()
    real_a = (hg_t < ag_t).mean()
    print(f"\nCalibration on 26/27:")
    print(f"  Real:     H={real_h:.3f}  D={real_d:.3f}  A={real_a:.3f}")
    print(f"  Deployed: H={mh.mean():.3f}  D={md.mean():.3f}  A={ma.mean():.3f}")
    print(f"  Tuned:    H={mh2.mean():.3f}  D={md2.mean():.3f}  A={ma2.mean():.3f}")

    return {"deployed": base_rps, "tuned": tuned_rps, "params": best_params}


# ── Experiment B: market level K ──────────────────────────────────────────────

def experiment_b(test: pd.DataFrame):
    print("\n" + "=" * 70)
    print("EXPERIMENT B: Market level K sensitivity on 26/27")
    print("=" * 70)

    # This is harder to test in isolation because market_level affects the lambdas
    # themselves before they reach the prediction. We can measure the GOALS
    # calibration at different K values to see if K=70 is still optimal.
    total_goals = (test["FTHG"] + test["FTAG"]).mean()
    pred_goals = (test["lh"] + test["la"]).mean()
    ratio = total_goals / pred_goals

    print(f"\nGoals: predicted={pred_goals:.3f} actual={total_goals:.3f} ratio={ratio:.3f}")
    print(f"The model underpredicts by {(ratio - 1)*100:.1f}%")
    print(f"Market level K={DEPLOYED['market_level_k']} is meant to close this gap.")
    print(f"\nNote: K affects lambdas BEFORE they reach the log. Changing K requires")
    print(f"re-running the pipeline. We can only measure the RESIDUAL gap here.")
    print(f"If the gap is large, K needs adjustment.")

    if abs(ratio - 1.0) > 0.05:
        print(f"\n** GAP IS {abs(ratio-1)*100:.1f}% — market_level_k likely needs updating **")
        # Estimate what the lambdas should be
        print(f"   Current lambdas would need ~{ratio:.3f}x scaling")
        print(f"   This suggests K should be LOWER (react faster to the season trend)")
        print("   Each K is scored in scripts/experiment_market_level_k.py")
    else:
        print(f"\nGap is within tolerance ({abs(ratio-1)*100:.1f}% < 5%). K=70 is fine.")

    return {"pred_goals": pred_goals, "actual_goals": total_goals, "ratio": ratio}


# ── Experiment C: rolling recalibration within 26/27 ──────────────────────────

def experiment_c(hist: pd.DataFrame, test: pd.DataFrame):
    print("\n" + "=" * 70)
    print("EXPERIMENT C: Rolling monthly recalibration")
    print("=" * 70)

    months = sorted(test["month"].unique())
    print(f"\nMonths available: {[str(m) for m in months]}")

    hg_t = test["hg"].to_numpy()
    ag_t = test["ag"].to_numpy()
    lh_t = test["lh"].to_numpy()
    la_t = test["la"].to_numpy()

    # Deployed: single config all season
    base_rps = eval_config(hg_t, ag_t, lh_t, la_t,
                           DEPLOYED["rho"], DEPLOYED["temper"],
                           DEPLOYED["gamma"], DEPLOYED["contrast_only"])

    # Rolling: for each month, train on all data before it
    hg_h = hist["hg"].to_numpy().clip(max=KMAX)
    ag_h = hist["ag"].to_numpy().clip(max=KMAX)
    lh_h = hist["lh"].to_numpy()
    la_h = hist["la"].to_numpy()

    gammas = np.round(np.arange(1.0, 1.61, 0.1), 1)
    rhos = np.round(np.arange(-0.15, 0.03, 0.02), 2)
    tempers = [1.0, 1.05, 1.10]

    all_rolling_rps = []
    all_fixed_rps = []

    for i, month in enumerate(months):
        m_test = test[test["month"] == month]
        if len(m_test) < 10:
            continue

        hg_m = m_test["hg"].to_numpy()
        ag_m = m_test["ag"].to_numpy()
        lh_m = m_test["lh"].to_numpy()
        la_m = m_test["la"].to_numpy()

        # Training data: all historical + earlier months of 26/27
        earlier = test[test["month"] < month]
        if len(earlier) > 0:
            train_hg = np.concatenate([hg_h, earlier["hg"].to_numpy()])
            train_ag = np.concatenate([ag_h, earlier["ag"].to_numpy()])
            train_lh = np.concatenate([lh_h, earlier["lh"].to_numpy()])
            train_la = np.concatenate([la_h, earlier["la"].to_numpy()])
        else:
            train_hg, train_ag = hg_h, ag_h
            train_lh, train_la = lh_h, la_h

        # Quick grid search
        best_r = float("inf")
        best_p = None
        for g in gammas:
            for rho in rhos:
                for t in tempers:
                    r = eval_config(train_hg, train_ag, train_lh, train_la, rho, t, g, True)
                    if r < best_r:
                        best_r = r
                        best_p = (g, rho, t)

        rolling_rps = eval_config(hg_m, ag_m, lh_m, la_m, best_p[1], best_p[2], best_p[0], True)
        fixed_rps = eval_config(hg_m, ag_m, lh_m, la_m,
                                DEPLOYED["rho"], DEPLOYED["temper"],
                                DEPLOYED["gamma"], True)
        delta = rolling_rps - fixed_rps
        all_rolling_rps.append((rolling_rps, len(m_test)))
        all_fixed_rps.append((fixed_rps, len(m_test)))

        print(f"  {month}: n={len(m_test):3d}  "
              f"fixed={fixed_rps:.5f}  rolling={rolling_rps:.5f}  "
              f"d={delta:+.5f}  chosen=g{best_p[0]:.1f}/r{best_p[1]:+.2f}/t{best_p[2]:.2f}")

    if all_rolling_rps:
        pool_r = sum(r * n for r, n in all_rolling_rps) / sum(n for _, n in all_rolling_rps)
        pool_f = sum(r * n for r, n in all_fixed_rps) / sum(n for _, n in all_fixed_rps)
        d = pool_r - pool_f
        print(f"\n  Pooled: fixed={pool_f:.5f}  rolling={pool_r:.5f}  d={d:+.5f}")
        if d < -0.0001:
            print(f"  ** Rolling recalibration IMPROVES by {abs(d):.5f} RPS **")
        elif d > 0.0001:
            print(f"  ** Rolling recalibration HURTS by {d:.5f} RPS (overfit) **")
        else:
            print(f"  Rolling recalibration makes no meaningful difference.")

    return {"pool_fixed": pool_f, "pool_rolling": pool_r}


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    print("Loading data...")
    hist = pd.read_csv(CACHE)
    hist["hg"] = hist["hg"].clip(upper=KMAX).astype(int)
    hist["ag"] = hist["ag"].clip(upper=KMAX).astype(int)

    test = load_2627_data()
    print(f"Historical walk-forward: {len(hist)} matches (20/21-25/26)")
    print(f"26/27 test set: {len(test)} settled matches with lambdas")

    if len(test) < 50:
        print("Not enough 26/27 data to run experiments. Aborting.")
        return

    result_a = experiment_a(hist, test)
    result_b = experiment_b(test)
    result_c = experiment_c(hist, test)

    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"A) Hyperparams re-scan: deployed={result_a['deployed']:.5f} -> tuned={result_a['tuned']:.5f} "
          f"(d={result_a['tuned'] - result_a['deployed']:+.5f})")
    print(f"   Best params: gamma={result_a['params'][0]}, rho={result_a['params'][1]}, temper={result_a['params'][2]}")
    print(f"B) Goals gap: pred={result_b['pred_goals']:.3f} actual={result_b['actual_goals']:.3f} "
          f"({(result_b['ratio']-1)*100:+.1f}%)")
    print(f"C) Rolling recalibration: fixed={result_c['pool_fixed']:.5f} rolling={result_c['pool_rolling']:.5f} "
          f"(d={result_c['pool_rolling'] - result_c['pool_fixed']:+.5f})")


if __name__ == "__main__":
    main()
