"""Settling player markets across spellings: the log against ESPN.

The log names players the way Understat does and ESPN spells some of them
differently. Measured on 2026-12-05, 19 player-matches settled only because
FBref happened to spell the name like the log: "Yeray" for "Yeray Álvarez",
"Javi" for "Javier Guerra", "Jeff" for "Julian Chabot". These rules settle them
from ESPN, inside one team's players in one match, and only when exactly one
player fits.

Run:  .venv/Scripts/python.exe -m pytest tests/test_player_name_variants.py -q
"""
from __future__ import annotations

import sys
from collections import namedtuple
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]

import mundialytics.serving.track_record as tr  # noqa: E402

Row = namedtuple("Row", "fecha equipo player goals")
DAY = "2026-09-12"


def _finder(team, *players, history=(), aliases=None, monkeypatch=None):
    plk = {(DAY, team, p): Row(DAY, team, p, i) for i, p in enumerate(players)}
    for p in history:                       # the same club on another day
        plk[("2025-01-01", team, p)] = Row("2025-01-01", team, p, -1)
    if monkeypatch is not None:
        monkeypatch.setattr(tr, "_player_aliases", lambda: aliases or {})
    return tr._player_finder(plk)


def _hit(find, team, name):
    row = find(DAY, team, name)
    return None if row is None else row.player


def test_a_unique_mononym_settles_the_full_name(monkeypatch):
    find = _finder("ath bilbao", "Yeray", "Jesús Areso", monkeypatch=monkeypatch)
    assert _hit(find, "ath bilbao", "Yeray Álvarez") == "Yeray"


def test_the_full_name_settles_a_unique_mononym(monkeypatch):
    find = _finder("liverpool", "Alisson Becker", "Virgil van Dijk", monkeypatch=monkeypatch)
    assert _hit(find, "liverpool", "Alisson") == "Alisson Becker"


def test_a_first_name_the_club_shares_settles_nobody(monkeypatch):
    """On a day only Magalhães played, "Gabriel" would otherwise be him, though
    at Arsenal it is also Martinelli and Jesus."""
    find = _finder("arsenal", "Gabriel Magalhães", "Bukayo Saka",
                   history=("Gabriel Martinelli", "Gabriel Jesus"), monkeypatch=monkeypatch)
    assert _hit(find, "arsenal", "Gabriel") is None


def test_a_shortened_first_name_with_the_same_surname_settles(monkeypatch):
    find = _finder("valencia", "Javi Guerra", "Pepelu", monkeypatch=monkeypatch)
    assert _hit(find, "valencia", "Javier Guerra") == "Javi Guerra"


def test_a_dropped_given_name_with_the_same_surname_settles(monkeypatch):
    find = _finder("bournemouth", "Junior Kroupi", "Evanilson", monkeypatch=monkeypatch)
    assert _hit(find, "bournemouth", "Eli Junior Kroupi") == "Junior Kroupi"


def test_a_different_first_name_with_the_same_surname_settles_nobody(monkeypatch):
    """Iñaki Williams' market must not settle on Nico's match."""
    find = _finder("ath bilbao", "Nico Williams", "Oihan Sancet", monkeypatch=monkeypatch)
    assert _hit(find, "ath bilbao", "Iñaki Williams") is None


def test_two_teammates_who_fit_settle_nobody(monkeypatch):
    find = _finder("valencia", "Javi Guerra", "Javier Guerra", "Pepelu",
                   monkeypatch=monkeypatch)
    assert _hit(find, "valencia", "Jav Guerra") is None


def test_a_curated_nickname_settles_both_ways(monkeypatch):
    aliases = {("stuttgart", "julian chabot"): ["Jeff Chabot"],
               ("stuttgart", "jeff chabot"): ["Julian Chabot"]}
    find = _finder("stuttgart", "Jeff Chabot", "Deniz Undav",
                   aliases=aliases, monkeypatch=monkeypatch)
    assert _hit(find, "stuttgart", "Julian Chabot") == "Jeff Chabot"


def test_a_nickname_is_not_applied_at_another_club(monkeypatch):
    aliases = {("stuttgart", "julian chabot"): ["Jeff Chabot"]}
    find = _finder("koln", "Jeff Chabot", aliases=aliases, monkeypatch=monkeypatch)
    assert _hit(find, "koln", "Julian Chabot") is None


def test_the_alias_file_reads_both_directions():
    table = tr._player_aliases()
    assert table[("sevilla", "kike salas")] == ["Enrique Salas"]
    assert table[("sevilla", "enrique salas")] == ["Kike Salas"]
