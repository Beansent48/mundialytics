from __future__ import annotations

"""Market drift report: is any market drifting away from what actually happens?

The 2026/27 shots drift was in the log from round 2: the model said 63% of
matches would go over, 77% did, in all five leagues. Nobody saw it until a
one-off scorecard on 2026-09-29, because the track record reports hit rates
and hit rates hide a bias that pushes every line the same way. This report
looks for exactly that, every day, over the pre-kickoff log:

  counts       every count the log carries an expectation for (goals, shots,
               shots on target, corners, fouls, yellows): mean actual minus
               mean expected per match, per league, as a z-score
  calibration  every over/under line and player market: mean predicted
               probability against the share that happened, as a z-score
               (sum of y - p over sqrt(sum p(1-p)))

Windows: the current season so far and the last 28 days. A row is an ALERT
when |z| >= 3 on at least MIN_N observations. Informational only: it never
changes a prediction. Written to data/processed/logs/market_drift.json.

Both windows pool model versions, and that made the report mislead on
2026-10-17: it showed nine alerts of which six were about a model that no
longer serves anything. Split by the `model_fp` the log carries since PR #25,
fouls went -4.20pp -> -0.59, shots +2.54 -> -0.19 and corners -2.62 -> +0.34:
the v0.56-0.60 work had already fixed them, and the pooled window kept
crediting them to the live board. So every pooled alert now carries a verdict
against the LATEST deployment that has settled results for that same market --
live, already fixed, or not yet decidable -- under `verdict` in the JSON. A
deployment is a change of model (serving/deployments.py); until 2026-12-27 this
used the fingerprint, which every refit changes, and nearly every verdict was
"undecided" for lack of matches.

The `deployment` window reads only the model in force, and says of each alert
whether it is worth a refit: live, on the same side in both halves by date, and
large enough to matter. Proposing is not deploying. A window of
calendar days cannot do this: October fixtures logged before PR #25 are priced
by the September model, so match date is not model version.

    python scripts/report_market_drift.py
    python scripts/report_market_drift.py --as-of 2026-08-31   # what it said then
    python scripts/report_market_drift.py --announce           # last report's alerts, for the CI run page
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mundialytics.serving.deployments import DEPLOYMENTS, deployment_index  # noqa: E402
from mundialytics.serving.track_record import PRED_LOG, evaluate_log  # noqa: E402

FOUND = ROOT / "data/processed/foundation_big5_multi_season.csv"
OUT = ROOT / "data/processed/logs/market_drift.json"
Z_ALERT = 3.0
MIN_N = 60
# When a live alert becomes "propose a refit". Fixed before it was simulated:
# docs/tfg/registro/2026-12-27-criterio-reajuste.md
Z_HALF = 2.0        # both halves by date, same side
MIN_PP = 0.02       # a probability off by two points
MIN_REL = 0.03      # a per-match count off by 3%
# expectation column pairs in the log -> actual column pairs in the foundation.
# For the five event counts the log carries two expectations: tp_* from
# TeamPropsModel (the model the board is actually priced with) and exp_* from the
# engine's own EventLambdaModel. tp_* wins where present -- a drift report should
# measure what we serve -- and exp_* covers the rows logged before 2026-10-06,
# when only it existed. Mixing the two in one series is the point: the question
# the report answers is "is the board drifting", not "which model was it".
COUNTS = {
    "goals": ((("lambda_home",), ("lambda_away",)), ("home_goals", "away_goals")),
    "shots": ((("tp_shots_home", "exp_shots_home"), ("tp_shots_away", "exp_shots_away")),
              ("home_shots", "away_shots")),
    "sot": ((("tp_sot_home", "exp_sot_home"), ("tp_sot_away", "exp_sot_away")),
            ("home_sot", "away_sot")),
    "corners": ((("tp_corners_home", "exp_corners_home"), ("tp_corners_away", "exp_corners_away")),
                ("home_corners", "away_corners")),
    "fouls": ((("tp_fouls_home", "exp_fouls_home"), ("tp_fouls_away", "exp_fouls_away")),
              ("home_fouls", "away_fouls")),
    "yellows": ((("tp_yellows_home", "exp_yellows_home"), ("tp_yellows_away", "exp_yellows_away")),
                ("home_yellow_cards", "away_yellow_cards")),
}


def _coalesce(m: pd.DataFrame, names: tuple[str, ...]) -> pd.Series | None:
    """First column of `names` present in `m`, filled from the ones after it."""
    have = [n for n in names if n in m.columns]
    if not have:
        return None
    out = m[have[0]].astype(float)
    for n in have[1:]:
        out = out.combine_first(m[n].astype(float))
    return out
PICK_ONE = {"1X2", "ht_1x2", "ht_ft"}
# rows logged before PR #25 carry no fingerprint; they are one era, the oldest
ERA_NONE = "pre-huella"


def _era_key(df: pd.DataFrame) -> pd.DataFrame:
    """Normalised (partido, market, scope, line) -- the log's unique row identity.

    `linea` reaches here as "2.5", "2.5000" or NaN depending on the writer, and
    evaluate_log turns a missing one into "", so both sides are canonicalised
    through a float. Without that the player markets (no line) do not join and
    45% of the log silently lands in the wrong era.
    """
    out = pd.DataFrame(index=df.index)
    out["partido"] = df["partido"].astype(str)
    out["mercado_id"] = (df["mercado_id"] if "mercado_id" in df.columns
                         else df["mercado"]).astype(str)
    out["_amb"] = df["ambito"].astype(str).str.strip()
    lin = pd.to_numeric(df["linea"], errors="coerce")
    out["_lin"] = np.where(lin.notna(), [f"{v:g}" if pd.notna(v) else "" for v in lin], "")
    return out


ERA_KEY = ["partido", "mercado_id", "_amb", "_lin"]


def attach_era(ev: pd.DataFrame, log: pd.DataFrame) -> pd.DataFrame:
    """`ev` plus the `era` (model_fp) and `logged_at` of the row that served it."""
    if ev.empty:
        return ev.assign(era=pd.Series(dtype=str), logged_at=pd.Series(dtype=str))
    cols = [c for c in ("model_fp", "logged_at", "fecha") if c in log.columns]
    right = pd.concat([_era_key(log), log[cols]], axis=1).drop_duplicates(ERA_KEY)
    out = pd.concat([ev.reset_index(drop=True),
                     _era_key(ev).reset_index(drop=True)[["_amb", "_lin"]]], axis=1)
    out = out.merge(right, on=ERA_KEY, how="left")
    out["era"] = out["model_fp"].fillna(ERA_NONE) if "model_fp" in out else ERA_NONE
    out["deploy"] = deployment_index(out["model_fp"], log) if "model_fp" in out else 0
    return out


def count_drift(log: pd.DataFrame, found: pd.DataFrame) -> pd.DataFrame:
    """Per count and league: expected vs actual per match, one row per match."""
    one = (log[log["mercado"] == "1X2"].sort_values("logged_at")
           .drop_duplicates(["home", "away", "fecha"], keep="last"))
    f = found.assign(fecha=found["date"].astype(str).str[:10])
    m = one.merge(f.rename(columns={"home_team": "home", "away_team": "away"}),
                  on=["home", "away", "fecha"], how="inner")
    rows = []
    for name, ((hnames, anames), (ah, aa)) in COUNTS.items():
        eh, ea = _coalesce(m, hnames), _coalesce(m, anames)
        if eh is None or ea is None or not {ah, aa} <= set(m.columns):
            continue
        d = m.assign(_eh=eh, _ea=ea).dropna(subset=["_eh", "_ea", ah, aa])
        d = d.assign(exp=d["_eh"] + d["_ea"], act=d[ah] + d[aa])
        for league, g in [("all", d)] + list(d.groupby("competition")):
            if len(g) < 2:
                continue
            diff = g["act"] - g["exp"]
            se = diff.std(ddof=1) / np.sqrt(len(g))
            rows.append({"kind": "count", "market": name, "scope": league, "n": len(g),
                         "expected": round(float(g["exp"].mean()), 3),
                         "actual": round(float(g["act"].mean()), 3),
                         "z": round(float(diff.mean() / se), 2) if se > 0 else 0.0})
    return pd.DataFrame(rows)


def calibration_drift(ev: pd.DataFrame) -> pd.DataFrame:
    """Per over/under line and player market: predicted vs happened."""
    ev = ev[~ev["mercado_id"].isin(PICK_ONE)].copy()
    if ev.empty:
        return pd.DataFrame()
    yes = ev["lado"].isin(["OVER", "SI"])
    ev["y"] = np.where(yes, ev["acierto"], 1 - ev["acierto"])
    ev["p"] = ev["prob"].clip(1e-4, 1 - 1e-4)
    ev["scope"] = np.where(ev["es_jugador"], "players", ev["ambito"].astype(str))
    rows = []
    for (mk, scope, line), g in ev.groupby(["mercado_id", "scope", "linea"], dropna=False):
        var = float((g["p"] * (1 - g["p"])).sum())
        rows.append({"kind": "calibration", "market": f"{mk} {line}".strip(), "scope": scope,
                     "n": len(g), "expected": round(float(g["p"].mean()), 3),
                     "actual": round(float(g["y"].mean()), 3),
                     "z": round(float((g["y"] - g["p"]).sum() / np.sqrt(var)), 2) if var > 0 else 0.0})
    return pd.DataFrame(rows)


def deployment_table(e: pd.DataFrame, log: pd.DataFrame, found: pd.DataFrame, i: int) -> pd.DataFrame:
    """Both kinds of row for deployment `i` alone. `e` comes from `attach_era`."""
    sub_e = e[e["deploy"] == i]
    parts = [calibration_drift(sub_e) if len(sub_e) else pd.DataFrame()]
    if len(found) and "date" in found.columns and "model_fp" in log.columns:
        sub_l = log[deployment_index(log["model_fp"], log) == i]
        if len(sub_l):
            parts.append(count_drift(sub_l, found))
    parts = [p for p in parts if len(p)]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


def _halves(row: dict, e: pd.DataFrame, log: pd.DataFrame, found: pd.DataFrame, i: int) -> list[float]:
    """z of the first and second half by date of one row of `deployment_table`."""
    if row["kind"] == "calibration":
        g = e[(e["deploy"] == i) & ~e["mercado_id"].isin(PICK_ONE)]
        scope = np.where(g["es_jugador"], "players", g["ambito"].astype(str))
        name = (g["mercado_id"].astype(str) + " " + g["linea"].astype(str)).str.strip()
        g = g[(name == row["market"]) & (scope == row["scope"])].sort_values("fecha", kind="stable")
        half, table = len(g) // 2, calibration_drift
    else:
        g = log[(log["mercado"] == "1X2") & (deployment_index(log["model_fp"], log) == i)]
        if row["scope"] != "all":
            found = found[found["competition"] == row["scope"]]
        played = set(zip(found["home_team"], found["away_team"], found["date"].astype(str).str[:10]))
        g = g[[k in played for k in zip(g["home"], g["away"], g["fecha"])]].sort_values("fecha", kind="stable")
        half = len(g) // 2

        def table(part: pd.DataFrame) -> pd.DataFrame:
            c = count_drift(part, found)
            return c[(c["market"] == row["market"]) & (c["scope"] == row["scope"])] if len(c) else c
    out = []
    for part in (g.iloc[:half], g.iloc[half:]):
        t = table(part)
        out.append(float(t["z"].iloc[0]) if len(t) else 0.0)
    return out


def refit_reasons(row: dict, halves: list[float]) -> dict:
    """`persistent`, `sized` and the action they lead to, for one live alert."""
    off = row["actual"] - row["expected"]
    sized = abs(off) >= (MIN_PP if row["kind"] == "calibration" else MIN_REL * row["expected"])
    side = np.sign(off)
    persistent = all(np.sign(z) == side and abs(z) >= Z_HALF for z in halves)
    return {"halves": halves, "persistent": bool(persistent), "sized": bool(sized),
            "action": "refit" if persistent and sized else "watch"}


def era_verdicts(alerts: list[dict], ev: pd.DataFrame, log: pd.DataFrame,
                 found: pd.DataFrame) -> list[dict]:
    """For each pooled alert: is it still there on the model in force?

    `status` is "live" when the newest deployment that priced that market still
    has |z| >= Z_ALERT on at least MIN_N observations, "fixed" when it is quiet,
    and "undecided" when it has too few -- which is the honest answer, not a
    clean bill.
    """
    out = []
    if not alerts:
        return out
    e = attach_era(ev, log)
    tables = {i: deployment_table(e, log, found, i) for i in range(len(DEPLOYMENTS))}
    for a in alerts:
        row = {"kind": a["kind"], "market": a["market"], "scope": a["scope"],
               "pooled_n": a["n"], "pooled_z": a["z"],
               "deployment": None, "n": 0, "z": None, "status": "undecided"}
        # The NEWEST deployment that priced this market at all, and only that one.
        # No falling back to an older one: doing so is how a pooled alert gets
        # blamed on a model that no longer serves it, which is the whole bug.
        for i in reversed(range(len(DEPLOYMENTS))):
            t = tables[i]
            if t.empty:
                continue
            hit = t[(t["kind"] == a["kind"]) & (t["market"] == a["market"])
                    & (t["scope"] == a["scope"])]
            if hit.empty:
                continue
            r = hit.iloc[0]
            row.update(deployment=DEPLOYMENTS[i][1], n=int(r["n"]), z=float(r["z"]))
            if int(r["n"]) >= MIN_N:
                row["status"] = "live" if abs(float(r["z"])) >= Z_ALERT else "fixed"
            break
        out.append(row)
    return out


def report(as_of: pd.Timestamp | None = None) -> dict:
    found = pd.read_csv(FOUND, low_memory=False)
    found["date"] = pd.to_datetime(found["date"], errors="coerce")
    if as_of is not None:
        found = found[found["date"] <= as_of]
    log = pd.read_csv(PRED_LOG, low_memory=False)
    season = str(log["season"].dropna().max())
    log = log[log["season"] == season]
    ev = evaluate_log(found)
    ev = ev[ev["season"] == season] if len(ev) else ev
    out = {"season": season, "as_of": str((as_of or found["date"].max()).date()), "windows": {}}
    for window, days in (("season", None), ("last_28_days", 28)):
        lg = log
        if days is not None:
            since = (as_of or found["date"].max()) - pd.Timedelta(days=days)
            lg = log[pd.to_datetime(log["fecha"], errors="coerce") > since]
        c = count_drift(lg, found)
        keep = set(zip(lg["partido"], lg["jornada"]))
        e = ev[[k in keep for k in zip(ev["partido"], ev["jornada"])]] if len(ev) else ev
        k = calibration_drift(e) if len(e) else pd.DataFrame()
        t = pd.concat([c, k], ignore_index=True)
        if t.empty:
            out["windows"][window] = {"rows": [], "alerts": []}
            continue
        t["alert"] = (t["z"].abs() >= Z_ALERT) & (t["n"] >= MIN_N)
        alerts = (t[t["alert"]].sort_values("z", key=abs, ascending=False)
                  .to_dict("records"))
        out["windows"][window] = {"rows": t.to_dict("records"), "alerts": alerts}
        if window == "season":
            out["verdict"] = era_verdicts(alerts, e, lg, found)
    if len(ev):
        e, last = attach_era(ev, log), len(DEPLOYMENTS) - 1
        t = deployment_table(e, log, found, last)
        alerts = []
        if len(t):
            t["alert"] = (t["z"].abs() >= Z_ALERT) & (t["n"] >= MIN_N)
            alerts = t[t["alert"]].sort_values("z", key=abs, ascending=False).to_dict("records")
        for a in alerts:
            a.update(refit_reasons(a, _halves(a, e, log, found, last)))
        out["windows"]["deployment"] = {"since": DEPLOYMENTS[last][0], "model": DEPLOYMENTS[last][1],
                                        "rows": t.to_dict("records"), "alerts": alerts}
    out["eras"] = (attach_era(ev, log)
                   .groupby("era")
                   .agg(n=("acierto", "size"), partidos=("partido", "nunique"),
                        logged_last=("logged_at", "max"))
                   .reset_index().to_dict("records")) if len(ev) else []
    return out


def announce(r: dict) -> list[str]:
    """The alerts of the model in force as GitHub annotations: a green run whose
    only trace of a drift is a JSON file is a drift nobody reads."""
    w = r["windows"].get("deployment") or {"alerts": []}
    lines = []
    for a in w["alerts"]:
        refit = a["action"] == "refit"
        lines.append(f"::{'warning' if refit else 'notice'} title={'Deriva: proponer reajuste' if refit else 'Deriva vigente'}::"
                     f"{a['market']} ({a['scope']}): dice {a['expected']:g}, pasa {a['actual']:g}, "
                     f"n={a['n']}, z={a['z']:+.1f}, resultados hasta {r['as_of']}")
    return lines


def main() -> int:
    ap = argparse.ArgumentParser(description="Market drift report over the pre-kickoff log.")
    ap.add_argument("--as-of", default=None, help="only results up to this date (YYYY-MM-DD)")
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--announce", action="store_true",
                    help="print the last report's alerts as GitHub annotations, computing nothing")
    args = ap.parse_args()
    if args.announce:
        print("\n".join(announce(json.loads(OUT.read_text(encoding="utf-8")))) or "Sin derivas en el modelo vigente.")
        return 0
    as_of = pd.Timestamp(args.as_of) if args.as_of else None
    r = report(as_of)
    for window, w in r["windows"].items():
        rows = pd.DataFrame(w["rows"])
        print(f"\n== {window} ({r['season']}, results to {r['as_of']}) ==")
        if rows.empty:
            print("  nothing settled")
            continue
        counts = rows[(rows["kind"] == "count") & (rows["scope"] == "all")] if "kind" in rows else rows
        if len(counts):
            print(counts[["market", "n", "expected", "actual", "z"]].to_string(index=False))
        else:
            # the log carries exp_*/lambda only for rows logged since 2026-09-14
            print("  medias por partido: aun sin partidos jugados con esperados en el log")
        if w["alerts"]:
            print(f"  ALERTA: {len(w['alerts'])} deriva(s) con |z| >= {Z_ALERT:g}")
            for a in w["alerts"][:12]:
                print(f"    {a['kind']:11s} {a['market']:22s} {a['scope']:16s} n={a['n']:<5} "
                      f"dice {a['expected']:.3f} / pasa {a['actual']:.3f}  z={a['z']:+.1f}"
                      + ({"refit": "  -> PROPONER REAJUSTE", "watch": "  -> vigilar"}.get(a.get("action"), "")))
        else:
            print("  sin derivas")
    v = r.get("verdict") or []
    if v:
        lab = {"live": "VIGENTE", "fixed": "ya arreglada", "undecided": "sin datos aun"}
        live = sum(1 for x in v if x["status"] == "live")
        print(f"\n== veredicto en el modelo vigente ({live} de {len(v)} vigentes) ==")
        print("  la alerta agrupada mezcla modelos; esto la juzga en el despliegue mas nuevo"
              " que tenga resultados")
        for x in sorted(v, key=lambda y: {"live": 0, "undecided": 1, "fixed": 2}[y["status"]]):
            z = f"z={x['z']:+.1f}" if x["z"] is not None else "z=--"
            print(f"    {lab[x['status']]:14s} {x['market']:22s} {x['scope']:16s} "
                  f"agrupada z={x['pooled_z']:+.1f} -> n={x['n']:<5} {z}  [{x['deployment'] or '-'}]")
    for e in r.get("eras") or []:
        print(f"  era {e['era']:14s} n={e['n']:<6} partidos={e['partidos']:<4} "
              f"ultimo log {str(e['logged_last'])[:16]}")
    if not args.no_write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(r, indent=1, default=str), encoding="utf-8")
        print(f"\n-> {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
