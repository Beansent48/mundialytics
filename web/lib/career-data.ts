import { and, eq, inArray, lte, or, sql } from "drizzle-orm";

import {
  pickQuestion, squadlabDuel, squadlabRun, userCard, userPick, userProgress,
} from "@/lib/db/app-schema";
import { getDb } from "@/lib/db/client";
import { formationFromXi, levelFromXp, startersOf, type Career } from "@/lib/gamification";
import { daysBefore, gameDay, streaks } from "@/lib/picks";

/** Calendar days in a row with the challenge played: it is there every day. */
export async function challengeStreak(userId: string): Promise<{ current: number; best: number }> {
  const rows = await getDb()
    .select({ day: squadlabRun.challengeDay })
    .from(squadlabRun)
    .where(and(eq(squadlabRun.userId, userId), eq(squadlabRun.mode, "daily")));
  const played = new Set(rows.flatMap((r) => r.day ?? []));
  if (!played.size) return { current: 0, best: 0 };
  const today = gameDay();
  const first = [...played].sort()[0];
  const days: string[] = [];
  for (let day = today; day >= first; day = daysBefore(day, 1)) days.unshift(day);
  return streaks(days, played, today);
}

/** Days in a row with a prediction, counting only the days that had matches. */
async function bestPicksStreak(userId: string): Promise<number> {
  const today = gameDay();
  const [days, played] = await Promise.all([
    getDb().selectDistinct({ day: pickQuestion.day }).from(pickQuestion)
      .where(lte(pickQuestion.day, today)).orderBy(pickQuestion.day),
    getDb().selectDistinct({ day: pickQuestion.day }).from(userPick)
      .innerJoin(pickQuestion, eq(pickQuestion.id, userPick.questionId))
      .where(eq(userPick.userId, userId)),
  ]);
  return streaks(days.map((d) => d.day), new Set(played.map((d) => d.day)), today).best;
}

type Card = { player: string; kind: string; league?: string; position?: string };

/** What an account has added up to, for the achievements that count things. */
export async function readCareer(userId: string): Promise<Career> {
  const db = getDb();
  const [progress, runs, [cards], daily, [picks], picksStreak, duelWins] = await Promise.all([
    db.select({ xp: userProgress.xp }).from(userProgress).where(eq(userProgress.userId, userId)),
    db.select({
      mode: squadlabRun.mode,
      competition: squadlabRun.competition,
      squad: squadlabRun.squad,
      won: sql<boolean>`coalesce(${squadlabRun.result} ->> 'champion'
        = ${squadlabRun.result} ->> 'teamName', false)`,
    }).from(squadlabRun)
      .where(and(eq(squadlabRun.userId, userId), eq(squadlabRun.status, "finished"))),
    db.select({
      all: sql<number>`count(*)::int`,
      special: sql<number>`(count(*) filter (where ${inArray(userCard.kind, ["partido", "premio"])}))::int`,
    }).from(userCard).where(eq(userCard.userId, userId)),
    challengeStreak(userId),
    db.select({
      settled: sql<number>`count(*)::int`,
      exact: sql<number>`(count(*) filter (where ${pickQuestion.market} <> 'result'
        and ${userPick.answer} = ${pickQuestion.actual}))::int`,
    }).from(userPick).innerJoin(pickQuestion, eq(pickQuestion.id, userPick.questionId))
      .where(and(eq(userPick.userId, userId), eq(pickQuestion.status, "settled"))),
    bestPicksStreak(userId),
    db.$count(squadlabDuel, or(
      and(eq(squadlabDuel.hostId, userId), sql`${squadlabDuel.result} ->> 'winner' = 'home'`),
      and(eq(squadlabDuel.guestId, userId), sql`${squadlabDuel.result} ->> 'winner' = 'away'`),
    )),
  ]);

  const icons = new Set<string>();
  const cardLeagues = new Set<string>();
  const formations = new Set<string>();
  for (const run of runs) {
    const squad = run.squad as Record<string, Card>;
    for (const card of Object.values(squad)) {
      if (card.kind === "icono") icons.add(card.player);
      if (card.league) cardLeagues.add(card.league);
    }
    const formation = run.won && run.mode !== "league" ? formationFromXi(startersOf(squad)) : null;
    if (formation) formations.add(formation);
  }
  return {
    level: levelFromXp(progress[0]?.xp ?? 0),
    runs: runs.length,
    titles: runs.filter((r) => r.won).length,
    icons: icons.size,
    formations: formations.size,
    cardLeagues: cardLeagues.size,
    leaguesPlayed: new Set(runs.flatMap((r) => (r.mode === "league" && r.competition) || [])).size,
    cards: cards.all,
    specials: cards.special,
    dailyStreak: daily.best,
    picks: picks.settled,
    exact: picks.exact,
    picksStreak,
    duelWins,
  };
}
