import { and, asc, eq, isNotNull, sql } from "drizzle-orm";

import { squadlabRun, userSettings } from "@/lib/db/app-schema";
import { getDb } from "@/lib/db/client";
import { challengeStreak } from "@/lib/gamification-data";

export type Leaderboard = {
  day: string;
  /** Everybody who played, named or not. */
  players: number;
  rows: { rank: number; name: string; stage: string; score: number; streak: number; me: boolean }[];
};

const TOP = 20;

/**
 * A day's table. Only people who chose a nickname are in it; the rest still
 * count for the ranks, so nobody named moves up because somebody is not.
 */
export async function readLeaderboard(day: string, userId: string | null): Promise<Leaderboard> {
  const played = and(eq(squadlabRun.challengeDay, day), eq(squadlabRun.status, "finished"));
  const ranked = getDb().$with("ranked").as(getDb()
    .select({
      userId: squadlabRun.userId,
      score: sql<number>`${squadlabRun.challengeScore}`.as("score"),
      stage: sql<string>`${squadlabRun.result} ->> 'stage'`.as("stage"),
      at: squadlabRun.createdAt,
      rank: sql<number>`(rank() over (order by ${squadlabRun.challengeScore} desc))::int`.as("rank"),
    }).from(squadlabRun).where(played));
  const [rows, players] = await Promise.all([
    getDb().with(ranked)
      .select({
        userId: ranked.userId, score: ranked.score, stage: ranked.stage, rank: ranked.rank,
        name: userSettings.nickname,
      })
      .from(ranked)
      .innerJoin(userSettings, eq(userSettings.userId, ranked.userId))
      .where(isNotNull(userSettings.nickname))
      .orderBy(asc(ranked.rank), asc(ranked.at)).limit(TOP),
    getDb().$count(squadlabRun, played),
  ]);
  const streaks = await Promise.all(rows.map((row) => challengeStreak(row.userId)));
  return {
    day, players,
    // The account's id stays here.
    rows: rows.map((row, i) => ({
      rank: row.rank, name: row.name!, stage: row.stage, score: row.score,
      streak: streaks[i].current, me: row.userId === userId,
    })),
  };
}
