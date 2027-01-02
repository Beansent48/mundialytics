"""
SquadLab for the HTTP API.

Your drafted eleven ALWAYS plays the real Champions League. Two build methods
reach the web: Draft (sign eleven from packs, each pick removed from the global
pool) and Sandbox (any eleven, no constraints). Either way the squad takes a
RANDOM real club's slot in the actual 36-team draw, so the eight league-phase
opponents and the knockout path change every time you play (see
squadlab/champions.py). The domestic-league season was retired: two thirds of a
Champions field have no row in the club engine's AttackDefenseModel, so the
tournament runs on Elo instead, and the squad reads its Elo off a line fitted
against the real clubs' own best elevens.

The whole run is played once and returned whole. Streaming it round by round
would be a nicer animation and a much worse contract: the client wants to move
at its own pace and to jump to the final, and both are trivial once it holds
every result.
"""
from __future__ import annotations

import hashlib
import json
import random
import time
from functools import lru_cache
from pathlib import Path

import pandas as pd

from api.team_names import display_team
from mundialytics.statistical_core.squadlab.champions import (
    ROUND_LABELS,
    SQUAD_TEAM_NAME,
)

ROOT = Path(__file__).resolve().parents[1]

POSITIONS = ["Goalkeeper", "Defender", "Midfielder", "Forward"]
SLOTS = {"Goalkeeper": 1, "Defender": 4, "Midfielder": 3, "Forward": 3}
# The reserves the live match brings on, and who covers a ban or an injury: a
# keeper and two of each outfield line, seven like a real matchday bench.
BENCH_SLOTS = {"Goalkeeper": 1, "Defender": 2, "Midfielder": 2, "Forward": 2}
# The shapes the eleven may be rearranged into before kick-off (GK-DEF-MID-FWD).
FORMATIONS = ["4-3-3", "4-4-2", "3-4-3", "3-5-2", "5-3-2", "5-2-3", "4-5-1"]

MICRO_STATS = ROOT / "data/processed/player_micro_stats.csv"
CARD_HIGHLIGHTS = ROOT / "data/curated/card_highlights.csv"
CARD_ENRICHMENT = ROOT / "data/processed/squadlab_card_enrichment.csv"

# The measured sub-stats, per player, that feed the role rating — the depth
# behind a card. Outfield first, keeper last; a card only carries the set for
# its own position. Percentiles within (season, position), 0-100 on the wire.
OUTFIELD_SUBSTATS = [
    "FIN", "BOX", "CONV", "XA", "BIGC", "THRU", "CROSS", "SETP_TAKE", "SETP_FIN",
    "DRIB", "PROG", "LONG", "RETEN", "FOULDRAWN", "DUEL", "AER", "INT", "RECOV",
    "HIGHREG", "GA_ON",
]
GK_SUBSTATS = ["SHOTSTOP", "AERIAL_GK", "SWEEP", "DISTRIB"]

# Human labels for the popup, so a reader sees "Finalización", not "FIN".
SUBSTAT_LABELS = {
    "FIN": "Finalización", "BOX": "Presencia en área", "CONV": "Conversión de tiro",
    "XA": "Asistencia esperada", "BIGC": "Ocasiones claras creadas",
    "THRU": "Pases al hueco", "CROSS": "Centros", "SETP_TAKE": "Balón parado (ejecuta)",
    "SETP_FIN": "Balón parado (remate)", "DRIB": "Regate", "PROG": "Progresión",
    "LONG": "Pase largo / cambio", "RETEN": "Retención de balón",
    "FOULDRAWN": "Faltas recibidas", "DUEL": "Duelos ganados", "AER": "Juego aéreo",
    "INT": "Intercepciones", "RECOV": "Recuperaciones", "HIGHREG": "Presión alta",
    "GA_ON": "Goles evitados", "SHOTSTOP": "Paradas", "AERIAL_GK": "Salidas aéreas",
    "SWEEP": "Portero-líbero", "DISTRIB": "Distribución",
}

# The role formula: how much each sub-stat weighs in a role's rating, /100.
# MIRROR of ROLE_WEIGHTS v3 in scripts/build_role_ratings.py (the source of
# truth that produces the ratings) — kept here only to show the formula in the
# card popup. If the weights change there, change them here.
ROLE_WEIGHTS = {
    "Killer":             {"FIN": 42, "BOX": 22, "CONV": 12, "XA": 8, "SETP_FIN": 6, "AER": 5, "HIGHREG": 5},
    "Target man":         {"FIN": 28, "AER": 18, "BOX": 16, "SETP_FIN": 12, "RETEN": 10, "CONV": 8, "FOULDRAWN": 8},
    "Delantero completo": {"FIN": 30, "XA": 17, "DRIB": 14, "BOX": 13, "CONV": 11, "PROG": 10, "AER": 5},
    "Falso 9":            {"XA": 26, "FIN": 18, "THRU": 16, "DRIB": 12, "FOULDRAWN": 12, "RETEN": 10, "HIGHREG": 6},
    "Extremo":            {"DRIB": 28, "FIN": 30, "CROSS": 12, "PROG": 12, "BOX": 12, "FOULDRAWN": 6},
    "Extremo interior":   {"FIN": 28, "DRIB": 22, "XA": 18, "BOX": 14, "CONV": 10, "HIGHREG": 8},
    "Mediapunta":         {"XA": 26, "BIGC": 16, "THRU": 14, "FIN": 14, "DRIB": 12, "PROG": 10, "SETP_TAKE": 8},
    "Creador":            {"XA": 22, "THRU": 18, "PROG": 18, "RETEN": 14, "DRIB": 10, "LONG": 10, "SETP_TAKE": 8},
    "Box-to-box":         {"PROG": 16, "FIN": 12, "DUEL": 12, "HIGHREG": 12, "XA": 12, "RECOV": 10, "RETEN": 11, "GA_ON": 10, "AER": 5},
    "Pivote organizador": {"RETEN": 20, "PROG": 18, "LONG": 14, "DUEL": 12, "GA_ON": 12, "INT": 10, "RECOV": 8, "XA": 6},
    "Destructor":         {"DUEL": 26, "INT": 18, "RECOV": 16, "HIGHREG": 12, "GA_ON": 12, "AER": 10, "RETEN": 6},
    "Central stopper":    {"DUEL": 22, "AER": 22, "GA_ON": 20, "INT": 14, "RETEN": 8, "PROG": 8, "SETP_FIN": 6},
    "Central de salida":  {"RETEN": 18, "PROG": 16, "GA_ON": 16, "DUEL": 15, "AER": 12, "INT": 9, "LONG": 8, "THRU": 6},
    "Lateral ofensivo":   {"PROG": 16, "XA": 14, "DRIB": 14, "GA_ON": 14, "CROSS": 12, "DUEL": 12, "RETEN": 10, "AER": 8},
    "Lateral defensivo":  {"DUEL": 22, "GA_ON": 18, "INT": 14, "RETEN": 14, "RECOV": 12, "AER": 10, "PROG": 10},
    "Portero":            {"SHOTSTOP": 55, "AERIAL_GK": 18, "DISTRIB": 15, "SWEEP": 12},
}

# How many of each card kind the shortlist carries, per position. The catalogue
# holds 138 primes and 62 icons against 2,811 current players, but sorting the
# lot by rating floats every special to the top and a draft becomes "take the
# eleven legends" — the shortlist has to carry the scarcity the pack odds carry.
POOL_MIX = {"actual": 32, "prime": 4, "icono": 2, "partido": 1, "premio": 1}

# The player-profile file and the results file spell competitions differently.
PLAYER_COMP = {
    "LaLiga": "La Liga",
    "Premier League": "Premier League",
    "Serie A": "Serie A",
    "Bundesliga": "Bundesliga",
    "Ligue 1": "Ligue 1",
}


@lru_cache(maxsize=1)
def strength_model():
    from mundialytics.statistical_core.player_strength import PlayerStrengthModel

    model = PlayerStrengthModel()
    model.fit()
    return model


def _fold_name(s: object) -> str:
    """Accent/transliteration-insensitive key, matching the identity layer."""
    import unicodedata

    try:
        from mundialytics.identity.current_squads import _fold

        return _fold(str(s))
    except Exception:
        text = str(s).translate(str.maketrans(
            {"ı": "i", "İ": "i", "ø": "o", "Ø": "o", "ł": "l", "Ł": "l",
             "đ": "d", "Đ": "d", "ð": "d", "Ð": "d", "ß": "ss", "æ": "ae"}))
        return "".join(ch for ch in unicodedata.normalize("NFKD", text)
                       if not unicodedata.combining(ch)).lower().strip()


@lru_cache(maxsize=1)
def _micro_index() -> dict:
    """folded player name -> {SUBSTAT: percentile 0-100}, the measured profile.

    Read straight off player_micro_stats.csv (the depth behind a role rating).
    On a name collision the row with the most minutes wins — the man actually
    playing this season, not a lower-league namesake.
    """
    if not MICRO_STATS.exists():
        return {}
    df = pd.read_csv(MICRO_STATS)
    codes = [c for c in (OUTFIELD_SUBSTATS + GK_SUBSTATS) if c in df.columns]
    if "n90" in df.columns:
        df = df.sort_values("n90", ascending=False)
    out: dict[str, dict[str, int]] = {}
    for r in df.itertuples(index=False):
        key = _fold_name(getattr(r, "player", ""))
        if not key or key in out:
            continue
        prof = {}
        for code in codes:
            v = getattr(r, code, None)
            if v is not None and not pd.isna(v):
                prof[code] = int(round(float(v) * 100))
        if prof:
            out[key] = prof
    return out


def _substats_for(name: object) -> dict | None:
    return _micro_index().get(_fold_name(name))


@lru_cache(maxsize=1)
def _highlights_index() -> dict:
    """Curated highlight per prime/icono card, so the popup shows what JUSTIFIES
    the card (a prime's season, an icono's career) instead of stale current data.

    Keyed `("prime", fold(player), season)` and `("icono", fold(player))`. Values
    are `{"stat": str, "note": str}`. See data/curated/card_highlights.csv.
    """
    if not CARD_HIGHLIGHTS.exists():
        return {}
    df = pd.read_csv(CARD_HIGHLIGHTS, dtype=str).fillna("")
    out: dict = {}
    for r in df.itertuples(index=False):
        kind = str(getattr(r, "kind", "")).strip().lower()
        who = _fold_name(getattr(r, "player", ""))
        if not who or kind not in ("prime", "icono"):
            continue
        val = {"stat": str(getattr(r, "stat", "")).strip(),
               "note": str(getattr(r, "note", "")).strip()}
        if kind == "prime":
            out[("prime", who, str(getattr(r, "season", "")).strip())] = val
        else:
            out[("icono", who)] = val
    return out


def _highlight_for(c) -> dict | None:
    """The curated highlight for a prime/icono card, else None (actual cards)."""
    kind = getattr(c, "kind", "actual")
    if kind not in ("prime", "icono"):
        return None
    idx = _highlights_index()
    who = _fold_name(getattr(c, "player", ""))
    if kind == "prime":
        return idx.get(("prime", who, str(getattr(c, "season_label", "") or "")))
    return idx.get(("icono", who))


@lru_cache(maxsize=1)
def _enrichment_index() -> dict:
    """ESPN athlete id -> height, birth date, nationality and foot.

    The file also carries the card number each row was written for. Numbers moved
    with every build: by January 2027 they gave the right man's details on 109 of
    5,093 cards. The athlete id does not move.
    """
    if not CARD_ENRICHMENT.exists():
        return {}
    df = pd.read_csv(CARD_ENRICHMENT)
    out: dict = {}
    for r in df.itertuples(index=False):
        eid = getattr(r, "espn_athlete_id", None)
        if pd.isna(eid):
            continue
        d: dict = {"espnId": int(eid)}
        h = getattr(r, "height_cm", None)
        if pd.notna(h):
            d["heightCm"] = int(h)
        dob = getattr(r, "dob", None)
        if pd.notna(dob):
            d["dob"] = str(dob)
        nat = getattr(r, "nationality", None)
        if pd.notna(nat):
            d["nationality"] = str(nat)
        foot = getattr(r, "foot", None)
        if pd.notna(foot):
            d["foot"] = str(foot)
        out[int(eid)] = d
    return out


@lru_cache(maxsize=1)
def _athlete_ids(_stamp: tuple) -> dict:
    """(name, club) -> athlete id, and the name alone when only one man has it."""
    from mundialytics.identity.current_squads import full_key, load_current_squads

    sq = load_current_squads()
    if sq.empty or "espn_athlete_id" not in sq.columns:
        return {}
    sq = sq.dropna(subset=["espn_athlete_id"])
    out: dict = {}
    by_name: dict = {}
    for name, club, eid in zip(sq["player"].map(full_key), sq["team"], sq["espn_athlete_id"]):
        out[(name, club)] = int(eid)
        by_name.setdefault(name, set()).add(int(eid))
    out.update({name: ids.pop() for name, ids in by_name.items() if len(ids) == 1})
    return out


def _athlete_id(c) -> int | None:
    from mundialytics.identity.current_squads import DEFAULT_CURRENT_SQUADS_PATH, full_key
    from mundialytics.statistical_core.squadlab.cards import file_stamp

    ids = _athlete_ids(file_stamp(DEFAULT_CURRENT_SQUADS_PATH))
    name = full_key(c.player)
    return ids.get((name, c.club)) or ids.get(name)


def _enrich_for(c) -> dict:
    d = _enrichment_index().get(_athlete_id(c), {}).copy()
    dob = d.pop("dob", None)
    if dob:
        from datetime import date
        born = date.fromisoformat(dob)
        today = date.today()
        age = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
        d["age"] = age
        d["dob"] = dob
        if c.kind == "prime" and c.season_label:
            start_year = int("20" + c.season_label.split("/")[0])
            d["ageAtSeason"] = start_year - born.year
    return d


def _special_of(c) -> dict | None:
    if c.kind not in ("partido", "premio"):
        return None
    moment, _, day = c.detail.partition("|")
    return {"tag": c.tag, "value": int(c.value) or None, "league": c.league or None,
            "moment": moment or None, "date": day or None,
            "stats": json.loads(c.stats) if c.stats else None}


@lru_cache(maxsize=1)
def special_cards() -> dict:
    """Every special card there is, for the album: what is missing matters there."""
    from mundialytics.statistical_core.squadlab.cards import cards_from_frame, load_cards

    df = load_cards()
    if df.empty:
        return {"cards": []}
    df = df[df["kind"].isin(["partido", "premio"])]
    return {"cards": [_card_entry(c) for c in cards_from_frame(df)]}


# Clubs the prime, icon and special cards spell differently from this season's.
# One name each: "one player per club" (web/lib/modifiers.ts) compares them.
CARD_CLUB = {
    "ajax": "Ajax Amsterdam",
    "atletico madrid": "Atlético Madrid",
    "bayer leverkusen": "Leverkusen",
    "borussia dortmund": "Dortmund",
    "borussia m.gladbach": "Mönchengladbach",
    "fc cologne": "1. FC Köln",
    "inter milan": "Inter",
    "internazionale": "Inter",
    "mainz 05": "Mainz",
    "manchester city": "Man City",
    "manchester united": "Man United",
    "newcastle united": "Newcastle",
    "paris saint germain": "Paris SG",
    "paris saint-germain": "Paris SG",
    "rasenballsport leipzig": "RB Leipzig",
    "sporting cp": "Sporting CP",
    "vfb stuttgart": "Stuttgart",
}


def _card_club(club) -> str:
    return CARD_CLUB.get(str(club or "").strip().lower()) or display_team(club)


def _card_entry(c) -> dict:
    """One card in the shape the client draws.

    `player` is the CARD id, not the man's name: a player has up to three cards
    (this season's, a prime season, an icon) and the client has to be able to
    post back which one it drafted.
    """
    return {
        "player": c.card_id,
        "display": c.display,
        "team": _card_club(c.club),
        "position": c.position,
        "role": c.role,
        "kind": c.kind,
        "season": c.season_label or None,
        "overall": round(float(c.overall), 1),
        # A keeper has one rating, shot-stopping, and the client reads it out of
        # the attack slot (see player-card.tsx). The other two axes are not
        # small for him, they do not exist.
        "attack": round(float(c.gk if c.position == "Goalkeeper" else c.attack), 1),
        "defense": None if c.position == "Goalkeeper" else round(float(c.defense), 1),
        "creation": None if c.position == "Goalkeeper" else round(float(c.creation), 1),
        "measured": bool(c.n_def > 0),
        "matches": int(c.matches),
        # The measured sub-stat profile behind the rating (percentiles 0-100),
        # for the card popup. ACTUAL only: a prime/icono's current-season stats
        # do not describe the season/career the card celebrates, so they get a
        # curated highlight instead (below), never stale numbers.
        "substats": _substats_for(c.player) if c.kind == "actual" else None,
        # Why a special card exists; the page puts it into words. None for the rest.
        "special": _special_of(c),
        # Curated "why this card" line for prime/icono; None for actual cards.
        "highlight": _highlight_for(c),
        "league": getattr(c, "league", None),
        "fullName": c.player if c.player != c.display else None,
        "enrichment": _enrich_for(c) or None,
    }


def pool(competition_id: str, limit_per_position: int = 40) -> dict:
    """The cards available to draft, by position, best first.

    Reads the card catalogue rather than the rating model. The model files every
    player under the club he is REMEMBERED for and knows one version of him, so
    the draft used to offer Messi at Barcelona and nothing else; the catalogue is
    built from this week's squads and carries the primes and the icons too. See
    scripts/build_squadlab_cards.py.

    The whole shortlist goes to the client in one response rather than five
    candidates at a time: rerolling a slot then costs nothing, and the draft
    stops feeling like a form.
    """
    from mundialytics.statistical_core.squadlab.cards import cards_from_frame, load_cards

    df = load_cards()
    if df.empty:                      # catalogue not built: fall back to the model
        return _pool_from_profiles(competition_id, limit_per_position)

    comp = PLAYER_COMP.get(competition_id, competition_id)
    # Primes and icons belong to no current league, and excluding them from a
    # league draft would remove the two card types worth chasing.
    keep = (df["kind"] != "actual") | (df["league"].isin({comp, competition_id}))
    by_pos: dict[str, list[dict]] = {p: [] for p in POSITIONS}
    for pos in POSITIONS:
        at_pos = df[keep & (df["position"] == pos)]
        picked: list[dict] = []
        for kind, n in POOL_MIX.items():
            grp = at_pos[at_pos["kind"] == kind]
            if grp.empty:
                continue
            if kind == "actual":
                # the best current players in the league, straightforwardly
                chosen = grp.nlargest(n, "overall")
            else:
                # a stable sample rather than the top n: otherwise every league
                # in every session is offered the same two icons, and the rarest
                # cards in the game turn into fixtures of the furniture
                chosen = grp.nlargest(min(len(grp), n * 6), "overall")
                chosen = _stable_sample(chosen, f"{competition_id}|{pos}|{kind}", n)
            picked += [_card_entry(c) for c in cards_from_frame(chosen)]
        by_pos[pos] = sorted(picked, key=lambda x: -x["overall"])[:limit_per_position]
    return {"slots": SLOTS, "positions": POSITIONS, "players": by_pos}


CHEAP = 10
CHEAP_FLOOR = 65
# And the lowest ones above this, for a bench averaging 70.
RESERVES = 5
RESERVE_FLOOR = 60


def champions_pool(limit_per_position: int = 55) -> dict:
    """The cards available to draft, from ANY league, by position, best first.

    The Champions field is pan-European, so unlike the retired domestic mode the
    pool is not filtered to one competition: the best forwards on offer might be
    from LaLiga, the Bundesliga and the Eredivisie at once. Primes and icons ride
    along at the same scarcity the pack odds carry (POOL_MIX).

    CHEAP more go from there down to ordinary first-team level. The sandbox picks
    from this list, and out of the best alone no squad fits the modifiers' caps.
    """
    from mundialytics.statistical_core.squadlab.cards import cards_from_frame, load_cards

    df = load_cards()
    if df.empty:                      # catalogue not built: fall back to the model
        return _pool_from_profiles("", limit_per_position)

    by_pos: dict[str, list[dict]] = {p: [] for p in POSITIONS}
    for pos in POSITIONS:
        at_pos = df[df["position"] == pos]
        picked: list[dict] = []
        for kind, n in POOL_MIX.items():
            grp = at_pos[at_pos["kind"] == kind]
            if grp.empty:
                continue
            if kind == "actual":
                best = grp.nlargest(n, "overall")
                rest = grp.drop(best.index).sort_values("overall", ascending=False)
                reserves = rest[rest["overall"] >= RESERVE_FLOOR].tail(RESERVES)
                rest = rest.drop(reserves.index)
                rest = rest[rest["overall"] >= CHEAP_FLOOR]
                step = max(1, -(-len(rest) // CHEAP))
                chosen = pd.concat([best, rest.iloc[step - 1::step], reserves])
            else:
                # a stable sample rather than the top n, so the two rarest card
                # types are not the same fixtures of the furniture every session
                chosen = grp.nlargest(min(len(grp), n * 6), "overall")
                chosen = _stable_sample(chosen, f"champions|{pos}|{kind}", n)
            picked += [_card_entry(c) for c in cards_from_frame(chosen)]
        by_pos[pos] = sorted(picked, key=lambda x: -x["overall"])[:limit_per_position]
    return {
        "slots": SLOTS,
        "benchSlots": BENCH_SLOTS,
        "formations": FORMATIONS,
        "positions": POSITIONS,
        "players": by_pos,
        # metadata for the card popup: the role formulas and readable labels
        "roleWeights": ROLE_WEIGHTS,
        "substatLabels": SUBSTAT_LABELS,
    }


# How many candidates a slot is offered, and how many times you may ask again.
# Three is the point where a reroll is still a decision: unlimited rerolls turn
# the draft into "keep spinning until the icon shows up", which is the same as
# having no rarity at all.
CANDIDATES_PER_SLOT = 5
# The most any level unlocks (web/lib/gamification.ts, LEVEL_REWARDS). The page
# shows each person their own allowance, three to start with; at three here, the
# fourth and fifth that levels 10 and 15 promise were refused.
MAX_REROLLS = 5


def _deal_rng(seed: int, position: str, index: int, reroll: int):
    """A generator fixed by (draft, slot, reroll) and nothing else.

    The five cards in a slot must not change when React re-renders, when the
    tab is reloaded or when the same draft is opened twice -- but they must
    differ between drafts. Deriving the stream from the client's per-draft seed
    gives both, with no session to store: the server stays stateless and the
    answer is reproducible from the request alone.
    """
    import numpy as np

    key = f"{int(seed)}|{position}|{int(index)}|{int(reroll)}".encode()
    return np.random.default_rng(
        int.from_bytes(hashlib.blake2b(key, digest_size=8).digest(), "big"))


def deal_slot(seed: int, position: str, index: int = 0, reroll: int = 0,
              taken: list[str] | None = None,
              competition: str | None = None) -> dict:
    """The candidates for one slot, rolled kind-then-tier by DraftPool.

    This used to be two layers of determinism stacked on each other: the pool
    sampled its primes and icons with a constant MD5 seed, and the client then
    shuffled the top 18 of it with a seed made from the slot's own name. Every
    player saw the same five cards in the same hole, for ever, and the tiers
    the catalogue carries meant nothing because nothing ever rolled against
    them. DraftPool has done this properly all along -- kind, then tier, with a
    ladder fallback and uniqueness by PERSON so drafting Messi takes his icon,
    his prime and his current card at once -- it was simply never called.
    """
    from mundialytics.statistical_core.squadlab.cards import (
        DraftPool, card_player_names, load_cards,
    )

    df = load_cards()
    if df.empty:
        return {"candidates": []}

    if competition:
        # The site sends the slug. Matching it raw against the catalogue's names
        # left no current player in, so a league draft dealt only legends.
        league = LEAGUE_COMP_SLUG.get(competition, competition)
        df = df[(df["kind"] != "actual") | (df["league"] == league)]

    pool = DraftPool(df, _deal_rng(seed, position, index, reroll))
    names = card_player_names()
    for card_id in taken or []:
        who = names.get(str(card_id))
        if who:
            pool.take_player(who)

    cards = pool.deal(position, CANDIDATES_PER_SLOT)
    return {
        "seed": int(seed),
        "position": position,
        "index": int(index),
        "reroll": int(reroll),
        "maxRerolls": MAX_REROLLS,
        # best first, the way a shortlist reads
        "candidates": sorted((_card_entry(c) for c in cards),
                             key=lambda x: -x["overall"]),
    }


@lru_cache(maxsize=2)
def daily_hands(day: str) -> dict:
    """The daily challenge: eighteen hands of five cards, fixed by the date.

    Unlike `deal_slot`, a hand does not depend on what was drafted before it:
    that is what makes the challenge the same for everybody, and lets the web
    server check a squad by looking each card up in its slot's hand.
    """
    return {"day": day, "hands": {k: v[0] for k, v in _fixed_hands(f"daily|{day}").items()}}


DUEL_REROLLS = 3


@lru_cache(maxsize=128)
def duel_hands(seed: int) -> dict:
    """One player's hands in a duel, each slot with the hands its rerolls bring.

    Each player gets a seed of their own. With the same cards for both, taking
    the best of every five is what everybody does, and the duel was a team
    against its own mirror.
    """
    return {"hands": _fixed_hands(f"duel|{int(seed)}", 1 + DUEL_REROLLS)}


def _fixed_hands(key: str, variants: int = 1) -> dict[str, list[list[dict]]]:
    """Eighteen slots with `variants` hands each, fixed by the key. No man appears
    in two hands, in any of his cards, so no squad can hold him twice."""
    from mundialytics.statistical_core.squadlab.cards import DraftPool, load_cards

    df = load_cards()
    if df.empty:
        return {}
    pool = DraftPool(df, _deal_rng(0, key, 0, 0))
    # The page's own slot keys: `Forward_0` on the pitch, `B_Forward_0` off it.
    slots = [(f"{prefix}{position}_{i}", position)
             for prefix, counts in (("", SLOTS), ("B_", BENCH_SLOTS))
             for position, n in counts.items() for i in range(n)]
    hands: dict[str, list[list[dict]]] = {slot: [] for slot, _ in slots}
    # Every slot's first hand before anybody's second: rerolls get the leftovers.
    for slot, position in slots * variants:
        cards = pool.deal(position, CANDIDATES_PER_SLOT)
        for c in cards:
            pool.take_player(c.player)
        hands[slot].append(sorted((_card_entry(c) for c in cards), key=lambda x: -x["overall"]))
    return hands


@lru_cache(maxsize=1)
def _champions_resources():
    """The real CL field, the squad-rating -> Elo line and the squad-shape fit.

    Cached: the draw is read off disk (a game wants a stable field), and the
    fitted lines do not change between requests. The RANDOM slot the squad
    takes is drawn per playthrough inside ChampionsRun, not here.
    """
    from mundialytics.statistical_core.squadlab.cards import load_cards
    from mundialytics.statistical_core.squadlab.champions import (
        fit_squad_shape, load_field, squad_elo_scale,
    )

    field = load_field()
    cards = load_cards()
    elo_df = pd.read_csv(ROOT / "data/processed/clubelo_local.csv").dropna(
        subset=["club", "elo"])
    scale = squad_elo_scale(
        None, cards, dict(zip(elo_df["club"].astype(str), elo_df["elo"].astype(float))),
    )
    return field, scale, fit_squad_shape(cards), cards


def _stable_sample(df: pd.DataFrame, seed: str, n: int) -> pd.DataFrame:
    if len(df) <= n:
        return df
    seed_int = int(hashlib.md5(seed.encode()).hexdigest(), 16) % (2**32)
    return df.sample(n=n, random_state=seed_int)


def _pool_from_profiles(competition_id: str, limit_per_position: int) -> dict:
    """The pre-catalogue pool, kept so a missing CSV degrades instead of 503s."""
    model = strength_model()
    comp = PLAYER_COMP.get(competition_id, competition_id)
    by_pos: dict[str, list[dict]] = {p: [] for p in POSITIONS}
    for name, prof in model.profiles_.items():
        if prof.position not in by_pos or getattr(prof, "matches", 0) < 3:
            continue
        if competition_id and getattr(prof, "competition", None) not in (comp, None):
            continue
        by_pos[prof.position].append({
            "player": name,
            "display": _display(name),
            "team": display_team(getattr(prof, "team", "") or ""),
            "position": prof.position,
            "role": getattr(prof, "role", ""),
            "kind": "actual",
            "season": None,
            "overall": round(float(prof.overall), 1),
            "attack": round(float(prof.gk_strength if prof.position == "Goalkeeper"
                                  else prof.offensive_strength), 1),
            "defense": round(float(prof.defensive_strength), 1),
            "creation": round(float(prof.creation_strength), 1),
            "measured": True,
            "matches": int(getattr(prof, "matches", 0)),
        })
    for p in by_pos:
        by_pos[p] = sorted(by_pos[p], key=lambda x: -x["overall"])[:limit_per_position]
    return {"slots": SLOTS, "positions": POSITIONS, "players": by_pos}


def _display(name: str) -> str:
    """Short name for the UI, clone mark handled first.

    `display_name` shortens to the recognisable part, which for "Lamine Yamal ✦"
    is the last token — the mark itself. Every drafted scorer came back as "✦"
    until the mark was stripped before shortening. Squad membership is carried
    by the `isSquad` flag, so the name does not need to encode it.
    """
    from mundialytics.serving.squad_roster import strip_clone
    from mundialytics.statistical_core.squadlab.cards import split_card_mark

    # A prime and an icon carry their own mark for the same reason a clone does:
    # they are separate identities in the scorer race. Shortening eats it —
    # "Suárez 15/16" came back as "15/16" — so it is put back afterwards.
    base, mark = split_card_mark(strip_clone(name))
    try:
        from mundialytics.identity.display_names import display_name

        return display_name(base) + mark
    except Exception:
        return base + mark


def play_champions(squad_names: list[str], seed: int | None = None,
                   bench_names: list[str] | None = None) -> dict:
    """Play the whole Champions League once with the chosen eleven and bench.

    The squad takes a RANDOM club's slot in the real draw (a fresh rng per call,
    so the path changes every time). Its Elo is read off the fitted line from
    whoever actually starts each match; the squad's own matches are played
    minute by minute by the live engine, the rest on the European Elo layer.
    """
    import numpy as np

    from mundialytics.statistical_core.squadlab.champions import ChampionsRun

    field, scale, shape, cards = _champions_resources()
    xi = resolve_cards(squad_names)
    if len(xi) < 11:
        raise ValueError("The squad needs eleven players the model knows")
    if sum(c.position == "Goalkeeper" for c in xi) != 1:
        raise ValueError("The eleven needs exactly one goalkeeper")
    bench = [c for c in resolve_cards(bench_names or [])
             if c.card_id not in {x.card_id for x in xi}]
    squad_elo = scale.elo_for([c.overall for c in xi])

    if seed is None:
        seed = random.randrange(2 ** 32)
    rng = np.random.default_rng(int(seed))
    run = ChampionsRun(SQUAD_TEAM_NAME, xi, squad_elo, field, rng=rng, bench=bench,
                       scale=scale, shape=shape, cards_df=cards)
    res = run.play()
    return _shape_champions(res, run.replaced, int(seed))


# ── Duel ─────────────────────────────────────────────────────────────────────

def play_duel(home: dict, away: dict, seed: int) -> dict:
    """One match between two drafted squads, on neutral ground and to the end.

    The same engine and the same squad -> Elo line as a Champions run, so a
    squad is worth here what it is worth there. Level after 90 minutes it goes
    to extra time and penalties: somebody wins. `home` and `away` carry `name`,
    `xi` and `bench` (card ids). Deterministic in the arguments.
    """
    import numpy as np

    from mundialytics.statistical_core.squadlab.champions import (
        ROOT as CL_ROOT, ChampionsMatch, load_calibration, load_event_calibration,
        predict_euro_events, typical_gap_cached,
    )
    from mundialytics.statistical_core.squadlab.match_engine import (
        Side, load_dynamics, play_match, rate_lines,
    )
    from mundialytics.statistical_core.squadlab.match_players import from_card

    _, scale, shape, cards_df = _champions_resources()
    calib = load_calibration(CL_ROOT)
    squads = []
    for side in (home, away):
        xi, bench = resolve_cards(side["xi"]), resolve_cards(side.get("bench") or [])
        if len({c.card_id for c in xi}) != 11 or sum(c.position == "Goalkeeper" for c in xi) != 1:
            raise ValueError("Each eleven needs eleven known players and one goalkeeper")
        squads.append((xi, bench))

    elo = [scale.elo_for([c.overall for c in xi]) for xi, _ in squads]
    shapes = [shape.multipliers(xi) for xi, _ in squads]
    ev_calib = load_event_calibration(CL_ROOT)
    # Each side seen once at home and once away: on neutral ground nobody hosts.
    events = [predict_euro_events(*pair, ev_calib) if ev_calib else {} for pair in (elo, elo[::-1])]
    typical = {"yellows": 2.0, "shots": 12.0, "corners": 5.0, "fouls": 11.0}
    sides = []
    for i, (spec, (xi, bench)) in enumerate(zip((home, away), squads)):
        lam = float(np.exp(calib["c"] + calib["b"] * (elo[i] - elo[1 - i]) / 400.0))
        side = Side(spec["name"], [from_card(c) for c in xi], [from_card(c) for c in bench],
                    elo_per_ovr=scale.slope_mean)
        # Your attack's shape times what the rival's defence lets through.
        side.lam = lam * shapes[i][0] * shapes[1 - i][1]
        for market, fallback in typical.items():
            hosting, visiting = events[i].get(market), events[1 - i].get(market)
            rate = ((float(hosting["lambda_home"]) + float(visiting["lambda_away"])) / 2
                    if hosting and visiting else fallback)
            setattr(side, f"{market}_lam", rate)
        sides.append(side)

    rng = np.random.default_rng(int(seed))
    log = play_match(*sides, rng, dyn=load_dynamics(), neutral=True, extra_time_if_level=True,
                     shootout_if_level=True, typical_gap=typical_gap_cached(cards_df))
    rate_lines(log, rng)
    m = ChampionsMatch(stage="final", matchday=1, home=home["name"], away=away["name"],
                       home_goals=log.home_goals, away_goals=log.away_goals, log=log)
    m.shots, m.sot, m.corners = log.stats["shots"], log.stats["sot"], log.stats["corners"]
    m.yellows, m.xg = log.stats["yellows"], log.stats["xg"]
    m.fouls = log.stats.get("fouls", (0, 0))
    m.possession = log.stats.get("possession", (50.0, 50.0))
    fixture = _champ_fixture(m)
    # A person's alias, not a club: no tidying up.
    fixture["home"], fixture["away"] = home["name"], away["name"]
    ratings = {}
    for tag in ("home", "away"):
        m.ratings = log.lines[tag]
        ratings[tag] = _champ_ratings(m)
    goals = log.shootout or (log.home_goals, log.away_goals)
    return {"fixture": fixture, "ratings": ratings,
            "winner": "home" if goals[0] > goals[1] else "away"}


# ── Monte Carlo ──────────────────────────────────────────────────────────────

STAGE_ORDER = [
    "Eliminado en la fase liga",
    "Eliminado",
    "Eliminado en playoff",
    "Eliminado en octavos",
    "Eliminado en cuartos",
    "Eliminado en semifinales",
    "Finalista",
    "Campeón",
]

_REACHED = {
    "Campeón": {"Campeón"},
    "Final": {"Campeón", "Finalista"},
    "Semifinales": {"Campeón", "Finalista", "Eliminado en semifinales"},
    "Cuartos": {"Campeón", "Finalista", "Eliminado en semifinales", "Eliminado en cuartos"},
    "Octavos": {"Campeón", "Finalista", "Eliminado en semifinales", "Eliminado en cuartos",
                "Eliminado en octavos"},
    "Playoff": {"Campeón", "Finalista", "Eliminado en semifinales", "Eliminado en cuartos",
                "Eliminado en octavos", "Eliminado en playoff", "Eliminado"},
}


def _analyze_squad(xi_cards, bench_cards, scale, shape=None) -> dict:
    """Player-level Elo impact and optimal XI from the 18-player pool.

    Uses an effective Elo that includes shape multipliers (attack/defense/gk)
    so that a defender's raw_defense and a forward's raw_attack affect their
    measured impact, not just their overall.
    """
    import numpy as np
    from mundialytics.statistical_core.squadlab.cards import FORMATION_SLOTS

    ELO_B = 0.7393927801465834

    def _effective_elo(cards):
        ovrs = [float(c.overall) for c in cards]
        base = float(scale.intercept + scale.slope_mean * float(np.mean(ovrs)))
        if shape is None or len(cards) < 11:
            return base
        m_att, m_def = shape.multipliers(cards)
        shape_bonus = 400.0 / ELO_B * (np.log(m_att) - np.log(m_def))
        return base + shape_bonus

    current_elo = _effective_elo(xi_cards)
    capped_elo = scale.elo_for([c.overall for c in xi_cards])
    xi_ids = {c.card_id for c in xi_cards}
    all_cards = list(xi_cards) + list(bench_cards)

    # ── Per-player marginal impact (shape-aware) ─────────────────────────
    impacts = []
    for i, player in enumerate(xi_cards):
        remaining = [c for j, c in enumerate(xi_cards) if j != i]
        best_repl, best_elo = None, -1e9
        for bp in bench_cards:
            candidate = remaining + [bp]
            if sum(1 for c in candidate if c.position == "Goalkeeper") != 1:
                continue
            elo = _effective_elo(candidate)
            if elo > best_elo:
                best_elo = elo
                best_repl = bp
        impacts.append({
            "player": _display(player.player),
            "cardId": player.card_id,
            "overall": int(player.overall),
            "position": player.position,
            "eloImpact": round(current_elo - best_elo, 1),
            "bestReplacement": _display(best_repl.player) if best_repl else None,
            "replacementOvr": int(best_repl.overall) if best_repl else None,
        })

    # ── Optimal XI: best formation from pool, position-balanced ──────────
    best_formation_xi = None
    best_formation_elo = -1e9
    best_formation_name = None
    for formation, slots in FORMATION_SLOTS.items():
        xi_candidate = []
        used: set[str] = set()
        for pos, n in slots.items():
            available = sorted(
                [c for c in all_cards if c.position == pos and c.card_id not in used],
                key=lambda c: -c.overall,
            )[:n]
            xi_candidate.extend(available)
            used.update(c.card_id for c in available)
        if len(xi_candidate) < 11:
            rest = sorted(
                [c for c in all_cards if c.card_id not in used and c.position != "Goalkeeper"],
                key=lambda c: -c.overall,
            )
            for c in rest:
                if len(xi_candidate) >= 11:
                    break
                xi_candidate.append(c)
                used.add(c.card_id)
        if len(xi_candidate) < 11:
            continue
        elo = _effective_elo(xi_candidate)
        if elo > best_formation_elo:
            best_formation_elo = elo
            best_formation_xi = xi_candidate
            best_formation_name = formation

    optimal_xi = best_formation_xi or list(xi_cards)
    optimal_elo = best_formation_elo if best_formation_xi else current_elo
    optimal_ids = {c.card_id for c in optimal_xi}

    pos_order = {"Goalkeeper": 0, "Defender": 1, "Midfielder": 2, "Forward": 3}

    # ── Recommended swaps ─────────────────────────────────────────────────
    players_in = sorted([c for c in optimal_xi if c.card_id not in xi_ids],
                        key=lambda c: -c.overall)
    players_out = sorted([c for c in xi_cards if c.card_id not in optimal_ids],
                         key=lambda c: c.overall)
    swaps = []
    for pin, pout in zip(players_in, players_out):
        swapped = [c for c in xi_cards if c.card_id != pout.card_id] + [pin]
        swap_elo = _effective_elo(swapped)
        swaps.append({
            "playerIn": _display(pin.player), "playerInOvr": int(pin.overall),
            "playerInPos": pin.position,
            "playerOut": _display(pout.player), "playerOutOvr": int(pout.overall),
            "playerOutPos": pout.position,
            "eloDelta": round(swap_elo - current_elo, 1),
        })

    return {
        "currentElo": round(capped_elo, 0),
        "optimalElo": round(min(optimal_elo, 2250.0), 0),
        "eloDelta": round(optimal_elo - current_elo, 1),
        "isOptimal": len(swaps) == 0,
        "bestFormation": best_formation_name,
        "playerImpacts": sorted(impacts, key=lambda x: -x["eloImpact"]),
        "optimalXI": [
            {"player": _display(c.player), "overall": int(c.overall),
             "position": c.position, "isNew": c.card_id not in xi_ids}
            for c in sorted(optimal_xi, key=lambda c: (pos_order.get(c.position, 9), -c.overall))
        ],
        "recommendedSwaps": swaps,
    }


# Below this many tournaments the probabilities are noise, so the budget waits.
MC_MIN_RUNS = 20


def _out_of_time(played: int, started: float, budget_s: float | None) -> bool:
    """Whether a Monte Carlo should stop here and report what it has.

    A tournament costs ~0.12 s on a fast desktop, so the 200 the site asks for
    are ~24 s there and more on a small server, and nobody waits for that. The
    runs are independent: stopping on the clock leaves fewer of them, not a
    different answer.
    """
    return (budget_s is not None and played >= MC_MIN_RUNS
            and time.monotonic() - started >= budget_s)


def monte_carlo_champions(
    squad_names: list[str],
    bench_names: list[str] | None = None,
    n: int = 200,
    narrative_seed: int | None = None,
    budget_s: float | None = None,
) -> dict:
    """Run the Champions League N times and return aggregate probabilities,
    per-player performance, and squad-composition analysis.
    """
    import numpy as np
    from collections import Counter, defaultdict

    from mundialytics.statistical_core.squadlab.champions import ChampionsRun

    field, scale, shape, cards = _champions_resources()
    xi = resolve_cards(squad_names)
    if len(xi) < 11:
        raise ValueError("The squad needs eleven players the model knows")
    if sum(c.position == "Goalkeeper" for c in xi) != 1:
        raise ValueError("The eleven needs exactly one goalkeeper")
    bench = [c for c in resolve_cards(bench_names or [])
             if c.card_id not in {x.card_id for x in xi}]
    squad_elo = scale.elo_for([c.overall for c in xi])

    if narrative_seed is None:
        narrative_seed = random.randrange(2 ** 32)

    stage_counts: Counter[str] = Counter()
    position_counts: Counter[int] = Counter()
    points_total = 0
    goals_for_total = 0
    goals_against_total = 0
    champion_counts: Counter[str] = Counter()
    narrative_result = None

    player_goals: Counter[str] = Counter()
    player_assists: Counter[str] = Counter()
    player_apps: Counter[str] = Counter()
    player_minutes: defaultdict[str, int] = defaultdict(int)
    player_rating_sum: defaultdict[str, float] = defaultdict(float)
    player_rating_apps: Counter[str] = Counter()

    sides_cache: dict[str, tuple] = {}
    started = time.monotonic()
    for i in range(n):
        if _out_of_time(i, started, budget_s):
            n = i           # every figure below divides by what was played
            break
        seed_i = narrative_seed if i == 0 else random.randrange(2 ** 32)
        rng = np.random.default_rng(int(seed_i))
        run = ChampionsRun(SQUAD_TEAM_NAME, xi, squad_elo, field, rng=rng,
                           bench=bench, scale=scale, shape=shape, cards_df=cards,
                           sides_cache=sides_cache)
        res = run.play()

        stage_counts[res.squad_stage] += 1
        position_counts[res.squad_position] += 1
        champion_counts[res.champion] += 1

        squad_row = res.table[res.table["team"] == SQUAD_TEAM_NAME]
        if len(squad_row):
            points_total += int(squad_row["pts"].iloc[0])
            goals_for_total += int(squad_row["gf"].iloc[0])
            goals_against_total += int(squad_row["ga"].iloc[0])

        for name, t in (res.squad_totals or {}).items():
            g = int(t.get("goals", 0))
            a = int(t.get("assists", 0))
            ap = int(t.get("apps", 0))
            player_goals[name] += g
            player_assists[name] += a
            player_apps[name] += ap
            player_minutes[name] += int(t.get("minutes", 0))
            rs = float(t.get("rating_sum", 0.0))
            if ap > 0:
                player_rating_sum[name] += rs
                player_rating_apps[name] += ap

        if i == 0:
            narrative_result = _shape_champions(res, run.replaced, int(narrative_seed))

    # Build probability distributions.
    stage_dist = []
    for stage in STAGE_ORDER:
        count = stage_counts.get(stage, 0)
        stage_dist.append({"stage": stage, "count": count, "probability": round(count / n, 4)})

    reach_dist = []
    for label, stages in _REACHED.items():
        count = sum(stage_counts.get(s, 0) for s in stages)
        reach_dist.append({"round": label, "probability": round(count / n, 4)})

    position_dist = []
    for pos in range(1, 37):
        count = position_counts.get(pos, 0)
        position_dist.append({"position": pos, "count": count, "probability": round(count / n, 4)})

    top_champions = champion_counts.most_common(10)

    all_players = set(player_goals) | set(player_assists) | set(player_apps)
    player_perf = []
    for name in all_players:
        apps = player_apps[name]
        ra = player_rating_apps[name]
        player_perf.append({
            "player": _display(name),
            "avgGoals": round(player_goals[name] / n, 2),
            "avgAssists": round(player_assists[name] / n, 2),
            "avgApps": round(apps / n, 1),
            "avgMinutes": round(player_minutes[name] / n, 0),
            "avgRating": round(player_rating_sum[name] / ra, 2) if ra else None,
            "totalGoals": player_goals[name],
        })
    player_perf.sort(key=lambda p: (-p["avgGoals"], -p["avgAssists"]))

    analysis = _analyze_squad(xi, bench, scale, shape)

    return {
        "n": n,
        "squadElo": round(float(squad_elo), 0),
        "narrativeSeed": int(narrative_seed),
        "narrative": narrative_result,
        "stages": stage_dist,
        "reachProbabilities": reach_dist,
        "leaguePhasePositions": position_dist,
        "averagePoints": round(points_total / n, 1),
        "averageGoalsFor": round(goals_for_total / n, 1),
        "averageGoalsAgainst": round(goals_against_total / n, 1),
        "topChampions": [
            {"team": _label(team), "count": count, "probability": round(count / n, 4),
             "isSquad": team == SQUAD_TEAM_NAME}
            for team, count in top_champions
        ],
        "playerPerformance": player_perf,
        "squadAnalysis": analysis,
    }


def monte_carlo_league(
    squad_names: list[str],
    competition_slug: str,
    bench_names: list[str] | None = None,
    replaced: str | None = None,
    n: int = 200,
    narrative_seed: int | None = None,
    budget_s: float | None = None,
) -> dict:
    """Run a domestic league N times and return aggregate probabilities."""
    import numpy as np
    from collections import Counter, defaultdict

    from mundialytics.statistical_core.squadlab.cards import load_cards
    from mundialytics.statistical_core.squadlab.lambda_source import (
        SeasonLambdaSource,
    )
    from mundialytics.statistical_core.squadlab.squad_lambda_model import SquadLambdaModel

    engine, comp, teams = _league_field(competition_slug)
    ad = engine.ad_model_

    if replaced is None:
        replaced = min(teams, key=lambda t: _club_strength(ad, t))

    if replaced not in teams:
        raise ValueError(f"{replaced} not found in {comp}")

    xi = resolve_cards(squad_names)
    if len(xi) < 11:
        raise ValueError("The squad needs eleven players the model knows")
    if sum(c.position == "Goalkeeper" for c in xi) != 1:
        raise ValueError("The eleven needs exactly one goalkeeper")
    bench_cards = [c for c in resolve_cards(bench_names or [])
                   if c.card_id not in {x.card_id for x in xi}]

    squad_profiles = resolve_squad(strength_model().profiles_, squad_names)
    real_source = _real_source(engine)
    squad_bridge = SquadLambdaModel(strength_model())

    cards_df = load_cards()
    if narrative_seed is None:
        narrative_seed = random.randrange(2 ** 32)

    position_counts: Counter[int] = Counter()
    points_total = 0
    champion_count = 0
    top4_count = 0
    relegation_count = 0
    champion_names: Counter[str] = Counter()
    narrative_result = None

    player_goals: Counter[str] = Counter()
    player_assists: Counter[str] = Counter()
    player_apps: Counter[str] = Counter()
    player_minutes: defaultdict[str, int] = defaultdict(int)
    player_rating_sum: defaultdict[str, float] = defaultdict(float)
    player_rating_apps: Counter[str] = Counter()

    from mundialytics.statistical_core.squadlab.league import LeagueRun
    from mundialytics.statistical_core.schemas import canonical_name

    squad_canon = canonical_name(SQUAD_TEAM_NAME)

    lambda_source = SeasonLambdaSource(
        squad_team_name=SQUAD_TEAM_NAME,
        squad=squad_profiles,
        squad_bridge=squad_bridge,
        real_source=real_source,
        ad_model=ad,
    )
    sides_cache: dict[str, tuple] = {}
    started = time.monotonic()
    for i in range(n):
        if _out_of_time(i, started, budget_s):
            n = i           # every figure below divides by what was played
            break
        seed_i = narrative_seed if i == 0 else random.randrange(2 ** 32)
        rng = np.random.default_rng(int(seed_i))

        run = LeagueRun(
            squad_name=SQUAD_TEAM_NAME, squad=xi, bench=bench_cards,
            competition=comp, teams=teams, replaced=replaced,
            lambda_source=lambda_source,
            cards_df=cards_df if not cards_df.empty else None, rng=rng,
            sides_cache=sides_cache,
        )
        res = run.play()

        position_counts[res.squad_position] += 1
        champion_row = res.table[res.table["rank"] == 1]
        champ_name = str(champion_row["team"].iloc[0]) if len(champion_row) else ""
        champion_names[champ_name] += 1

        squad_row = res.table[res.table["team"] == squad_canon]
        if len(squad_row):
            points_total += int(squad_row["points"].iloc[0])

        if res.squad_position == 1:
            champion_count += 1
        if res.squad_position <= 4:
            top4_count += 1
        if res.squad_position > len(teams) - 3:
            relegation_count += 1

        for name, t in (res.squad_totals or {}).items():
            g = int(t.get("goals", 0))
            a = int(t.get("assists", 0))
            ap = int(t.get("apps", 0))
            player_goals[name] += g
            player_assists[name] += a
            player_apps[name] += ap
            player_minutes[name] += int(t.get("minutes", 0))
            rs = float(t.get("rating_sum", 0.0))
            if ap > 0:
                player_rating_sum[name] += rs
                player_rating_apps[name] += ap

        if i == 0:
            narrative_result = _shape_league(res, int(narrative_seed))

    n_teams = len(teams)
    position_dist = []
    for pos in range(1, n_teams + 1):
        count = position_counts.get(pos, 0)
        position_dist.append({"position": pos, "count": count, "probability": round(count / n, 4)})

    top_champions = champion_names.most_common(10)

    all_players = set(player_goals) | set(player_assists) | set(player_apps)
    player_perf = []
    for name in all_players:
        apps = player_apps[name]
        ra = player_rating_apps[name]
        player_perf.append({
            "player": _display(name),
            "avgGoals": round(player_goals[name] / n, 2),
            "avgAssists": round(player_assists[name] / n, 2),
            "avgApps": round(apps / n, 1),
            "avgMinutes": round(player_minutes[name] / n, 0),
            "avgRating": round(player_rating_sum[name] / ra, 2) if ra else None,
            "totalGoals": player_goals[name],
        })
    player_perf.sort(key=lambda p: (-p["avgGoals"], -p["avgAssists"]))

    return {
        "mode": "league",
        "n": n,
        "competition": comp,
        "narrativeSeed": int(narrative_seed),
        "narrative": narrative_result,
        "positions": position_dist,
        "averagePoints": round(points_total / n, 1),
        "pChampion": round(champion_count / n, 4),
        "pTop4": round(top4_count / n, 4),
        "pRelegation": round(relegation_count / n, 4),
        "topChampions": [
            {"team": _label(team), "count": count, "probability": round(count / n, 4),
             "isSquad": team == SQUAD_TEAM_NAME or canonical_name(team) == squad_canon}
            for team, count in top_champions
        ],
        "playerPerformance": player_perf,
    }


def resolve_cards(names: list[str]):
    """Card ids -> Card objects, in the order given (unknown ids dropped)."""
    from mundialytics.statistical_core.squadlab.cards import cards_from_frame, load_cards

    df = load_cards()
    if df.empty:
        return []
    wanted = [str(n) for n in names]
    sub_df = df[df["card_id"].astype(str).isin(wanted)]
    by_id = {c.card_id: c for c in cards_from_frame(sub_df)}
    return [by_id[n] for n in wanted if n in by_id]


def resolve_squad(model, names: list[str]):
    """Card ids (or, for an old client, player names) -> playable profiles.

    A profile built from a card carries the MEASURED axes, not the ones printed
    on its face: the scorer weights and the squad-to-lambda bridge were fitted
    against the measured scale, and handing them card-face numbers would flatten
    the gap between a striker and a full-back. See squadlab/cards.py.
    """
    from mundialytics.statistical_core.squadlab.cards import cards_from_frame, load_cards

    df = load_cards()
    by_id = {}
    if not df.empty:
        by_id = {c.card_id: c for c in cards_from_frame(df)}
    out = []
    for n in names:
        card = by_id.get(str(n))
        if card is not None:
            out.append(card.to_profile())
            continue
        prof = model.get(n)             # a name, from a client older than the catalogue
        if prof is not None:
            out.append(prof)
    return out


def _shape_champions(res, replaced: str, seed: int) -> dict:
    """The Champions run in the shape the client reveals round by round.

    Only the squad's own matches carry the narrative detail (events, stats,
    ratings): they are the only ones the client plays out, and the other 35
    clubs' 144 games resolve as scorelines inside the league-phase table.
    """
    table = res.table
    league_phase = [
        {
            "rank": int(r["pos"]),
            "team": _label(str(r["team"])),
            "played": int(r["played"]),
            "points": int(r["pts"]),
            "goalsFor": int(r["gf"]),
            "goalsAgainst": int(r["ga"]),
            "goalDiff": int(r["gd"]),
            "isSquad": str(r["team"]) == SQUAD_TEAM_NAME,
        }
        for r in table.to_dict("records")
    ]

    own = [m for m in res.matches if SQUAD_TEAM_NAME in (m.home, m.away)]
    matches = [_champ_fixture(m) for m in own]

    scorers = []
    sc = res.scorers
    if sc is not None and len(sc):
        for r in sc.head(15).itertuples():
            team = str(getattr(r, "equipo", "") or "")
            scorers.append({
                "player": _display(str(r.jugador)),
                "team": _label(team),
                "goals": int(r.goles),
                "assists": int(r.asistencias),
                "isSquad": team == SQUAD_TEAM_NAME,
            })

    return {
        "teamName": SQUAD_TEAM_NAME,
        "replaced": _label(replaced) if replaced else None,
        "squadElo": round(float(res.squad_elo), 0),
        "seed": int(seed),
        "champion": _label(res.champion),
        "runnerUp": _label(res.runner_up),
        "stage": res.squad_stage,
        "leaguePhaseRank": int(res.squad_position),
        "leaguePhase": league_phase,
        "matches": matches,
        "bracket": _champ_bracket(res.rounds),
        "scorers": scorers,
        "squadTotals": _squad_totals(res.squad_totals),
    }


def _squad_totals(totals: dict) -> list[dict]:
    """Your players over the whole competition, most used first."""
    rows = []
    for name, t in (totals or {}).items():
        apps = int(t.get("apps", 0))
        rows.append({
            "player": _display(str(name)), "apps": apps, "minutes": int(t.get("minutes", 0)),
            "goals": int(t.get("goals", 0)), "assists": int(t.get("assists", 0)),
            "yellows": int(t.get("yellows", 0)), "reds": int(t.get("reds", 0)),
            "injuries": int(t.get("injuries", 0)),
            "rating": round(float(t.get("rating_sum", 0.0)) / apps, 2) if apps else None,
        })
    return sorted(rows, key=lambda r: (-r["minutes"], -r["goals"]))


def _label(team: str) -> str:
    return team if team == SQUAD_TEAM_NAME else display_team(team)


def _stage_label(stage: str, matchday: int) -> str:
    if stage == "liga":
        return f"Fase liga · J{matchday}"
    if stage == "final":
        return "Final"
    return f"{ROUND_LABELS.get(stage, stage)} · {'Ida' if matchday == 1 else 'Vuelta'}"


def _champ_fixture(m) -> dict:
    """One of the squad's own matches, in the client's fixture shape."""
    log = getattr(m, "log", None)
    shoot = None
    if log is not None and log.shootout:
        shoot = {"home": int(log.shootout[0]), "away": int(log.shootout[1]),
                 "kicks": [{"side": k["side"], "player": _display(k["player"]),
                            "scored": bool(k["scored"])} for k in log.shootout_kicks]}
    return {
        "stage": m.stage,
        "stageLabel": _stage_label(m.stage, m.matchday),
        "home": _label(m.home),
        "away": _label(m.away),
        "homeGoals": int(m.home_goals),
        "awayGoals": int(m.away_goals),
        "isSquad": True,
        "events": _champ_timeline(m),
        "stats": _champ_stats(m),
        "ratings": _champ_ratings(m),
        "extraTime": bool(log.extra_time) if log is not None else False,
        "shootout": shoot,
        "lineup": [_display(p) for p in (getattr(m, "lineup", None) or [])],
        "absences": [{"player": _display(a.player), "reason": a.reason, "detail": a.detail}
                     for a in (getattr(m, "absences", None) or [])],
        "date": m.date.strftime("%Y-%m-%d") if getattr(m, "date", None) is not None else None,
    }


# live-engine event kind -> the client's event type (+ a detail it can print)
_EVENT_TYPE: dict[str, tuple[str, str | None] | None] = {
    "goal": ("goal", None), "pen_goal": ("goal", "pen"), "own_goal": ("goal", "og"),
    "pen_saved": ("penMiss", "saved"), "pen_missed": ("penMiss", "missed"),
    "yellow": ("card", None), "second_yellow": ("red", "2y"), "red": ("red", None),
    "sub": ("sub", None), "injury": ("injury", None),
    "shot_saved": None, "shot_blocked": None,
}


def _minute_number(label: str) -> int:
    """'45+2' -> 45, '90+4' -> 90, '105' -> 105: where the live clock stops."""
    return int(str(label).split("+")[0])


def _champ_timeline(m) -> list[dict]:
    """Every event of the match, in order, both sides named.

    The live engine played it minute by minute, so the minute IS the minute:
    nothing here is drawn after the fact any more.
    """
    log = getattr(m, "log", None)
    if log is None:
        return []
    out = []
    for e in log.events:
        entry = _EVENT_TYPE.get(e.kind, (e.kind, None))
        if entry is None:
            continue
        typ, detail = entry
        out.append({
            "type": typ,
            "detail": detail,
            "side": e.side,
            "player": _display(str(e.player)),
            # a saved penalty names the keeper who saved it in `assist`
            "assist": _display(str(e.assist)) if e.assist else None,
            "playerIn": _display(str(e.player_in)) if e.player_in else None,
            "minute": _minute_number(e.minute),
            "minuteLabel": e.minute,
        })
    return out


_CHAMP_STAT_KEYS = [
    ("xg", "xg"), ("shots", "shots"), ("sot", "sot"),
    ("corners", "corners"), ("fouls", "fouls"), ("cards", "yellows"),
    ("possession", "possession"),
]


def _champ_stats(m) -> list[dict]:
    out = []
    for key, attr in _CHAMP_STAT_KEYS:
        pair = getattr(m, attr, (0, 0)) or (0, 0)
        out.append({"key": key, "home": round(float(pair[0]), 2),
                    "away": round(float(pair[1]), 2)})
    return out


def _champ_ratings(m) -> list[dict]:
    """Your players' marks for this match — everyone who played — best first."""
    rows = [
        {
            "player": _display(str(line.name)),
            "rating": round(float(line.rating), 1),
            "goals": int(line.goals),
            "assists": int(line.assists),
            "cards": int(line.yellows),
            "red": bool(line.red),
            "minutes": int(line.minutes),
            "started": bool(line.started),
            "injured": bool(line.injured),
        }
        for line in (m.ratings or {}).values()
    ]
    return sorted(rows, key=lambda r: -r["rating"])


def _champ_bracket(rounds: dict) -> dict:
    """Every knockout tie, by round, with the squad's own ties flagged."""
    out: dict[str, list[dict]] = {}
    for key in ("playoff", "r16", "qf", "sf", "final"):
        out[key] = [
            {
                "round": key,
                "roundLabel": ROUND_LABELS[key],
                "teamA": _label(t["team_a"]),
                "teamB": _label(t["team_b"]),
                "leg1": t.get("leg1", ""),
                "leg2": t.get("leg2", ""),
                "agg": t.get("agg", ""),
                "winner": _label(t["winner"]),
                "note": t.get("note", ""),
                "isSquad": SQUAD_TEAM_NAME in (t["team_a"], t["team_b"]),
            }
            for t in rounds.get(key, [])
        ]
    return out


# ── liga doméstica ────────────────────────────────────────────────────────────

LEAGUE_COMP_SLUG = {
    "laliga": "LaLiga",
    "premier-league": "Premier League",
    "serie-a": "Serie A",
    "bundesliga": "Bundesliga",
    "ligue-1": "Ligue 1",
}

LEAGUE_COMP_NAME = {
    "LaLiga": "LaLiga",
    "Premier League": "Premier League",
    "Serie A": "Serie A",
    "Bundesliga": "Bundesliga",
    "Ligue 1": "Ligue 1",
}


def _league_field(competition_slug: str):
    """(engine, competition, its clubs this season, as the engine names them).

    The clubs come from the results the engine was fitted on: the fitted model
    knows every club since 2000 and does not say which league each is in. In
    the first week, before every club has played, last season's field stands in.
    """
    from api.engine import served_club
    from mundialytics.statistical_core.schemas import canonical_name

    comp = LEAGUE_COMP_SLUG.get(competition_slug)
    if comp is None:
        raise ValueError(f"Unknown competition: {competition_slug}")

    engine, _, df = served_club()
    known = engine.ad_model_.team_index_
    played = df[df["competition"] == comp]
    for season in sorted(played["season"].dropna().unique(), reverse=True):
        rows = played[played["season"] == season]
        teams = sorted({canonical_name(t) for t in
                        set(rows["home_team"]) | set(rows["away_team"])} & set(known))
        if len(teams) >= 18:
            return engine, comp, teams
    raise ValueError(f"Not enough teams for {comp}")


def _club_strength(ad, team: str) -> float:
    """Attack plus defence: a HIGH defence is a good one in this model, because
    it is subtracted from what the opponent scores. (attack - defence is the
    model's "balance", how offensive a side is.)"""
    i = ad.team_index_[team]
    return float(ad.attack_[i]) + float(ad.defense_[i])


@lru_cache(maxsize=1)
def _real_source(engine):
    """Goal lambdas between real clubs, kept for as long as the engine is.

    They are the same in every season played, and most of what one costs.
    """
    from mundialytics.statistical_core.squadlab.lambda_source import RealTeamLambdaSource

    return RealTeamLambdaSource(engine)


def warm() -> None:
    """Pay what the first tournament or league of the process would pay."""
    from mundialytics.statistical_core.squadlab.champions import typical_gap_cached

    strength_model()
    typical_gap_cached(_champions_resources()[3])
    for slug in LEAGUE_COMP_SLUG:
        engine, comp, teams = _league_field(slug)
        source = _real_source(engine)
        for home in teams:
            for away in teams:
                if home != away:
                    source.match_lambdas(home, away, competition=comp, neutral=False)


def league_teams(competition_slug: str) -> list[dict]:
    """The 20 teams in a domestic league with their AD-model strength ranking."""
    engine, _, field = _league_field(competition_slug)
    ad = engine.ad_model_

    league_teams_list = []
    for team in field:
        idx = ad.team_index_[team]
        att = float(ad.attack_[idx])
        defe = float(ad.defense_[idx])
        league_teams_list.append({
            "team": _label(team),
            "teamId": team,
            "attack": round(att, 3),
            "defense": round(defe, 3),
            "strength": round(_club_strength(ad, team), 3),
        })

    league_teams_list.sort(key=lambda x: x["strength"], reverse=True)
    for i, t in enumerate(league_teams_list, 1):
        t["rank"] = i
    return league_teams_list


def play_league(
    squad_names: list[str],
    competition_slug: str,
    replaced: str | None = None,
    seed: int | None = None,
    bench_names: list[str] | None = None,
) -> dict:
    """Play a full domestic season with the chosen eleven replacing a real club."""
    import numpy as np

    from mundialytics.statistical_core.squadlab.cards import load_cards
    from mundialytics.statistical_core.squadlab.lambda_source import (
        SeasonLambdaSource,
    )
    from mundialytics.statistical_core.squadlab.squad_lambda_model import (
        SquadLambdaModel,
    )

    engine, comp, teams = _league_field(competition_slug)
    ad = engine.ad_model_

    if replaced is None:
        replaced = min(teams, key=lambda t: _club_strength(ad, t))

    if replaced not in teams:
        raise ValueError(f"{replaced} not found in {comp}")

    xi = resolve_cards(squad_names)
    if len(xi) < 11:
        raise ValueError("The squad needs eleven players the model knows")
    if sum(c.position == "Goalkeeper" for c in xi) != 1:
        raise ValueError("The eleven needs exactly one goalkeeper")
    bench = [c for c in resolve_cards(bench_names or [])
             if c.card_id not in {x.card_id for x in xi}]

    squad_profiles = resolve_squad(strength_model().profiles_, squad_names)

    real_source = _real_source(engine)
    squad_bridge = SquadLambdaModel(strength_model())
    lambda_source = SeasonLambdaSource(
        squad_team_name=SQUAD_TEAM_NAME,
        squad=squad_profiles,
        squad_bridge=squad_bridge,
        real_source=real_source,
        ad_model=ad,
    )

    cards_df = load_cards()
    if seed is None:
        seed = random.randrange(2**32)
    rng = np.random.default_rng(int(seed))

    from mundialytics.statistical_core.squadlab.league import LeagueRun

    run = LeagueRun(
        squad_name=SQUAD_TEAM_NAME,
        squad=xi,
        bench=bench,
        competition=comp,
        teams=teams,
        replaced=replaced,
        lambda_source=lambda_source,
        cards_df=cards_df if not cards_df.empty else None,
        rng=rng,
    )
    res = run.play()
    return _shape_league(res, int(seed))


def _shape_league(res, seed: int) -> dict:
    """The league run in the shape the client reveals matchday by matchday."""
    from mundialytics.statistical_core.schemas import canonical_name

    squad_canon = canonical_name(SQUAD_TEAM_NAME)

    standings = []
    for r in res.table.to_dict("records"):
        standings.append({
            "rank": int(r["rank"]),
            "team": _label(str(r["team"])),
            "played": int(r["played"]),
            "won": int(r["won"]),
            "drawn": int(r["drawn"]),
            "lost": int(r["lost"]),
            "goalsFor": int(r["goals_for"]),
            "goalsAgainst": int(r["goals_against"]),
            "goalDiff": int(r["goal_diff"]),
            "points": int(r["points"]),
            "isSquad": str(r["team"]) == squad_canon,
        })

    matches = [_champ_fixture(m) for m in res.matches]

    all_results = [
        {
            "matchday": int(r["matchday"]),
            "home": _label(str(r["home"])),
            "away": _label(str(r["away"])),
            "homeGoals": int(r["home_goals"]),
            "awayGoals": int(r["away_goals"]),
        }
        for r in res.all_results
    ]

    scorers = []
    if res.scorers is not None and len(res.scorers):
        for r in res.scorers.head(20).itertuples():
            team = str(getattr(r, "equipo", "") or "")
            scorers.append({
                "player": _display(str(r.jugador)),
                "team": _label(team),
                "goals": int(r.goles),
                "assists": int(r.asistencias),
                "isSquad": team == SQUAD_TEAM_NAME,
            })

    champion_row = res.table[res.table["rank"] == 1]
    champion = str(champion_row["team"].iloc[0]) if len(champion_row) else ""

    return {
        "mode": "league",
        "teamName": SQUAD_TEAM_NAME,
        "replaced": _label(res.replaced),
        "competition": res.competition,
        "competitionName": res.competition_name,
        "seed": seed,
        "champion": _label(champion),
        "stage": res.stage,
        "finalPosition": res.squad_position,
        "standings": standings,
        "matches": matches,
        "allResults": all_results,
        "scorers": scorers,
        "squadTotals": _squad_totals(res.squad_totals),
    }


# ── la Champions histórica ─────────────────────────────────────────────────────
def play_historic(pool: str = "campeones", seed: int = 7) -> dict:
    """Sides from any era in the modern format, rated by their real ClubElo.

    See squadlab/historic.py for why the rating is the club's own Elo at the
    end of that season and not the player bridge the first version used.
    """
    from mundialytics.statistical_core.squadlab.historic import play

    res = play(pool, int(seed))
    odds = res.odds.set_index("team")
    champion_p = float(odds.loc[res.champion, "p_champion"]) if res.champion in odds.index else None
    return {
        "pool": pool,
        "seed": int(seed),
        "champion": res.champion,
        "runnerUp": res.runner_up,
        "championOdds": round(champion_p, 4) if champion_p is not None else None,
        "entrants": [
            {"team": r.label, "elo": round(float(r.elo)), "year": int(r.year),
             "europeanChampion": bool(r.champion)}
            for r in res.entrants.itertuples()
        ],
        "leaguePhase": [
            {"rank": int(r.pos), "team": str(r.team), "points": int(r.pts), "elo": int(r.elo)}
            for r in res.table.itertuples()
        ],
        "bracket": {
            key: [{"round": key, "roundLabel": ROUND_LABELS[key], "teamA": t["team_a"],
                   "teamB": t["team_b"], "leg1": t.get("leg1", ""), "leg2": t.get("leg2", ""),
                   "agg": t.get("agg", ""), "winner": t["winner"], "note": t.get("note", ""),
                   "isSquad": False}
                  for t in res.rounds.get(key, [])]
            for key in ("playoff", "r16", "qf", "sf", "final")
        },
        "favourites": [
            {"team": str(team), "elo": int(r["elo"]), "pChampion": round(float(r["p_champion"]), 4),
             "pFinal": round(float(r["p_final"]), 4)}
            for team, r in odds.sort_values("p_champion", ascending=False).head(10).iterrows()
        ],
    }
