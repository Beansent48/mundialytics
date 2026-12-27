import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { Client } from "pg";

/**
 * The daily games over HTTP: predictions, private leagues, the SquadLab
 * challenge and password recovery. Same setup as user-data.test.mjs, plus the
 * database itself, to put in it a match that has already been played.
 *
 * Only runs against the stand-in API (`model-api-stub.mjs`): the matches it
 * needs are the ones that file invents.
 */
const BASE = process.env.WEB_URL ?? "http://localhost:3000";
const API = process.env.API_URL ?? "http://localhost:8000";
const HOUR = 3_600_000;

function databaseUrl() {
  if (process.env.DATABASE_URL) return process.env.DATABASE_URL;
  try {
    const env = readFileSync(new URL("../.env.local", import.meta.url), "utf8");
    return /^\s*DATABASE_URL\s*=\s*["']?(.+?)["']?\s*$/m.exec(env)?.[1] ?? null;
  } catch {
    return null;
  }
}

async function ready() {
  try {
    const [web, api] = await Promise.all([
      fetch(`${BASE}/api/auth/get-session`, { signal: AbortSignal.timeout(3000) }),
      fetch(`${API}/picks/upcoming`, { signal: AbortSignal.timeout(3000) }),
    ]);
    return web.ok && api.ok && (await api.text()).includes("laliga/stub/");
  } catch {
    return false;
  }
}

const post = (path, body, headers = {}) =>
  fetch(`${BASE}${path}`, {
    method: "POST", body: JSON.stringify(body),
    headers: { origin: BASE, "content-type": "application/json", ...headers },
  });

/** Better Auth allows a few of these every ten seconds; wait rather than fail. */
async function patient(request) {
  for (let i = 0; ; i++) {
    const res = await request();
    if (res.status !== 429 || i === 6) return res;
    await new Promise((resolve) => setTimeout(resolve, 11_000));
  }
}

async function signUp() {
  const email = `games-${Date.now()}-${Math.random().toString(36).slice(2, 8)}@example.invalid`;
  const password = "a-password-long-enough";
  const res = await patient(() => post("/api/auth/sign-up/email", { name: "Secret Name", email, password }));
  assert.equal(res.status, 200);
  const cookie = res.headers.getSetCookie().map((c) => c.split(";")[0]).join("; ");
  const { user } = await res.json();
  const call = async (method, path, body) => {
    const r = await fetch(`${BASE}${path}`, {
      method, body: body && JSON.stringify(body),
      headers: { cookie, origin: BASE, "content-type": "application/json" },
    });
    return { status: r.status, body: await r.json().catch(() => null) };
  };
  return { id: user.id, email, password, call };
}

test("the daily games", async (t) => {
  const url = databaseUrl();
  if (!url || !(await ready())) {
    assert.ok(!process.env.CI, "CI must have the web app, the stand-in API and a database");
    t.skip("needs the web app, tests/model-api-stub.mjs and DATABASE_URL");
    return;
  }
  const db = new Client({ connectionString: url });
  await db.connect();
  const tag = `finished-${Date.now()}`;
  const a = await signUp();
  const b = await signUp();
  const progress = async (who) => (await who.call("GET", "/api/user/progress")).body;

  try {
    await t.test("anyone sees the questions, and never the model's answer before kick-off", async () => {
      const page = await (await fetch(`${BASE}/api/picks`)).json();
      assert.equal(page.signedIn, false);
      const open = page.days.flatMap((d) => d.questions).filter((q) => !q.locked);
      assert.deepEqual(new Set(open.map((q) => q.market)), new Set(["result", "goals", "corners", "cards"]));
      assert.ok(open.every((q) => q.modelAnswer === null));
      assert.ok(!JSON.stringify(open).includes('"9"'));
    });

    await t.test("an answer can change until kick-off and not after", async () => {
      const { days } = (await a.call("GET", "/api/picks")).body;
      const all = days.flatMap((d) => d.questions);
      const corners = all.find((q) => q.slug === "open-corners");
      const started = all.find((q) => q.slug === "started");
      assert.equal((await a.call("PUT", "/api/user/picks", { question: corners.id, answer: "8" })).status, 200);
      assert.equal((await a.call("PUT", "/api/user/picks", { question: corners.id, answer: "12" })).status, 200);
      assert.equal((await a.call("PUT", "/api/user/picks", { question: corners.id, answer: "99" })).status, 400);
      assert.equal((await a.call("PUT", "/api/user/picks", { question: started.id, answer: "2" })).status, 400);
      assert.equal((await a.call("PUT", "/api/user/picks", { question: "nope", answer: "2" })).status, 404);
      const again = (await a.call("GET", "/api/picks")).body.days.flatMap((d) => d.questions);
      assert.equal(again.find((q) => q.id === corners.id).answer, "12");
      const other = (await b.call("GET", "/api/picks")).body.days.flatMap((d) => d.questions);
      assert.equal(other.find((q) => q.id === corners.id).answer, null, "nobody sees another's answer");
    });

    let league;
    await t.test("a private league opens with its code and shows only nicknames", async () => {
      const made = await a.call("POST", "/api/user/leagues", { name: "Los del bar", alias: "Ana" });
      assert.equal(made.status, 200);
      league = made.body;
      assert.equal((await b.call("GET", `/api/user/leagues/${league.id}`)).status, 404);
      assert.equal((await b.call("POST", "/api/user/leagues/join", { code: "ZZZZZZZZ", alias: "Bea" })).status, 400);
      const clash = await b.call("POST", "/api/user/leagues/join", { code: league.code, alias: "ANA" });
      assert.equal(clash.body.error, "alias taken");
      const joined = await b.call("POST", "/api/user/leagues/join",
        { code: ` ${league.code.toLowerCase()} `, alias: "Bea" });
      assert.equal(joined.status, 200);
      const table = await b.call("GET", `/api/user/leagues/${league.id}`);
      assert.deepEqual(new Set(table.body.rows.map((r) => r.alias)), new Set(["Ana", "Bea", "Mundialytics"]));
      const raw = JSON.stringify(table.body);
      assert.ok(!raw.includes("Secret Name") && !raw.includes(a.email) && !raw.includes(a.id));
    });

    await t.test("a finished match pays each person once, however many ask at once", async () => {
      const day = new Date(Date.now() - 30 * HOUR).toISOString().slice(0, 10);
      const id = `${day}/laliga/stub/${tag}`;
      await db.query(
        `insert into pick_question (id, day, fixture, competition, competition_name, slug, home, away,
                                    kickoff, market, model_answer)
         values ($1, $2, $3, 'laliga', 'LaLiga', $4, 'H', 'A', $5, 'corners', '9')`,
        [id, day, `laliga/stub/${tag}`, tag, new Date(Date.now() - 30 * HOUR)]);
      await db.query(`insert into user_pick (user_id, question_id, answer) values ($1, $3, '11'), ($2, $3, '20')`,
        [a.id, b.id, id]);
      // The league began before the match, so that its points count in it.
      await db.query(`update pick_league set created_at = now() - interval '3 days' where id = $1`, [league.id]);
      const before = await progress(a);

      await Promise.all(Array.from({ length: 8 }, () => a.call("GET", "/api/picks")));

      const page = (await a.call("GET", "/api/picks")).body;
      const q = page.recent.flatMap((d) => d.questions).find((x) => x.id === id);
      assert.equal(q.actual, "11");
      assert.equal(q.points, 50);
      assert.equal(q.modelPoints, 20);
      assert.equal(page.stats.points, 50);
      const after = await progress(a);
      // 50 points, "First Call" (25) and "Spot On" (100).
      assert.equal(after.xp - before.xp, 175);
      const rows = (await a.call("GET", `/api/user/leagues/${league.id}`)).body.rows;
      assert.equal(rows.find((r) => r.me).points, 50);
      assert.equal(rows.find((r) => r.alias === "Bea").points, 0);
      assert.ok(rows.find((r) => r.model).points >= 20);
    });

    await t.test("the challenge takes only the cards it dealt, once a day", async () => {
      const { day, hands } = await (await fetch(`${API}/squadlab/daily`)).json();
      const squad = Object.fromEntries(Object.entries(hands).map(([slot, cards]) => [slot, cards[0]]));
      const names = (bench) => Object.entries(squad)
        .filter(([slot]) => slot.startsWith("B_") === bench).map(([, card]) => card.player);
      const run = (changes = {}) => ({
        id: crypto.randomUUID(), mode: "daily", seed: 1, squad, rerolls: {}, status: "finished",
        competition: null, challengeDay: day, lineup: { xi: names(false), bench: names(true) }, ...changes,
      });
      const swapped = { ...squad, Forward_0: squad.Forward_1, Forward_1: squad.Forward_0 };
      assert.equal((await a.call("POST", "/api/user/squadlab/runs", run({ squad: swapped }))).status, 400);
      assert.equal((await a.call("POST", "/api/user/squadlab/runs", run({ challengeDay: "2020-01-01" }))).status, 400);

      const both = await Promise.all([1, 2].map(() => a.call("POST", "/api/user/squadlab/runs", run())));
      assert.deepEqual(both.map((r) => r.status).sort(), [200, 400]);
      const played = both.find((r) => r.status === 200).body;
      assert.equal(played.result.seed, 0, "the day's seed stays on the server");
      assert.ok(played.gamification.newAchievements.includes("daily_first"));
      const status = (await a.call("GET", "/api/user/squadlab/daily")).body;
      assert.equal(status.day, day);
      assert.ok(status.played.rank >= 1 && status.played.players >= status.played.rank);
      assert.equal((await b.call("GET", "/api/user/squadlab/daily")).body.played, null);
    });

    await t.test("a league ends with its last member, account deletion included", async () => {
      assert.equal((await a.call("DELETE", `/api/user/leagues/${league.id}`)).status, 200);
      const gone = await b.call("POST", "/api/auth/delete-user", { password: b.password });
      assert.equal(gone.status, 200);
      const left = await db.query("select 1 from pick_league where id = $1", [league.id]);
      assert.equal(left.rowCount, 0);
    });

    await t.test("a forgotten password is replaced and every session closed", async () => {
      const ask = (email) => patient(() => post("/api/auth/request-password-reset", { email, redirectTo: "/reset-password" }));
      const known = await ask(a.email);
      const unknown = await ask("nobody@example.invalid");
      assert.equal(known.status, 200);
      assert.deepEqual(await known.json(), await unknown.json(), "the answer must not tell who has an account");
      const { rows } = await db.query(
        `select identifier from verification where value = $1 and identifier like 'reset-password:%'`, [a.id]);
      assert.equal(rows.length, 1);
      const token = rows[0].identifier.split(":")[1];
      const reset = () => patient(() => post("/api/auth/reset-password", { token, newPassword: "another-long-password" }));
      assert.equal((await reset()).status, 200);
      assert.equal((await a.call("GET", "/api/user/progress")).status, 401);
      assert.equal((await reset()).status, 400, "the link works once");
      const signIn = (password) => patient(() => post("/api/auth/sign-in/email", { email: a.email, password }));
      assert.equal((await signIn(a.password)).status, 401);
      assert.equal((await signIn("another-long-password")).status, 200);
    });
  } finally {
    await db.query("delete from pick_question where slug = $1", [tag]);
    await db.query(`delete from "user" where id = any($1)`, [[a.id, b.id]]);
    await db.end();
  }
});
