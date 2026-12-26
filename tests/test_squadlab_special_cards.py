"""Special cards: awards and memorable matches, on top of the catalogue."""
from __future__ import annotations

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
    for tag in ("TS", "TA", "GG"):
        assert by_tag.min()[tag] == by_tag.max()[tag] == 99
    match = special.loc[special["tag"] == "MN", "overall"]
    assert match.between(84, 96).all()


def test_the_file_is_complete(special):
    assert special["card_id"].is_unique
    needed = [c for c in C.Card.__dataclass_fields__ if c not in ("league", "value", "detail")]
    assert not special[needed].isna().any().any()
    assert set(special["position"]) == set(C.FORMATION_SLOTS["4-3-3"])


def test_known_seasons_are_right(special):
    cards = special.set_index("card_id")
    assert cards.loc["pre_ts_robert-lewandowski_2021", "value"] == 41
    assert cards.loc["pre_bd_lionel-messi_2012", "club"] == "Barcelona"
    # Lewandowski's five in nine minutes.
    night = cards.loc["par_mn_robert-lewandowski_20150922"]
    assert night["value"] == 5 and night["detail"] == "Wolfsburg|2015-09-22"


def test_one_man_whatever_name_his_card_uses():
    assert C.person_key("Lionel Andrés Messi Cuccittini") == C.person_key("Lionel Messi")
    assert C.person_key("Cristiano Ronaldo dos Santos Aveiro") == C.person_key("Cristiano Ronaldo")
    assert C.person_key("Luis Díaz") != C.person_key("Luis Alberto Suárez Díaz")


def test_an_award_is_the_rarest_deal_and_still_happens():
    df = C.load_cards()
    if df.empty:
        pytest.skip("squadlab_cards.csv not built")
    pool = C.DraftPool(df, np.random.default_rng(5))
    kinds = pd.Series([c.kind for _ in range(1200) for c in pool.deal("Forward", 5)])
    share = kinds.value_counts(normalize=True)
    assert 0.002 < share["premio"] < 0.01
    assert share["premio"] < share["partido"] < share["prime"]


def test_the_sandbox_can_fit_every_difficulty():
    """web/lib/gamification.ts caps the average at 79 on legend."""
    from api import squadlab as sl

    if C.load_cards().empty:
        pytest.skip("squadlab_cards.csv not built")
    pool = sl.champions_pool()
    cheapest = []
    for pos, cards in pool["players"].items():
        need = sl.SLOTS[pos] + sl.BENCH_SLOTS[pos]
        cheapest += sorted(c["overall"] for c in cards)[:need]
    assert len(cheapest) == 18
    # Well under it, so that a star or two still fit.
    assert sum(cheapest) / 18 < 75
