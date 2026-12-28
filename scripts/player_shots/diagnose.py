"""Why player shots run short in 2026/27: refit at a cutoff, price what follows.

    python scripts/player_shots/diagnose.py run 2025-10-28 2025-12-04   # one window
    python scripts/player_shots/diagnose.py summary                     # diagnosis.json

Each window fits the deployed PlayerPropsModel on what was known at the cutoff,
prices the likely XI of every match in the window and compares with what those
players did (if they played). Four prices per player: the deployed one, the same
with the attack factor held at 1, and both again with every past season's shots
rescaled to the shot level of the current one. Diagnosis only: nothing is saved
where production could read it. Unlike production, rosters are not updated with
the current squad lists.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from mundialytics.enrichment.espn_minutes import season_minutes  # noqa: E402
from mundialytics.enrichment.text_xg import penalties_from_commentary  # noqa: E402
from mundialytics.enrichment.understat_team_aliases import to_foundation_name  # noqa: E402
from mundialytics.props.player_props import PlayerPropsModel, likely_xi  # noqa: E402

WORK = ROOT / "data/processed/cache/player_shots_diagnosis"
UND, ESPN = ROOT / "data/external/advanced/understat", ROOT / "data/external/advanced/espn"
XG = ROOT / "data/processed/enriched/understat_xg"
COLS = ["game_id", "team", "player", "player_id", "position", "minutes", "goals", "shots", "xg", "xa",
        "assists", "yellow_cards"]


def season_of(dates: pd.Series) -> pd.Series:
    return (dates - pd.DateOffset(months=7)).dt.year


def lambdas(live: bool) -> pd.Series:
    """(date, foundation team) -> the deployed engine's expected goals."""
    if live:
        d = pd.read_csv(ROOT / "data/processed/logs/predictions_log.csv", low_memory=False,
                        usecols=["season", "fecha", "home", "away", "lambda_home", "lambda_away"])
        d = d[d["season"] == "2026-2027"].dropna()
    else:
        f = pd.read_csv(XG / "canonical_matches_with_xg.csv", low_memory=False,
                        usecols=["match_id", "date", "home_team", "away_team"])
        d = pd.read_csv(XG / "walkforward_preds_deployed.csv").merge(f, on="match_id").rename(
            columns={"home_team": "home", "away_team": "away", "lh": "lambda_home", "la": "lambda_away"})
        d["fecha"] = d["date"].astype(str).str[:10]
    sides = [d[["fecha", s, f"lambda_{s}"]].set_axis(["f", "t", "lam"], axis=1) for s in ("home", "away")]
    return pd.concat(sides).drop_duplicates(["f", "t"], keep="last").set_index(["f", "t"])["lam"]


def run(cut: str, end: str) -> None:
    pm = pd.read_csv(UND / "understat_player_match.csv", usecols=COLS, low_memory=False)
    tm = pd.read_csv(ROOT / "data/processed/understat_team_match_xg.csv", usecols=["provider_match_id", "date"])
    pm = pm.merge(tm.drop_duplicates("provider_match_id"), left_on="game_id", right_on="provider_match_id")
    pm["date"] = pd.to_datetime(pm["date"])
    live, cur, extra, full = cut > "2026-07", None, {}, pm
    if live:
        cur = pd.read_csv(ESPN / "espn_player_match_current.csv", low_memory=False)
        cur["date"] = pd.to_datetime(cur["date"])
        comm = ESPN / "commentary/2026-2027.jsonl"
        extra = {"current_penalties": penalties_from_commentary(comm),
                 "current_minutes": season_minutes(comm, cur[["event_id", "player", "starter"]])}
        full = PlayerPropsModel._append_current(pm, cur, *extra.values())
        cur = cur[cur["date"] < cut]

    past = full[(full["date"] < cut) & (full["minutes"] > 0)]
    by = past.groupby(season_of(past["date"]))
    level = by["shots"].sum() / by["minutes"].sum()
    known = pm[pm["date"] < cut]
    rescaled = known.assign(shots=known["shots"] * season_of(known["date"]).map(level.iloc[-1] / level).fillna(1.0))
    models = {n: PlayerPropsModel().fit(p, shots_path=UND / "understat_shots.csv", current=cur, **extra)
              for n, p in (("deployed", known), ("level", rescaled))}

    m, lam, rows = models["deployed"], lambdas(live), []
    window = full[(full["date"] >= cut) & (full["date"] < end) & (full["minutes"] > 0)]
    for (team, date), x in window.groupby(["team", "date"]):
        name = to_foundation_name(team)
        if (str(date)[:10], name) not in lam.index or team not in m._rosters:
            continue
        factor = m._atk_factor(name, lam[(str(date)[:10], name)], None)
        shortlist = likely_xi(m.predict_team_players(team))
        x = x[x["player_id"].isin(shortlist.index)][["player_id", "team", "date", "shots", "minutes"]].copy()
        x["exp_min"], x["factor"] = shortlist["exp_min"].reindex(x["player_id"]).to_numpy(), factor
        for n, model in models.items():
            for tag, a in (("", factor), ("_f1", 1.0)):
                q = model.predict_team_players(team, a).reindex(x["player_id"])
                x[n + tag] = q["p_shots_over_1_5"].to_numpy()
                x[n + tag + "_mu"] = q["mu_shots"].to_numpy()
        rows.append(x)
    d = pd.concat(rows)
    d["cut"], d["level_change"] = cut, level.iloc[-1] / level.iloc[-4:-1].mean()
    WORK.mkdir(parents=True, exist_ok=True)
    d.to_pickle(WORK / f"{cut}.pkl")


def ratio(x: pd.DataFrame, col: str, rng) -> dict:
    """Observed / published share over 1.5 shots, resampling whole team-matches."""
    g = x.assign(y=(x["shots"] >= 2).astype(float)).groupby(["team", "date"])[["y", col]].sum().to_numpy()
    b = g[rng.integers(0, len(g), (2000, len(g)))].sum(axis=1)
    lo, hi = np.percentile(b[:, 0] / b[:, 1], [2.5, 97.5])
    return {"ratio": round(float(g[:, 0].sum() / g[:, 1].sum()), 3), "ci": [round(float(lo), 3), round(float(hi), 3)]}


def summary() -> None:
    d, rng, out = pd.concat([pd.read_pickle(f) for f in sorted(WORK.glob("*.pkl"))]), np.random.default_rng(1), {}
    for name, x in [("control", d[d["cut"] < "2026-07"]), ("2026/27", d[d["cut"] > "2026-07"]), *d.groupby("cut")]:
        sides = x.drop_duplicates(["team", "date"])
        out[name] = {
            "n": len(x), "published": round(x["deployed"].mean(), 4), "observed": round((x["shots"] >= 2).mean(), 4),
            "minutes_real_over_expected": round(x["minutes"].mean() / x["exp_min"].mean(), 3),
            "attack_multiplier": round((sides["factor"].clip(0.4, 2.5) ** 0.7).mean(), 3),
            "level_change": round(sides["level_change"].mean(), 3),
            "mean_shots_ratio": round(x["shots"].mean() / x["deployed_mu"].mean(), 3),
            **{c: ratio(x, c, rng) for c in ("deployed", "deployed_f1", "level", "level_f1")}}
    text = json.dumps(out, indent=1, ensure_ascii=False)
    (Path(__file__).parent / "diagnosis.json").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    run(*sys.argv[2:4]) if sys.argv[1] == "run" else summary()
