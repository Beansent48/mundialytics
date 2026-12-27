import { sql, type SQL } from "drizzle-orm";

import {
  pickQuestion, squadlabDuel, userPick, userProgress, userSettings, xpEvent,
} from "@/lib/db/app-schema";
import { getDb } from "@/lib/db/client";
import { levelFromXp, rewardsForLevel, type Frame } from "@/lib/gamification";

export const BOARDS = ["xp", "picks", "duels"] as const;
export type Board = (typeof BOARDS)[number];
export const PERIODS = ["week", "month", "all"] as const;
export type Period = (typeof PERIODS)[number];

export type RankingRow = {
  rank: number;
  name: string;
  score: number;
  level: number;
  frame: Frame;
  titleKey: string;
  me: boolean;
};

export type Ranking = {
  /** Everybody with a score, named or not. */
  players: number;
  rows: RankingRow[];
  /** Where the person asking is, in the rows or not; null without a score. */
  me: { rank: number; score: number; named: boolean } | null;
};

const TOP = 50;

/** From Monday, or from the 1st, on Madrid's clock like the rest of the games. */
function since(column: SQL | typeof xpEvent.createdAt, period: Period): SQL {
  if (period === "all") return sql`true`;
  return sql`${column} >= date_trunc(${period}, now() at time zone 'Europe/Madrid') at time zone 'Europe/Madrid'`;
}

/** Each board as (user_id, score). */
function scores(board: Board, period: Period): SQL {
  if (board === "picks") {
    return sql`select ${userPick.userId} as user_id, sum(${userPick.points})::int as score
      from ${userPick} join ${pickQuestion} on ${pickQuestion.id} = ${userPick.questionId}
      where ${since(sql`${pickQuestion.kickoff}`, period)} group by 1`;
  }
  if (board === "duels") {
    return sql`select case when ${squadlabDuel.result} ->> 'winner' = 'home'
        then ${squadlabDuel.hostId} else ${squadlabDuel.guestId} end as user_id, count(*)::int as score
      from ${squadlabDuel}
      where ${squadlabDuel.status} = 'finished' and ${since(sql`${squadlabDuel.finishedAt}`, period)}
      group by 1`;
  }
  // The total and not the ledger's sum: it began after some had been playing.
  if (period === "all") {
    return sql`select ${userProgress.userId} as user_id, ${userProgress.xp} as score from ${userProgress}`;
  }
  return sql`select ${xpEvent.userId} as user_id, sum(${xpEvent.amount})::int as score
    from ${xpEvent} where ${since(xpEvent.createdAt, period)} group by 1`;
}

/**
 * Only people who chose a nickname are shown. The rest still count for the
 * ranks, so nobody named moves up because somebody is not.
 */
export async function readRanking(
  board: Board, period: Period, userId: string | null,
): Promise<Ranking> {
  const { rows } = await getDb().execute<{
    rank: number; score: number; name: string | null; xp: number; me: boolean; players: number;
  }>(sql`
    with scores as (${scores(board, period)}),
    ranked as (
      select user_id, score, (rank() over (order by score desc))::int as rank,
        (count(*) over ())::int as players
      from scores where score > 0
    )
    select r.rank, r.score, r.players, s.nickname as name, coalesce(p.xp, 0) as xp,
      coalesce(r.user_id = ${userId}::text, false) as me
    from ranked r
      left join ${userSettings} s on s.user_id = r.user_id
      left join ${userProgress} p on p.user_id = r.user_id
    where s.nickname is not null or r.user_id = ${userId}::text
    order by r.rank, lower(s.nickname)
  `);
  const mine = rows.find((r) => r.me);
  const [{ players }] = rows.length
    ? rows
    : (await getDb().execute<{ players: number }>(sql`
        select count(*)::int as players from (${scores(board, period)}) s where score > 0`)).rows;
  return {
    players,
    // The accounts' ids stay here.
    rows: rows.filter((r) => r.name !== null).slice(0, TOP).map((r) => {
      const level = levelFromXp(r.xp);
      const { frame, titleKey } = rewardsForLevel(level);
      return { rank: r.rank, name: r.name!, score: r.score, level, frame, titleKey, me: r.me };
    }),
    me: mine ? { rank: mine.rank, score: mine.score, named: mine.name !== null } : null,
  };
}
