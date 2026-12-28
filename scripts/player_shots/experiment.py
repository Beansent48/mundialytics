"""The two corrections for player shots, against the deployed recipe.

    python scripts/player_shots/experiment.py run 2023      # season 2023/24
    python scripts/player_shots/experiment.py summary       # experiment.json

Criterion: docs/tfg/registro/2026-12-27-experimento-tiros-jugador.md, written
before running. Refits every 28 days from 15 September on what was known then
and prices the likely XI of the next 28 days. Nothing here touches production.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import diagnose as dx
from mundialytics.props.player_props import PlayerPropsModel, likely_xi

WORK = dx.ROOT / "data/processed/cache/player_shots_experiment"
SEASONS = [2021, 2022, 2023, 2024, 2025, 2026]
LEVEL_K = 100       # matches of the current season worth half the correction
MARKETS = {"tiros_1.5": ("p_shots_over_1_5", "shots", 2), "tiros_2.5": ("p_shots_over_2_5", "shots", 3),
           "goleador": ("p_anytime_scorer", "goals", 1), "asistencia": ("p_assist", "assists", 1)}
ARMS = ("desplegado", "nivel", "factor", "ambas")


def load(live: bool):
    pm = pd.read_csv(dx.UND / "understat_player_match.csv", usecols=dx.COLS, low_memory=False)
    tm = pd.read_csv(dx.ROOT / "data/processed/understat_team_match_xg.csv", usecols=["provider_match_id", "date"])
    pm = pm.merge(tm.drop_duplicates("provider_match_id"), left_on="game_id", right_on="provider_match_id")
    pm["date"] = pd.to_datetime(pm["date"])
    if not live:
        return pm, pm, None, {}
    cur = pd.read_csv(dx.ESPN / "espn_player_match_current.csv", low_memory=False)
    cur["date"] = pd.to_datetime(cur["date"])
    comm = dx.ESPN / "commentary/2026-2027.jsonl"
    extra = {"current_penalties": dx.penalties_from_commentary(comm),
             "current_minutes": dx.season_minutes(comm, cur[["event_id", "player", "starter"]])}
    return pm, PlayerPropsModel._append_current(pm, cur, *extra.values()), cur, extra


def rescale(known: pd.DataFrame, past: pd.DataFrame, season: int) -> pd.DataFrame:
    """Past shots at the current season's level, believed n/(n+LEVEL_K)."""
    s = dx.season_of(past["date"])
    by = past.groupby(s)
    level = by["shots"].sum() / by["minutes"].sum()
    n = past.loc[s == season, "game_id"].nunique()
    factor = 1 + n / (n + LEVEL_K) * (level[season] / level - 1)
    return known.assign(shots=known["shots"] * dx.season_of(known["date"]).map(factor))


def price(season: int, cuts, end: str | None = None) -> pd.DataFrame:
    """The four prices of every likely starter who played, 28 days from each cut."""
    live = season == 2026
    pm, full, cur, extra = load(live)
    lam = dx.lambdas(False)
    if live:
        lam = pd.concat([lam, dx.lambdas(True)])
    lam = lam[~lam.index.duplicated(keep="last")]
    day = pd.to_datetime(lam.index.get_level_values(0))
    rows = []
    for cut in cuts:
        stop = cut + pd.Timedelta(days=28)
        if end is not None:
            stop = min(stop, pd.Timestamp(end))
        window = full[(full["date"] >= cut) & (full["date"] < stop) & (full["minutes"] > 0)]
        if window.empty:
            continue
        known, past = pm[pm["date"] < cut], full[(full["date"] < cut) & (full["minutes"] > 0)]
        kw = {"shots_path": dx.UND / "understat_shots.csv", "current": None if cur is None else cur[cur["date"] < cut], **extra}
        base = PlayerPropsModel().fit(known, **kw)
        level = PlayerPropsModel().fit(rescale(known, past, season), **kw)
        # the reference of the factor: last year's means, not all of history's
        year = cut - pd.Timedelta(days=365)
        ref_lam = lam[(day >= year) & (day < cut)].mean()
        recent = past[past["date"] >= year]
        # production's own xG for the current season comes out of the appended rows
        ref_xg = recent.groupby(["team", "game_id"])["xg"].sum().mean()
        for (team, date), x in window.groupby(["team", "date"]):
            key = (str(date)[:10], dx.to_foundation_name(team))
            if key not in lam.index or team not in base._rosters:
                continue
            old = base._atk_factor(key[1], lam[key], None)
            xgb = base._team_xg_base.get(team)
            new = (lam[key] / ref_lam) / (xgb / ref_xg) if xgb else 1.0
            ids = likely_xi(base.predict_team_players(team)).index
            x = x[x["player_id"].isin(ids)][["player_id", "team", "date", "game_id", "shots", "goals", "assists"]].copy()
            for arm, model, f in (("desplegado", base, old), ("nivel", level, old), ("factor", base, new), ("ambas", level, new)):
                q = model.predict_team_players(team, f).reindex(x["player_id"])
                for mk, (col, _, _) in MARKETS.items():
                    x[f"{arm}|{mk}"] = q[col].to_numpy()
            x["f_old"], x["f_new"] = old, new
            rows.append(x)
    return pd.concat(rows).assign(season=season)


def run(season: int) -> None:
    d = price(season, pd.date_range(f"{season}-09-15", f"{season + 1}-05-20", freq="28D"))
    WORK.mkdir(parents=True, exist_ok=True)
    d.to_pickle(WORK / f"{season}.pkl")
    print(season, len(d), flush=True)


def compare(d: pd.DataFrame, arm: str, mk: str, rng) -> dict:
    _, stat, k = MARKETS[mk]
    y = (d[stat] >= k).to_numpy(float)
    p = {a: d[f"{a}|{mk}"].clip(1e-6, 1 - 1e-6).to_numpy(float) for a in ("desplegado", arm)}
    ll = {a: -(y * np.log(q) + (1 - y) * np.log(1 - q)) for a, q in p.items()}
    g = pd.DataFrame({"g": d["game_id"].to_numpy(), "d": ll[arm] - ll["desplegado"], "n": 1.0}).groupby("g").sum().to_numpy()
    b = g[rng.integers(0, len(g), (2000, len(g)))].sum(axis=1)
    lo, hi = np.percentile(b[:, 0] / b[:, 1], [2.5, 97.5])
    return {"n": len(d), "logloss_desplegado": round(ll["desplegado"].mean(), 5),
            "dif": round((ll[arm] - ll["desplegado"]).mean(), 5), "ic": [round(lo, 5), round(hi, 5)],
            "razon_antes": round(y.mean() / p["desplegado"].mean(), 3), "razon": round(y.mean() / p[arm].mean(), 3)}


def summary() -> None:
    d, rng, out = pd.concat([pd.read_pickle(WORK / f"{s}.pkl") for s in SEASONS]), np.random.default_rng(7), {}
    groups = {"normales": d[d["season"] < 2026], **{str(s): d[d["season"] == s] for s in SEASONS}}
    for name, x in groups.items():
        out[name] = {"factor_viejo": round(x["f_old"].mean(), 3), "factor_nuevo": round(x["f_new"].mean(), 3),
                     **{arm: {mk: compare(x, arm, mk, rng) for mk in MARKETS} for arm in ARMS[1:]}}
    now, normal = out["2026"]["ambas"], out["normales"]["ambas"]
    out["criterio"] = {
        "1_mejora_2026": now["tiros_1.5"]["ic"][1] < 0 and now["tiros_2.5"]["dif"] <= 0,
        "2_calibrado_2026": 0.95 <= now["tiros_1.5"]["razon"] <= 1.05,
        "3_no_empeora_normales": all(normal[mk]["ic"][1] < 0.0005 for mk in MARKETS),
        "4_goles_asistencias_2026": all(now[mk]["dif"] <= 0.0005 for mk in ("goleador", "asistencia"))}
    out["criterio"] = {k: bool(v) for k, v in out["criterio"].items()}
    (Path(__file__).parent / "experiment.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    for name in groups:
        print(name, out[name]["factor_viejo"], out[name]["factor_nuevo"])
        for arm in ARMS[1:]:
            print("  ", arm, {mk: (r["dif"], r["ic"], r["razon_antes"], r["razon"]) for mk, r in out[name][arm].items()})
    print(out["criterio"])


if __name__ == "__main__":
    run(int(sys.argv[2])) if sys.argv[1] == "run" else summary()
