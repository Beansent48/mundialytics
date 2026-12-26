import { createHmac } from "node:crypto";

import { api, ApiError, type SquadPlayer, type SquadSeason } from "@/lib/api";
import { engineFingerprint } from "@/lib/engine-fingerprint";
import { processFinishedRun } from "@/lib/gamification-data";
import { challengeScore } from "@/lib/gamification";
import { daysBefore, gameDay } from "@/lib/picks";
import { listRuns, readChallenge, readRun, saveRun, type RunStatus } from "@/lib/user-data";
import {
  brokenModifiers, dailyModifiers, MODIFIER_MODES, validModifiers, type ModifierCode,
} from "@/lib/modifiers";
import { BadRequest, isUniqueViolation, readJson, stringList, withUser } from "@/lib/user-route";

/**
 * A person's SquadLab runs.
 *
 * `GET` is the list for the panel and deliberately leaves `result` out: a
 * played tournament carries every match, the bracket and the scorers, and a
 * handful of them would be megabytes to render four lines. Opening one fetches
 * it by id.
 *
 * `POST` saves, by an id the browser minted, so that saving a draft and later
 * saving the tournament it became are the same row and not two.
 *
 * A finished run is played HERE, not taken from the browser. XP and
 * achievements are awarded on the result, and a result the client sends can say
 * anything: posting `{position: 1}` with an empty squad used to earn four
 * achievements and 1,500 XP. The browser sends the eleven and the bench it
 * picked from its own saved squad; this plays them through the model API and
 * stores and scores that. The cards are the catalogue's too: the browser names
 * them by id, and their rating, kind and league are looked up, because those
 * are what the squad achievements and the album read. Gamification runs once
 * per run, on the request that finishes it, so re-posting a finished run, or
 * posting it twice at once, earns nothing extra.
 */
export const dynamic = "force-dynamic";

const MODES = ["draft", "sandbox", "historic", "league", "daily"];
const STATUSES = ["in_progress", "finished"];
// Modes whose finished run is a season this route can play.
const PLAYABLE = ["draft", "sandbox", "league", "daily"];
const XI = 11;
const MAX_BENCH = 7;
const MAX_SQUAD = XI + MAX_BENCH;

type Lineup = { xi: string[]; bench: string[] };

/** The eleven and the bench, each drawn from the squad saved with the run. */
function lineupFrom(payload: Record<string, unknown>, squad: Record<string, never>): Lineup {
  const raw = payload.lineup;
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    throw new BadRequest("a finished run must carry its lineup");
  }
  const lineup = raw as Record<string, unknown>;
  const xi = stringList(lineup.xi, "lineup.xi");
  const bench = stringList(lineup.bench, "lineup.bench");
  if (xi.length !== XI) throw new BadRequest(`lineup.xi must name ${XI} players`);
  if (bench.length > MAX_BENCH) throw new BadRequest(`lineup.bench takes at most ${MAX_BENCH}`);
  const owned = new Set(
    Object.values(squad).map((card) => (card as { player?: unknown }).player),
  );
  const all = [...xi, ...bench];
  if (new Set(all).size !== all.length) throw new BadRequest("a player appears twice");
  if (all.some((p) => !owned.has(p))) {
    throw new BadRequest("every player in the lineup must be in the run's squad");
  }
  return { xi, bench };
}

/**
 * The squad as the catalogue has it, keyed by the browser's slots.
 *
 * Only the ids are taken from the request. A squad that repeats a card or names
 * one that does not exist is refused.
 */
async function catalogueSquad(
  squad: Record<string, never>,
): Promise<Record<string, SquadPlayer>> {
  const slots = Object.keys(squad);
  const ids = Object.values(squad).map((card) => (card as { player?: unknown } | null)?.player);
  if (ids.length < XI || ids.length > MAX_SQUAD) {
    throw new BadRequest(`a finished squad has between ${XI} and ${MAX_SQUAD} cards`);
  }
  if (!ids.every((id): id is string => typeof id === "string" && id.length > 0)) {
    throw new BadRequest("every card in the squad must have its id");
  }
  if (new Set(ids).size !== ids.length) throw new BadRequest("a card appears twice");
  try {
    const cards = await api.squadCards(ids);
    return Object.fromEntries(slots.map((slot, i) => [slot, cards[i]]));
  } catch (error) {
    if (error instanceof ApiError && error.status === 400) {
      throw new BadRequest("the squad has a card that does not exist");
    }
    throw error;
  }
}

/**
 * The day's challenge a finished squad was drafted for, checked card by card.
 *
 * Every slot must hold one of the five cards that slot was dealt that day.
 * Yesterday's still counts, for a draft that crosses midnight.
 */
async function challengeFor(payload: Record<string, unknown>, squad: Record<string, SquadPlayer>) {
  const day = payload.challengeDay;
  const today = gameDay();
  if (typeof day !== "string" || (day !== today && day !== daysBefore(today, 1))) {
    throw new BadRequest("that challenge is over");
  }
  const { hands } = await api.squadDaily(day);
  const slots = Object.keys(hands);
  const dealt = slots.length === Object.keys(squad).length
    && slots.every((slot) => hands[slot].some((card) => card.player === squad[slot]?.player));
  if (!dealt) throw new BadRequest("the squad has a card the challenge did not deal");
  return { day, modifiers: dailyModifiers(day, hands) };
}

/**
 * One seed a day for everybody's season, and not one anybody can work out:
 * knowing it, the best squad could be found by trying them all beforehand.
 */
function challengeSeed(day: string): number {
  const secret = process.env.BETTER_AUTH_SECRET ?? "";
  return createHmac("sha256", secret).update(`daily|${day}`).digest().readUInt32BE(0);
}

function text(payload: Record<string, unknown>, field: string, allowed?: string[]) {
  const value = payload[field];
  if (typeof value !== "string" || !value) {
    throw new BadRequest(`${field} is required`);
  }
  if (allowed && !allowed.includes(value)) {
    throw new BadRequest(`${field} must be one of ${allowed.join(", ")}`);
  }
  if (value.length > 128) throw new BadRequest(`${field} is too long`);
  return value;
}

function record(payload: Record<string, unknown>, field: string) {
  const value = payload[field];
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    throw new BadRequest(`${field} must be an object`);
  }
  return value as Record<string, never>;
}

export const GET = withUser((userId) => listRuns(userId));

export const POST = withUser(async (userId, request) => {
  const payload = await readJson(request);

  const seed = payload.seed;
  // A uint32 from crypto.getRandomValues. Checked rather than trusted: the
  // column is a bigint and a float would be silently truncated by Postgres.
  if (typeof seed !== "number" || !Number.isSafeInteger(seed) || seed < 0) {
    throw new BadRequest("seed must be a non-negative integer");
  }

  const id = text(payload, "id");
  const mode = text(payload, "mode", MODES);
  const status = text(payload, "status", STATUSES) as RunStatus;
  let squad: Record<string, unknown> = record(payload, "squad");
  const competition = typeof payload.competition === "string" ? payload.competition : null;

  // Already finished: final, and already scored. Answer with what is stored.
  const existing = await readRun(userId, id);
  if (existing?.status === "finished") {
    return { id: existing.id, status: existing.status, result: existing.result, gamification: null };
  }

  // The challenge brings its own below; a page from before there were any, none.
  let modifiers: ModifierCode[] = [];
  if (MODIFIER_MODES.includes(mode) && payload.modifiers !== undefined) {
    if (!validModifiers(payload.modifiers)) throw new BadRequest("unknown or clashing modifiers");
    modifiers = payload.modifiers;
  }

  if (mode === "daily" && status !== "finished") {
    throw new BadRequest("a daily challenge is only saved once played");
  }

  let challengeDay: string | null = null;
  let score: number | null = null;
  let result: unknown = null;
  if (status === "finished") {
    if (!PLAYABLE.includes(mode)) {
      throw new BadRequest(`a ${mode} run cannot be finished here`);
    }
    const { xi, bench } = lineupFrom(payload, record(payload, "squad"));
    squad = await catalogueSquad(record(payload, "squad"));
    if (mode === "daily") {
      ({ day: challengeDay, modifiers } = await challengeFor(
        payload, squad as Record<string, SquadPlayer>));
    }
    const cards = Object.values(squad as Record<string, SquadPlayer>);
    const broken = brokenModifiers(modifiers, cards.filter((c) => xi.includes(c.player)),
      cards.filter((c) => !xi.includes(c.player)));
    if (broken.length) throw new BadRequest(`the squad breaks ${broken.join(", ")}`);
    if (mode === "league") {
      if (!competition) throw new BadRequest("a league run needs its competition");
      const replaced = typeof payload.replaced === "string" ? payload.replaced : undefined;
      result = await api.playLeague(xi, competition, "draft", bench, replaced);
    } else if (mode === "daily") {
      if (await readChallenge(userId, challengeDay!)) {
        throw new BadRequest("already played");
      }
      const season: SquadSeason = await api.playChampions(
        xi, mode, bench, challengeSeed(challengeDay!));
      score = challengeScore(season);
      // The seed stays here: see challengeSeed.
      result = { ...season, seed: 0 };
    } else {
      result = await api.playChampions(xi, mode, bench);
    }
  }

  const { run, written } = await saveRun(userId, {
    id,
    mode,
    seed,
    squad,
    rerolls: record(payload, "rerolls") as Record<string, number>,
    status,
    result,
    competition,
    engineFingerprint: await engineFingerprint(),
    challengeDay,
    challengeScore: score,
    modifiers,
  }).catch((error) => {
    // Two tabs finishing the same challenge at once: the first one counts.
    if (isUniqueViolation(error)) throw new BadRequest("already played");
    throw error;
  });

  // XP, achievements and the album, on the result played above and the mode
  // the run was saved with -- never on anything the client asserted. `written`
  // is false when a simultaneous request finished this run first; that one
  // scores it.
  let gamification = null;
  if (status === "finished" && written) {
    try {
      gamification = await processFinishedRun(
        userId,
        id,
        mode,
        result as Parameters<typeof processFinishedRun>[3],
        squad as Parameters<typeof processFinishedRun>[4],
        modifiers,
      );
    } catch (err) {
      console.error("[gamification]", err);
    }
  }

  return {
    id: run?.id ?? null,
    status: run?.status ?? null,
    // The stored season, which is not the one played here if another request won.
    result: written ? result : (run?.result ?? null),
    gamification,
  };
});
