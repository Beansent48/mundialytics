"""Build the special cards: awards and historic performances.

    PREMIO   an award won. 100 for a Ballon d'Or (BD). 99 for the best in Europe:
             the Golden Shoe (GS), the top assister of the big five (EA) and the
             Yashin Trophy (YT). 95 for the best in a league: top scorer (TS), top
             assister (TA) and best keeper (GG: Zamora, Premier League Golden Glove).
             Whoever led Europe has that card only, not the league's as well.
    PARTIDO  one of a few performances everybody remembers (MN), at 97. Chosen by
             hand in data/curated/memorable_performances.csv, for every position;
             the page's words for each are in web/messages, under its key.

They sit on top of the normal catalogue and never replace a card. The output is
COMMITTED (data/curated/special_cards.csv) and its ids are stable, because an
album stores them: `load_cards` appends the file to the catalogue, which is
rebuilt weekly and not in git.

Sources: Understat for scorers and assisters (big five, 2014/15 to
2025/26); data/reference/ballon_dor_winners.csv and data/curated/
award_winners.csv for the rest. Understat counts assists its own way, so a TA
or EA card is the leader by Understat's count, not necessarily the league's.

`stats` holds each award's season in figures: from Understat since 2014/15
(special_card_facts.py), and before that from data/curated/award_seasons.csv,
read off the career tables on Wikipedia. The Ballon d'Or cards always use the
latter, because they count every competition.

    python scripts/build_squadlab_special_cards.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from mundialytics.identity.current_squads import _fold  # noqa: E402
from mundialytics.statistical_core.squadlab.match_players import CARD_RATES  # noqa: E402
from mundialytics.statistical_core.squadlab.cards import (  # noqa: E402
    DEFAULT_CARDS_PATH, SPECIAL_CARDS_PATH, person_key,
)
from special_card_facts import SeasonFacts  # noqa: E402

UNDERSTAT = ROOT / "data/external/advanced/understat"
LEAGUES = {"ENG-Premier League": "Premier League", "ESP-La Liga": "La Liga",
           "ITA-Serie A": "Serie A", "GER-Bundesliga": "Bundesliga", "FRA-Ligue 1": "Ligue 1"}
BALLON_OVERALL, EUROPE_OVERALL, LEAGUE_OVERALL = 100.0, 99.0, 95.0
OVERALL = {"BD": BALLON_OVERALL, **dict.fromkeys(("GS", "EA", "YT"), EUROPE_OVERALL),
           **dict.fromkeys(("TS", "TA", "GG"), LEAGUE_OVERALL)}
# What each European award is about, for the role and the axis it shows.
LIKE = {"GS": "TS", "EA": "TA"}
MOMENT_OVERALL = 97.0
SEASONS = ROOT / "data/curated/award_seasons.csv"
MOMENTS = ROOT / "data/curated/memorable_performances.csv"
# More than two men level at the top is not an award, it is a queue.
MAX_TIED = 2

CLUBS = {"Paris Saint Germain": "Paris Saint-Germain", "RasenBallsport Leipzig": "RB Leipzig",
         "Paris Saint-Germain / Inter Miami": "Paris Saint-Germain", "Verona": "Hellas Verona",
         "AC Milan": "Milan"}
# Rivals Understat spells its own way.
RIVALS = {**CLUBS, "SPAL 2013": "SPAL", "Parma Calcio 1913": "Parma", "FC Cologne": "Köln",
          "Deportivo La Coruna": "Deportivo", "Alaves": "Alavés", "Sporting Gijon": "Sporting de Gijón",
          "Saint-Etienne": "Saint-Étienne", "Atletico Madrid": "Atlético Madrid"}
# Team-mates whose one-word name says too little on its own.
PARTNERS = {"Vinícius Júnior": "Vinícius", "Luis Henrique": "Luis Henrique", "Ferrán Torres": "Ferran Torres",
            "Luis Díaz": "Luis Díaz", "Karl Toko Ekambi": "Toko Ekambi",
            "Sergej Milinkovic-Savic": "Milinković-Savić"}
DISPLAY = {"Son Heung-Min": "Son", "Wissam Ben Yedder": "Ben Yedder", "Ángel Di María": "Di María",
           "Kevin De Bruyne": "De Bruyne", "Marco van Basten": "Van Basten", "Bas Dost": "Dost",
           "Marc-André ter Stegen": "ter Stegen", "David de Gea": "de Gea", "Sepe Elye Wahi": "Wahi",
           "Kylian Mbappe-Lottin": "Mbappé", "Cristiano Ronaldo": "Cristiano Ronaldo",
           "Ronaldo Nazário": "Ronaldo", "Yassine Bounou": "Bono", "Alisson Becker": "Alisson",
           "Lautaro Martínez": "Lautaro", "Luis Alberto": "Luis Alberto", "Bruno Fernandes": "Bruno Fernandes",
           "Lamine Yamal": "Lamine Yamal", "Carlos Eduardo": "Carlos Eduardo", "Cole Palmer": "Palmer",
           "Alejandro Gomez": "Papu Gómez", "Raphael Guerreiro": "Guerreiro", "Zlatan Ibrahimovic": "Ibrahimović",
           "Lucas Moura": "Lucas Moura", "Roberto Carlos": "Roberto Carlos",
           "Santi Mina": "Santi Mina", "Gabriel Jesus": "Gabriel Jesus", "Michail Antonio": "Antonio"}
# Ballon d'Or winners without a card to copy the position from.
POSITION = {"Matthias Sammer": "Defender", "Fabio Cannavaro": "Defender", "Luís Figo": "Midfielder",
            "Zinedine Zidane": "Midfielder", "Pavel Nedvěd": "Midfielder", "Ronaldinho": "Midfielder",
            "Kaká": "Midfielder", "Luka Modrić": "Midfielder", "Rodri": "Midfielder"}
ROLE = {("TS", "Forward"): "Killer", ("TS", "Midfielder"): "Mediapunta",
        ("TA", "Forward"): "Mediapunta", ("TA", "Midfielder"): "Mediapunta",
        ("TA", "Defender"): "Lateral ofensivo", ("BD", "Forward"): "Delantero completo",
        ("BD", "Midfielder"): "Mediapunta", ("BD", "Defender"): "Central de salida"}
AXES = ("attack", "defense", "creation")
RAW = ("raw_attack", "raw_defense", "raw_creation", "raw_gk")
LEGENDS_ROLE = {"Rodri": "Pivote organizador", "Luka Modrić": "Creador"}


def season_label(code: object) -> str:
    s = str(int(code)).zfill(4)
    return f"{s[:2]}/{s[2:]}"


def slug(name: str) -> str:
    return "-".join(_fold(name).split())


class Catalogue:
    """The normal cards, asked what a player's special one should look like."""

    def __init__(self, cards: pd.DataFrame):
        self.cards = cards.assign(person=cards["player"].map(person_key))
        self.rates = pd.read_csv(CARD_RATES)
        self.legends = cards[cards["kind"] != "actual"]

    def of(self, player: str, position: str | None = None) -> pd.DataFrame:
        own = self.cards[self.cards["person"] == person_key(player)]
        order = {"actual": 0, "prime": 1, "icono": 2}
        own = own.sort_values("kind", key=lambda k: k.map(order))
        return own[own["position"] == position] if position else own

    def rates_of(self, own: pd.DataFrame, position: str) -> dict:
        """His best card's per-90 figures, or a legend's of that position: they
        only decide whose name goes on a goal."""
        best = self.rates[self.rates["card_id"].isin(own["card_id"])]
        if best.empty:
            best = self.rates[(self.rates["position"] == position) & (self.rates["kind"] != "actual")]
            row = best[["g", "a", "sh"]].mean()
        else:
            row = best.loc[best["g"].idxmax()]
        return {f"rate_{k}": round(float(row[k]), 4) for k in ("g", "a", "sh")}

    def typical(self, position: str, role: str) -> pd.Series:
        """The mean prime or icon of that role: the axes of a great season."""
        same = self.legends[self.legends["position"] == position]
        by_role = same[same["role"] == role]
        return (by_role if len(by_role) >= 3 else same)[[*AXES, *RAW]].mean().fillna(50.0)


def card(cat: Catalogue, *, tag: str, player: str, club: str, league: str, season: str,
         when: str, overall: float, position: str | None, value, detail: str = "",
         rates: dict | None = None, role: str | None = None) -> dict:
    own = cat.of(player)
    position = position or (own.iloc[0]["position"] if len(own) else "Forward")
    if role is None:
        role = LEGENDS_ROLE.get(player) or (
            "Portero" if position == "Goalkeeper" else ROLE.get((LIKE.get(tag, tag), position), "Mediapunta"))
        same = own[own["position"] == position]
        if len(same) and position != "Goalkeeper":
            role = same.iloc[0]["role"]
    if rates is None and position != "Goalkeeper":
        rates = cat.rates_of(own, position)
    typical = cat.typical(position, role)
    face = {a: float(typical[a]) for a in AXES}
    if position != "Goalkeeper":
        # What the card celebrates is the axis that reaches the rating.
        best = {"TS": "attack", "TA": "creation"}.get(LIKE.get(tag, tag)) or max(face, key=face.get)
        if tag == "MN" and (position == "Midfielder" or role == "Lateral ofensivo"):
            best = "creation"
        face = {a: min(v, overall - 1) for a, v in face.items()}
        face[best] = overall
    kind = "partido" if tag == "MN" else "premio"
    return {
        "card_id": f"{kind[:3]}_{tag.lower()}_{slug(player)}_{when.replace('/', '').replace('-', '')}",
        "kind": kind, "player": player,
        "display": DISPLAY.get(player) or (own.iloc[0]["display"] if len(own) else player.split()[-1]),
        "club": CLUBS.get(club, club), "league": league, "position": position, "role": role,
        "season_label": season, "overall": round(overall, 1),
        **{a: round(v, 1) for a, v in face.items()},
        "gk": overall if position == "Goalkeeper" else 50.0,
        **{r: round(float(typical[r]), 1) for r in RAW},
        "n_att": 0.0, "n_def": 0.0, "matches": 0, "source": "especial",
        "tag": tag, "value": "" if value is None or pd.isna(value) else int(value), "detail": detail,
        **(rates or {}),
    }


def season_code(label: str) -> int:
    """Understat's season: 14/15 is 1415, and so is an award given in 2015."""
    return int(label.replace("/", "")) if "/" in label else (int(label) - 2001) * 100 + int(label) - 2000


def add_stats(cat: Catalogue, cards: list[dict], seasons: pd.DataFrame) -> None:
    """Fill in `stats` for every award."""
    facts = SeasonFacts()
    typed = pd.read_csv(SEASONS)
    typed = {(r.tag, r.when, person_key(r.player)): r for r in typed.itertuples()}

    def short(name: str) -> str:
        own = cat.of(name)
        return PARTNERS.get(name) or DISPLAY.get(name) or (own.iloc[0]["display"] if len(own) else name)

    for c in cards:
        tag, who = c["tag"], person_key(c["player"])
        if tag == "MN":
            continue
        hand = typed.pop((tag, c["season_label"], who), None)
        if hand is not None:
            figures = {"matches": hand.matches, "goals": hand.goals, "leagueGoals": hand.league_goals}
            c["stats"] = {"scope": "all" if tag == "BD" else "league", "season": hand.season, "club": hand.club,
                          **{k: int(v) for k, v in figures.items() if pd.notna(v)}}
        code = season_code(c["season_label"])
        if code < 1415 or code > 2526:
            assert hand is not None, c["card_id"]
            continue
        found = facts.find(code, {who, person_key(c["display"])}, person_key)
        row = seasons[(seasons["season"] == code) & (seasons["player"].map(person_key) == who)]
        if tag == "BD":
            # Every competition from the table; the assists, the league's.
            c["stats"]["leagueAssists"] = facts.outfield(found[0], code, found[1], "goals")["assists"]
        elif c["position"] == "Goalkeeper":
            s = facts.keeper(found[0], code, found[1])
            if tag == "GG" and c["league"] == "La Liga":
                s["conceded"] = c["value"]  # the trophy's own count
            elif tag == "GG":
                assert s["clean"] == c["value"], c["card_id"]
            if tag == "YT":  # the award looks at more than one league
                s = {k: s[k] for k in ("matches", "clean")}
            c["stats"] = {"scope": "league", "season": season_label(code), **s}
        elif found is None:
            # Understat has no matches for the Bundesliga in 2024/25, only totals.
            r = row.sort_values("minutes").iloc[-1]
            c["stats"] = {"scope": "league", "season": season_label(code), "matches": int(r.matches),
                          "goals": int(r.goals), "assists": int(r.assists), "shots": int(r.shots),
                          "chances": int(r.key_passes)}
            what = "assists" if tag in ("TA", "EA") else "goals"
            rest = seasons[(seasons["league"] == r.league) & (seasons["season"] == code)
                           & (seasons["player_id"] != r.player_id)]
            c["stats"]["lead"] = int(r[what]) - int(rest[what].max())
        else:
            what = "assists" if tag in ("TA", "EA") else "goals"
            s = facts.outfield(found[0], code, found[1], what)
            assert s[what] == c["value"], c["card_id"]
            s["rival"] = RIVALS.get(s["rival"], s["rival"])
            if "partner" in s:
                s["partner"] = short(s["partner"])
            c["stats"] = {"scope": "league", "season": season_label(code), **s}
    assert not typed, typed
    for c in cards:
        c["stats"] = json.dumps(c["stats"], ensure_ascii=False, separators=(",", ":")) if "stats" in c else ""


def per90(row) -> dict:
    n = max(float(row.minutes), 90.0) / 90.0
    return {"rate_g": round(row.goals / n, 4), "rate_a": round(row.assists / n, 4),
            "rate_sh": round(row.shots / n, 4)}


def build() -> pd.DataFrame:
    base = pd.read_csv(DEFAULT_CARDS_PATH)
    cat = Catalogue(base)
    out: list[dict] = []

    seasons = pd.read_csv(UNDERSTAT / "understat_player_season.csv")
    # A January transfer splits a season in two rows.
    seasons = seasons.sort_values("minutes").groupby(
        ["league", "season", "player_id", "player"], as_index=False,
    ).agg(goals=("goals", "sum"), assists=("assists", "sum"), shots=("shots", "sum"),
          key_passes=("key_passes", "sum"), matches=("matches", "sum"), minutes=("minutes", "sum"), team=("team", "last"), position=("position", "last"))
    awards = pd.read_csv(ROOT / "data/curated/award_winners.csv")
    shoes = {(r.season, person_key(r.player)): r.value
             for r in awards[awards["tag"] == "GS"].itertuples()}
    best_assists = seasons.groupby("season")["assists"].max()
    line = {"F": "Forward", "M": "Midfielder", "D": "Defender"}
    for tag, col in (("TS", "goals"), ("TA", "assists")):
        grp = seasons.groupby(["league", "season"])[col]
        top = seasons[seasons[col] == grp.transform("max")]
        top = top.assign(tied=top.groupby(["league", "season"])[col].transform("size"))
        for r in top.itertuples():
            label = season_label(r.season)
            won = tag
            if tag == "TS" and (label, person_key(r.player)) in shoes:
                won = "GS"
                official = shoes.pop((label, person_key(r.player)))
                assert official == r.goals, (label, r.player, official, r.goals)
            elif tag == "TA" and r.assists == best_assists[r.season]:
                won = "EA"
            elif r.tied > MAX_TIED:
                continue
            out.append(card(
                cat, tag=won, player=r.player, club=r.team, league=LEAGUES[r.league], season=label,
                when=label, overall=OVERALL[won], value=getattr(r, col), rates=per90(r),
                position=None if len(cat.of(r.player)) else line.get(str(r.position)[:1])))

    winners = pd.read_csv(ROOT / "data/reference/ballon_dor_winners.csv")
    winners = winners.rename(columns={"year": "season", "winner": "player"}).assign(tag="BD")
    # Golden Shoes from before Understat: the rest are already in, with its figures.
    assert all(int(season[:2]) > 90 or int(season[:2]) < 14 for season, _ in shoes), shoes
    awards = awards[[t != "GS" or (s, person_key(p)) in shoes
                     for t, s, p in zip(awards["tag"], awards["season"], awards["player"])]]
    for r in pd.concat([winners, awards], ignore_index=True).itertuples():
        out.append(card(
            cat, tag=r.tag, player=r.player, club=r.club,
            league=r.league if isinstance(r.league, str) else "", season=str(r.season),
            when=str(r.season), overall=OVERALL[r.tag],
            position=r.position if isinstance(r.position, str) else POSITION.get(r.player, "Forward"),
            value=r.value))

    for r in pd.read_csv(MOMENTS, keep_default_na=False).itertuples():
        out.append(card(cat, tag="MN", player=r.player, club=r.club, league=r.league,
                        season=r.season, when=r.date, overall=MOMENT_OVERALL, position=r.position,
                        role=r.role, value=None, detail=f"{r.key}|{r.date}"))

    add_stats(cat, out, seasons)
    df = pd.DataFrame(out)
    # Two leagues' trophies in one season would share an id.
    assert df["card_id"].is_unique, df.loc[df["card_id"].duplicated(keep=False), "card_id"].tolist()
    return df.sort_values(["kind", "tag", "card_id"]).reset_index(drop=True)


if __name__ == "__main__":
    df = build()
    df.to_csv(SPECIAL_CARDS_PATH, index=False, lineterminator="\n")
    print(df.groupby(["kind", "tag", "position"]).size().to_string())
    print(f"{len(df)} cards -> {SPECIAL_CARDS_PATH.relative_to(ROOT)}")
