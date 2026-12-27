import assert from "node:assert/strict";
import { test } from "node:test";

import {
  ACHIEVEMENT_CATALOGUE, challengeScore, detectLeagueAchievements, LEVEL_REWARDS, levelFromXp,
  rewardsForLevel, totalXpForLevel, xpProgress,
} from "../lib/gamification.ts";
import { daysBefore, detectPickAchievements, pickPoints, streaks, validAnswer } from "../lib/picks.ts";

test("a number scores by how close it is, and more for beating the model", () => {
  assert.equal(pickPoints("corners", "11", "11", "9"), 50);
  assert.equal(pickPoints("corners", "11", "11", "11"), 40, "a tie with the model is not a win");
  assert.equal(pickPoints("corners", "9", "11", "14"), 30);
  assert.equal(pickPoints("corners", "20", "11", "30"), 0, "no bonus for a miss, however bad the model");
  assert.equal(pickPoints("result", "draw", "draw", "home"), 35);
  assert.equal(pickPoints("result", "home", "draw", "home"), 0);
});

test("only a real answer to that question is accepted", () => {
  assert.ok(validAnswer("result", "draw"));
  assert.ok(validAnswer("goals", "0"));
  for (const bad of ["-1", "16", "2.5", "07", "", "home", "1e1", 3, null]) {
    assert.ok(!validAnswer("goals", bad), String(bad));
  }
  assert.ok(!validAnswer("result", "3"));
});

test("a streak survives days without football and today until it is over", () => {
  const days = ["2026-12-20", "2026-12-21", "2026-12-26"];
  assert.deepEqual(streaks(days, new Set(days.slice(0, 2)), "2026-12-26"), { current: 2, best: 2 });
  assert.deepEqual(streaks(days, new Set(days.slice(0, 2)), "2026-12-27"), { current: 0, best: 2 });
  assert.deepEqual(streaks(days, new Set(days), "2026-12-27"), { current: 3, best: 3 });
  assert.equal(daysBefore("2027-01-01", 1), "2026-12-31");
});

test("day achievements wait for the whole day", () => {
  const picks = Array.from({ length: 5 }, () => ({
    day: "d", market: "goals", answer: "2", actual: "3", points: 25, modelPoints: 0,
  }));
  assert.deepEqual(detectPickAchievements(picks, new Map(), 1), ["picks_first"]);
  const codes = detectPickAchievements(picks, new Map([["d", 5]]), 3);
  assert.deepEqual(codes.sort(),
    ["picks_beat_model", "picks_first", "picks_full_day", "picks_streak_3"]);
});

test("the new curve never takes a level away", () => {
  const old = (xp) => Math.floor((1 + Math.sqrt(1 + (8 * xp) / 300)) / 2);
  for (let xp = 0; xp <= 200_000; xp += 50) assert.ok(levelFromXp(xp) >= old(xp), String(xp));
  for (let level = 2; level < 60; level++) {
    assert.equal(levelFromXp(totalXpForLevel(level)), level);
    assert.equal(levelFromXp(totalXpForLevel(level) - 1), level - 1);
  }
  assert.deepEqual(xpProgress(200), [0, 250]);
});

test("rewards only add up", () => {
  let before = rewardsForLevel(1);
  for (let level = 2; level <= 31; level++) {
    const now = rewardsForLevel(level);
    assert.ok(now.maxRerolls >= before.maxRerolls);
    assert.ok(before.formations.every((f) => now.formations.includes(f)));
    before = now;
  }
  // What api/squadlab.py accepts at most (MAX_REROLLS).
  assert.equal(Math.max(...LEVEL_REWARDS.map((r) => r.maxRerolls ?? 0)), 5);
  assert.equal(new Set(ACHIEVEMENT_CATALOGUE.map((a) => a.code)).size, ACHIEVEMENT_CATALOGUE.length);
});

/** A league where our side has `pos30` clubs' worth of points at matchday 30. */
function league(teams, pos30, final) {
  const names = Array.from({ length: teams }, (_, i) => (i === pos30 - 1 ? "Us" : `T${i}`));
  const allResults = [];
  // One win per place above the bottom, against nobody in the table.
  names.forEach((team, i) => {
    for (let w = 0; w < teams - i; w++) {
      allResults.push({ matchday: 1 + w, home: team, away: "nobody", homeGoals: 1, awayGoals: 0 });
    }
  });
  return {
    mode: "league", teamName: "Us", champion: "T0", finalPosition: final, matches: [], scorers: [],
    standings: names.map((team) => ({ team, isSquad: team === "Us", points: 0 })), allResults,
  };
}

test("surviving means the right places in a league of 18 and in one of 20", () => {
  const survived = (...args) => detectLeagueAchievements(league(...args), {}).includes("league_survived");
  assert.ok(survived(18, 16, 15), "16th of 18 is a relegation place");
  assert.ok(!survived(18, 18, 16), "16th of 18 at the end went down");
  assert.ok(!survived(18, 15, 14));
  assert.ok(survived(20, 18, 17));
  assert.ok(!survived(20, 17, 16));
});

test("in the daily challenge, going further always beats a better league phase", () => {
  const run = (stage, points, goalDiff) =>
    challengeScore({ stage, leaguePhase: [{ isSquad: true, points, goalDiff }] });
  assert.ok(run("Eliminado en octavos", 0, -9) > run("Eliminado en playoff", 24, 60));
  assert.ok(run("Finalista", 20, 9) > run("Finalista", 19, 9));
  assert.equal(run("Eliminado en la fase liga", 1, -20), 0);
});
