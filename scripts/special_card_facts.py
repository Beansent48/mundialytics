"""What an award-winning league season looked like, match by match.

The figures behind the panel of each special card since 2014/15, all from
Understat: league matches only. scripts/build_squadlab_special_cards.py stores
them with the card; the words around them are in web/messages.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

UNDERSTAT = Path(__file__).resolve().parents[1] / "data/external/advanced/understat"


class SeasonFacts:
    def __init__(self) -> None:
        m = pd.read_csv(UNDERSTAT / "understat_player_match.csv",
                        usecols=["league", "season", "game", "game_id", "team", "player_id", "player",
                                 "position", "minutes", "goals", "own_goals", "shots", "assists", "key_passes"])
        goals = m.groupby(["game_id", "team"])[["goals", "own_goals"]].sum().reset_index()
        both = goals.merge(goals, on="game_id", suffixes=("", "_rival"))
        both = both[both["team"] != both["team_rival"]]
        both["scored"] = both["goals"] + both["own_goals_rival"]
        both["conceded"] = both["goals_rival"] + both["own_goals"]
        self.m = m.merge(both[["game_id", "team", "team_rival", "scored", "conceded"]], on=["game_id", "team"])
        self.m["date"] = self.m["game"].str[:10]
        self.m = self.m.sort_values("date", kind="stable")
        shots = pd.read_csv(UNDERSTAT / "understat_shots.csv",
                            usecols=["season", "league", "player", "assist_player", "result"])
        self.passes = shots[(shots["result"] == "Goal") & shots["assist_player"].notna()]

    def _of(self, league: str, season: int, player_id: int) -> pd.DataFrame:
        m = self.m
        return m[(m["league"] == league) & (m["season"] == season) & (m["player_id"] == player_id)]

    @staticmethod
    def _streak(hit: pd.Series) -> int:
        """The longest run of appearances in a row."""
        best = run = 0
        for yes in hit:
            run = run + 1 if yes else 0
            best = max(best, run)
        return best

    def outfield(self, league: str, season: int, player_id: int, what: str) -> dict:
        """A scorer's or an assister's season; `what` is "goals" or "assists"."""
        own = self._of(league, season, player_id)
        everyone = self.m[(self.m["league"] == league) & (self.m["season"] == season)]
        total = everyone.groupby("player_id")[what].sum().sort_values(ascending=False)
        n = int(own[what].sum())
        name = own["player"].iloc[0]
        p = self.passes[(self.passes["league"] == league) & (self.passes["season"] == season)]
        partners = (p[p["player"] == name]["assist_player"] if what == "goals"
                    else p[p["assist_player"] == name]["player"]).value_counts()
        # Ties for the best match go to the last one.
        top = own[own[what] == own[what].max()].iloc[-1]
        out = {
            "matches": len(own), "goals": int(own["goals"].sum()), "assists": int(own["assists"].sum()),
            "shots": int(own["shots"].sum()), "chances": int(own["key_passes"].sum()),
            "lead": n - int(total.drop(player_id).iloc[0]),
            "share": round(100 * n / int(own["scored"].sum())),
            "streak": self._streak(own[what] > 0),
            "hattricks": int((own["goals"] >= 3).sum()),
            "best": int(top[what]), "rival": top["team_rival"], "day": top["date"],
        }
        if len(partners) and partners.iloc[0] >= 3 and (len(partners) == 1 or partners.iloc[0] > partners.iloc[1]):
            out |= {"partner": partners.index[0], "together": int(partners.iloc[0])}
        return out

    def keeper(self, league: str, season: int, player_id: int) -> dict:
        own = self._of(league, season, player_id)
        full = own[own["minutes"] >= 90]
        return {"matches": len(own), "conceded": int(own["conceded"].sum()),
                "clean": int((full["conceded"] == 0).sum()), "streak": self._streak(own["conceded"] == 0)}

    def find(self, season: int, names: set[str], key) -> tuple[str, int] | None:
        """(league, player id) of the man with one of these names who played most."""
        s = self.m[self.m["season"] == season]
        who = s.drop_duplicates(["league", "player_id"])
        who = who[[key(p) in names for p in who["player"]]]
        if who.empty:
            return None
        played = s.groupby(["league", "player_id"])["minutes"].sum()
        return max(zip(who["league"], who["player_id"]), key=lambda k: played[k])
