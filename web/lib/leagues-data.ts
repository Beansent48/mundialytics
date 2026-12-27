import { randomInt, randomUUID } from "node:crypto";

import { and, asc, eq, inArray, sql } from "drizzle-orm";

import { pickLeague, pickLeagueMember, squadlabRun } from "@/lib/db/app-schema";
import { getDb } from "@/lib/db/client";
import { deleteEmptyLeagues } from "@/lib/leagues-cleanup";
import { gameDay } from "@/lib/picks";
import { modelPointsSince, pointsSince, refreshPicks } from "@/lib/picks-data";
import { BadRequest, NotFound } from "@/lib/user-route";

/**
 * Private leagues: whoever has the code gets in, and only members see anything.
 *
 * What a member shows the others is the alias they typed for that league. The
 * account's name and address never leave this file.
 */
const MAX_LEAGUES = 10;
const MAX_MEMBERS = 50;
// No 0/O, 1/I/L: these are read aloud and typed on phones.
const ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789";
const CODE_LENGTH = 8;

export function clean(value: unknown, field: string, max: number): string {
  // Control and zero-width characters would let two members look identical.
  const text = typeof value === "string"
    ? value.normalize("NFKC").replace(/[\p{C}]/gu, "").replace(/\s+/g, " ").trim()
    : "";
  if (text.length < 2 || text.length > max) {
    throw new BadRequest(`${field} must have between 2 and ${max} characters`);
  }
  return text;
}

export function mintCode(): string {
  return Array.from({ length: CODE_LENGTH }, () => ALPHABET[randomInt(ALPHABET.length)]).join("");
}

export type LeagueSummary = { id: string; name: string; code: string; members: number };

export async function listLeagues(userId: string): Promise<LeagueSummary[]> {
  return getDb()
    .select({
      id: pickLeague.id,
      name: pickLeague.name,
      code: pickLeague.code,
      members: sql<number>`(select count(*)::int from ${pickLeagueMember} m where m.league_id = ${pickLeague.id})`,
    })
    .from(pickLeagueMember)
    .innerJoin(pickLeague, eq(pickLeague.id, pickLeagueMember.leagueId))
    .where(eq(pickLeagueMember.userId, userId))
    .orderBy(asc(pickLeagueMember.joinedAt));
}

async function checkRoom(userId: string) {
  const mine = await getDb().$count(pickLeagueMember, eq(pickLeagueMember.userId, userId));
  if (mine >= MAX_LEAGUES) throw new BadRequest("too many leagues");
}

export async function createLeague(userId: string, name: unknown, alias: unknown) {
  const values = { name: clean(name, "name", 40), alias: clean(alias, "alias", 20) };
  await checkRoom(userId);
  const league = { id: randomUUID(), name: values.name, code: mintCode() };
  await getDb().transaction(async (tx) => {
    await tx.insert(pickLeague).values(league);
    await tx.insert(pickLeagueMember).values({ leagueId: league.id, userId, alias: values.alias });
  });
  return { ...league, members: 1 };
}

export async function joinLeague(userId: string, code: unknown, alias: unknown) {
  const wanted = typeof code === "string" ? code.toUpperCase().replace(/[^A-Z0-9]/g, "") : "";
  const name = clean(alias, "alias", 20);
  await checkRoom(userId);
  return getDb().transaction(async (tx) => {
    // Locked, so that two people cannot both take the last place or one alias.
    const [league] = await tx.select().from(pickLeague)
      .where(eq(pickLeague.code, wanted)).for("update");
    if (!league) throw new BadRequest("no league with that code");
    const members = await tx.select().from(pickLeagueMember)
      .where(eq(pickLeagueMember.leagueId, league.id));
    if (!members.some((m) => m.userId === userId)) {
      if (members.length >= MAX_MEMBERS) throw new BadRequest("league is full");
      if (members.some((m) => m.alias.toLowerCase() === name.toLowerCase())) {
        throw new BadRequest("alias taken");
      }
      await tx.insert(pickLeagueMember).values({ leagueId: league.id, userId, alias: name });
    }
    return { id: league.id, name: league.name, code: league.code };
  });
}

export async function leaveLeague(userId: string, leagueId: string): Promise<void> {
  const left = await getDb().delete(pickLeagueMember)
    .where(and(eq(pickLeagueMember.leagueId, leagueId), eq(pickLeagueMember.userId, userId)))
    .returning({ id: pickLeagueMember.leagueId });
  if (!left.length) throw new NotFound();
  await deleteEmptyLeagues();
}

export type LeagueRow = {
  alias: string;
  me: boolean;
  /** The model, which plays every question of every league. */
  model: boolean;
  points: number;
  week: number;
  settled: number;
  /** Today's SquadLab challenge, if they have played it. */
  challenge: number | null;
};

export async function readLeague(userId: string, leagueId: string) {
  const [league] = await getDb().select().from(pickLeague).where(eq(pickLeague.id, leagueId));
  const members = league
    ? await getDb().select().from(pickLeagueMember).where(eq(pickLeagueMember.leagueId, leagueId))
    : [];
  // The same answer for a league that is not there and one you are not in.
  if (!members.some((m) => m.userId === userId)) throw new NotFound();

  await refreshPicks();
  const ids = members.map((m) => m.userId);
  // Everybody starts at zero the day the league is made, the model included.
  const start = league.createdAt;
  const weekAgo = new Date(Math.max(Date.now() - 7 * 86_400_000, start.getTime()));
  const [total, week, model, modelWeek, challenges] = await Promise.all([
    pointsSince(ids, start),
    pointsSince(ids, weekAgo),
    modelPointsSince(start),
    modelPointsSince(weekAgo),
    getDb().select({ userId: squadlabRun.userId, score: squadlabRun.challengeScore })
      .from(squadlabRun)
      .where(and(inArray(squadlabRun.userId, ids), eq(squadlabRun.challengeDay, gameDay()))),
  ]);
  const played = new Map(challenges.map((c) => [c.userId, c.score]));
  const rows: LeagueRow[] = members.map((m) => ({
    alias: m.alias,
    me: m.userId === userId,
    model: false,
    points: total.get(m.userId)?.points ?? 0,
    week: week.get(m.userId)?.points ?? 0,
    settled: total.get(m.userId)?.settled ?? 0,
    challenge: played.get(m.userId) ?? null,
  }));
  rows.push({
    alias: "Mundialytics", me: false, model: true,
    points: model.points, week: modelWeek.points, settled: model.settled, challenge: null,
  });
  rows.sort((a, b) => b.points - a.points || b.week - a.week || a.alias.localeCompare(b.alias));
  return { id: league.id, name: league.name, code: league.code, rows };
}
