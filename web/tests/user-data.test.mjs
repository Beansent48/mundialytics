import assert from "node:assert/strict";
import { test } from "node:test";

/**
 * The account layer, over HTTP, with two real accounts.
 *
 * Deliberately not unit tests over `lib/user-data.ts`: the questions worth
 * answering here are "does a session reach the right rows" and "can one
 * account see another's", and both live in the seam between the route handler,
 * Better Auth and Postgres. Calling the functions directly would skip exactly
 * the part that can be wrong.
 *
 * Needs the web app running against the compose Postgres with the migrations
 * applied:
 *
 *   docker compose up -d postgres
 *   npm --prefix web run db:migrate
 *   uvicorn api.main:app --port 8000      # the build guard wants it
 *   npm --prefix web run prod
 *   node --test --test-reporter=spec web/tests/user-data.test.mjs
 *
 * Skips when nothing is listening, so `npm test` works on a bare checkout. In CI
 * that is a failure: the job starts the app, a Postgres and a stand-in for the
 * model API (`model-api-stub.mjs`), and a skip would read as a pass.
 */
const skipUnlessCI = (t, why) => {
  if (process.env.CI) assert.fail(why);
  t.skip(why);
};
const BASE = process.env.WEB_URL ?? "http://localhost:3000";

async function reachable() {
  try {
    const res = await fetch(`${BASE}/api/auth/get-session`, {
      signal: AbortSignal.timeout(2000),
    });
    return res.ok;
  } catch {
    return false;
  }
}

/**
 * One signed-in account, holding its own cookie — two of these never mix.
 *
 * Every request carries `Origin`, because Better Auth refuses one without it
 * (`MISSING_OR_NULL_ORIGIN`, 403) and a browser always sends it. Leaving it off
 * here would be testing a client no browser resembles.
 */
async function signUp(retry = true) {
  const email = `test-${Date.now()}-${Math.random().toString(36).slice(2, 8)}@example.invalid`;
  const password = "a-password-long-enough";
  const res = await fetch(`${BASE}/api/auth/sign-up/email`, {
    method: "POST",
    headers: { "content-type": "application/json", origin: BASE },
    body: JSON.stringify({ name: "Test Account", email, password }),
  });
  if (res.status === 429 && retry) {
    // The other test files sign up too; the window is ten seconds.
    await new Promise((resolve) => setTimeout(resolve, 11_000));
    return signUp(false);
  }
  if (res.status === 429) {
    // Better Auth rate-limits its own endpoints, which is a property worth
    // having and makes this file flaky when it is run repeatedly. Say so,
    // rather than leaving a bare 429 to look like a bug in the account layer.
    throw new RateLimited();
  }
  assert.equal(res.status, 200, "sign-up should succeed");
  const cookie = (res.headers.getSetCookie?.() ?? [])
    .map((c) => c.split(";")[0])
    .join("; ");
  assert.ok(cookie, "sign-up should set a session cookie");

  const call = async (path, init = {}) =>
    fetch(`${BASE}${path}`, {
      ...init,
      headers: {
        ...(init.headers ?? {}),
        cookie,
        origin: BASE,
        "content-type": "application/json",
      },
    });

  return { email, password, cookie, call };
}

const json = (body) => ({ body: JSON.stringify(body) });

const API = process.env.API_URL ?? "http://localhost:8000";

/**
 * A full squad from the live pool, and the lineup that plays it: the server
 * plays a finished run itself, so the cards must be real.
 */
async function realSquad() {
  const pool = await (await fetch(`${API}/squadlab/pool`)).json();
  const squad = {};
  const xi = [];
  const bench = [];
  for (const [position, starters] of Object.entries(pool.slots)) {
    const reserves = pool.benchSlots[position] ?? 0;
    pool.players[position].slice(0, starters + reserves).forEach((card, i) => {
      squad[`${position}_${i}`] = card;
      (i < starters ? xi : bench).push(card.player);
    });
  }
  return { squad, lineup: { xi, bench } };
}

/** Not a failure of the thing under test — the auth library defending itself. */
class RateLimited extends Error {}

test("the account layer keeps each account to its own rows", async (t) => {
  if (!(await reachable())) {
    skipUnlessCI(t, `nothing answering at ${BASE}; start the web app first`);
    return;
  }

  let a;
  let b;
  try {
    a = await signUp();
    b = await signUp();
  } catch (error) {
    if (error instanceof RateLimited) {
      skipUnlessCI(t, "Better Auth is rate-limiting sign-up; wait a minute and re-run");
      return;
    }
    throw error;
  }

  await t.test("signed out is 401, not a redirect to HTML", async () => {
    const res = await fetch(`${BASE}/api/user/favorites`);
    assert.equal(res.status, 401);
    assert.match(res.headers.get("content-type") ?? "", /json/);
  });

  await t.test("a user's own data is never cacheable", async () => {
    const res = await a.call("/api/user/favorites");
    assert.equal(res.status, 200);
    // The whole point of the separate module: this must never be stored by a
    // shared cache and handed to the next person.
    assert.match(res.headers.get("cache-control") ?? "", /no-store/);
    assert.match(res.headers.get("cache-control") ?? "", /private/);
  });

  await t.test("favourites round-trip and stay sorted", async () => {
    const res = await a.call("/api/user/favorites", {
      method: "PUT",
      ...json({ teams: ["Valencia", "Betis"], competitions: ["laliga"] }),
    });
    assert.equal(res.status, 200);
    assert.deepEqual(await res.json(), {
      teams: ["Betis", "Valencia"],
      competitions: ["laliga"],
    });
  });

  await t.test("merge is a union, never a replace (design §5)", async () => {
    // The phone-and-laptop case: this browser knows one team the server does
    // not, and the server knows two it does not.
    const res = await a.call("/api/user/favorites", {
      method: "POST",
      ...json({ teams: ["Sevilla"], competitions: [] }),
    });
    const merged = await res.json();
    assert.deepEqual(merged.teams, ["Betis", "Sevilla", "Valencia"]);
    assert.deepEqual(merged.competitions, ["laliga"], "a merge drops nothing");
  });

  await t.test("one account's favourites are invisible to another", async () => {
    const res = await b.call("/api/user/favorites");
    assert.deepEqual(await res.json(), { teams: [], competitions: [] });
  });

  await t.test("a bad body is a 400, not a 500", async () => {
    const res = await a.call("/api/user/favorites", {
      method: "PUT",
      ...json({ teams: "Valencia" }),
    });
    assert.equal(res.status, 400);
  });

  await t.test("settings patch one field without clearing the others", async () => {
    await a.call("/api/user/settings", { method: "PUT", ...json({ theme: "dark" }) });
    const res = await a.call("/api/user/settings", {
      method: "PUT",
      ...json({ locale: "es" }),
    });
    const settings = await res.json();
    assert.equal(settings.theme, "dark", "the theme survived a locale write");
    assert.equal(settings.locale, "es");
  });

  await t.test("settings reject a value that is not ours", async () => {
    const res = await a.call("/api/user/settings", {
      method: "PUT",
      ...json({ locale: "fr" }),
    });
    assert.equal(res.status, 400);
  });

  let runId;
  let stage;
  const { squad, lineup } = await realSquad();

  await t.test("a run saves, and the server plays the finished one", async () => {
    runId = crypto.randomUUID();
    const draft = await a.call("/api/user/squadlab/runs", {
      method: "POST",
      ...json({
        id: runId,
        mode: "sandbox",
        seed: 4000000000,
        squad,
        rerolls: {},
        status: "in_progress",
      }),
    });
    assert.equal(draft.status, 200, "sandbox is a real mode, and a big seed fits");

    const finished = await a.call("/api/user/squadlab/runs", {
      method: "POST",
      ...json({
        id: runId,
        mode: "sandbox",
        seed: 4000000000,
        squad,
        rerolls: {},
        status: "finished",
        lineup,
        // a client result is ignored: the season below is the server's own
        result: { stage: "Campeón", teamName: "Forged XI", position: 1 },
      }),
    });
    assert.equal(finished.status, 200);
    const body = await finished.json();
    assert.ok(body.result?.stage, "the server played the season and returned it");
    assert.notEqual(body.result.teamName, "Forged XI", "the client's result was not used");
    assert.ok(body.gamification, "the finishing request is scored");
    stage = body.result.stage;

    const list = await (await a.call("/api/user/squadlab/runs")).json();
    assert.equal(list.length, 1, "the draft and the season are one row, not two");
    assert.equal(list[0].status, "finished");
    assert.equal(list[0].stage, stage);
    assert.equal(list[0].seed, 4000000000, "the seed survived the bigint column");
  });

  await t.test("a finished run is never overwritten, nor scored twice", async () => {
    const xp = (await (await a.call("/api/user/progress")).json()).xp;
    const again = await a.call("/api/user/squadlab/runs", {
      method: "POST",
      ...json({
        id: runId,
        mode: "sandbox",
        seed: 1,
        squad,
        rerolls: {},
        status: "finished",
        lineup,
      }),
    });
    assert.equal((await again.json()).gamification, null, "re-posting earns nothing");
    const run = await (await a.call(`/api/user/squadlab/runs/${runId}`)).json();
    assert.equal(run.result.stage, stage, "replaying cannot rewrite history");
    assert.equal((await (await a.call("/api/user/progress")).json()).xp, xp);
  });

  await t.test("a finished run must carry a lineup from its own squad", async () => {
    const post = (extra) =>
      a.call("/api/user/squadlab/runs", {
        method: "POST",
        ...json({
          id: crypto.randomUUID(),
          mode: "draft",
          seed: 1,
          squad,
          rerolls: {},
          status: "finished",
          ...extra,
        }),
      });
    assert.equal((await post({ result: { position: 1 } })).status, 400, "no lineup");
    const stranger = { ...lineup, xi: [...lineup.xi.slice(1), "not_in_the_squad"] };
    assert.equal((await post({ lineup: stranger })).status, 400, "a player not drafted");
    const short = { ...lineup, xi: lineup.xi.slice(1) };
    assert.equal((await post({ lineup: short })).status, 400, "ten men");
  });

  await t.test("the cards are the catalogue's, whatever the browser says", async () => {
    const before = (await (await b.call("/api/user/profile")).json()).achievements;
    assert.ok(before.length > 0, "the catalogue seeds itself on a new database");

    // The same real squad, relabelled as eighteen 99-rated icons.
    const forged = Object.fromEntries(
      Object.entries(squad).map(([slot, card]) => [
        slot,
        { ...card, kind: "icono", overall: 99, display: "Forged" },
      ]),
    );
    const id = crypto.randomUUID();
    const res = await b.call("/api/user/squadlab/runs", {
      method: "POST",
      ...json({ id, mode: "sandbox", seed: 1, squad: forged, rerolls: {}, status: "finished", lineup }),
    });
    assert.equal(res.status, 200);
    const { gamification } = await res.json();
    assert.ok(gamification, "the run is scored");
    const icons = Object.values(squad).filter((c) => c.kind === "icono").length;
    assert.equal(gamification.newAchievements.includes("draft_two_icons"), icons >= 2);

    const album = await (await b.call("/api/user/album")).json();
    const real = new Map(Object.values(squad).map((c) => [c.player, c]));
    assert.equal(album.length, real.size);
    for (const card of album) {
      assert.equal(card.kind, real.get(card.cardId).kind);
      assert.equal(card.overall, Math.round(real.get(card.cardId).overall));
      assert.notEqual(card.display, "Forged");
    }
    const run = await (await b.call(`/api/user/squadlab/runs/${id}`)).json();
    assert.deepEqual(
      Object.values(run.squad).map((c) => c.overall).sort(),
      Object.values(squad).map((c) => c.overall).sort(),
      "the stored squad is the catalogue's too",
    );
  });

  await t.test("a squad with an invented or repeated card is refused", async () => {
    const [first, second] = Object.keys(squad);
    const reserve = Object.keys(squad).find((slot) => lineup.bench.includes(squad[slot].player));
    const post = (cards) =>
      b.call("/api/user/squadlab/runs", {
        method: "POST",
        ...json({
          id: crypto.randomUUID(), mode: "sandbox", seed: 1, squad: cards, rerolls: {},
          status: "finished", lineup: { xi: lineup.xi, bench: [] },
        }),
      });
    const invented = { ...squad, [reserve]: { player: "no_such_card", kind: "icono", overall: 99 } };
    assert.equal((await post(invented)).status, 400, "an unknown id");
    assert.equal((await post({ ...squad, [reserve]: squad[first] })).status, 400, "a repeated card");
    assert.equal((await post({ ...squad, extra: squad[second] })).status, 400, "nineteen cards");
  });

  await t.test("finishing the same run twice at once scores it once", async () => {
    const xpOf = async () => (await (await b.call("/api/user/progress")).json()).xp;
    const before = await xpOf();
    const body = json({
      id: crypto.randomUUID(), mode: "sandbox", seed: 1, squad, rerolls: {},
      status: "finished", lineup,
    });
    const answers = await Promise.all(
      [1, 2, 3].map(async () =>
        (await b.call("/api/user/squadlab/runs", { method: "POST", ...body })).json(),
      ),
    );
    const scored = answers.filter((x) => x.gamification);
    assert.equal(scored.length, 1);
    assert.equal(await xpOf(), before + scored[0].gamification.xpEarned);
    assert.equal(new Set(answers.map((x) => x.result.stage)).size, 1, "one season, not three");
  });

  await t.test("a session keeps neither the IP nor the browser", async () => {
    const { session } = await (await a.call("/api/auth/get-session")).json();
    assert.ok(!session.ipAddress);
    assert.ok(!session.userAgent);
  });

  await t.test("another account's run is a 404, not a 403", async () => {
    // 403 would confirm it exists, which is itself the leak.
    assert.equal((await b.call(`/api/user/squadlab/runs/${runId}`)).status, 404);
    assert.equal(
      (await b.call(`/api/user/squadlab/runs/${runId}`, { method: "DELETE" })).status,
      404,
    );
    // And it is still there afterwards.
    assert.equal((await a.call(`/api/user/squadlab/runs/${runId}`)).status, 200);
  });

  await t.test("deleting the account takes the lot", async () => {
    const res = await a.call("/api/auth/delete-user", {
      method: "POST",
      ...json({ password: a.password }),
    });
    assert.equal(res.status, 200, "delete-user should succeed with the password");

    // The session is gone with the user, so the only thing left to check is
    // that nothing answers for it any more.
    assert.equal((await a.call("/api/user/favorites")).status, 401);

    // B is untouched: a cascade must not reach past its own user.
    assert.equal((await b.call("/api/user/favorites")).status, 200);

    await b.call("/api/auth/delete-user", {
      method: "POST",
      ...json({ password: b.password }),
    });
  });
});
