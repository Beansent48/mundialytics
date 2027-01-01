"""Event-model round 7: venue-conditioned features.

Diagnostic findings (2026-11-25):
  - Corners: home 5.43 vs away 4.41 (ratio 1.23), team home-game vs away-game
    rate correlation r=0.555 — huge venue-specific signal
  - Shots: home 13.63 vs away 11.15 (ratio 1.22)
  - Yellows: home 1.92 vs away 2.15 (ratio 0.89, referee bias)
  - Fouls: r=0.790, weak venue split
  - Trend (r5-r19): r=0.01-0.05, too weak → skip
  - Match density: concentrated at 1-2 games/14d, "rest" already failed → skip

Ideas tested:
  A. Venue-split rollings: ev_for computed separately for home and away games,
     used as extra features alongside the existing mixed rollings.
  B. Match congestion: games played in last 14 days (all markets).

Walk-forward 5-fold validation on O/U log-loss.

SECTION A NEVER MEASURED ANYTHING. Every fold prints "skip" (the split columns
are NaN on the other venue, so dropna leaves no training rows) and the summary
still says "WINS: 0/5". That is not a negative result: round 7b has the valid
version of the same idea. Section B is valid.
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


# Match congestion: games in last 14 days per team
df = df.sort_values("date")
team_dates: dict[str, list] = {}
for _, r in df.iterrows():
    for t in [r.home_team, r.away_team]:
        team_dates.setdefault(t, []).append((r.match_id, r.date))

cong_map = {}
for team, entries in team_dates.items():
    entries.sort(key=lambda x: x[1])
    for i, (mid, d) in enumerate(entries):
        n = sum(1 for j in range(max(0, i-10), i) if (d - entries[j][1]).days <= 14)
        cong_map[(mid, team)] = n


def make_long(m, hc, ac, hl=5, venue_split=False, add_congestion=False):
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

    # Venue-split rollings: compute ev_for separately for home and away games
    if venue_split:
        for venue_val, prefix in [(1, "h_"), (0, "a_")]:
            mask = lr["is_home"] == venue_val
            venue_ev = lr["ev_for"].where(mask, np.nan)
            shifted_v = lr.groupby("team", sort=False).apply(
                lambda g: g.assign(_v=venue_ev.loc[g.index]).groupby(level=0)["_v"].shift(1),
                include_groups=False).droplevel(0)
            g_v = shifted_v.groupby(tkey, sort=False)
            lr[f"{prefix}ev_for_r10"] = g_v.rolling(10, min_periods=2).mean().reset_index(level=0, drop=True)
            lr[f"{prefix}ev_for_ewm"] = g_v.ewm(halflife=hl, min_periods=2).mean().reset_index(level=0, drop=True)

    opp_src = [f"ev_against_r{w}" for w in W] + ["ev_against_ewm", "gf_ewm", "ga_ewm"]
    if venue_split:
        opp_src += ["h_ev_for_r10", "h_ev_for_ewm", "a_ev_for_r10", "a_ev_for_ewm"]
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
    if add_congestion:
        lr["congestion"] = lr.apply(
            lambda r: cong_map.get((r.match_id, r.team), 1), axis=1).astype(float)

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


def eval_fold(lr, m, feats, hc, ac, lines, season):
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
        ll = float(-(y * np.log(p) + (1-y) * np.log(1-p)).mean())
        lls.append(ll)
    return float(np.mean(lls))


# ======================================================================
# A. VENUE-SPLIT ROLLINGS
# ======================================================================
# Instead of one ev_for rolling (all games), add separate home-game and
# away-game rollings. When predicting, the model uses: the team's
# HOME-game event rate (h_ev_for_r10, h_ev_for_ewm) and their AWAY-game
# rate (a_ev_for_r10, a_ev_for_ewm) — the PoissonRegressor can weight
# these differently and learn venue-specific effects beyond is_home.
print("=" * 70)
print("A. VENUE-SPLIT ROLLINGS (home-game + away-game ev_for)")
print("=" * 70)

for name, (hc, ac, lines) in EVENTS.items():
    m = df.dropna(subset=[hc, ac]).copy()
    if len(m) < 5000:
        continue
    hl = EWM_HL.get(name, 5)
    # Baseline
    lr_base = make_long(m, hc, ac, hl=hl, venue_split=False)
    feats_base = base_feats(name)
    # Venue-split
    lr_vs = make_long(m, hc, ac, hl=hl, venue_split=True)
    feats_vs = base_feats(name) + [
        "h_ev_for_r10", "h_ev_for_ewm", "a_ev_for_r10", "a_ev_for_ewm",
        "opp_h_ev_for_r10", "opp_h_ev_for_ewm", "opp_a_ev_for_r10", "opp_a_ev_for_ewm"]
    print(f"\n  {name.upper():>8}:")
    wins = 0
    for s in FOLDS:
        ll_b = eval_fold(lr_base, m, feats_base, hc, ac, lines, s)
        ll_v = eval_fold(lr_vs, m, feats_vs, hc, ac, lines, s)
        if ll_b is None or ll_v is None:
            print(f"    {s}: skip")
            continue
        d = ll_v - ll_b
        tag = "<-- VENUE BETTER" if d < -0.0001 else ("WORSE" if d > 0.0001 else "~")
        if d < -0.0001:
            wins += 1
        print(f"    {s}: base={ll_b:.5f}  venue={ll_v:.5f}  diff={d:+.5f}  {tag}")
    print(f"    WINS: {wins}/{len(FOLDS)}")


# ======================================================================
# B. MATCH CONGESTION (games in last 14 days)
# ======================================================================
print(f"\n{'='*70}")
print("B. MATCH CONGESTION (games in last 14 days)")
print("=" * 70)

for name, (hc, ac, lines) in EVENTS.items():
    m = df.dropna(subset=[hc, ac]).copy()
    if len(m) < 5000:
        continue
    hl = EWM_HL.get(name, 5)
    lr_base = make_long(m, hc, ac, hl=hl)
    feats_base = base_feats(name)
    lr_cong = make_long(m, hc, ac, hl=hl, add_congestion=True)
    feats_cong = base_feats(name) + ["congestion"]
    print(f"\n  {name.upper():>8}:")
    wins = 0
    for s in FOLDS:
        ll_b = eval_fold(lr_base, m, feats_base, hc, ac, lines, s)
        ll_c = eval_fold(lr_cong, m, feats_cong, hc, ac, lines, s)
        if ll_b is None or ll_c is None:
            print(f"    {s}: skip")
            continue
        d = ll_c - ll_b
        tag = "<-- CONG BETTER" if d < -0.0001 else ("WORSE" if d > 0.0001 else "~")
        if d < -0.0001:
            wins += 1
        print(f"    {s}: base={ll_b:.5f}  cong={ll_c:.5f}  diff={d:+.5f}  {tag}")
    print(f"    WINS: {wins}/{len(FOLDS)}")

print(f"\n{'='*70}")
print("DONE round 7.")
print("=" * 70)
