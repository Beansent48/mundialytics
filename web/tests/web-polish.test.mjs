import assert from "node:assert/strict";
import test from "node:test";

import { ownPath } from "../lib/after-sign-in.ts";
import { attempt } from "../lib/auth-attempt.ts";
import { errorKey } from "../lib/auth-errors.ts";
import { xpForRun } from "../lib/gamification.ts";
import { stageIn } from "../lib/stage.ts";

test("signing in only ever goes back to a page of this site", () => {
  assert.equal(ownPath("/squadlab/duels?code=ABC123"), "/squadlab/duels?code=ABC123");
  for (const other of ["//evil.example", "/\\evil.example", "https://evil.example", "", null]) {
    assert.equal(ownPath(other), "/profile", String(other));
  }
});

test("an auth call with the network down is an answer, not an exception", async () => {
  const { error } = await attempt(Promise.reject(new TypeError("Failed to fetch")));
  assert.equal(errorKey(error.code), "offline");
  const limited = await attempt(Promise.resolve({ error: { status: 429 } }));
  assert.equal(errorKey(limited.error.code), "tooMany");
});

test("rounds are in the page's language, in the engine's words", () => {
  assert.equal(stageIn("es", "Octavos · Ida"), "Octavos · Ida");
  assert.equal(stageIn("en", "Octavos · Ida"), "Round of 16 · 1st leg");
  assert.equal(stageIn("en", "Fase liga · J3"), "League phase · MD3");
  assert.equal(stageIn("en", "Something new"), "Something new");
});

test("a better place in the league never pays less", () => {
  // As the engine names them, best first (squadlab/league.py, STAGE_LABELS).
  const places = ["Campeón", "Clasificación Champions", "Europa League", "Mitad de tabla", "Salvación", "Descenso"];
  const paid = places.map((stage) => xpForRun(stage, "league"));
  assert.deepEqual(paid, [350, 200, 150, 100, 75, 50]);
  for (const stage of places) assert.notEqual(stageIn("en", stage), stage);
});
