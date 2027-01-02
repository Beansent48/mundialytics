"""Paired live 1X2 evaluation. Read-only, independent of production code."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np

LEAGUES = ("E0", "SP1", "D1", "I1", "F1")
MONTHS = ("2026-11", "2026-12")
FUTURE = ("2027-01", "2027-02", "2027-03")
SEED = 20270102
FROZEN_T = 0.88  # Fit on 502 accepted Oct-Dec rows, before any future score.


def utc(s):
    t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return t.astimezone(timezone.utc) if t.tzinfo else t.replace(tzinfo=timezone.utc)


def key(d, h, a):
    def norm(s):
        raw = unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()
        return re.sub("[^a-z0-9]+", " ", raw).strip()

    return d, norm(h), norm(a)


def prices(folder):
    found = defaultdict(list)
    for code in LEAGUES:
        with (folder / f"2627_{code}.csv").open(encoding="utf-8-sig", newline="") as src:
            for r in csv.DictReader(src):
                if not r.get("Date"):
                    continue
                d = datetime.strptime(r["Date"], "%d/%m/%Y").date().isoformat()
                if r["Div"] != code:
                    raise ValueError(f"Unexpected competition in {code}")
                found[key(d, r["HomeTeam"], r["AwayTeam"])].append(r)
    return found


def pair(k, r, fd):
    d = k[0]
    try:
        log, start = utc(r["logged_at"]), utc(r["kickoff_utc"])
        cutoff = date.fromisoformat(r["train_cutoff"])
        if (log >= start or cutoff > log.date() or cutoff >= start.date()
                or start.date().isoformat() != d):
            return "timing"
        p = np.array([float(r[c]) for c in ("p_home", "p_draw", "p_away")])
        if not (np.all((p >= 0) & (p <= 1)) and abs(p.sum() - 1) <= 0.0002):
            return "vector"
    except (ValueError, TypeError):
        return "missing_metadata"
    try:
        hg, ag = int(fd["FTHG"]), int(fd["FTAG"])
        y = 0 if hg > ag else 1 if hg == ag else 2
        if min(hg, ag) < 0 or fd["FTR"] != "HDA"[y]:
            return "score"
        odds = np.array([float(fd["B365C" + side]) for side in "HDA"])
        if not np.all(np.isfinite(odds) & (odds > 1)):
            return "closing"
    except (ValueError, TypeError):
        return "incomplete_score_or_close"
    inv = 1 / odds
    return dict(day=d, week=date.fromisoformat(d).isocalendar()[:2], logged=log.date().isoformat(),
                league=fd["Div"], y=y, p=p / p.sum(), q=inv / inv.sum(), fp=r["model_fp"])


def load_data(log, folder, future):
    matches = prices(folder)
    seen, audit = defaultdict(list), Counter()
    end = "2027-04-01" if future else "2027-01-01"
    with log.open(encoding="utf-8-sig", newline="") as src:
        for r in csv.DictReader(src):
            if (r["mercado"] == "1X2" and r["ambito"] == "Total"
                    and "2026-10-01" <= r["fecha"] < end):
                if r["model_fp"].startswith("euro-"):
                    audit["europe"] += 1
                    continue
                seen[key(r["fecha"], r["home"], r["away"])].append(r)
    rows = []
    for k, entries in sorted(seen.items()):
        if len(entries) != 1 or len(matches[k]) > 1:
            audit["ambiguous"] += len(entries)
        elif not matches[k]:
            audit["outside_or_unmatched"] += 1
        else:
            row = pair(k, entries[0], matches[k][0])
            if isinstance(row, str):
                audit[row] += 1
            elif (k[0] >= "2027-01-01" and
                  (k[0] < "2027-01-03" or row["logged"] < "2027-01-03")):
                audit["pre_protocol"] += 1
            else:
                rows.append(row)
    return rows, dict(audit)


def vectors(rows):
    return np.array([r["p"] for r in rows]), np.array([r["y"] for r in rows])


def temper(p, t):
    z = p ** (1 / t)
    return z / z.sum(axis=1, keepdims=True)


def fit(train):
    if len(train) < 50:
        raise ValueError("Insufficient training history")
    p, y = vectors(train)

    def loss(i):
        prob = temper(p, i / 100)[np.arange(len(y)), y]
        return -np.log(prob.clip(1e-12)).mean(), abs(i - 100)

    return min(range(70, 151), key=loss) / 100


def train_before(rows, test, month, future=False):
    first = min(r["logged"] for r in test)
    limit = min(first, "2027-01-01" if future else month + "-01")
    return [r for r in rows if r["day"] < limit], limit


def scores(p, y):
    obs = np.eye(3)[y]
    delta = p - obs
    rps = (delta.cumsum(axis=1)[:, :2] ** 2).mean(axis=1)
    conf = p.max(axis=1)
    residual = conf - (p.argmax(axis=1) == y)
    bins = np.minimum((conf * 10).astype(int), 9)
    ece = np.abs(np.bincount(bins, weights=residual)).sum() / len(y)
    return dict(rps=rps.mean(), logloss=-np.log(p[np.arange(len(y)), y].clip(1e-12)).mean(),
                brier=(delta ** 2).sum(axis=1).mean(), ece=ece, bias=residual.mean()), rps


def interval(rows, values):
    blocks = defaultdict(list)
    for row, v in zip(rows, values, strict=True):
        blocks[row["week"]].append(v)
    n = len(blocks)
    if n < 2:
        return None
    data = np.array([(sum(b), len(b)) for b in blocks.values()])
    ids = np.random.default_rng(SEED).integers(n, size=(5000, n))
    samples = data[ids].sum(axis=1)
    return np.quantile(samples[:, 0] / samples[:, 1], [.025, .975]).tolist()


def report(rows):
    p, y = vectors(rows)
    q = np.array([r["q"] for r in rows])
    z = np.array([r["cal"] for r in rows])
    top = p.argmax(axis=1)
    i = np.arange(len(y))
    margin = p[i, top] - q[i, top]
    mask = margin >= .03 - 1e-12
    subset = [r for r, keep in zip(rows, mask) if keep]
    group = {"n": len(subset), "weeks": len({r["week"] for r in subset})}
    if subset:
        hit = (top == y)[mask]
        group["observed"] = hit.mean()
        for name, a in (("engine", p), ("market", q), ("temperature", z)):
            pred = a[i, top][mask]
            group[name] = dict(mean=pred.mean(), bias=(pred - hit).mean(),
                               ci=interval(subset, pred - hit))
    result = dict(n=len(y), weeks=len({r["week"] for r in rows}), discordant=group,
                  leagues=dict(Counter(r["league"] for r in rows)),
                  versions=dict(Counter(r["fp"] for r in rows)))
    result["engine"], original = scores(p, y)
    for name, a in (("market", q), ("temperature", z)):
        result[name], rps = scores(a, y)
        result[name].update(delta=(rps - original).mean(), ci=interval(rows, rps - original))
    return result


def evaluate(rows, future=False):
    months = FUTURE if future else MONTHS
    out, pooled = {}, []
    for month in months:
        test = [r for r in rows if r["day"].startswith(month)]
        if not test:
            raise ValueError(f"No test matches in {month}")
        train, limit = train_before(rows, test, month, future)
        if future and (len(train) != 502 or fit(train) != FROZEN_T):
            raise ValueError("Frozen cohort changed. Restore the original Oct-Dec inputs.")
        t = FROZEN_T if future else fit(train)
        p, _ = vectors(test)
        scored = [dict(r, cal=v) for r, v in zip(test, temper(p, t))]
        pooled.extend(scored)
        out[month] = dict(report(scored), training=len(train), before=limit, T=t)
    all_rows = report(pooled)
    g, cal = all_rows["discordant"], all_rows["temperature"]
    all_rows["signal"] = bool(
        g["n"] >= (100 if future else 50) and g["engine"]["bias"] > .03
        and g["engine"]["ci"] and g["engine"]["ci"][0] > 0
        and all(out[m]["discordant"].get("engine", {}).get("bias", 0) > 0 for m in months))
    all_rows["candidate"] = bool(
        cal["delta"] <= -.001 and cal["ci"] and cal["ci"][1] < 0
        and cal["logloss"] <= all_rows["engine"]["logloss"]
        and all(out[m]["temperature"]["delta"] < 0 for m in months))
    baseline = [r for r in rows if r["day"] < "2027-01-01"]
    return dict(folds=out, pooled=all_rows,
                frozen_fit={"n": len(baseline), "T": fit(baseline)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", type=Path, default=Path("data/processed/logs/predictions_log.csv"))
    parser.add_argument("--fd", type=Path, required=True, help="directory with 2627_E0.csv etc.")
    parser.add_argument("--prospective", action="store_true")
    args = parser.parse_args()
    if args.prospective and datetime.now(timezone.utc).date() < date(2027, 4, 1):
        parser.error("Wait until March is complete and all results are available")
    rows, audit = load_data(args.log, args.fd, args.prospective)
    result = evaluate(rows, args.prospective)
    result["excluded"] = audit
    result["files"] = {code: hashlib.sha256((args.fd / f"2627_{code}.csv").read_bytes()).hexdigest()
                       for code in LEAGUES}
    print(json.dumps(result, indent=2, allow_nan=False, sort_keys=True))


if __name__ == "__main__":
    main()
