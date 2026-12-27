import { and, asc, eq, gte, inArray, isNotNull, isNull, lt, lte, or, sql } from "drizzle-orm";

import { api, type PickOutcomes, type PickSet } from "@/lib/api";
import { pickQuestion, userPick } from "@/lib/db/app-schema";
import { getDb } from "@/lib/db/client";
import { addXp, awardAchievements } from "@/lib/gamification-data";
import {
  basePoints,
  daysBefore,
  detectPickAchievements,
  gameDay,
  pickPoints,
  streaks,
  validAnswer,
  type Market,
  type PickStatus,
  type SettledPick,
} from "@/lib/picks";
import { BadRequest, NotFound } from "@/lib/user-route";

/**
 * The daily prediction game, server side.
 *
 * Nothing runs on a timer. Opening the game freezes the day's questions if
 * nobody had, and settles whatever has ended since the last time somebody
 * looked; both are guarded so that ten visitors at once do the work once.
 */

const MINUTE = 60_000;
/** How long the API is left alone after being asked. */
const ASK_EVERY = 5 * MINUTE;
/** A match is not worth asking about before it can have ended. */
const MATCH_LENGTH = 105 * MINUTE;
/** Postponed, or its corners never published: give up and call it void. */
const VOID_AFTER = 14 * 24 * 60 * MINUTE;

// ── The day's questions ─────────────────────────────────────────────────────

let askedAt = 0;
let nextDay: string | null = null;

async function syncQuestions(): Promise<void> {
  if (Date.now() - askedAt < ASK_EVERY) return;
  askedAt = Date.now();
  try {
    const upcoming = await api.picksUpcoming();
    nextDay = upcoming.next;
    for (const set of upcoming.sets) await freeze(set);
  } catch (error) {
    // The game still shows what is already in the database.
    askedAt = Date.now() - ASK_EVERY + 20_000;
    console.error("[picks] could not fetch the questions", error);
  }
}

async function freeze(set: PickSet): Promise<void> {
  await getDb().transaction(async (tx) => {
    // Two first visitors must not each store half of a different draw.
    await tx.execute(sql`select pg_advisory_xact_lock(hashtext(${`picks|${set.day}`}))`);
    const stored = await tx
      .select({ id: pickQuestion.id, kickoff: pickQuestion.kickoff, status: pickQuestion.status })
      .from(pickQuestion)
      .where(eq(pickQuestion.day, set.day));
    if (!stored.length) {
      await tx.insert(pickQuestion).values(set.questions.map((q) => ({
        id: `${set.day}/${q.fixture}`,
        day: set.day,
        fixture: q.fixture,
        competition: q.competition,
        competitionName: q.competitionName,
        slug: q.slug,
        home: q.home,
        away: q.away,
        kickoff: new Date(q.kickoff),
        market: q.market,
        featured: q.featured,
        modelAnswer: q.model.answer,
      })));
      return;
    }
    // Only the clock may still move: a match brought forward has to close earlier.
    const known = new Map(stored.map((q) => [q.id, q]));
    for (const q of set.questions) {
      const old = known.get(`${set.day}/${q.fixture}`);
      const kickoff = new Date(q.kickoff);
      if (old?.status === "open" && old.kickoff.getTime() !== kickoff.getTime()) {
        await tx.update(pickQuestion).set({ kickoff }).where(eq(pickQuestion.id, old.id));
      }
    }
  });
}

// ── Settlement ──────────────────────────────────────────────────────────────

async function settleDue(): Promise<void> {
  const now = Date.now();
  // Claiming the rows by stamping them is what keeps two requests from asking
  // about the same matches.
  const due = await getDb()
    .update(pickQuestion)
    .set({ checkedAt: new Date(now) })
    .where(and(
      eq(pickQuestion.status, "open"),
      lt(pickQuestion.kickoff, new Date(now - MATCH_LENGTH)),
      or(isNull(pickQuestion.checkedAt), lt(pickQuestion.checkedAt, new Date(now - ASK_EVERY))),
    ))
    .returning();
  if (!due.length) return;

  let results: PickOutcomes = {};
  const fixtures = [...new Set(due.map((q) => q.fixture))];
  for (let i = 0; i < fixtures.length; i += 50) {
    try {
      results = { ...results, ...(await api.picksResults(fixtures.slice(i, i + 50))) };
    } catch (error) {
      console.error("[picks] could not fetch the results", error);
      return;
    }
  }

  const players = new Set<string>();
  for (const question of due) {
    const actual = results[question.fixture]?.[question.market as Market];
    if (actual !== undefined) {
      for (const id of await settle(question, actual)) players.add(id);
    } else if (question.kickoff.getTime() < now - VOID_AFTER) {
      await getDb().update(pickQuestion).set({ status: "void" })
        .where(and(eq(pickQuestion.id, question.id), eq(pickQuestion.status, "open")));
    }
  }
  for (const userId of players) await awardFor(userId);
}

/** Close a question and pay everyone who answered it, all or nothing. */
async function settle(
  question: typeof pickQuestion.$inferSelect, actual: string,
): Promise<string[]> {
  const market = question.market as Market;
  return getDb().transaction(async (tx) => {
    const closed = await tx
      .update(pickQuestion)
      .set({
        status: "settled",
        actual,
        modelPoints: basePoints(market, question.modelAnswer, actual),
      })
      .where(and(eq(pickQuestion.id, question.id), eq(pickQuestion.status, "open")))
      .returning({ id: pickQuestion.id });
    if (!closed.length) return [];

    const picks = await tx
      .select({ userId: userPick.userId, answer: userPick.answer })
      .from(userPick)
      .where(eq(userPick.questionId, question.id))
      .orderBy(asc(userPick.userId));
    for (const pick of picks) {
      const points = pickPoints(market, pick.answer, actual, question.modelAnswer);
      await tx.update(userPick).set({ points }).where(and(
        eq(userPick.questionId, question.id), eq(userPick.userId, pick.userId),
      ));
      // A point is a point of experience, the same as in SquadLab.
      if (points > 0) await addXp(pick.userId, points, tx);
    }
    return picks.map((p) => p.userId);
  });
}

/** Every day that had questions, oldest first, up to today. */
async function playedDays(today: string): Promise<string[]> {
  const rows = await getDb()
    .selectDistinct({ day: pickQuestion.day })
    .from(pickQuestion)
    .where(lte(pickQuestion.day, today))
    .orderBy(asc(pickQuestion.day));
  return rows.map((r) => r.day);
}

async function historyOf(userId: string) {
  return getDb()
    .select({
      day: pickQuestion.day,
      market: pickQuestion.market,
      status: pickQuestion.status,
      actual: pickQuestion.actual,
      modelPoints: pickQuestion.modelPoints,
      answer: userPick.answer,
      points: userPick.points,
    })
    .from(userPick)
    .innerJoin(pickQuestion, eq(pickQuestion.id, userPick.questionId))
    .where(eq(userPick.userId, userId));
}

function settledOf(history: Awaited<ReturnType<typeof historyOf>>): SettledPick[] {
  return history.flatMap((p) =>
    p.status === "settled" && p.actual !== null
      ? [{
          day: p.day, market: p.market as Market, answer: p.answer, actual: p.actual,
          points: p.points ?? 0, modelPoints: p.modelPoints ?? 0,
        }]
      : []);
}

async function awardFor(userId: string): Promise<void> {
  const today = gameDay();
  const [history, days, finished] = await Promise.all([
    historyOf(userId),
    playedDays(today),
    getDb()
      .select({
        day: pickQuestion.day,
        settled: sql<number>`count(*) filter (where ${pickQuestion.status} = 'settled')::int`,
      })
      .from(pickQuestion)
      .groupBy(pickQuestion.day)
      .having(sql`count(*) filter (where ${pickQuestion.status} = 'open') = 0`),
  ]);
  const { best } = streaks(days, new Set(history.map((p) => p.day)), today);
  const { xpEarned } = await awardAchievements(userId, detectPickAchievements(
    settledOf(history), new Map(finished.map((d) => [d.day, d.settled])), best,
  ));
  if (xpEarned > 0) await addXp(userId, xpEarned);
}

/** Bring the game up to date. Called before anything of it is read. */
export async function refreshPicks(): Promise<void> {
  await syncQuestions();
  await settleDue();
}

// ── What the page reads ─────────────────────────────────────────────────────

export type PickView = {
  id: string;
  day: string;
  competition: string;
  competitionName: string;
  slug: string;
  home: string;
  away: string;
  kickoff: string;
  market: Market;
  featured: boolean;
  status: PickStatus;
  /** Kicked off, so nothing can be answered any more. */
  locked: boolean;
  /** The model's answer; null until kick-off, so nobody can just copy it. */
  modelAnswer: string | null;
  modelPoints: number | null;
  actual: string | null;
  answer: string | null;
  points: number | null;
};

export type PicksPage = {
  signedIn: boolean;
  /** The next days with questions, today first when it has any. */
  days: { day: string; questions: PickView[] }[];
  /** The next day with football when none of the days above is on the board. */
  nextDay: string | null;
  recent: { day: string; questions: PickView[] }[];
  stats: {
    points: number;
    /** The model's points on the same questions this person answered. */
    modelPoints: number;
    settled: number;
    streak: number;
    bestStreak: number;
  } | null;
};

function group(questions: PickView[]) {
  const days = new Map<string, PickView[]>();
  for (const q of questions) days.set(q.day, [...(days.get(q.day) ?? []), q]);
  return [...days].map(([day, list]) => ({ day, questions: list }));
}

export async function readPicks(userId: string | null): Promise<PicksPage> {
  await refreshPicks();
  const now = Date.now();
  const today = gameDay();
  const [rows, answers] = await Promise.all([
    getDb().select().from(pickQuestion)
      .where(gte(pickQuestion.day, daysBefore(today, 10)))
      .orderBy(asc(pickQuestion.kickoff), asc(pickQuestion.id)),
    userId
      ? getDb().select().from(userPick)
          .innerJoin(pickQuestion, eq(pickQuestion.id, userPick.questionId))
          .where(and(eq(userPick.userId, userId), gte(pickQuestion.day, daysBefore(today, 10))))
      : [],
  ]);
  const mine = new Map(answers.map((a) => [a.user_pick.questionId, a.user_pick]));
  const views = rows.map((q): PickView => {
    const locked = q.status !== "open" || q.kickoff.getTime() <= now;
    const pick = mine.get(q.id);
    return {
      id: q.id, day: q.day, competition: q.competition, competitionName: q.competitionName,
      slug: q.slug, home: q.home, away: q.away, kickoff: q.kickoff.toISOString(),
      market: q.market as Market, featured: q.featured, status: q.status as PickStatus, locked,
      modelAnswer: locked ? q.modelAnswer : null,
      modelPoints: q.modelPoints, actual: q.actual,
      answer: pick?.answer ?? null, points: pick?.points ?? null,
    };
  });

  let stats: PicksPage["stats"] = null;
  if (userId) {
    const [history, days] = await Promise.all([historyOf(userId), playedDays(today)]);
    const settled = settledOf(history);
    const { current, best } = streaks(days, new Set(history.map((p) => p.day)), today);
    stats = {
      points: settled.reduce((sum, p) => sum + p.points, 0),
      modelPoints: settled.reduce((sum, p) => sum + p.modelPoints, 0),
      settled: settled.length,
      streak: current,
      bestStreak: best,
    };
  }
  const days = group(views.filter((q) => q.day >= today));
  return {
    signedIn: userId !== null,
    days,
    nextDay: days.length ? null : nextDay,
    recent: group(views.filter((q) => q.day < today)).reverse(),
    stats,
  };
}

/** Save or change an answer. Refused from kick-off on, by the database's clock. */
export async function savePick(userId: string, questionId: string, answer: unknown) {
  return getDb().transaction(async (tx) => {
    const [question] = await tx
      .select({
        market: pickQuestion.market,
        open: sql<boolean>`${pickQuestion.status} = 'open' and ${pickQuestion.kickoff} > now()`,
      })
      .from(pickQuestion)
      .where(eq(pickQuestion.id, questionId))
      .for("share");
    if (!question) throw new NotFound();
    if (!question.open) throw new BadRequest("the match has started");
    if (!validAnswer(question.market as Market, answer)) {
      throw new BadRequest("that is not an answer to this question");
    }
    await tx.insert(userPick).values({ userId, questionId, answer })
      .onConflictDoUpdate({
        target: [userPick.userId, userPick.questionId],
        set: { answer, updatedAt: new Date() },
      });
    return { id: questionId, answer };
  });
}

/** Points per person over a stretch of matches, for the leagues' tables. */
export async function pointsSince(userIds: string[], since: Date) {
  if (!userIds.length) return new Map<string, { points: number; settled: number }>();
  const rows = await getDb()
    .select({
      userId: userPick.userId,
      points: sql<number>`coalesce(sum(${userPick.points}), 0)::int`,
      settled: sql<number>`count(*)::int`,
    })
    .from(userPick)
    .innerJoin(pickQuestion, eq(pickQuestion.id, userPick.questionId))
    .where(and(
      inArray(userPick.userId, userIds), isNotNull(userPick.points),
      gte(pickQuestion.kickoff, since),
    ))
    .groupBy(userPick.userId);
  return new Map(rows.map((r) => [r.userId, { points: r.points, settled: r.settled }]));
}

/** The model's own line in those tables: it answers every question. */
export async function modelPointsSince(since: Date) {
  const [row] = await getDb()
    .select({
      points: sql<number>`coalesce(sum(${pickQuestion.modelPoints}), 0)::int`,
      settled: sql<number>`count(*)::int`,
    })
    .from(pickQuestion)
    .where(and(eq(pickQuestion.status, "settled"), gte(pickQuestion.kickoff, since)));
  return row ?? { points: 0, settled: 0 };
}
