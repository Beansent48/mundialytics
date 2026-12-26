"""The duel: two drafted squads, one match, one winner."""
from __future__ import annotations

import pytest

from api import squadlab as sl
from mundialytics.statistical_core.squadlab.cards import load_cards, person_key


@pytest.fixture(scope="module")
def hands() -> dict:
    if not (load_cards()["kind"] == "actual").any():
        pytest.skip("squadlab_cards.csv not built")
    return {slot: v[0] for slot, v in sl.duel_hands(7)["hands"].items()}


def _side(hands: dict, name: str, choice: int) -> dict:
    return {"name": name,
            "xi": [h[choice]["player"] for k, h in hands.items() if not k.startswith("B_")],
            "bench": [h[choice]["player"] for k, h in hands.items() if k.startswith("B_")]}


def test_hands_are_fixed_by_the_seed_and_repeat_nobody(hands):
    dealt = sl.duel_hands(7)["hands"]
    assert len(dealt) == 18 and all(len(v) == 1 + sl.DUEL_REROLLS for v in dealt.values())
    cards = [c for v in dealt.values() for hand in v for c in hand]
    assert len(cards) == 18 * 4 * 5
    men = [person_key(c["fullName"] or c["display"]) for c in cards]
    assert len(set(men)) == len(men)
    assert sl.duel_hands(8)["hands"] != dealt


def test_a_duel_replays_and_always_has_a_winner(hands):
    best, worst = _side(hands, "Ana", 0), _side(hands, "Luis", 4)
    assert sl.play_duel(best, worst, 3) == sl.play_duel(best, worst, 3)
    for seed in range(12):
        out = sl.play_duel(best, worst, seed)
        f = out["fixture"]
        assert (f["home"], f["away"]) == ("Ana", "Luis")
        score = f["shootout"] or {"home": f["homeGoals"], "away": f["awayGoals"]}
        assert score["home"] != score["away"]
        assert out["winner"] == ("home" if score["home"] > score["away"] else "away")
        assert len(out["ratings"]["home"]) >= 11 and len(out["ratings"]["away"]) >= 11


def test_the_better_squad_wins_more_and_the_side_does_not_matter(hands):
    best, worst = _side(hands, "Ana", 0), _side(hands, "Luis", 4)
    n = 60
    at_home = sum(sl.play_duel(best, worst, s)["winner"] == "home" for s in range(n))
    away = sum(sl.play_duel(worst, best, s)["winner"] == "away" for s in range(n))
    assert at_home > n * 0.6 and away > n * 0.6
    assert abs(at_home - away) < n * 0.25


def test_an_incomplete_eleven_is_refused(hands):
    side = _side(hands, "Ana", 0)
    broken = {**side, "xi": side["xi"][:10] + ["no-existe"]}
    with pytest.raises(ValueError):
        sl.play_duel(broken, side, 1)
