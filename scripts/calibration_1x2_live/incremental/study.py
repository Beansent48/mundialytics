"""Exploratory paired forecasts on a fixed historical cohort. Never writes to the model."""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
from collections import defaultdict
from datetime import timedelta, date
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("explain", HERE.parent / "disagreement/explain.py")
ex = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ex)
base = ex.base
WEIGHT = .20


def rps(p, y):
    return float(np.mean(np.cumsum(p - np.eye(3)[y])[:2] ** 2))


def increment(p, a, y):
    mix = (1 - WEIGHT) * a + WEIGHT * p
    residual = np.cumsum(a - np.eye(3)[y])[:2]
    shift = np.cumsum(p - a)[:2]
    return dict(reference=rps(a, y), mixed=rps(mix, y), delta=rps(mix, y) - rps(a, y),
                slope=float(residual @ shift), curvature=float(shift @ shift / 2),
                ll_reference=float(-np.log(max(a[y], 1e-12))),
                ll_mixed=float(-np.log(max(mix[y], 1e-12))))


def summarize(rows, key):
    values = [r[key] for r in rows if r.get(key) is not None]
    if not values:
        return {"n": 0}
    out = {k: float(np.mean([v[k] for v in values])) for k in values[0]}
    subset = [r for r in rows if r.get(key) is not None]
    out.update(n=len(values), weeks=len({r["week"] for r in subset}))
    for k in ("delta", "slope"):
        out[k + "_ci"] = base.interval(subset, [v[k] for v in values])
    return out


def history(matches):
    """Lag opponent strength. Never use a result on its own date."""
    past = defaultdict(list)
    for (day, home, away), batch in sorted(matches.items()):
        if len(batch) != 1 or day >= "2027-01-01":
            continue
        row = batch[0]
        if not row.get("FTHG") or not row.get("FTAG"):
            continue
        g = int(row["FTHG"]) - int(row["FTAG"])
        xg = (float(row["HxG"]) - float(row["AxG"])
              if row.get("HxG") and row.get("AxG") else None)
        for t, opponent, sign in ((home, away, 1), (away, home, -1)):
            earlier = [u["pts"] for u in past[opponent] if u["day"] < day]
            past[t].append(dict(day=day, pts=3 if sign * g > 0 else int(g == 0),
                                xg_gap=None if xg is None else sign * (xg - g),
                                difficulty=np.mean(earlier) if len(earlier) >= 3 else None))
    return past


def lagged(past, team, cutoff, logged):
    prior = [r for r in past[team] if r["day"] <= cutoff and r["day"] < logged]
    five = prior[-5:]
    def avg(field):
        vals = [r[field] for r in five if r[field] is not None and np.isfinite(r[field])]
        return float(np.mean(vals)) if len(vals) == 5 else None

    start = (date.fromisoformat(logged) - timedelta(days=14)).isoformat()
    load = sum(start <= r["day"] < logged for r in past[team])
    return avg("xg_gap"), avg("difficulty"), load


def read_xi(path, players):
    starters = defaultdict(set)
    with players.open(encoding="utf-8-sig", newline="") as src:
        for r in csv.DictReader(src):
            kick = base.utc(r["kickoff_utc"])
            if (r["started"] == "True" and r["player"].strip()
                    and base.utc(r["logged_at_utc"]) < kick and kick.year == 2026):
                starters[r["event_id"], kick, r["team"]].add(r["player"].strip().casefold())
    grouped = defaultdict(list)
    with path.open(encoding="utf-8-sig", newline="") as src:
        for r in csv.DictReader(src):
            k = base.key(base.utc(r["kickoff_utc"]), r["home"], r["away"])
            if k[0].year == 2026:
                grouped[k].append(r)
    valid = ex.lineups(path)
    xi, by_day = {}, defaultdict(list)
    for k, entries in grouped.items():
        if len(entries) != 1 or len(valid[k]) != 1:
            continue
        r = entries[0]
        logged, vector = valid[k][0]
        absent = [float(r[col]) if r[col] else None for col in ("absent_home", "absent_away")]
        xi[k] = (logged, vector, absent)
        for team in k[1:]:
            names = starters[r["event_id"], k[0], team]
            if len(names) == 11:
                by_day[team, k[0].date().isoformat()].append(names)
    return xi, {k: v[0] for k, v in by_day.items() if len(v) == 1}


def changes(past, lineups, team, day):
    prev = [r["day"] for r in past[team] if r["day"] < day]
    current = lineups.get((team, day))
    former = lineups.get((team, prev[-1])) if prev else None
    if not current or not former:
        return None
    return len(current - former)


def contrast(rows, feature, outcome):
    subset = [r for r in rows if r.get(feature) is not None and r.get(outcome) is not None]
    grouped = {s: [r for r in subset if r[feature] == b] for s, b in (("yes", True), ("no", False))}
    out = {"n": len(subset)}
    for label, group in grouped.items():
        out[label] = {"n": len(group)}
        for name in ("error", "gap", "revision", "rps_change"):
            values = [r[name] for r in group if name in r]
            if values and len(values) == len(group):
                out[label][name] = float(np.mean(values))
    if not all(grouped.values()):
        return out
    blocks = defaultdict(lambda: np.zeros(4))
    for r in subset:
        j = 0 if r[feature] else 2
        blocks[r["week"]][j:j+2] += [r[outcome], 1]
    n = len(blocks)
    mat = np.array(list(blocks.values()))
    rng = np.random.default_rng(base.SEED)
    sample = mat[rng.integers(n, size=(5000, n))].sum(axis=1)
    sample = sample[(sample[:, 1] > 0) & (sample[:, 3] > 0)]
    diff = sample[:, 0] / sample[:, 1] - sample[:, 2] / sample[:, 3]
    ci = np.quantile(diff, [.025, .975]).tolist() if len(diff) and n >= 2 else None
    ok = bool(ci and min(map(len, grouped.values())) >= 30
              and (ci[1] < 0 if outcome == "revision" else ci[0] > 0))
    return dict(out, difference=out["yes"][outcome] - out["no"][outcome],
                ci=ci, weeks=n, valid_replicates=len(diff), signal=ok)


def dataset(log, folder, xi, players):
    references = base.prices(folder)
    past = history(references)
    updates, lineups = read_xi(xi, players)
    seen = defaultdict(list)
    with log.open(encoding="utf-8-sig", newline="") as src:
        for r in csv.DictReader(src):
            if (r["mercado"] == "1X2" and r["ambito"] == "Total"
                    and r["fecha"][:7] in base.MONTHS and not r["model_fp"].startswith("euro-")):
                seen[base.key(r["fecha"], r["home"], r["away"])].append(r)
    rows = []
    for k, entries in sorted(seen.items()):
        if len(entries) != 1 or len(references[k]) != 1:
            continue
        first, fd = entries[0], references[k][0]
        core = base.pair(k, first, fd)
        if isinstance(core, str):
            continue
        p, y = core["p"], core["y"]
        row = dict(day=k[0], week=core["week"])
        a = ex.devig(fd, "B365")
        for field, q in (("initial", a), ("closing", core["q"]), ("avg", ex.devig(fd, "AvgC"))):
            if q is not None:
                row[field] = increment(p, q, y)
        rows.append(row)
        top = int(p.argmax())
        if top == 1 or a is None:
            continue
        j = int(top == 2)
        teams = k[1:]
        f, other = teams[j], teams[1-j]
        row.update(error=float(p[top] - int(y == top)), gap=float(p[top] - a[top]))
        fav, opp = [lagged(past, t, first["train_cutoff"], core["logged"]) for t in (f, other)]
        for idx, field in enumerate(("xg", "easier", "busier")):
            if fav[idx] is not None and opp[idx] is not None:
                row[field] = fav[idx] < opp[idx] if idx == 1 else fav[idx] > opp[idx]
        kickoff = base.utc(first["kickoff_utc"])
        line = updates.get((kickoff, *teams))
        if line and base.utc(first["logged_at"]) < line[0]:
            _, revised, absences = line
            row.update(revision=float(revised[top] - p[top]), rps_change=rps(revised, y) - rps(p, y))
            if all(x is not None and 0 <= x <= 1 for x in absences):
                row["absent"] = absences[j] > absences[1-j]
            u, v = [changes(past, lineups, t, k[0]) for t in (f, other)]
            if u is not None and v is not None:
                row["rotation"] = u > v
    if len(rows) != 324 or sum(r["day"].startswith("2026-11") for r in rows) != 157:
        raise ValueError("Restore the 324-match cohort")
    return rows


def analyze(rows):
    out = {}
    for key in ("initial", "closing", "avg"):
        full = summarize(rows, key)
        months = {m: summarize([r for r in rows if r["day"][:7] == m], key) for m in base.MONTHS}
        ok = bool(full.get("delta_ci") and full["delta"] <= -.001 and full["delta_ci"][1] < 0
                  and all(v.get("delta", 0) < 0 for v in months.values())
                  and full["ll_mixed"] <= full["ll_reference"])
        out[key] = dict(pooled=full, months=months, passes=ok)
    for field in ("xg", "easier", "busier", "absent", "rotation"):
        out[field] = contrast(rows, field, "revision" if field in ("rotation", "absent") else "error")
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fd", type=Path, required=True)
    for key, name in (("log", "predictions_log"), ("xi", "lineup_pass_log"),
                      ("players", "lineup_pass_players_log")):
        cli.add_argument("--" + key, type=Path, default=Path("data/processed/logs") / (name + ".csv"))
    args = cli.parse_args()
    print(json.dumps(analyze(dataset(args.log, args.fd, args.xi, args.players)),
                     allow_nan=False, indent=2))
