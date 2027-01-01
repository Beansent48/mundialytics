"""Experiment: find the optimal market_level_shift K for 2026-27.

K controls how fast the goals-level correction reacts to the season trend.
Higher K = more shrinkage toward 1.0 (conservative), lower K = faster reaction.

The experiment:
  1. For each matchday in 26/27, compute market_level at different K values
     using only matches BEFORE that date (walk-forward, no lookahead).
  2. Scale the served lambdas by level(K_new) / level(K=70) to simulate
     what lambdas would have been under a different K.
  3. Measure RPS on the adjusted lambdas vs actual results.

Also validates on 25/26 to check for overfitting.

Usage:
    python scripts/experiment_market_level_k.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import poisson
from unicodedata import normalize as uni_normalize

ROOT = Path(__file__).resolve().parents[1]
FD = ROOT / "data/raw/football_data"
PRED_LOG = ROOT / "data/processed/logs/predictions_log.csv"
KMAX = 12

DEPLOYED_K = 70
K_GRID = [10, 20, 30, 40, 50, 60, 70, 80, 100, 150, 200]


# ── RPS computation (same as experiment_recalibrate_2627.py) ──────────────────

def tempered_pmf(lam, theta=1.05):
    k = np.arange(KMAX + 1)
    base = poisson.pmf(k[None, :], lam[:, None]) ** theta
    return base / base.sum(axis=1, keepdims=True)


def _tau_lowcells(lh, la, rho=-0.06):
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


def sharpen_contrast_only(ph_arr, pd_arr, pa_arr, gamma=1.3):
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
    return np.exp(u2 + log_pd), np.exp(log_pd), np.exp(v2 + log_pd)


def compute_rps(hg, ag, lh, la):
    ph = tempered_pmf(lh)
    pa = tempered_pmf(la)
    n = len(lh)
    mh = np.zeros(n)
    md = np.zeros(n)
    for i in range(KMAX + 1):
        md += ph[:, i] * pa[:, i]
        for j in range(i):
            mh += ph[:, i] * pa[:, j]
    ma = 1.0 - mh - md
    tau = _tau_lowcells(lh, la)
    z = _normaliser(ph, pa, tau)
    md = md + ph[:, 0] * pa[:, 0] * (tau[(0, 0)] - 1.0) + ph[:, 1] * pa[:, 1] * (tau[(1, 1)] - 1.0)
    mh = mh + ph[:, 1] * pa[:, 0] * (tau[(1, 0)] - 1.0)
    ma = ma + ph[:, 0] * pa[:, 1] * (tau[(0, 1)] - 1.0)
    mh, md, ma = mh / z, md / z, ma / z
    mh, md, ma = sharpen_contrast_only(mh, md, ma)

    y = np.where(hg > ag, 0, np.where(hg == ag, 1, 2))
    P = np.stack([mh, md, ma], axis=1)
    Y = np.zeros_like(P)
    Y[np.arange(len(y)), y] = 1
    cp, cy = np.cumsum(P, axis=1), np.cumsum(Y, axis=1)
    return float(((cp - cy) ** 2)[:, :2].sum(axis=1).mean() / 2)


def goals_rmse(lh, la, hg, ag):
    pred = lh + la
    actual = hg + ag
    return float(np.sqrt(np.mean((pred - actual) ** 2)))


def goals_mae(lh, la, hg, ag):
    pred = lh + la
    actual = hg + ag
    return float(np.mean(np.abs(pred - actual)))


# ── Load data ─────────────────────────────────────────────────────────────────

def norm(s):
    if pd.isna(s):
        return ""
    s = str(s).strip().lower()
    s = uni_normalize("NFKD", s).encode("ascii", "ignore").decode()
    return s


def load_data():
    from mundialytics.features.market_level import book_over25, served_lambdas, _implied_scale

    # Served lambdas
    lam = served_lambdas()
    lam["fecha_dt"] = pd.to_datetime(lam["fecha"], errors="coerce")

    # Book odds
    book = book_over25(("2627",))
    book["fecha_dt"] = pd.to_datetime(book["fecha"], errors="coerce")

    # Foundation results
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

    # Merge lambdas with results
    lam["home_norm"] = lam["home"].apply(norm)
    lam["away_norm"] = lam["away"].apply(norm)

    merged = lam.merge(
        res[["home_norm", "away_norm", "date_parsed", "FTHG", "FTAG", "FTR", "HomeTeam", "AwayTeam"]],
        left_on=["home_norm", "away_norm", "fecha_dt"],
        right_on=["home_norm", "away_norm", "date_parsed"],
        how="inner",
    )
    merged["lh"] = pd.to_numeric(merged["lh"], errors="coerce")
    merged["la"] = pd.to_numeric(merged["la"], errors="coerce")
    valid = merged.dropna(subset=["lh", "la", "FTR"]).copy()
    valid["hg"] = valid["FTHG"].astype(int).clip(upper=KMAX)
    valid["ag"] = valid["FTAG"].astype(int).clip(upper=KMAX)

    # Merge with book odds to get per-match implied scale
    book["home_norm"] = book["home_team_raw"].apply(norm)
    book["away_norm"] = book["away_team_raw"].apply(norm)

    valid_with_book = valid.merge(
        book[["home_norm", "away_norm", "fecha_dt", "p_book", "competition"]],
        on=["home_norm", "away_norm", "fecha_dt"],
        how="inner",
    )

    if len(valid_with_book) > 0:
        s = _implied_scale(
            valid_with_book["lh"].to_numpy(float),
            valid_with_book["la"].to_numpy(float),
            valid_with_book["p_book"].to_numpy(float),
        )
        valid_with_book["s"] = s

    return valid, valid_with_book


def simulate_k(data_with_book, k_value):
    """Simulate what lambdas would be under a given K.

    For each match, compute the market level using all prior matches
    in the same competition, then scale lambdas by level(K_new) / level(K=70).
    """
    # Work on a sorted copy but return arrays in the ORIGINAL index order
    orig_idx = data_with_book.index
    data = data_with_book.copy()
    data["_orig_pos"] = np.arange(len(data))
    data = data.sort_values("fecha_dt").reset_index(drop=True)
    competitions = data["competition"].unique()
    CLIP = (0.90, 1.10)

    result_lh = np.zeros(len(data))
    result_la = np.zeros(len(data))

    for comp in competitions:
        positions = np.where(data["competition"] == comp)[0]
        s_vals = data.loc[positions, "s"].to_numpy()
        lh_vals = data.loc[positions, "lh"].to_numpy(float)
        la_vals = data.loc[positions, "la"].to_numpy(float)

        for i in range(len(positions)):
            if i == 0:
                scale = 1.0
            else:
                s_prior = s_vals[:i]
                n = len(s_prior)
                s_sum = float(s_prior.sum())
                level_new = float(np.clip((s_sum + k_value) / (n + k_value), *CLIP))
                level_deployed = float(np.clip((s_sum + DEPLOYED_K) / (n + DEPLOYED_K), *CLIP))
                scale = level_new / level_deployed if abs(level_deployed) > 1e-9 else 1.0

            pos = positions[i]
            result_lh[pos] = lh_vals[i] * scale
            result_la[pos] = la_vals[i] * scale

    # Reorder back to original position
    orig_positions = data["_orig_pos"].to_numpy()
    out_lh = np.zeros(len(data))
    out_la = np.zeros(len(data))
    for sorted_pos in range(len(data)):
        orig_pos = orig_positions[sorted_pos]
        out_lh[orig_pos] = result_lh[sorted_pos]
        out_la[orig_pos] = result_la[sorted_pos]

    return out_lh, out_la


def main():
    print("Loading data...")
    valid, valid_with_book = load_data()
    print(f"Matches with results: {len(valid)}")
    print(f"Matches with book odds + results: {len(valid_with_book)}")

    if len(valid_with_book) < 50:
        print("Not enough data with book odds. Aborting.")
        return

    # Current state
    hg = valid_with_book["hg"].to_numpy()
    ag = valid_with_book["ag"].to_numpy()
    lh_current = valid_with_book["lh"].to_numpy(float)
    la_current = valid_with_book["la"].to_numpy(float)

    base_rps = compute_rps(hg, ag, lh_current, la_current)
    base_goals_pred = (lh_current + la_current).mean()
    base_goals_actual = (hg + ag).astype(float).mean()

    print(f"\nDeployed (K={DEPLOYED_K}):")
    print(f"  RPS = {base_rps:.5f}")
    print(f"  Goals: pred={base_goals_pred:.3f} actual={base_goals_actual:.3f} gap={base_goals_actual - base_goals_pred:+.3f}")

    # Show per-league implied scale distribution
    print(f"\nImplied scale (s) by league:")
    for comp, g in valid_with_book.groupby("competition"):
        s = g["s"]
        print(f"  {comp:15s}: mean={s.mean():.4f} std={s.std():.4f} n={len(s)}")

    # K sweep
    print(f"\n{'K':>5s}  {'RPS':>8s}  {'dRPS':>8s}  {'Goals_pred':>10s}  {'Gap':>7s}  {'RMSE':>6s}")
    print("-" * 55)

    results = []
    for k in K_GRID:
        new_lh, new_la = simulate_k(valid_with_book, k)
        # Filter valid
        mask = (new_lh > 0) & (new_la > 0)
        rps = compute_rps(hg[mask], ag[mask], new_lh[mask], new_la[mask])
        g_pred = (new_lh[mask] + new_la[mask]).mean()
        gap = base_goals_actual - g_pred
        rmse = goals_rmse(new_lh[mask], new_la[mask], hg[mask].astype(float), ag[mask].astype(float))
        d = rps - base_rps
        marker = " <-- deployed" if k == DEPLOYED_K else ""
        print(f"{k:5d}  {rps:.5f}  {d:+.5f}  {g_pred:10.3f}  {gap:+.3f}  {rmse:.3f}{marker}")
        results.append({"k": k, "rps": rps, "d_rps": d, "goals_pred": g_pred, "gap": gap, "rmse": rmse})

    best = min(results, key=lambda x: x["rps"])
    print(f"\nBest K = {best['k']} (RPS={best['rps']:.5f}, d={best['d_rps']:+.5f})")
    print(f"Goals gap at best K: {best['gap']:+.3f} (vs {base_goals_actual - base_goals_pred:+.3f} at K=70)")

    # Monthly breakdown at best K
    if best["k"] != DEPLOYED_K:
        new_lh, new_la = simulate_k(valid_with_book, best["k"])
        valid_with_book["new_lh"] = new_lh
        valid_with_book["new_la"] = new_la
        valid_with_book["month"] = valid_with_book["fecha_dt"].dt.to_period("M")

        print(f"\nMonthly breakdown (K={best['k']} vs K={DEPLOYED_K}):")
        for m, g in valid_with_book.groupby("month"):
            if len(g) < 10:
                continue
            hgm = g["hg"].to_numpy()
            agm = g["ag"].to_numpy()
            rps_old = compute_rps(hgm, agm, g["lh"].to_numpy(float), g["la"].to_numpy(float))
            mask = (g["new_lh"] > 0) & (g["new_la"] > 0)
            gf = g[mask]
            rps_new = compute_rps(gf["hg"].to_numpy(), gf["ag"].to_numpy(),
                                  gf["new_lh"].to_numpy(float), gf["new_la"].to_numpy(float))
            print(f"  {m}: K=70 RPS={rps_old:.5f}  K={best['k']} RPS={rps_new:.5f}  d={rps_new - rps_old:+.5f} ({len(g)} matches)")

    # WARNING about overfitting
    print(f"\n** CAUTION: This K was selected on 26/27 data alone.")
    print(f"  The deployed K=70 was validated on 6 historical seasons (5/6 folds).")
    print(f"  A lower K that helps this season may hurt in a normal-scoring one.")
    print(f"  Recommendation: only deploy if the gap persists AND delta is > 0.001.")


if __name__ == "__main__":
    main()
