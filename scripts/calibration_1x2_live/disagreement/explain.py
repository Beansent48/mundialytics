"""Where does disagreement arise? Read only the original November-December cohort."""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

import numpy as np

root = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("live_1x2", root.parent / "evaluate.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)


def devig(row, prefix):
    try:
        odds = np.array([float(row[prefix + c]) for c in "HDA"])
    except (ValueError, KeyError, TypeError):
        return None
    if not (np.isfinite(odds) & (odds > 1)).all():
        return None
    inv = 1 / odds
    return inv / inv.sum()


def lineups(path):
    out = defaultdict(list)
    with path.open(encoding="utf-8-sig", newline="") as src:
        for r in csv.DictReader(src):
            try:
                kick, logged = map(base.utc, (r["kickoff_utc"], r["logged_at_utc"]))
                p = np.array([float(r[k]) for k in ("p_home", "p_draw", "p_away")])
                if (logged >= kick or not r["train_cutoff"]
                        or r["train_cutoff"] > logged.date().isoformat()
                        or not np.all((0 <= p) & (p <= 1)) or abs(p.sum() - 1) > .0002):
                    continue
                out[base.key(kick, r["home"], r["away"])].append((logged, p / p.sum()))
            except (TypeError, ValueError):
                continue
    return out


def cohort(log, folder, xi):
    source = base.prices(folder)
    later = lineups(xi)
    expected, _ = base.load_data(log, folder, False)
    expected = [r for r in expected if r["day"][:7] in base.MONTHS]
    seen = defaultdict(list)
    with log.open(encoding="utf-8-sig", newline="") as src:
        for r in csv.DictReader(src):
            if (r["mercado"] == "1X2" and r["ambito"] == "Total"
                    and r["fecha"][:7] in base.MONTHS and not r["model_fp"].startswith("euro-")):
                seen[base.key(r["fecha"], r["home"], r["away"])].append(r)
    rows = []
    for k, entries in sorted(seen.items()):
        if len(entries) != 1 or len(source[k]) != 1:
            continue
        r, fd = entries[0], source[k][0]
        core = base.pair(k, r, fd)
        if isinstance(core, str):
            continue
        kick, logged = map(base.utc, (r["kickoff_utc"], r["logged_at"]))
        candidates = later[base.key(kick, r["home"], r["away"])]
        vector = candidates[0][1] if len(candidates) == 1 and candidates[0][0] > logged else None
        side = int(core["p"].argmax())
        row = dict(day=k[0], week=core["week"], league=core["league"],
                   early=kick - logged >= timedelta(days=7), top="1X2"[side],
                   p=core["p"][side], close=core["q"][side], hit=int(core["y"] == side),
                   shared=bool(side == core["q"].argmax()), xi=None if vector is None else vector[side])
        for col, prefix in (("initial", "B365"), ("average", "AvgC")):
            q = devig(fd, prefix)
            row[col] = None if q is None else q[side]
        rows.append(row)
    if len(rows) != len(expected) or len(rows) != 324:
        raise ValueError("Restore the original 324 paired matches")
    return rows


def summary(rows):
    if not rows:
        return {"n": 0}
    p, c, y = [np.array([r[k] for r in rows]) for k in ("p", "close", "hit")]
    return dict(n=len(rows), hits=int(y.sum()), engine=p.mean(), close=c.mean(),
                observed=y.mean(), bias=(p - y).mean(), ci=base.interval(rows, p - y))


def decomposition(rows):
    valid = [r for r in rows if r["initial"] is not None]
    if not valid:
        return {"n": 0}
    p, a, c, y = [np.array([r[k] for r in valid]) for k in ("p", "initial", "close", "hit")]
    d = (a - c) - (p - a)
    return dict(summary(valid), initial=a.mean(), existing=(p - a).mean(), movement=(a - c).mean(),
                remainder=(c - y).mean(), contrast=d.mean(), contrast_ci=base.interval(valid, d))


def disagree(r, field):
    return r[field] is not None and r["p"] - r[field] >= .03 - 1e-12


def analyze(rows):
    high = [r for r in rows if disagree(r, "close")]
    if len(high) != 90 or sum(r["hit"] for r in high) != 40:
        raise ValueError("Initial cohort mismatch")
    low = [r for r in rows if r["close"] - r["p"] >= .03 - 1e-12]
    middle = [r for r in rows if abs(r["p"] - r["close"]) < .03 - 1e-12]
    result = dict(high=decomposition(high), low=summary(low), middle=summary(middle))
    months = {m: decomposition([r for r in high if r["day"].startswith(m)]) for m in base.MONTHS}
    result["monthly"] = months
    total = result["high"]
    verdict = "inconclusive"
    if (total["n"] >= 50 and total["contrast_ci"] and all(z["n"] for z in months.values())):
        if total["contrast_ci"][0] > 0 and min(z["contrast"] for z in months.values()) > 0:
            verdict = "movement"
        if total["contrast_ci"][1] < 0 and max(z["contrast"] for z in months.values()) < 0:
            verdict = "existing"
    result["dominant"] = verdict
    for field in ("initial", "average"):
        group = [r for r in rows if disagree(r, field)]
        result[field] = dict(summary(group), available=sum(r[field] is not None for r in rows),
                             overlap=sum(bool(disagree(r, field)) for r in high),
                             reference=np.mean([r[field] for r in group]) if group else None)
    for field, categories in (("shared", [True, False]), ("early", [True, False]), ("top", "1X2")):
        result[field] = {str(v): summary([r for r in high if r[field] == v]) for v in categories}
    result["omit"] = {code: summary([r for r in high if r["league"] != code])
                      for code in base.LEAGUES}
    paired = [r for r in high if r["xi"] is not None]
    result["lineup"] = summary(paired)
    if paired:
        change = np.array([r["xi"] - r["p"] for r in paired])
        result["lineup"].update(revised=np.mean([r["xi"] for r in paired]), change=change.mean(),
                                change_ci=base.interval(paired, change))
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fd", type=Path, required=True)
    logs = Path("data/processed/logs")
    cli.add_argument("--log", type=Path, default=logs / "predictions_log.csv")
    cli.add_argument("--xi", type=Path, default=logs / "lineup_pass_log.csv")
    args = cli.parse_args()
    print(json.dumps(analyze(cohort(args.log, args.fd, args.xi)), allow_nan=False, indent=2))
