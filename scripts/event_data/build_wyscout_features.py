from __future__ import annotations

"""Build team-per-match event features from the free Wyscout 2017/18 release.

WHY THIS DATASET. The engine has never had event data: the foundation carries
goals, shots, shots on target, corners, fouls, cards and half-time goals, and
Understat xG on top, but nothing about WHERE the ball was or HOW it got there.
Paid event feeds (StatsBomb, Opta) are enterprise-only. Two free releases exist
and both are historical:

  * Pappalardo et al. 2019, "A public data set of spatio-temporal match events
    in soccer competitions", Scientific Data 6:236. All five big leagues,
    2017/18: 1,826 league matches and ~3.07M events. CC BY 4.0, so commercial
    use is allowed with attribution. 77 MB zipped, 921 MB unzipped. THIS FILE.
  * StatsBomb Open Data (github.com/statsbomb/open-data). Four big-5 leagues
    for 2015/16 only -- Premier League 380, La Liga 380, Serie A 380, Ligue 1
    377, Bundesliga just 34 (one team). Its other 17 La Liga seasons are the
    Messi release: 35 matches each, Barcelona only. Non-commercial licence.

Wyscout was chosen for the wider coverage, the single download and the licence.

WHAT IT BUILDS. One row per team per match with features picked for what the
chain does NOT already see -- progression, territory and pressing height. Shot
volume and shot quality are deliberately left out: the foundation and Understat
xG already cover them, and a feature that duplicates them would score as new
information when it is not.

THE JOIN. Wyscout team names do not match the foundation's football-data style
('Celta de Vigo' vs 'celta'), so names are not the key. Pass 1 matches on
(competition, date, score) where that is unique -- 1,434 of 1,826 -- and a
name map is learned from those pairs. Pass 2 resolves the remaining 392, which
are same-date same-score collisions on simultaneous final matchdays, using that
map. Result: 1,826 / 1,826, with no hand-written aliases.

    .venv/Scripts/python.exe scripts/event_data/build_wyscout_features.py

Re-running is cheap: anything already on disk is left alone unless --refresh.
"""

import argparse
import json
import sys
import urllib.request
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/external/wyscout_2017_18"          # gitignored
FOUND = ROOT / "data/processed/foundation_big5_multi_season.csv"
COLLECTION = "https://api.figshare.com/v2/collections/4415000/articles?page_size=20"
SEASON = "2017-2018"
LEAGUE = {"England": "Premier League", "Spain": "LaLiga", "Italy": "Serie A",
          "Germany": "Bundesliga", "France": "Ligue 1"}
ACCURATE = 1801
DEF_EVENTS = {"Duel", "Foul"}
DEF_SUB = {"Ground defending duel", "Clearance", "Interception", "Air duel",
           "Ground loose ball duel"}
FEATURES = ["pass_into_f3", "deep_completion", "prog_dist", "touch_f3_share",
            "pass_acc_opp_half", "def_act_high", "ppda", "passes"]


def _get(url: str, dest: Path) -> None:
    with urllib.request.urlopen(url, timeout=900) as r, dest.open("wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)


def download(refresh: bool = False) -> None:
    """Resolve the figshare articles by title, then fetch what is missing.

    File ids are resolved through the collection rather than hard-coded: the
    direct ndownloader ids have changed before.
    """
    DATA.mkdir(parents=True, exist_ok=True)
    have = {"events": (DATA / "events_England.json").exists(),
            "matches": (DATA / "matches_England.json").exists(),
            "teams": (DATA / "teams.json").exists()}
    if all(have.values()) and not refresh:
        print("datos ya presentes; --refresh para volver a bajarlos")
        return
    with urllib.request.urlopen(COLLECTION, timeout=180) as r:
        arts = json.load(r)
    want = {"Events": "events", "Matches": "matches", "Teams": "teams"}
    for a in arts:
        key = want.get(a["title"])
        if key is None or (have[key] and not refresh):
            continue
        with urllib.request.urlopen(f"https://api.figshare.com/v2/articles/{a['id']}",
                                    timeout=180) as r:
            files = json.load(r)["files"]
        for f in files:
            tmp = DATA / f["name"]
            print(f"bajando {f['name']} ({f['size']/1e6:.1f} MB)", flush=True)
            _get(f["download_url"], tmp)
            if zipfile.is_zipfile(tmp):
                with zipfile.ZipFile(tmp) as z:
                    z.extractall(DATA)
                tmp.unlink()
            elif tmp.suffix != ".json":        # Teams ships a bare .json named .zip
                tmp.rename(DATA / "teams.json")


# -- the join ----------------------------------------------------------------
def wyscout_matches() -> pd.DataFrame:
    teams = {t["wyId"]: t["name"] for t in
             json.loads((DATA / "teams.json").read_text(encoding="utf-8"))}
    rows = []
    for country, comp in LEAGUE.items():
        for m in json.loads((DATA / f"matches_{country}.json").read_text(encoding="utf-8")):
            d = {"wy_id": m["wyId"], "competition": comp,
                 "wy_date": pd.to_datetime(m["dateutc"]).date(),
                 "gameweek": m.get("gameweek")}
            for tid, td in m["teamsData"].items():
                s = "home" if td["side"] == "home" else "away"
                d[f"wy_{s}"] = teams.get(int(tid), str(tid))
                d[f"wy_{s}_id"] = int(tid)
                d[f"{s}_goals"] = td["score"]
            rows.append(d)
    return pd.DataFrame(rows)


def build_join(wy: pd.DataFrame) -> pd.DataFrame:
    fd = pd.read_csv(FOUND, low_memory=False,
                     usecols=["season", "competition", "date", "home_team",
                              "away_team", "home_goals", "away_goals", "match_id"])
    fd = fd[fd.season == SEASON].copy()
    fd["fd_date"] = pd.to_datetime(fd["date"], errors="coerce").dt.date

    taken_fd, taken_wy, matched = set(), set(), []
    for r in wy.itertuples(index=False):      # pass 1: date + score, unique only
        c = fd[(fd.competition == r.competition) & (fd.fd_date == r.wy_date)
               & (fd.home_goals == r.home_goals) & (fd.away_goals == r.away_goals)
               & (~fd.match_id.isin(taken_fd))]
        if len(c) == 1:
            matched.append((r.wy_id, c.iloc[0].match_id, 1, r.wy_home,
                            c.iloc[0].home_team, r.wy_away, c.iloc[0].away_team))
            taken_fd.add(c.iloc[0].match_id)
            taken_wy.add(r.wy_id)
    print(f"pase 1 (fecha+marcador unico): {len(matched)} / {len(wy)}")

    votes = Counter()
    for _, _, _, wh, fh, wa, fa in matched:
        votes[(wh, fh)] += 1
        votes[(wa, fa)] += 1
    name_map: dict[str, str] = {}
    for (w, f), _ in sorted(votes.items(), key=lambda kv: -kv[1]):
        name_map.setdefault(w, f)

    for r in wy[~wy.wy_id.isin(taken_wy)].itertuples(index=False):
        h, a = name_map.get(r.wy_home), name_map.get(r.wy_away)
        if h is None or a is None:
            continue
        for off in (0, 1, -1):                # kickoff timezone can slip a day
            d = r.wy_date + pd.Timedelta(days=off)
            c = fd[(fd.competition == r.competition) & (fd.fd_date == d)
                   & (fd.home_team == h) & (fd.away_team == a)
                   & (~fd.match_id.isin(taken_fd))]
            if len(c) == 1:
                matched.append((r.wy_id, c.iloc[0].match_id, 2, r.wy_home, h,
                                r.wy_away, a))
                taken_fd.add(c.iloc[0].match_id)
                taken_wy.add(r.wy_id)
                break

    mt = pd.DataFrame(matched, columns=["wy_id", "match_id", "pass", "wy_home",
                                        "fd_home", "wy_away", "fd_away"])
    print(f"join total: {len(mt)} / {len(wy)} ({len(mt)/len(wy)*100:.1f}%)")
    if len(mt) < len(wy):
        print(f"  SIN EMPAREJAR: {len(wy) - len(mt)} -- no sigas sin mirarlos")
    mt.to_csv(DATA / "join_map.csv", index=False)
    pd.Series(name_map).rename("fd_name").to_csv(DATA / "name_map.csv")
    return mt


# -- the features ------------------------------------------------------------
def build_features() -> pd.DataFrame:
    rows = []
    for country, comp in LEAGUE.items():
        ev = json.loads((DATA / f"events_{country}.json").read_text(encoding="utf-8"))
        sx = [e["positions"][0]["x"] for e in ev
              if e["eventName"] == "Shot" and e.get("positions")]
        mean_shot_x = sum(sx) / max(len(sx), 1)
        # Wyscout x runs 0-100 from the ACTING team's goal, so shots must sit high.
        # Asserted, not assumed: if this flips, every feature below flips with it.
        assert mean_shot_x > 70, (
            f"{comp}: x medio de tiros {mean_shot_x:.1f}; la convencion de "
            "coordenadas no es la supuesta y las features no valen")
        print(f"{comp}: {len(ev):,} eventos (x medio de tiros {mean_shot_x:.1f})",
              flush=True)

        per = defaultdict(lambda: defaultdict(float))
        own60 = defaultdict(float)
        for e in ev:
            pos = e.get("positions") or []
            if not pos:
                continue
            k = (e["matchId"], e["teamId"])
            x0 = pos[0]["x"]
            x1 = pos[-1]["x"] if len(pos) > 1 else x0
            acc = any(t["id"] == ACCURATE for t in e.get("tags", []))
            per[k]["events"] += 1
            if x0 > 66:
                per[k]["touch_f3"] += 1
            if e["eventName"] == "Pass":
                per[k]["passes"] += 1
                if acc:
                    if x1 > 66:
                        per[k]["pass_into_f3"] += 1
                    if x1 > 83:
                        per[k]["deep_completion"] += 1
                    per[k]["prog_dist"] += max(0.0, x1 - x0)
                if x0 > 50:
                    per[k]["pass_opp_half"] += 1
                    if acc:
                        per[k]["pass_opp_half_acc"] += 1
                if x0 < 60:
                    own60[k] += 1
            if (e["eventName"] in DEF_EVENTS or e.get("subEventName") in DEF_SUB) \
                    and x0 > 40:
                per[k]["def_act_high"] += 1

        by_match = defaultdict(list)
        for (mid, tid) in per:
            by_match[mid].append(tid)
        for mid, tids in by_match.items():
            if len(tids) != 2:
                continue
            for tid, otid in ((tids[0], tids[1]), (tids[1], tids[0])):
                d = per[(mid, tid)]
                da = d.get("def_act_high", 0.0)
                rows.append({
                    "competition": comp, "wy_match_id": mid, "wy_team_id": tid,
                    "pass_into_f3": d.get("pass_into_f3", 0.0),
                    "deep_completion": d.get("deep_completion", 0.0),
                    "prog_dist": d.get("prog_dist", 0.0),
                    "touch_f3_share": d.get("touch_f3", 0.0) / max(d.get("events", 1.0), 1.0),
                    "pass_acc_opp_half": (d.get("pass_opp_half_acc", 0.0)
                                          / max(d.get("pass_opp_half", 1.0), 1.0)),
                    "def_act_high": da,
                    # opponent passes in their own 60% per high defensive action
                    # of ours: lower means a higher, harder press
                    "ppda": own60.get((mid, otid), 0.0) / max(da, 1.0),
                    "passes": d.get("passes", 0.0),
                })
    return pd.DataFrame(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="volver a bajar los datos")
    a = ap.parse_args()

    download(a.refresh)
    wy = wyscout_matches()
    print(f"\nwyscout: {len(wy)} partidos de liga")
    build_join(wy)

    out = DATA / "team_match_events.csv"
    feats = build_features()
    # carry the side over, so the experiment does not have to re-read the JSON
    sides = {}
    for country in LEAGUE:
        for m in json.loads((DATA / f"matches_{country}.json").read_text(encoding="utf-8")):
            for tid, td in m["teamsData"].items():
                sides[(m["wyId"], int(tid))] = "home" if td["side"] == "home" else "away"
    feats["side"] = [sides.get((r.wy_match_id, r.wy_team_id))
                     for r in feats.itertuples(index=False)]
    jm = pd.read_csv(DATA / "join_map.csv")[["wy_id", "match_id"]]
    feats = feats.merge(jm, left_on="wy_match_id", right_on="wy_id", how="left")
    feats.to_csv(out, index=False)
    print(f"\n{len(feats)} filas equipo-partido -> {out}")
    print(f"  con match_id de la foundation: {feats.match_id.notna().sum()}")
    print(feats.groupby("competition").size().to_string())


if __name__ == "__main__":
    main()
