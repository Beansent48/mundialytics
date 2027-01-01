"""Event-model round 8: untapped features.

Ideas:
  A. xG for shots/SOT — currently only corners uses xG rollings.
     xG measures attacking threat -> should correlate with shot volume.
  B. Cross-market sot<-shots -- SOT is a subset of shots, so predicted
     shot lambda should be informative for SOT prediction.
  C. Squad value as event feature — expensive squads ≈ better players
     = different event profiles (more corners, fewer fouls?).

  D. Follow-up on C for fouls (2027-01-01). Squad value improved fouls in 5/5
     folds, but the deployed fouls model carries a league-season level (lg_lvl)
     that this baseline lacks, and the richest league commits the fewest fouls.
     So: does squad value add anything ON TOP of the league level?
     Criterion, written before running D: candidate only if it improves at
     least 4/5 folds, the pooled paired 95% interval excludes zero, and
     2026-27 (never scored before) is not worse.

Walk-forward 5-fold validation on O/U log-loss.
"""
import sys, warnings
from pathlib import Path
import numpy as np, pandas as pd
from scipy.stats import nbinom, poisson
from sklearn.linear_model import PoissonRegressor

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
warnings.filterwarnings("ignore")

EVENTS = {
    "corners": ("home_corners", "away_corners", [7.5, 8.5, 9.5, 10.5, 11.5]),
    "yellows": ("home_yellow_cards", "away_yellow_cards", [2.5, 3.5, 4.5, 5.5, 6.5]),
    "fouls":   ("home_fouls", "away_fouls", [19.5, 21.5, 23.5, 25.5]),
    "shots":   ("home_shots", "away_shots", [20.5, 22.5, 24.5, 26.5]),
    "sot":     ("home_sot", "away_sot", [6.5, 7.5, 8.5, 9.5]),
}
W = (5, 10, 19)
FOLDS = ["2021-2022", "2022-2023", "2023-2024", "2024-2025", "2025-2026"]
EWM_HL = {"corners": 20, "yellows": 12, "fouls": 8, "sot": 12, "shots": 5}
STAKES_MARKETS = {"yellows", "fouls", "sot", "shots"}

df = pd.read_csv(ROOT / "data/processed/foundation_big5_multi_season.csv", low_memory=False)
df["date"] = pd.to_datetime(df["date"], errors="coerce")
df = df[df["season"] >= "2014-2015"].copy()
for name, (hc, ac, _) in EVENTS.items():
    df[hc] = pd.to_numeric(df[hc], errors="coerce")
    df[ac] = pd.to_numeric(df[ac], errors="coerce")
df["home_goals"] = pd.to_numeric(df["home_goals"], errors="coerce")
df["away_goals"] = pd.to_numeric(df["away_goals"], errors="coerce")
df["home_xg"] = pd.to_numeric(df.get("home_xg", pd.Series(dtype=float)), errors="coerce")
df["away_xg"] = pd.to_numeric(df.get("away_xg", pd.Series(dtype=float)), errors="coerce")
HAS_XG = df["home_xg"].notna().mean() > 0.3
print(f"xG coverage: {df['home_xg'].notna().mean()*100:.1f}%  HAS_XG={HAS_XG}")

# Lambdas
parts = []
for rel in ["data/processed/enriched/understat_xg/walkforward_preds.csv",
            "data/processed/enriched/understat_xg/walkforward_preds_hist.csv"]:
    p = ROOT / rel
    if p.exists():
        parts.append(pd.read_csv(p)[["match_id", "lh", "la"]])
if parts:
    lam_df = pd.concat(parts, ignore_index=True).drop_duplicates("match_id")
    df = df.merge(lam_df, on="match_id", how="left")
else:
    df["lh"] = np.nan; df["la"] = np.nan
USE_LAM = df["lh"].notna().mean() > 0.3

# Squad values
sv = pd.read_csv(ROOT / "data/processed/squad_values.csv")
sv["snap"] = pd.to_datetime(sv["snap"])
sv = sv.sort_values("snap")

def squad_value_asof(date, team):
    """Get latest squad value before date for team."""
    mask = (sv["team"] == team.lower()) & (sv["snap"] < date)
    r = sv.loc[mask]
    if r.empty:
        return np.nan
    return float(r.iloc[-1]["v18"])

# Precompute squad value map for efficiency
print("Building squad value lookup...")
sv_teams = set(sv["team"].str.lower())
# build a team→snap→value dict
sv_dict: dict[str, list[tuple]] = {}
for _, r in sv.iterrows():
    t = r["team"].lower()
    sv_dict.setdefault(t, []).append((r["snap"], r["v18"]))
for t in sv_dict:
    sv_dict[t].sort()

def sv_asof(team, date):
    entries = sv_dict.get(team.lower(), [])
    if not entries:
        return np.nan
    # binary search for latest before date
    lo, hi = 0, len(entries) - 1
    result = np.nan
    while lo <= hi:
        mid = (lo + hi) // 2
        if entries[mid][0] < date:
            result = entries[mid][1]
            lo = mid + 1
        else:
            hi = mid - 1
    return result

# Positions
def add_positions(full):
    full = full.sort_values("date").copy()
    rows = []
    for (_, _), g in full.groupby(["competition", "season"], sort=False):
        pts, played = {}, {}
        for r in g.itertuples(index=False):
            def rank(t):
                p_ = pts.get(t, 0)
                return 1 + sum(1 for v in pts.values() if v > p_)
            rows.append((r.match_id, rank(r.home_team), rank(r.away_team), played.get(r.home_team, 0)))
            hg, ag = r.home_goals, r.away_goals
            pts[r.home_team] = pts.get(r.home_team, 0) + (3 if hg > ag else (1 if hg == ag else 0))
            pts[r.away_team] = pts.get(r.away_team, 0) + (3 if ag > hg else (1 if hg == ag else 0))
            played[r.home_team] = played.get(r.home_team, 0) + 1
            played[r.away_team] = played.get(r.away_team, 0) + 1
    pos = pd.DataFrame(rows, columns=["match_id", "pos_home", "pos_away", "played_home"])
    return full.merge(pos, on="match_id", how="left")

df = df.dropna(subset=["home_goals", "away_goals"])
df = add_positions(df)


def make_long(m, hc, ac, hl=5, include_xg=False, include_sv=False):
    h_map = {"home_team": "team", "away_team": "opp", hc: "ev_for", ac: "ev_against",
             "home_goals": "gf", "away_goals": "ga"}
    a_map = {"away_team": "team", "home_team": "opp", ac: "ev_for", hc: "ev_against",
             "away_goals": "gf", "home_goals": "ga"}
    if USE_LAM:
        h_map.update({"lh": "lam_t", "la": "lam_o"})
        a_map.update({"la": "lam_t", "lh": "lam_o"})
    if "pos_home" in m.columns:
        h_map.update({"pos_home": "pos_t", "pos_away": "pos_o", "played_home": "played"})
        a_map.update({"pos_away": "pos_t", "pos_home": "pos_o", "played_home": "played"})
    if include_xg and HAS_XG:
        h_map.update({"home_xg": "xg_for", "away_xg": "xg_against"})
        a_map.update({"away_xg": "xg_for", "home_xg": "xg_against"})
    base = ["match_id", "date"]
    h = m[base + list(h_map)].rename(columns=h_map).assign(is_home=1)
    a = m[base + list(a_map)].rename(columns=a_map).assign(is_home=0)
    lr = pd.concat([h, a], ignore_index=True).sort_values(["team", "date", "match_id"])
    tkey = lr["team"]
    for col in ["ev_for", "ev_against", "gf", "ga"]:
        shifted = lr.groupby("team", sort=False)[col].shift(1)
        g = shifted.groupby(tkey, sort=False)
        for w in W:
            lr[f"{col}_r{w}"] = g.rolling(w, min_periods=3).mean().reset_index(level=0, drop=True)
        use_hl = hl if col in ("ev_for", "ev_against") else 5
        lr[f"{col}_ewm"] = g.ewm(halflife=use_hl, min_periods=3).mean().reset_index(level=0, drop=True)

    if include_xg and HAS_XG:
        for col in ["xg_for", "xg_against"]:
            shifted = lr.groupby("team", sort=False)[col].shift(1)
            g = shifted.groupby(tkey, sort=False)
            for w in W:
                lr[f"{col}_r{w}"] = g.rolling(w, min_periods=3).mean().reset_index(level=0, drop=True)
            lr[f"{col}_ewm"] = g.ewm(halflife=hl, min_periods=3).mean().reset_index(level=0, drop=True)

    opp_src = [f"ev_against_r{w}" for w in W] + ["ev_against_ewm", "gf_ewm", "ga_ewm"]
    if include_xg and HAS_XG:
        opp_src += [f"xg_for_r{w}" for w in W] + ["xg_for_ewm"]
    opp = lr[["match_id", "team"] + opp_src].rename(
        columns={"team": "opp", **{c: f"opp_{c}" for c in opp_src}})
    lr = lr.merge(opp, on=["match_id", "opp"], how="left")
    lr["delta"] = (lr["gf_ewm"] + lr["opp_ga_ewm"]) / 2 - (lr["opp_gf_ewm"] + lr["ga_ewm"]) / 2
    lr["abs_delta"] = lr["delta"].abs()
    if USE_LAM:
        lr["delta_lam"] = lr["lam_t"] - lr["lam_o"]
        lr["abs_delta_lam"] = lr["delta_lam"].abs()
    if "pos_t" in lr.columns:
        lr["round_frac"] = (lr["played"] / 38.0).clip(0, 1)
        lr["pos_diff_abs"] = (lr["pos_t"] - lr["pos_o"]).abs()
        lr["releg_battle"] = (((lr["pos_t"] >= 15) | (lr["pos_o"] >= 15))
                              & (lr["round_frac"] > 0.6)).astype(float)

    if include_sv:
        sv_vals = []
        for _, row in lr.iterrows():
            sv_vals.append(sv_asof(row["team"], row["date"]))
        lr["sv_log"] = np.log1p(pd.Series(sv_vals, index=lr.index).fillna(0))
        opp_sv = lr[["match_id", "team", "sv_log"]].rename(
            columns={"team": "opp", "sv_log": "opp_sv_log"})
        lr = lr.merge(opp_sv, on=["match_id", "opp"], how="left")
        lr["sv_diff"] = lr["sv_log"] - lr["opp_sv_log"]

    return lr


def base_feats(market):
    f = ([f"ev_for_r{w}" for w in W] + ["ev_for_ewm"]
         + [f"opp_ev_against_r{w}" for w in W] + ["opp_ev_against_ewm"]
         + ["is_home", "delta", "abs_delta"])
    if USE_LAM:
        f += ["delta_lam", "abs_delta_lam"]
    if market in STAKES_MARKETS:
        f += ["pos_diff_abs", "releg_battle", "round_frac"]
    return f


def xg_feats():
    return ([f"xg_for_r{w}" for w in W] + ["xg_for_ewm"]
            + [f"opp_xg_for_r{w}" for w in W] + ["opp_xg_for_ewm"])


def sv_feats():
    return ["sv_log", "opp_sv_log", "sv_diff"]


def eval_fold(lr, m, feats, hc, ac, lines, season, per_match=False):
    te_m = m[m.season == season]
    s0 = te_m.date.min()
    tr = lr[lr.date < s0].dropna(subset=feats + ["ev_for"])
    te = lr[lr.match_id.isin(set(te_m.match_id))].dropna(subset=feats).copy()
    if len(tr) < 2000 or te.empty:
        return None
    reg = PoissonRegressor(alpha=0.1, max_iter=1000).fit(tr[feats], tr["ev_for"].clip(lower=0))
    te["pred"] = np.clip(reg.predict(te[feats]), 0.1, 25)
    pv = te.pivot_table(index="match_id", columns="is_home", values="pred").dropna()
    if pv.empty:
        return None
    tot = pv[1] + pv[0]
    tei = te_m.set_index("match_id").loc[tot.index]
    act = (tei[hc] + tei[ac]).astype(float)
    tt = (m[m.date < s0][hc] + m[m.date < s0][ac]).astype(float)
    disp = float(np.clip(tt.var() / max(tt.mean(), 1e-9), 0.8, 3.0))
    lls = []
    for ln in lines:
        y = (act > ln).astype(float).to_numpy()
        k = int(np.floor(ln))
        lam = np.clip(tot.to_numpy(), 0.2, 40)
        if disp > 1.1:
            r_ = lam / (disp - 1)
            p = 1 - nbinom.cdf(k, r_, 1/disp)
        else:
            p = 1 - poisson.cdf(k, lam)
        p = np.clip(p, 1e-6, 1-1e-6)
        ll = -(y * np.log(p) + (1-y) * np.log(1-p))
        lls.append(ll if per_match else float(ll.mean()))
    if per_match:
        return pd.Series(np.mean(lls, axis=0), index=tot.index)
    return float(np.mean(lls))


# ===========================================================
# EXPERIMENT A: xG for shots and SOT
# ===========================================================
print("\n" + "="*60)
print("A. xG ROLLINGS FOR SHOTS AND SOT")
print("="*60)
XG_TEST_MARKETS = {"shots", "sot", "corners"}
for market in XG_TEST_MARKETS:
    hc, ac, lines = EVENTS[market]
    m = df.dropna(subset=[hc, ac]).copy()
    # Baseline
    lr_base = make_long(m, hc, ac, hl=EWM_HL.get(market, 5), include_xg=False)
    feats_base = base_feats(market)
    # With xG
    lr_xg = make_long(m, hc, ac, hl=EWM_HL.get(market, 5), include_xg=True)
    feats_xg = base_feats(market) + xg_feats()

    print(f"\n--- {market.upper()} ---")
    for season in FOLDS:
        b = eval_fold(lr_base, m, feats_base, hc, ac, lines, season)
        x = eval_fold(lr_xg, m, feats_xg, hc, ac, lines, season)
        if b is not None and x is not None:
            diff = x - b
            tag = "BETTER" if diff < -0.001 else ("WORSE" if diff > 0.001 else "~")
            print(f"  {season}: base={b:.5f}  +xG={x:.5f}  diff={diff:+.5f}  {tag}")

# ===========================================================
# EXPERIMENT B: Cross-market sot←shots
# ===========================================================
print("\n" + "="*60)
print("B. CROSS-MARKET: SOT <- SHOTS PREDICTION")
print("="*60)
hc_sot, ac_sot, lines_sot = EVENTS["sot"]
hc_sh, ac_sh, lines_sh = EVENTS["shots"]
m_sot = df.dropna(subset=[hc_sot, ac_sot, hc_sh, ac_sh]).copy()

lr_sot_base = make_long(m_sot, hc_sot, ac_sot, hl=EWM_HL.get("sot", 5))
# For cross-market: add shots rollings as extra features
lr_sot_cross = make_long(m_sot, hc_sot, ac_sot, hl=EWM_HL.get("sot", 5))
# Need to also compute shots rollings and merge
lr_sh = make_long(m_sot, hc_sh, ac_sh, hl=EWM_HL.get("shots", 5))
# Merge shots rollings into sot frame
shots_cols = ["match_id", "team", "ev_for_ewm"]
lr_sh_rename = lr_sh[shots_cols].rename(columns={"ev_for_ewm": "shots_ewm"})
lr_sot_cross = lr_sot_cross.merge(lr_sh_rename, on=["match_id", "team"], how="left")
# Also get opponent's shots
opp_shots = lr_sh[["match_id", "team", "ev_for_ewm"]].rename(
    columns={"team": "opp", "ev_for_ewm": "opp_shots_ewm"})
lr_sot_cross = lr_sot_cross.merge(opp_shots, on=["match_id", "opp"], how="left")

feats_sot_base = base_feats("sot")
feats_sot_cross = base_feats("sot") + ["shots_ewm", "opp_shots_ewm"]

print("\n--- SOT with shots cross-feature ---")
for season in FOLDS:
    b = eval_fold(lr_sot_base, m_sot, feats_sot_base, hc_sot, ac_sot, lines_sot, season)
    x = eval_fold(lr_sot_cross, m_sot, feats_sot_cross, hc_sot, ac_sot, lines_sot, season)
    if b is not None and x is not None:
        diff = x - b
        tag = "BETTER" if diff < -0.001 else ("WORSE" if diff > 0.001 else "~")
        print(f"  {season}: base={b:.5f}  +shots={x:.5f}  diff={diff:+.5f}  {tag}")

# ===========================================================
# EXPERIMENT C: Squad value as event feature
# ===========================================================
print("\n" + "="*60)
print("C. SQUAD VALUE AS EVENT FEATURE")
print("="*60)
for market in ["corners", "shots", "sot", "yellows", "fouls"]:
    hc, ac, lines = EVENTS[market]
    m = df.dropna(subset=[hc, ac]).copy()
    lr_base = make_long(m, hc, ac, hl=EWM_HL.get(market, 5))
    lr_sv = make_long(m, hc, ac, hl=EWM_HL.get(market, 5), include_sv=True)
    feats_base = base_feats(market)
    feats_sv = base_feats(market) + sv_feats()

    print(f"\n--- {market.upper()} + squad value ---")
    for season in FOLDS:
        b = eval_fold(lr_base, m, feats_base, hc, ac, lines, season)
        x = eval_fold(lr_sv, m, feats_sv, hc, ac, lines, season)
        if b is not None and x is not None:
            diff = x - b
            tag = "BETTER" if diff < -0.001 else ("WORSE" if diff > 0.001 else "~")
            print(f"  {season}: base={b:.5f}  +SV={x:.5f}  diff={diff:+.5f}  {tag}")

# ===========================================================
# EXPERIMENT D: squad value for fouls, on top of the league-season level
# ===========================================================
from mundialytics.props.team_props import LEVEL_K, _league_levels  # noqa: E402

print("\n" + "="*60)
print("D. FOULS: SQUAD VALUE ON TOP OF THE LEAGUE LEVEL")
print("="*60)


def paired_ci(d, n_boot=5000):
    rng = np.random.default_rng(0)
    d = np.asarray(d, float)
    means = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(n_boot)]
    return np.percentile(means, [2.5, 97.5])


hc, ac, lines = EVENTS["fouls"]
m = df.dropna(subset=[hc, ac]).copy()
lr = make_long(m, hc, ac, hl=EWM_HL["fouls"], include_sv=True)
lvl, _ = _league_levels(m, hc, ac, LEVEL_K["fouls"])
lr["lg_lvl"] = lr["match_id"].map(lvl)
known = lr["sv_log"].gt(0) & lr["opp_sv_log"].gt(0)
print(f"squad value known for both sides: {known.mean()*100:.1f}% of rows")

plain = base_feats("fouls")
arms = {"+SV over base": (plain, plain + sv_feats()),
        "+level over base": (plain, plain + ["lg_lvl"]),
        "+SV over level": (plain + ["lg_lvl"], plain + ["lg_lvl"] + sv_feats())}
# the walk-forward lambdas stop in 2025-26, so 2026-27 drops them in both arms
no_lam = lambda fs: [f for f in fs if "lam" not in f]  # noqa: E731
for label, (fa, fb) in arms.items():
    diffs = []
    print(f"\n--- {label} ---")
    for season in FOLDS:
        a = eval_fold(lr, m, fa, hc, ac, lines, season, per_match=True)
        b = eval_fold(lr, m, fb, hc, ac, lines, season, per_match=True)
        d = (b - a).dropna()
        diffs.append(d)
        print(f"  {season}: n={len(d)}  diff={d.mean():+.5f}")
    alld = pd.concat(diffs)
    lo, hi = paired_ci(alld)
    wins = sum(d.mean() < 0 for d in diffs)
    print(f"  pooled: n={len(alld)}  diff={alld.mean():+.5f} [{lo:+.5f}, {hi:+.5f}]  {wins}/{len(diffs)}")
    a = eval_fold(lr, m, no_lam(fa), hc, ac, lines, "2026-2027", per_match=True)
    b = eval_fold(lr, m, no_lam(fb), hc, ac, lines, "2026-2027", per_match=True)
    if a is not None and b is not None:
        d = (b - a).dropna()
        lo, hi = paired_ci(d)
        print(f"  2026-27 (unseen): n={len(d)}  diff={d.mean():+.5f} [{lo:+.5f}, {hi:+.5f}]")

print("\nDone.")
