"""Special cards: awards and historic performances, on top of the catalogue."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from mundialytics.statistical_core.squadlab import cards as C


@pytest.fixture(scope="module")
def special() -> pd.DataFrame:
    return pd.read_csv(C.SPECIAL_CARDS_PATH, dtype={"season_label": str})


def test_awards_rate_what_they_should(special):
    by_tag = special.groupby("tag")["overall"]
    assert by_tag.min()["BD"] == by_tag.max()["BD"] == 100
    for tag in ("GS", "EA", "YT"):  # the best in Europe
        assert by_tag.min()[tag] == by_tag.max()[tag] == 99
    for tag in ("TS", "TA", "GG"):  # the best in a league
        assert by_tag.min()[tag] == by_tag.max()[tag] == 95
    assert by_tag.min()["MN"] == by_tag.max()["MN"] == 97


def test_the_file_is_complete(special):
    assert special["card_id"].is_unique
    needed = [c for c in C.Card.__dataclass_fields__ if c not in ("league", "value", "detail", "stats")]
    assert not special[needed].isna().any().any()
    assert set(special["position"]) == set(C.FORMATION_SLOTS["4-3-3"])


def test_known_seasons_are_right(special):
    cards = special.set_index("card_id")
    assert cards.loc["pre_gs_robert-lewandowski_2021", "value"] == 41
    assert cards.loc["pre_yt_unai-simon_2026", "position"] == "Goalkeeper"


def test_europe_s_best_does_not_have_his_league_s_card_as_well(special):
    def who(*tags):
        rows = special[special["tag"].isin(tags)]
        return set(zip(rows["player"].map(C.person_key), rows["season_label"]))

    assert not who("GS") & who("TS")
    assert not who("EA") & who("TA")
    # Every season since 1996/97 has its Golden Shoe.
    assert special.loc[special["tag"] == "GS", "season_label"].nunique() == 30


def test_a_ballon_d_or_has_the_right_club(special):
    cards = special.set_index("card_id")
    assert cards.loc["pre_bd_lionel-messi_2012", "club"] == "Barcelona"


def test_historic_performances_are_few_from_every_line_and_have_their_words(special):
    moments = special[special["tag"] == "MN"]
    assert len(moments) <= 30
    lines = moments["position"].value_counts()
    assert set(lines.index) == set(C.FORMATION_SLOTS["4-3-3"]) and lines.min() >= 4
    keys = {d.split("|")[0] for d in moments["detail"]}
    for language in ("es", "en"):
        text = json.loads((C.ROOT / f"web/messages/{language}.json").read_text(encoding="utf-8"))
        words = text["squadlab"]["special"]["moments"]
        assert set(words) == keys
        assert all(w[k] for w in words.values() for k in ("mark", "title", "match", "what", "story"))
        assert all(len(w["mark"]) <= 5 for w in words.values())  # it is printed on the card


def test_every_award_says_how_that_season_went(special):
    awards = special[special["kind"] == "premio"]
    stats = awards.set_index("card_id")["stats"].map(json.loads)
    assert all(s["season"] and len(s) >= 4 for s in stats)
    written = awards[awards["tag"].isin(["BD", "GS", "EA", "YT"])]["card_id"].str.removeprefix("pre_")
    for language in ("es", "en"):
        text = json.loads((C.ROOT / f"web/messages/{language}.json").read_text(encoding="utf-8"))
        stories = text["squadlab"]["special"]["stories"]
        assert set(stories) == set(written) and all(stories.values())
    # Known seasons, one from each source.
    assert stats["pre_bd_lionel-messi_2012"]["goals"] == 73
    assert stats["pre_gs_robert-lewandowski_2021"]["matches"] == 29
    assert stats["pre_ta_harry-kane_2021"]["partner"] == "Son"


def test_one_man_whatever_name_his_card_uses():
    assert C.person_key("Lionel Andrés Messi Cuccittini") == C.person_key("Lionel Messi")
    assert C.person_key("Cristiano Ronaldo dos Santos Aveiro") == C.person_key("Cristiano Ronaldo")
    assert C.person_key("Luis Díaz") != C.person_key("Luis Alberto Suárez Díaz")


def test_special_cards_are_the_rarest_deal_and_still_happen():
    df = C.load_cards()
    if df.empty:
        pytest.skip("squadlab_cards.csv not built")
    pool = C.DraftPool(df, np.random.default_rng(5))
    dealt = [c for _ in range(4000) for c in pool.deal("Forward", 5)]
    kinds = pd.Series([c.kind for c in dealt])
    share = kinds.value_counts(normalize=True)
    assert 0.0015 < share["premio"] < 0.006
    assert 0 < share["partido"] < share["premio"] < share["icono"] < share["prime"]


def test_a_ballon_d_or_is_scarcer_than_the_other_awards():
    awards = pd.read_csv(C.SPECIAL_CARDS_PATH)
    awards = awards[awards["kind"] == "premio"]
    pool = C.DraftPool(C.load_cards(), np.random.default_rng(3)) if not C.load_cards().empty else None
    if pool is None:
        pytest.skip("squadlab_cards.csv not built")
    got = pd.Series([pool._pick("premio", "elite", "Forward").tag for _ in range(1500)])
    per_card = got.value_counts() / awards[awards["position"] == "Forward"]["tag"].value_counts()
    assert per_card["BD"] * 2 < per_card["GS"] < min(per_card["TS"], per_card["TA"])


def test_the_sandbox_can_keep_every_modifier():
    """web/lib/modifiers.ts: an average of 79, a bench of 70, only this season's."""
    from api import squadlab as sl

    if C.load_cards().empty:
        pytest.skip("squadlab_cards.csv not built")
    pool = sl.champions_pool()
    cheapest, bench = [], []
    for pos, cards in pool["players"].items():
        need = sl.SLOTS[pos] + sl.BENCH_SLOTS[pos]
        lowest = sorted(c["overall"] for c in cards)[:need]
        cheapest += lowest
        bench += lowest[:sl.BENCH_SLOTS[pos]]
        current = {c["team"] for c in cards if c["kind"] == "actual" and c["overall"] <= 88}
        assert len(current) >= 18, pos
    assert len(cheapest) == 18
    # Well under it, so that a star or two still fit.
    assert sum(cheapest) / 18 < 75
    assert sum(bench) / 7 < 70


def test_a_club_has_one_name_on_every_card():
    from api import squadlab as sl

    df = C.load_cards()
    if df.empty:
        pytest.skip("squadlab_cards.csv not built")
    names = {sl._card_club(club) for club in df["club"].unique()}
    for twice in ({"Man City", "Manchester City"}, {"Inter", "Internazionale", "Inter Milan"},
                  {"Paris SG", "Paris Saint Germain", "Paris Saint-Germain"}):
        assert len(names & twice) == 1
