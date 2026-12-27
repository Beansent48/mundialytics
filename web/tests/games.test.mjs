import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { Client } from "pg";

import { ACHIEVEMENT_CATALOGUE, xpForRun } from "../lib/gamification.ts";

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
  const claim = async (who) => (await who.call("POST", "/api/user/rewards")).body;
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
      // Two tabs asking at once: each thing is announced in one of them.
      const told = await Promise.all([claim(a), claim(a)]);
      const events = told.flatMap((r) => r.events);
      assert.deepEqual(events.map((e) => [e.source, e.amount, e.code ?? null]).sort(), [
        ["achievement", 100, "picks_exact"], ["achievement", 25, "picks_first"], ["pick", 50, null],
      ]);
      assert.equal(told[0].xp, after.xp);
      assert.deepEqual((await claim(a)).events, [], "and only once");
      const { achievements, history } = (await a.call("GET", "/api/user/profile")).body;
      assert.equal(history.reduce((sum, e) => sum + e.amount, 0), after.xp, "the history adds up");
      assert.deepEqual(achievements.find((x) => x.code === "picks_50").progress, { have: 1, need: 50 });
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

      // The day's rules are on the public page, and the server holds everybody to them.
      const open = await (await fetch(`${BASE}/api/squadlab/daily`)).json();
      assert.equal(open.modifiers.length, 2);
      const star = { ...squad, Goalkeeper_0: hands.Goalkeeper_0[1] };
      const starred = { xi: names(false).map((p) => p === squad.Goalkeeper_0.player ? star.Goalkeeper_0.player : p), bench: names(true) };
      const refused = await a.call("POST", "/api/user/squadlab/runs", run({ squad: star, lineup: starred }));
      assert.equal(refused.status, 400);
      assert.match(refused.body.error, /breaks/);

      const both = await Promise.all([1, 2].map(() => a.call("POST", "/api/user/squadlab/runs", run())));
      assert.deepEqual(both.map((r) => r.status).sort(), [200, 400]);
      const played = both.find((r) => r.status === 200).body;
      assert.equal(played.result.seed, 0, "the day's seed stays on the server");
      assert.ok(played.gamification.newAchievements.includes("daily_first"));
      const { parts } = played.gamification;
      assert.equal(parts.daily, 50, "no streak on the first day");
      assert.ok(parts.modifiers > 0);
      const status = (await a.call("GET", "/api/user/squadlab/daily")).body;
      assert.equal(status.day, day);
      assert.ok(status.played.rank >= 1 && status.played.players >= status.played.rank);
      assert.equal((await b.call("GET", "/api/user/squadlab/daily")).body.played, null);
    });

    await t.test("only a chosen nickname is in the public table", async () => {
      const table = async (who) => (who
        ? (await who.call("GET", "/api/squadlab/daily")).body
        : await (await fetch(`${BASE}/api/squadlab/daily`)).json()).today;
      const before = await table();
      assert.ok(before.players >= 1, "who has no nickname still counts");
      const nick = `Ana ${tag}`.slice(0, 20);
      assert.equal((await a.call("PUT", "/api/user/settings", { nickname: nick })).body.nickname, nick);
      assert.equal((await b.call("PUT", "/api/user/settings", { nickname: nick.toUpperCase() })).body.error,
        "nickname taken");
      assert.equal((await b.call("PUT", "/api/user/settings", { nickname: "x" })).status, 400);
      const mine = (await table(a)).rows.find((r) => r.name === nick);
      assert.ok(mine.me && mine.rank >= 1 && mine.streak === 1);
      const open = await table();
      assert.equal(open.rows.find((r) => r.name === nick).me, false);
      const raw = JSON.stringify(open);
      for (const secret of ["Secret Name", a.email, a.id]) assert.ok(!raw.includes(secret));
      await a.call("PUT", "/api/user/settings", { nickname: null });
      const left = await table();
      assert.ok(!left.rows.some((r) => r.name === nick));
      assert.equal(left.players, before.players);
    });

    await t.test("the ranking shows only nicknames, and tells you your own place", async () => {
      const table = async (who, query) => (who
        ? (await who.call("GET", `/api/ranking?${query}`)).body
        : await (await fetch(`${BASE}/api/ranking?${query}`)).json());
      for (const board of ["xp", "picks", "duels"]) {
        for (const period of ["week", "month", "all"]) {
          const got = await table(a, `board=${board}&period=${period}`);
          assert.ok(Array.isArray(got.rows), `${board} ${period}`);
        }
      }
      assert.equal((await fetch(`${BASE}/api/ranking?board=nope`)).status, 400);
      const { xp, level } = await progress(a);
      const unnamed = await table(a, "board=xp&period=all");
      assert.deepEqual([unnamed.me.score, unnamed.me.named], [xp, false]);
      assert.ok(!unnamed.rows.some((r) => r.me));
      const nick = `Rank ${tag}`.slice(0, 20);
      await a.call("PUT", "/api/user/settings", { nickname: nick });
      const named = await table(a, "board=xp&period=week");
      const mine = named.rows.find((r) => r.name === nick);
      assert.deepEqual([mine.score, mine.level, mine.me, mine.rank], [xp, level, true, named.me.rank]);
      const open = await table(null, "board=xp&period=week");
      assert.equal(open.me, null);
      assert.equal(open.players, named.players);
      const raw = JSON.stringify(open);
      for (const secret of ["Secret Name", a.email, a.id]) assert.ok(!raw.includes(secret));
      await a.call("PUT", "/api/user/settings", { nickname: null });
    });

    await t.test("an achievement reached before it existed is given on opening the profile", async () => {
      await claim(b);
      await db.query("update user_progress set xp = 1100 where user_id = $1", [b.id]);
      const { achievements, progress: now } = (await b.call("GET", "/api/user/profile")).body;
      assert.ok(achievements.find((x) => x.code === "level_5").awardedAt);
      assert.equal(now.xp, 1150);
      assert.deepEqual((await claim(b)).events.map((e) => e.code), ["level_5"]);
      await b.call("GET", "/api/user/profile");
      assert.deepEqual((await claim(b)).events, []);
    });

    const RUNS = "/api/user/squadlab/runs";
    await t.test("modifiers are enforced and paid for", async () => {
      const pool = await (await fetch(`${API}/squadlab/pool`)).json();
      const team = (from) => {
        const squad = {}, xi = [], bench = [];
        for (const [position, n] of Object.entries(pool.slots)) {
          pool.players[position].slice(from, from + n + pool.benchSlots[position]).forEach((card, i) => {
            squad[`${position}_${i}`] = card;
            (i < n ? xi : bench).push(card.player);
          });
        }
        return { squad, lineup: { xi, bench } };
      };
      const run = (modifiers, from) => b.call("POST", RUNS, {
        id: crypto.randomUUID(), mode: "sandbox", seed: 1, rerolls: {}, status: "finished",
        competition: null, modifiers, ...team(from),
      });
      assert.equal((await run(["cap82"], 8)).status, 400, "eighteen stars are over the cap");
      assert.equal((await run(["cap82", "cap79"], 0)).status, 400);
      assert.equal((await run([], 8)).status, 200);
      const paid = await run(["cap79", "clubs"], 0);
      assert.equal(paid.status, 200);
      const { xpEarned, newAchievements } = paid.body.gamification;
      const stage = xpForRun(paid.body.result.stage);
      const extra = newAchievements.reduce(
        (sum, code) => sum + ACHIEVEMENT_CATALOGUE.find((x) => x.code === code).points, 0);
      assert.ok(newAchievements.includes("mods_first"));
      assert.equal(xpEarned, stage + Math.round(stage * 1.75) + extra);
      const { rows } = await db.query(
        "select modifiers from squadlab_run where user_id = $1 order by created_at desc limit 1", [b.id]);
      assert.deepEqual(rows[0].modifiers, ["cap79", "clubs"]);

      // A draft left half-way comes back with the modifiers it was started on.
      const id = crypto.randomUUID();
      await b.call("POST", RUNS, {
        id, mode: "draft", seed: 1, rerolls: {}, status: "in_progress", competition: null,
        modifiers: ["cap82"], squad: { Goalkeeper_0: pool.players.Goalkeeper[0] },
      });
      assert.deepEqual((await b.call("GET", `${RUNS}/${id}`)).body.modifiers, ["cap82"]);
    });

    const DUELS = "/api/user/squadlab/duels";
    const open = async () => {
      const { id } = (await a.call("POST", DUELS, { alias: "Ana" })).body;
      return { id, code: (await a.call("GET", `${DUELS}/${id}`)).body.code };
    };
    /** Picks the first card of every hand; answers with the lineup it makes. */
    const draft = async (who, id) => {
      const { hands } = (await who.call("GET", `${DUELS}/${id}`)).body;
      for (const [slot, hand] of Object.entries(hands)) {
        const res = await who.call("POST", `${DUELS}/${id}`, { action: "pick", slot, card: hand[0].player });
        assert.equal(res.status, 200);
      }
      const ids = (bench) => Object.keys(hands)
        .filter((s) => s.startsWith("B_") === bench).map((s) => hands[s][0].player);
      return { xi: ids(false), bench: ids(true) };
    };

    let duel;
    await t.test("a duel's room takes one friend, and each sees only their own draft", async () => {
      duel = await open();
      assert.equal((await b.call("GET", `${DUELS}/${duel.id}`)).status, 404);
      assert.equal((await a.call("POST", `${DUELS}/${duel.id}`, { action: "pick" })).status, 400, "nobody to play yet");
      assert.equal((await b.call("POST", `${DUELS}/join`, { code: duel.code, alias: "ana" })).body.error, "alias taken");
      assert.equal((await b.call("POST", `${DUELS}/join`, { code: duel.code.toLowerCase(), alias: "Bea" })).status, 200);

      const mine = (await a.call("GET", `${DUELS}/${duel.id}`)).body;
      const theirs = (await b.call("GET", `${DUELS}/${duel.id}`)).body;
      assert.equal(mine.status, "drafting");
      assert.ok(mine.secondsLeft > 400);
      const seeds = (await db.query("select * from squadlab_duel where id = $1", [duel.id])).rows[0];
      const raw = JSON.stringify(mine);
      for (const secret of [seeds.guest_seed, seeds.match_seed, b.id, b.email, "Secret Name"]) {
        assert.ok(!raw.includes(secret), "the rival's cards and account stay on the server");
      }
      const slot = "Midfielder_0";
      assert.ok(!raw.includes(`_${slot}_1_`), "nor the hands behind a reroll");
      const pick = (who, card) => who.call("POST", `${DUELS}/${duel.id}`, { action: "pick", slot, card });
      assert.equal((await pick(a, theirs.hands[slot][0].player)).status, 400, "a card of the rival's");
      assert.equal((await pick(a, mine.hands[slot][0].player)).status, 200);
      const rival = (await b.call("GET", `${DUELS}/${duel.id}?light`)).body;
      assert.deepEqual(rival.rival, { alias: "Ana", picked: 1, ready: false });
      assert.equal(rival.hands, undefined);

      const reroll = () => a.call("POST", `${DUELS}/${duel.id}`, { action: "reroll", slot });
      const first = (await reroll()).body;
      assert.equal(first.mine.picks[slot], undefined, "the pick goes with its hand");
      assert.equal((await pick(a, mine.hands[slot][0].player)).status, 400, "and does not come back");
      const rest = await Promise.all([reroll(), reroll(), reroll()]);
      assert.deepEqual(rest.map((r) => r.status).sort(), [200, 200, 400], "three for the whole draft");
    });

    await t.test("the match is played once and pays both", async () => {
      await Promise.all([claim(a), claim(b)]);
      const before = [await progress(a), await progress(b)];
      const [one, two] = await Promise.all([draft(a, duel.id), draft(b, duel.id)]);
      const ready = (who, lineup) => who.call("POST", `${DUELS}/${duel.id}`, { action: "ready", ...lineup });
      assert.equal((await ready(a, { ...one, xi: one.xi.slice(1) })).status, 400, "ten men");
      assert.equal((await ready(a, two)).status, 400, "the rival's team");
      assert.equal((await ready(a, one)).status, 200);
      assert.equal((await ready(a, one)).status, 400, "done is done");
      assert.equal((await a.call("GET", `${DUELS}/${duel.id}?light`)).body.result, null);
      assert.equal((await ready(b, two)).status, 200);

      const seen = await Promise.all([a, b, a, b, a, b].map((w) => w.call("GET", `${DUELS}/${duel.id}?light`)));
      assert.ok(seen.every((r) => r.body.status === "finished"));
      assert.deepEqual(seen[0].body.result.xp, { home: 150, away: 75 });
      // The achievements land just after the match does, for whoever settled it.
      await new Promise((resolve) => setTimeout(resolve, 1500));
      const after = [await progress(a), await progress(b)];
      const cards = ["award_first", "award_ballon"];
      for (const [i, who, xp, codes] of [
        [0, a, 150, ["duel_first", "duel_win", ...cards]], [1, b, 75, ["duel_first", ...cards]],
      ]) {
        const { events } = await claim(who);
        assert.equal(events.find((e) => e.source === "duel").amount, xp);
        const got = events.flatMap((e) => e.code ?? []);
        // Whatever else the XP itself brought is a level or a full album.
        assert.deepEqual(got.filter((c) => !/^(level|album)_/.test(c)).sort(), codes.sort());
        const points = got.reduce((sum, code) => sum + ACHIEVEMENT_CATALOGUE.find((x) => x.code === code).points, 0);
        assert.equal(after[i].xp - before[i].xp, xp + points);
      }
      const [lost] = (await b.call("GET", DUELS)).body;
      assert.deepEqual(lost.outcome, { won: false, score: "1-2" });
      assert.equal(lost.rival, "Ana");
    });

    await t.test("the clock finishes an abandoned draft, without XP", async () => {
      const { id, code } = await open();
      await b.call("POST", `${DUELS}/join`, { code, alias: "Bea" });
      await db.query("update squadlab_duel set deadline = now() - interval '1 minute' where id = $1", [id]);
      const late = await a.call("POST", `${DUELS}/${id}`, { action: "reroll", slot: "Forward_0" });
      assert.equal(late.status, 400);
      const { status, result } = (await a.call("GET", `${DUELS}/${id}?light`)).body;
      assert.equal(status, "finished");
      assert.deepEqual(result.xp, { home: 0, away: 0 });
      assert.ok(result.squads.home.every((c) => c.overall === 76), "the worst card of each hand");
    });

    await t.test("only an empty room can be closed", async () => {
      const { id, code } = await open();
      assert.equal((await b.call("DELETE", `${DUELS}/${id}`)).status, 404);
      assert.equal((await a.call("DELETE", `${DUELS}/${id}`)).status, 200);
      assert.equal((await b.call("POST", `${DUELS}/join`, { code, alias: "Bea" })).status, 400);
      assert.equal((await a.call("DELETE", `${DUELS}/${duel.id}`)).status, 404);
    });

    await t.test("a league ends with its last member, account deletion included", async () => {
      assert.equal((await a.call("DELETE", `/api/user/leagues/${league.id}`)).status, 200);
      const gone = await b.call("POST", "/api/auth/delete-user", { password: b.password });
      assert.equal(gone.status, 200);
      const left = await db.query("select 1 from pick_league where id = $1", [league.id]);
      assert.equal(left.rowCount, 0);
      const duels = await db.query("select 1 from squadlab_duel where host_id = $1", [a.id]);
      assert.equal(duels.rowCount, 0, "a duel goes with either of its players");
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
