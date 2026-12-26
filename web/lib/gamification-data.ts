import { and, desc, eq, inArray, like, ne, sql } from "drizzle-orm";

import {
  achievement,
  squadlabRun,
  userAchievement,
  userCard,
  userProgress,
} from "@/lib/db/app-schema";
import { getDb } from "@/lib/db/client";
import type { LeagueSeason, SquadSeason } from "@/lib/api";
import { modifierBonus, type ModifierCode } from "@/lib/modifiers";
import { gameDay, streaks, daysBefore } from "@/lib/picks";
import {
  detectAchievements,
  detectLeagueAchievements,
  levelFromXp,
  rewardsForLevel,
  xpForRun,
  xpProgress,
  ACHIEVEMENT_CATALOGUE,
  CHALLENGE_XP,
  streakXp,
  type Rewards,
} from "@/lib/gamification";

// ── Progress ────────────────────────────────────────────────────────────────

export type UserProgressData = {
  xp: number;
  level: number;
  xpInLevel: number;
  xpNeeded: number;
} & Rewards;

type Db = ReturnType<typeof getDb>;
/** The pool, or the transaction a caller is already in. */
type Executor = Db | Parameters<Parameters<Db["transaction"]>[0]>[0];

export async function readProgress(userId: string): Promise<UserProgressData> {
  const [row] = await getDb()
    .select({ xp: userProgress.xp })
    .from(userProgress)
    .where(eq(userProgress.userId, userId))
    .limit(1);

  const xp = row?.xp ?? 0;
  // From the XP, not the stored level: that one was computed with whatever curve
  // was in force the last time this person earned something.
  const level = levelFromXp(xp);
  const [xpInLevel, xpNeeded] = xpProgress(xp);
  const rewards = rewardsForLevel(level);

  return { xp, level, xpInLevel, xpNeeded, ...rewards };
}

async function ensureProgress(userId: string, db: Executor): Promise<void> {
  await db
    .insert(userProgress)
    .values({ userId, xp: 0, level: 1 })
    .onConflictDoNothing();
}

export async function addXp(
  userId: string, amount: number, db: Executor = getDb(),
): Promise<{ xp: number; level: number }> {
  await ensureProgress(userId, db);
  const [row] = await db
    .update(userProgress)
    .set({
      xp: sql`${userProgress.xp} + ${amount}`,
    })
    .where(eq(userProgress.userId, userId))
    .returning({ xp: userProgress.xp });

  const newXp = row?.xp ?? amount;
  const newLevel = levelFromXp(newXp);

  await db
    .update(userProgress)
    .set({ level: newLevel })
    .where(eq(userProgress.userId, userId));

  return { xp: newXp, level: newLevel };
}

// ── Achievements ────────────────────────────────────────────────────────────

export type UserAchievementRow = {
  code: string;
  name: string;
  description: string;
  points: number;
  category: string;
  icon: string;
  hidden: number;
  awardedAt: string | null;
};

export async function readAchievements(userId: string): Promise<UserAchievementRow[]> {
  await ensureCatalogue();
  const rows = await getDb()
    .select({
      code: achievement.code,
      name: achievement.name,
      description: achievement.description,
      points: achievement.points,
      category: achievement.category,
      icon: achievement.icon,
      hidden: achievement.hidden,
      awardedAt: userAchievement.awardedAt,
    })
    .from(achievement)
    .leftJoin(
      userAchievement,
      and(
        eq(userAchievement.code, achievement.code),
        eq(userAchievement.userId, userId),
      ),
    )
    .orderBy(desc(achievement.points));

  return rows.map((r) => ({
    ...r,
    awardedAt: r.awardedAt?.toISOString() ?? null,
  }));
}

export async function awardAchievements(
  userId: string,
  codes: string[],
): Promise<{ newCodes: string[]; xpEarned: number }> {
  if (!codes.length) return { newCodes: [], xpEarned: 0 };

  // The award references the catalogue row, so an unseeded database would
  // refuse it and the run would lose its XP with it.
  await ensureCatalogue();

  const existing = await getDb()
    .select({ code: userAchievement.code })
    .from(userAchievement)
    .where(
      and(
        eq(userAchievement.userId, userId),
        inArray(userAchievement.code, codes),
      ),
    );

  const owned = new Set(existing.map((r) => r.code));
  const newCodes = codes.filter((c) => !owned.has(c));
  if (!newCodes.length) return { newCodes: [], xpEarned: 0 };

  // Only what this call inserted pays: two runs finishing at once can both
  // find the same achievement missing.
  const inserted = await getDb()
    .insert(userAchievement)
    .values(newCodes.map((code) => ({ userId, code })))
    .onConflictDoNothing()
    .returning({ code: userAchievement.code });
  const awarded = inserted.map((row) => row.code);

  // Sum up XP from the catalogue
  const catalogue = new Map(ACHIEVEMENT_CATALOGUE.map((a) => [a.code, a.points]));
  const xpEarned = awarded.reduce((sum, c) => sum + (catalogue.get(c) ?? 0), 0);

  return { newCodes: awarded, xpEarned };
}

// ── Album ───────────────────────────────────────────────────────────────────

export type AlbumCard = {
  cardId: string;
  kind: string;
  display: string;
  position: string;
  overall: number;
  count: number;
  firstDraftedAt: string;
};

export async function readAlbum(userId: string): Promise<AlbumCard[]> {
  const rows = await getDb()
    .select()
    .from(userCard)
    .where(eq(userCard.userId, userId))
    .orderBy(desc(userCard.overall));

  return rows.map((r) => ({
    cardId: r.cardId,
    kind: r.kind,
    display: r.display,
    position: r.position,
    overall: r.overall,
    count: r.count,
    firstDraftedAt: r.firstDraftedAt.toISOString(),
  }));
}

export async function albumStats(userId: string): Promise<{
  total: number;
  actual: number;
  prime: number;
  icono: number;
  partido: number;
  premio: number;
}> {
  const [row] = await getDb()
    .select({
      total: sql<number>`count(*)`,
      actual: sql<number>`count(*) filter (where ${userCard.kind} = 'actual')`,
      prime: sql<number>`count(*) filter (where ${userCard.kind} = 'prime')`,
      icono: sql<number>`count(*) filter (where ${userCard.kind} = 'icono')`,
      partido: sql<number>`count(*) filter (where ${userCard.kind} = 'partido')`,
      premio: sql<number>`count(*) filter (where ${userCard.kind} = 'premio')`,
    })
    .from(userCard)
    .where(eq(userCard.userId, userId));

  return {
    total: Number(row?.total ?? 0),
    actual: Number(row?.actual ?? 0),
    prime: Number(row?.prime ?? 0),
    icono: Number(row?.icono ?? 0),
    partido: Number(row?.partido ?? 0),
    premio: Number(row?.premio ?? 0),
  };
}

/** What an album has earned, special cards being its only goal. */
export async function albumAchievements(userId: string): Promise<string[]> {
  const { partido, premio } = await albumStats(userId);
  const codes: string[] = [];
  if (premio >= 1) codes.push("award_first");
  if (partido + premio >= 25) codes.push("special_25");
  // The catalogue's ids say what the award is; they are stable (see
  // scripts/build_squadlab_special_cards.py).
  const ballons = await getDb().$count(
    userCard, and(eq(userCard.userId, userId), like(userCard.cardId, "pre\\_bd\\_%")));
  if (ballons >= 1) codes.push("award_ballon");
  return codes;
}

export async function collectCards(
  userId: string,
  squad: Record<string, { player: string; kind: string; display: string; position: string; overall: number }>,
): Promise<void> {
  const cards = Object.values(squad);
  if (!cards.length) return;

  for (const card of cards) {
    await getDb()
      .insert(userCard)
      .values({
        userId,
        cardId: card.player,
        kind: card.kind,
        display: card.display,
        position: card.position,
        overall: Math.round(card.overall),
      })
      .onConflictDoUpdate({
        target: [userCard.userId, userCard.cardId],
        set: {
          count: sql`${userCard.count} + 1`,
          // Update display/overall if the card was rebuilt since last draft
          display: card.display,
          overall: Math.round(card.overall),
        },
      });
  }
}

// ── Profile stats (computed from runs) ──────────────────────────────────────

export type ProfileStats = {
  totalRuns: number;
  wins: number;
  winRate: number;
  bestStage: string | null;
  bestSquadRating: number | null;
  totalGoals: number;
  bestMatchGoals: number;
};

export async function readProfileStats(userId: string): Promise<ProfileStats> {
  const runs = await getDb()
    .select({
      status: squadlabRun.status,
      result: squadlabRun.result,
      squad: squadlabRun.squad,
    })
    .from(squadlabRun)
    .where(and(eq(squadlabRun.userId, userId), eq(squadlabRun.status, "finished")));

  let wins = 0;
  let bestStage: string | null = null;
  let bestSquadRating: number | null = null;
  let totalGoals = 0;
  let bestMatchGoals = 0;

  const stageRank: Record<string, number> = {
    "Eliminado en la fase liga": 1,
    "Eliminado en fase de liga": 1,
    "Eliminated in league phase": 1,
    "Eliminado en playoff": 2,
    "Eliminated in play-off": 2,
    "Eliminado en octavos": 3,
    "Eliminated in R16": 3,
    "Eliminado en cuartos": 4,
    "Eliminated in QF": 4,
    "Eliminado en semifinales": 5,
    "Eliminated in SF": 5,
    "Finalista": 6,
    "Runner-up": 6,
    "Campeón": 7,
    "Champion": 7,
  };

  let bestStageRank = 0;

  for (const run of runs) {
    const result = run.result as SquadSeason | null;
    if (!result) continue;

    const isWin = result.champion === result.teamName;
    if (isWin) wins++;

    const rank = stageRank[result.stage] ?? 0;
    if (rank > bestStageRank) {
      bestStageRank = rank;
      bestStage = result.stage;
    }

    const squad = run.squad as Record<string, { overall: number }>;
    const cards = Object.values(squad);
    if (cards.length) {
      const avg = cards.reduce((a, c) => a + (c.overall ?? 0), 0) / cards.length;
      if (bestSquadRating === null || avg > bestSquadRating) {
        bestSquadRating = Math.round(avg * 10) / 10;
      }
    }

    for (const m of result.matches ?? []) {
      const home = m.home === result.teamName;
      const us = home ? m.homeGoals : m.awayGoals;
      totalGoals += us;
      if (us > bestMatchGoals) bestMatchGoals = us;
    }
  }

  return {
    totalRuns: runs.length,
    wins,
    winRate: runs.length > 0 ? Math.round((wins / runs.length) * 100) : 0,
    bestStage,
    bestSquadRating,
    totalGoals,
    bestMatchGoals,
  };
}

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

// ── Post-run hook ───────────────────────────────────────────────────────────

export type PostRunResult = {
  xpEarned: number;
  /** How that adds up; the zeros are left off the page. */
  parts: { run: number; modifiers: number; daily: number; achievements: number };
  newLevel: number;
  levelUp: boolean;
  newAchievements: string[];
  albumNew: number;
};

/**
 * Called after a run finishes. Awards XP, checks achievements, collects cards.
 * Returns the gamification outcome to show in the UI.
 */
export async function processFinishedRun(
  userId: string,
  runId: string,
  mode: string,
  result: SquadSeason | LeagueSeason,
  squad: Record<string, { player: string; kind: string; display: string; position: string; overall: number; league?: string }>,
  modifiers: ModifierCode[] = [],
): Promise<PostRunResult> {
  const oldProgress = await readProgress(userId);
  // The run's own mode, as saved -- not a field inside the result.
  const isLeague = mode === "league";

  // 1. Collect cards into the album
  await collectCards(userId, squad);

  // 2. Load the OTHER finished runs for collection achievements. This one is
  // already stored, and the detectors add it themselves: loading it too counted
  // it twice, so "10 runs" was awarded on the ninth.
  const allRunRows = await getDb()
    .select({ result: squadlabRun.result, squad: squadlabRun.squad })
    .from(squadlabRun)
    .where(
      and(
        eq(squadlabRun.userId, userId),
        eq(squadlabRun.status, "finished"),
        ne(squadlabRun.id, runId),
      ),
    );

  const allRuns = allRunRows
    .filter((r) => r.result)
    .map((r) => ({
      result: r.result as SquadSeason,
      squad: r.squad as Record<string, { player: string; kind: string; overall: number; league?: string }>,
    }));

  // 3. Detect achievements — route by mode
  const detected = isLeague
    ? detectLeagueAchievements(result as LeagueSeason, squad, allRuns)
    : detectAchievements(result as SquadSeason, squad, allRuns);
  let streakBonus = 0;
  if (mode === "daily") {
    detected.push("daily_first");
    if (result.champion === result.teamName) detected.push("daily_champion");
    const { current, best } = await challengeStreak(userId);
    streakBonus = streakXp(current);
    if (best >= 3) detected.push("daily_streak_3");
    if (best >= 7) detected.push("daily_streak_7");
    if (best >= 30) detected.push("daily_streak_30");
  }
  detected.push(...await albumAchievements(userId));
  const won = isLeague
    ? result.stage === "Campeón"
    : result.champion === result.teamName;
  const bonus = modifierBonus(modifiers);
  if (modifiers.length >= 2) detected.push("mods_first");
  if (won && bonus >= 75) detected.push("mods_champion");
  if (won && bonus >= 150) detected.push("mods_champion_150");
  const { newCodes, xpEarned: achievementXp } = await awardAchievements(userId, detected);

  // 4. Award XP (run + achievements)
  const runXp = xpForRun(result.stage, isLeague ? "league" : undefined);
  const modifierXp = Math.round((runXp * bonus) / 100);
  const dailyXp = mode === "daily" ? CHALLENGE_XP + streakBonus : 0;
  const totalXp = runXp + modifierXp + dailyXp + achievementXp;
  const { level: newLevel } = await addXp(userId, totalXp);

  // 5. Count newly collected cards (cards with count=1 that were just inserted)
  // Approximate — counts all cards with count=1, not just new ones.
  await getDb()
    .select({ count: sql<number>`count(*)` })
    .from(userCard)
    .where(and(eq(userCard.userId, userId), eq(userCard.count, 1)));

  return {
    xpEarned: totalXp,
    parts: { run: runXp, modifiers: modifierXp, daily: dailyXp, achievements: achievementXp },
    newLevel,
    levelUp: newLevel > oldProgress.level,
    newAchievements: newCodes,
    albumNew: 0, // The UI can show new card count from the response
  };
}

// ── Seed achievements ───────────────────────────────────────────────────────

let catalogueReady: Promise<void> | null = null;

/**
 * Bring the catalogue table in line with the code, once per process.
 *
 * It used to be a POST somebody had to remember after each deployment, and on a
 * database where nobody had, every award failed on its foreign key. A failure
 * is not remembered, so the next request tries again.
 */
function ensureCatalogue(): Promise<void> {
  catalogueReady ??= seedAchievements("es").catch((error) => {
    catalogueReady = null;
    throw error;
  });
  return catalogueReady;
}

export async function seedAchievements(locale: "es" | "en" = "es"): Promise<void> {
  const rows = ACHIEVEMENT_CATALOGUE.map((a) => ({
    code: a.code,
    name: locale === "es" ? a.nameEs : a.nameEn,
    description: locale === "es" ? a.descEs : a.descEn,
    points: a.points,
    category: a.category,
    icon: a.icon,
    hidden: a.hidden,
  }));

  for (const row of rows) {
    await getDb()
      .insert(achievement)
      .values(row)
      .onConflictDoUpdate({
        target: achievement.code,
        set: {
          name: row.name,
          description: row.description,
          points: row.points,
          category: row.category,
          icon: row.icon,
          hidden: row.hidden,
        },
      });
  }
}
