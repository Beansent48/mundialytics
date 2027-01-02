"""Prime seasons are an eye test kept in a file, and a card keeps its id.

Until 2027-01-02 a prime needed a club above 1720 Elo, read TODAY: Lyon dropping
to 1717 in December 2026 removed Lacazette 16/17 and six others. And a card's id
was its row number, so a rebuild left every file keyed by it describing someone else.
"""
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from mundialytics.statistical_core.squadlab import cards as C
from mundialytics.statistical_core.squadlab import match_players as MP

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import build_squadlab_cards as B  # noqa: E402


def _rewrite(path: Path, df: pd.DataFrame, tick: int) -> None:
    df.to_csv(path, index=False)
    os.utime(path, ns=(tick, tick))


def _seasons(monkeypatch, rows: list[tuple]) -> pd.DataFrame:
    monkeypatch.setattr(B, "axes_for_card", lambda *a, **k: {"attack": 80.0, "defense": 50.0, "creation": 70.0})
    monkeypatch.setattr(B, "raw_axes", lambda *a, **k: {"attack": 80.0, "defense": 50.0, "creation": 70.0})
    seasons = pd.DataFrame(rows, columns=["player", "season", "era", "matches", "role", "version_ovr", "team"])
    roles = pd.DataFrame({"player": ["Alexandre Lacazette"], "base_ovr": [93.0]})
    # no Elo table at all: the choice cannot depend on one
    return B.build_primes({"seasons": seasons, "roles": roles, "model": SimpleNamespace(profiles_={})}, {}, {})


def test_the_list_decides_and_the_data_rates(monkeypatch):
    out = _seasons(monkeypatch, [
        ("Alexandre Lacazette", "1516", "MOD", 34, "Killer", 95.0, "Lyon"),
        ("Alexandre Lacazette", "1617", "MOD", 30, "Killer", 80.0, "Lyon"),
        ("Álex Granell", "1718", "MOD", 34, "Killer", 99.0, "Girona")])
    assert out[["player", "club", "season_label"]].values.tolist() == [["Alexandre Lacazette", "Lyon", "16/17"]]
    assert out["overall"].iloc[0] == pytest.approx(0.58 * 80 + 0.42 * 93, abs=0.06)


def test_the_list_has_one_season_per_man_and_every_card_has_its_text():
    df = pd.read_csv(B.PRIME_SEASONS, dtype=str)
    assert df.notna().all().all() and df["season"].str.fullmatch(r"\d\d/\d\d").all()
    assert not df["player"].map(C.person_key).duplicated().any()
    text = pd.read_csv(ROOT / "data/curated/card_highlights.csv", dtype=str)
    text = text[text["kind"] == "prime"]
    assert set(zip(df["player"], df["season"])) <= set(zip(text["player"], text["season"]))


def test_a_card_id_is_the_card_and_not_its_row():
    one = B.card_id("prime", "Alexandre Lacazette", "Lyon", "16/17")
    assert one == B.card_id("prime", "Alexandre Lacazette", "Lyon", "16/17") and one.startswith("pri_")
    assert B.card_id("actual", "A", "B", float("nan")) == B.card_id("actual", "A", "B", "")
    assert len({one, B.card_id("prime", "Alexandre Lacazette", "Arsenal", "17/18"),
                B.card_id("icono", "Alexandre Lacazette", "Lyon", "16/17")}) == 3


def test_cards_and_rates_are_read_again_when_a_refresh_rewrites_them(tmp_path, monkeypatch):
    cards, rates = tmp_path / "cards.csv", tmp_path / "rates.csv"
    monkeypatch.setattr(C, "DEFAULT_CARDS_PATH", cards)
    monkeypatch.setattr(MP, "CARD_RATES", rates)
    for m in (C, MP):
        monkeypatch.setattr(m, "SPECIAL_CARDS_PATH", tmp_path / "none.csv")
    face = {"kind": "actual", "overall": 80.0, "attack": 1.0, "defense": 1.0, "creation": 1.0, "gk": 1.0}
    for tick, name, goals in ((1_000_000_000, "Old", 0.1), (2_000_000_000, "New", 0.9)):
        _rewrite(cards, pd.DataFrame([{"card_id": "act_1", "player": name, **face}]), tick)
        _rewrite(rates, pd.DataFrame([{"card_id": "act_1", "g": goals}]), tick)
        assert C.load_cards()["player"].tolist() == [name]
        assert C.card_player_names() == {"act_1": name}
        assert MP._rates()["act_1"]["g"] == goals


def test_player_details_follow_the_man_and_not_the_card_number(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    import mundialytics.identity.current_squads as cs
    from api import squadlab as sl

    f = tmp_path / "details.csv"
    pd.DataFrame([{"card_id": "act_00000", "espn_athlete_id": 7, "height_cm": 191, "nationality": "Greece"},
                  {"card_id": "act_00001", "espn_athlete_id": 9, "height_cm": 170, "nationality": "Chile"}]).to_csv(f, index=False)
    monkeypatch.setattr(sl, "CARD_ENRICHMENT", f)
    monkeypatch.setattr(cs, "load_current_squads", lambda *a: pd.DataFrame(
        {"player": ["Ana Uno", "Leo Dos", "Leo Dos"], "team": ["x", "y", "z"], "espn_athlete_id": [9, 7, 8]}))
    sl._enrichment_index.cache_clear()
    sl._athlete_ids.cache_clear()

    def details(player, club):
        return sl._enrich_for(SimpleNamespace(card_id="act_00000", kind="actual", player=player, club=club, season_label=""))
    try:
        assert details("Ana Uno", "x")["nationality"] == "Chile"      # row 0 on the card, row 1 in the file
        assert details("Ana Uno", "moved")["nationality"] == "Chile"  # one man has that name
        assert details("Leo Dos", "y")["nationality"] == "Greece"
        assert details("Leo Dos", "elsewhere") == {}                  # two men do: say nothing
    finally:
        sl._enrichment_index.cache_clear()
        sl._athlete_ids.cache_clear()
