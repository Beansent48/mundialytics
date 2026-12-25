"""SquadLab's league mode finds its clubs, prices them cheaply and stops on time.

It shipped reading an attribute the engine never had and naming LaLiga
differently from the data, so every league request failed and nothing noticed.

Run:  .venv/Scripts/python.exe -m pytest tests/test_squadlab_league_mode.py -q
"""
from types import SimpleNamespace

import pandas as pd
import pytest
from fastapi import HTTPException

import api.engine
from api import main, squadlab as sl
from mundialytics.statistical_core.squadlab.lambda_source import RealTeamLambdaSource
from mundialytics.statistical_core.squadlab.league import DISCIPLINE, stage_for_position

# The names the foundation and the card catalogue use.
DATA_NAMES = {"LaLiga", "Premier League", "Serie A", "Bundesliga", "Ligue 1"}


def _season(comp, season, n):
    teams = [f"{comp} {i}".lower() for i in range(n)]
    return [{"competition": comp, "season": season, "home_team": t,
             "away_team": teams[(i + 1) % n]} for i, t in enumerate(teams)]


@pytest.fixture
def engine(monkeypatch):
    def install(rows):
        df = pd.DataFrame(rows)
        names = sorted(set(df["home_team"]) | set(df["away_team"]))
        eng = SimpleNamespace(ad_model_=SimpleNamespace(
            team_index_={t: i for i, t in enumerate(names)}))
        monkeypatch.setattr(api.engine, "club_engine", lambda: (eng, names, df))
    return install


def test_every_league_is_named_as_the_data_names_it():
    assert set(sl.LEAGUE_COMP_SLUG.values()) == DATA_NAMES
    assert set(DISCIPLINE) == DATA_NAMES


def test_the_field_is_this_seasons_clubs(engine):
    old = [{**r, "home_team": "relegated"} for r in _season("LaLiga", "2025-2026", 20)[:1]]
    engine(old + _season("LaLiga", "2025-2026", 20) + _season("LaLiga", "2026-2027", 20)
           + _season("Serie A", "2026-2027", 20))
    _, comp, teams = sl._league_field("laliga")
    assert comp == "LaLiga" and len(teams) == 20
    assert "relegated" not in teams and all(t.startswith("laliga") for t in teams)


def test_a_season_that_has_barely_started_uses_the_last_one(engine):
    engine(_season("LaLiga", "2025-2026", 20) + _season("LaLiga", "2026-2027", 4))
    assert len(sl._league_field("laliga")[2]) == 20


def test_an_unknown_league_is_refused():
    with pytest.raises(ValueError):
        sl._league_field("eredivisie")


@pytest.mark.parametrize("pos, n, stage", [
    (17, 20, "Salvación"), (18, 20, "Descenso"), (15, 18, "Salvación"), (16, 18, "Descenso"),
])
def test_the_bottom_three_go_down_in_any_league(pos, n, stage):
    assert stage_for_position(pos, n) == stage


def test_real_clubs_are_priced_once_and_without_events():
    class Engine:
        event_models_ = {"shots_for": object()}
        calls: list = []

        def predict_match(self, home, away, competition, neutral):
            assert self.event_models_ == {}
            self.calls.append((home, away))
            return SimpleNamespace(lambda_home=1.5, lambda_away=1.1)

    eng = Engine()
    src = RealTeamLambdaSource(eng)
    for _ in range(3):
        assert src.match_lambdas("a", "b", competition="x", neutral=False) == (1.5, 1.1)
    assert eng.calls == [("a", "b")]
    assert eng.event_models_            # the engine everyone shares is untouched


def test_a_monte_carlo_stops_on_the_clock_but_never_with_too_few(monkeypatch):
    monkeypatch.setattr(sl.time, "monotonic", lambda: 100.0)
    assert not sl._out_of_time(sl.MC_MIN_RUNS - 1, 0.0, 12.0)
    assert sl._out_of_time(sl.MC_MIN_RUNS, 0.0, 12.0)
    assert not sl._out_of_time(500, 95.0, 12.0)
    assert not sl._out_of_time(500, 0.0, None)


def test_a_second_monte_carlo_is_told_to_wait(monkeypatch):
    monkeypatch.setattr(main, "MC_QUEUE_S", 0.01)
    monkeypatch.setattr(sl, "monte_carlo_champions", lambda *a, **k: {"n": k["n"]})
    req = main.MonteCarloRequest(squad=[f"p{i}" for i in range(11)], n=50)
    assert main._MC_SLOT.acquire(timeout=1)
    try:
        with pytest.raises(HTTPException) as err:
            main.squadlab_montecarlo(req)
    finally:
        main._MC_SLOT.release()
    assert err.value.status_code == 429
    assert main.squadlab_montecarlo(req) == {"n": 50}      # and the slot came back


@pytest.mark.parametrize("slug, name", sorted(sl.LEAGUE_COMP_SLUG.items()))
def test_a_league_draft_deals_from_that_leagues_current_players(monkeypatch, slug, name):
    from mundialytics.statistical_core.squadlab import cards

    seen = {}

    class Pool:
        def __init__(self, df, rng):
            seen["df"] = df

        def deal(self, position, n):
            return []

    monkeypatch.setattr(cards, "load_cards", lambda *a: pd.DataFrame({
        "kind": ["actual", "actual", "icono"], "league": [name, "Eredivisie", "Eredivisie"]}))
    monkeypatch.setattr(cards, "DraftPool", Pool)
    monkeypatch.setattr(cards, "card_player_names", lambda *a: {})
    sl.deal_slot(1, "Forward", 0, 0, [], competition=slug)
    assert list(seen["df"]["league"]) == [name, "Eredivisie"]
    assert list(seen["df"]["kind"]) == ["actual", "icono"]


def test_a_solid_defence_makes_a_club_stronger_not_weaker(engine, monkeypatch):
    names = [f"club {i}" for i in range(20)]
    ad = SimpleNamespace(team_index_={t: i for i, t in enumerate(names)},
                         attack_=[0.0] * 20, defense_=[i / 10 for i in range(20)])
    monkeypatch.setattr(sl, "_league_field",
                        lambda slug: (SimpleNamespace(ad_model_=ad), "LaLiga", names))
    ranked = [t["teamId"] for t in sl.league_teams("laliga")]
    assert ranked[0] == "club 19"           # concedes least
    assert ranked[-1] == "club 0"           # the one replaced by default
