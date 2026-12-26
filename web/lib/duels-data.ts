import { randomInt, randomUUID } from "node:crypto";

import { and, count, desc, eq, gte, ne, or, sql } from "drizzle-orm";

import { api, type DuelHands, type SquadPlayer } from "@/lib/api";
import { squadlabDuel } from "@/lib/db/app-schema";
import { getDb } from "@/lib/db/client";
import {
  closeDraft, DRAFT_MINUTES, DUEL_XP, EMPTY_DRAFT, handOf, PAID_DUELS_A_DAY, PICKS_FOR_XP,
  withLineup, withPick, withReroll,
  type DuelDraft, type DuelResult, type DuelSide, type DuelSummary, type DuelView,
} from "@/lib/duels";
import { addXp, albumAchievements, awardAchievements, collectCards } from "@/lib/gamification-data";
import { clean, mintCode } from "@/lib/leagues-data";
import { BadRequest, NotFound } from "@/lib/user-route";

/**
 * Duels, on the server: the only place that sees both drafts, the seeds and the
 * hands nobody has asked for yet. Each player is told how many cards the other
 * has picked and nothing else until the match is played.
 *
 * There is no timer process. Whoever asks after the deadline finds the draft
 * over and plays the match; if nobody asks, nobody is waiting for it.
 */
type Row = typeof squadlabDuel.$inferSelect;

/** An answer sent on the last second still has to travel. */
const GRACE_MS = 2_000;
/** A room nobody joined in a day is not going to be joined. */
const ROOM_MS = 24 * 3_600_000;
const SEED_MAX = 2 ** 32;

const handsCache = new Map<number, Promise<DuelHands>>();

/** Fixed by the seed, and asked for on every pick: kept, for the last few. */
function handsFor(seed: number): Promise<DuelHands> {
  const known = handsCache.get(seed);
  if (known) return known;
  const hands = api.duelHands(seed);
  handsCache.set(seed, hands);
  hands.catch(() => handsCache.delete(seed));
  if (handsCache.size > 100) handsCache.delete(handsCache.keys().next().value!);
  return hands;
}

function sideOf(row: Row, userId: string): DuelSide {
  return row.hostId === userId ? "host" : "guest";
}

const draftOf = (row: Row, side: DuelSide) =>
  (side === "host" ? row.hostDraft : row.guestDraft) as DuelDraft;
const seedOf = (row: Row, side: DuelSide) => (side === "host" ? row.hostSeed : row.guestSeed);
const mine = (userId: string) =>
  or(eq(squadlabDuel.hostId, userId), eq(squadlabDuel.guestId, userId));

/** The same answer for a duel that is not there and one that is not yours. */
async function readOwn(userId: string, id: string): Promise<Row> {
  const [row] = await getDb().select().from(squadlabDuel)
    .where(and(eq(squadlabDuel.id, id), mine(userId)));
  if (!row) throw new NotFound();
  return row;
}

export async function createDuel(userId: string, alias: unknown) {
  const hostAlias = clean(alias, "alias", 20);
  const id = randomUUID();
  await getDb().transaction(async (tx) => {
    // One open room at a time: a second one is a change of mind.
    await tx.delete(squadlabDuel)
      .where(and(eq(squadlabDuel.hostId, userId), eq(squadlabDuel.status, "waiting")));
    await tx.insert(squadlabDuel).values({
      id, code: mintCode(), status: "waiting", hostId: userId, hostAlias,
      hostSeed: randomInt(SEED_MAX), guestSeed: randomInt(SEED_MAX), matchSeed: randomInt(SEED_MAX),
      hostDraft: EMPTY_DRAFT, guestDraft: EMPTY_DRAFT,
    });
  });
  return { id };
}

/** Joining starts the clock for both: whoever made the room is waiting in it. */
export async function joinDuel(userId: string, code: unknown, alias: unknown) {
  const wanted = typeof code === "string" ? code.toUpperCase().replace(/[^A-Z0-9]/g, "") : "";
  const guestAlias = clean(alias, "alias", 20);
  return getDb().transaction(async (tx) => {
    const [row] = await tx.select().from(squadlabDuel)
      .where(eq(squadlabDuel.code, wanted)).for("update");
    if (!row) throw new BadRequest("no duel with that code");
    if (row.hostId === userId || row.guestId === userId) return { id: row.id };
    if (row.status !== "waiting") throw new BadRequest("duel is full");
    if (row.createdAt.getTime() < Date.now() - ROOM_MS) {
      throw new BadRequest("no duel with that code");
    }
    if (row.hostAlias.toLowerCase() === guestAlias.toLowerCase()) throw new BadRequest("alias taken");
    await tx.update(squadlabDuel).set({
      guestId: userId, guestAlias, status: "drafting",
      deadline: new Date(Date.now() + DRAFT_MINUTES * 60_000),
    }).where(eq(squadlabDuel.id, row.id));
    return { id: row.id };
  });
}

/** Closing a room nobody has joined. A duel under way cannot be called off. */
export async function closeDuel(userId: string, id: string): Promise<void> {
  const gone = await getDb().delete(squadlabDuel).where(and(
    eq(squadlabDuel.id, id), eq(squadlabDuel.hostId, userId), eq(squadlabDuel.status, "waiting"),
  )).returning({ id: squadlabDuel.id });
  if (!gone.length) throw new NotFound();
}

export async function listDuels(userId: string): Promise<DuelSummary[]> {
  const rows = await getDb().select().from(squadlabDuel).where(and(
    mine(userId),
    or(ne(squadlabDuel.status, "waiting"),
      gte(squadlabDuel.createdAt, new Date(Date.now() - ROOM_MS))),
  )).orderBy(desc(squadlabDuel.createdAt)).limit(20);
  return rows.map((row) => {
    const side = sideOf(row, userId);
    const result = row.result as DuelResult | null;
    return {
      id: row.id, code: row.code, status: row.status as DuelSummary["status"],
      rival: side === "host" ? row.guestAlias : row.hostAlias,
      outcome: result && {
        won: (result.winner === "home") === (side === "host"),
        score: scoreFor(result, side),
      },
      createdAt: row.createdAt.toISOString(),
    };
  });
}

/** Own goals first, penalties in brackets. */
function scoreFor({ fixture }: DuelResult, side: DuelSide): string {
  const order = (home: number, away: number) =>
    side === "host" ? `${home}-${away}` : `${away}-${home}`;
  const score = order(fixture.homeGoals, fixture.awayGoals);
  return fixture.shootout
    ? `${score} (${order(fixture.shootout.home, fixture.shootout.away)})` : score;
}

/** `light` leaves the hands out: the page asks every few seconds. */
export async function readDuel(userId: string, id: string, light: boolean): Promise<DuelView> {
  const row = await settle(await readOwn(userId, id));
  const side = sideOf(row, userId);
  const other = side === "host" ? "guest" : "host";
  const draft = draftOf(row, side);
  const view: DuelView = {
    id: row.id, code: row.code, status: row.status as DuelView["status"], side,
    alias: (side === "host" ? row.hostAlias : row.guestAlias)!,
    rival: row.guestAlias === null ? null : {
      alias: side === "host" ? row.guestAlias : row.hostAlias,
      picked: Object.keys(draftOf(row, other).picks).length,
      ready: draftOf(row, other).lineup !== null,
    },
    secondsLeft: row.deadline && row.status === "drafting"
      ? Math.max(0, Math.round((row.deadline.getTime() - Date.now()) / 1000)) : null,
    mine: draft,
    result: row.result as DuelResult | null,
  };
  if (!light && row.status === "drafting") {
    const hands = await handsFor(seedOf(row, side));
    view.hands = Object.fromEntries(
      Object.keys(hands).map((slot) => [slot, handOf(hands, draft, slot)]));
  }
  return view;
}

/** A pick, a reroll, or "I am done". Answers with the draft as it now stands. */
export async function playDuelTurn(userId: string, id: string, payload: Record<string, unknown>) {
  const before = await readOwn(userId, id);
  const side = sideOf(before, userId);
  if (before.status !== "drafting") throw new BadRequest("the draft is closed");
  const hands = await handsFor(seedOf(before, side));
  const slot = typeof payload.slot === "string" ? payload.slot : "";
  const ids = (value: unknown) =>
    Array.isArray(value) && value.every((v) => typeof v === "string") ? (value as string[]) : [];

  const next = await getDb().transaction(async (tx) => {
    const [row] = await tx.select().from(squadlabDuel).where(eq(squadlabDuel.id, id)).for("update");
    if (row?.status !== "drafting" || Date.now() > row.deadline!.getTime() + GRACE_MS) {
      throw new BadRequest("the draft is closed");
    }
    const draft = draftOf(row, side);
    const after = payload.action === "pick" ? withPick(hands, draft, slot, String(payload.card))
      : payload.action === "reroll" ? withReroll(hands, draft, slot)
      : payload.action === "ready" ? withLineup(hands, draft, ids(payload.xi), ids(payload.bench))
      : null;
    if (!after) throw new BadRequest("not a legal move");
    await tx.update(squadlabDuel)
      .set(side === "host" ? { hostDraft: after } : { guestDraft: after })
      .where(eq(squadlabDuel.id, id));
    return after;
  });
  return {
    mine: next,
    hand: payload.action === "reroll" ? handOf(hands, next, slot) : null,
  };
}

/** Plays the match if both are done or out of time; otherwise the row as it was. */
async function settle(row: Row): Promise<Row> {
  if (row.status !== "drafting") return row;
  const done = draftOf(row, "host").lineup && draftOf(row, "guest").lineup;
  if (!done && Date.now() <= row.deadline!.getTime() + 2 * GRACE_MS) return row;

  const team = async (side: DuelSide) => {
    const hands = await handsFor(seedOf(row, side));
    const draft = closeDraft(hands, draftOf(row, side));
    const cards = new Map(Object.keys(hands)
      .flatMap((slot) => handOf(hands, draft, slot)).map((c) => [c.player, c]));
    const pick = (ids: string[]) => ids.map((id) => cards.get(id)!);
    return {
      draft, xi: pick(draft.lineup.xi), bench: pick(draft.lineup.bench),
      own: Object.keys(draftOf(row, side).picks).length,
    };
  };
  const [host, guest] = await Promise.all([team("host"), team("guest")]);
  // The seed is the row's, so two requests settling at once play the same match.
  const match = await api.playDuel(
    { name: row.hostAlias, ...host.draft.lineup },
    { name: row.guestAlias!, ...guest.draft.lineup }, row.matchSeed);

  const stored = await getDb().transaction(async (tx) => {
    const xp = async (userId: string, own: number, won: boolean) => {
      if (own < PICKS_FOR_XP) return 0;
      const [today] = await tx.select({ n: count() }).from(squadlabDuel).where(and(
        mine(userId), eq(squadlabDuel.status, "finished"),
        sql`${squadlabDuel.finishedAt} at time zone 'Europe/Madrid'
          >= date_trunc('day', now() at time zone 'Europe/Madrid')`));
      return today.n < PAID_DUELS_A_DAY ? (won ? DUEL_XP.win : DUEL_XP.loss) : 0;
    };
    const result: DuelResult = {
      ...match,
      squads: { home: host.xi, away: guest.xi },
      xp: {
        home: await xp(row.hostId, host.own, match.winner === "home"),
        away: await xp(row.guestId!, guest.own, match.winner === "away"),
      },
    };
    const [won] = await tx.update(squadlabDuel).set({
      status: "finished", result, finishedAt: new Date(),
      hostDraft: host.draft, guestDraft: guest.draft,
    }).where(and(eq(squadlabDuel.id, row.id), eq(squadlabDuel.status, "drafting"))).returning();
    // Paid with the result, so a duel is paid once however many ask for it. In
    // the order of the ids: two duels between the same two cannot lock crosswise.
    if (won) {
      const pay = [[row.hostId, result.xp.home], [row.guestId!, result.xp.away]] as const;
      for (const [userId, amount] of [...pay].sort((a, b) => (a[0] < b[0] ? -1 : 1))) {
        if (amount) await addXp(userId, amount, tx);
      }
    }
    return won;
  });
  if (!stored) {
    const [now] = await getDb().select().from(squadlabDuel).where(eq(squadlabDuel.id, row.id));
    if (!now) throw new NotFound();
    return now;
  }

  for (const [userId, side] of [[row.hostId, host], [row.guestId!, guest]] as const) {
    try {
      await reward(userId, side.own, [...side.xi, ...side.bench]);
    } catch (error) {
      console.error("[duel rewards]", error);
    }
  }
  return stored;
}

/** The album and the achievements, for whoever drafted their own team. */
async function reward(userId: string, own: number, squad: SquadPlayer[]): Promise<void> {
  if (own < PICKS_FOR_XP) return;
  await collectCards(userId, Object.fromEntries(squad.map((c) => [c.player, c])));
  const [{ wins }] = await getDb().select({ wins: count() }).from(squadlabDuel).where(or(
    and(eq(squadlabDuel.hostId, userId), sql`${squadlabDuel.result} ->> 'winner' = 'home'`),
    and(eq(squadlabDuel.guestId, userId), sql`${squadlabDuel.result} ->> 'winner' = 'away'`),
  ));
  const codes = ["duel_first", ...await albumAchievements(userId)];
  if (wins >= 1) codes.push("duel_win");
  if (wins >= 10) codes.push("duel_wins_10");
  const { xpEarned } = await awardAchievements(userId, codes);
  if (xpEarned) await addXp(userId, xpEarned);
}
