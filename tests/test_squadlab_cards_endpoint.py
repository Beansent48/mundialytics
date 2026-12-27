"""POST /squadlab/cards: the catalogue's own cards, by id.

The web app scores a finished SquadLab run on these, never on what the browser
says a card is, so an unknown id has to be refused and not dropped.

Run:  .venv/Scripts/python.exe -m pytest tests/test_squadlab_cards_endpoint.py -q
"""
import pytest
from fastapi import HTTPException

from api import main, squadlab as sl


class _Card:
    def __init__(self, card_id):
        self.card_id = card_id


@pytest.fixture(autouse=True)
def catalogue(monkeypatch):
    known = {"act_1", "ico_2"}
    monkeypatch.setattr(sl, "resolve_cards",
                        lambda ids: [_Card(i) for i in ids if i in known])
    monkeypatch.setattr(sl, "_card_entry", lambda c: {"player": c.card_id})


def test_cards_come_back_in_the_order_asked():
    out = main.squadlab_cards(main.CardsRequest(cards=["ico_2", "act_1"]))
    assert [c["player"] for c in out["cards"]] == ["ico_2", "act_1"]


def test_an_unknown_card_is_refused():
    with pytest.raises(HTTPException) as err:
        main.squadlab_cards(main.CardsRequest(cards=["act_1", "made_up"]))
    assert err.value.status_code == 400
