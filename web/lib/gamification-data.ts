import { and, desc, eq, like, sql } from "drizzle-orm";

import {
  achievement,
  squadlabRun,
  userAchievement,
  userCard,
  userProgress,
  xpEvent,
} from "@/lib/db/app-schema";
import { getDb } from "@/lib/db/client";
import type { LeagueSeason, SquadSeason } from "@/lib/api";
import { modifierBonus, type ModifierCode } from "@/lib/modifiers";
import { challengeStreak, readCareer } from "@/lib/career-data";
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
  achievementProgress,
  reachedAchievements,
  type Rewards,
  type XpEntry,
  type XpSource,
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

/**
 * Pays, and writes down what for. Together or not at all: the ledger is what
 * the rankings add up and what the person is told they earned.
 */
export async function addXp(
  userId: string, entries: XpEntry[], db: Executor = getDb(),
): Promise<{ xp: number; level: number }> {
  const paid = entries.filter((e) => e.amount > 0);
  const amount = paid.reduce((sum, e) => sum + e.amount, 0);
  return db.transaction(async (tx) => {
    const [row] = await tx
      .insert(userProgress)
      .values({ userId, xp: amount, level: levelFromXp(amount) })
      .onConflictDoUpdate({
        target: userProgress.userId,
        set: { xp: sql`${userProgress.xp} + ${amount}` },
      })
      .returning({ xp: userProgress.xp });
    const level = levelFromXp(row.xp);
    await tx.update(userProgress).set({ level }).where(eq(userProgress.userId, userId));
    if (paid.length) {
      await tx.insert(xpEvent).values(
        paid.map(({ source, amount: xp, code }) => ({ userId, source, amount: xp, code: code ?? null })));
    }
    return { xp: row.xp, level };
  });
}

export type XpEventRow = XpEntry & { at: string };

/** The last payments, newest first. */
export async function readXpHistory(userId: string, limit = 25): Promise<XpEventRow[]> {
  const rows = await getDb().select().from(xpEvent)
    .where(eq(xpEvent.userId, userId)).orderBy(desc(xpEvent.id)).limit(limit);
  return rows.map((r) => ({
    source: r.source as XpSource, amount: r.amount, code: r.code ?? undefined,
    at: r.createdAt.toISOString(),
  }));
}

export type Rewarded = {
  /** What was earned since this was last asked, oldest first. */
  events: XpEntry[];
  /** The total now, all of that included. */
  xp: number;
};

/**
 * What this person has earned and not been told. Asking is what marks it as
 * told, in one statement, so two tabs never announce the same thing twice.
 */
export async function claimRewards(userId: string): Promise<Rewarded> {
  const claimed = await getDb().update(xpEvent).set({ seen: true })
    .where(and(eq(xpEvent.userId, userId), eq(xpEvent.seen, false)))
    .returning({ id: xpEvent.id, source: xpEvent.source, amount: xpEvent.amount, code: xpEvent.code });
  const { xp } = await readProgress(userId);
  return {
    events: claimed.sort((a, b) => a.id - b.id).map((e) => ({
      source: e.source as XpSource, amount: e.amount, code: e.code ?? undefined,
    })),
    xp,
  };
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
  /** For the ones that add up: how many of how many. */
  progress: { have: number; need: number } | null;
};

export async function readAchievements(userId: string): Promise<UserAchievementRow[]> {
  await ensureCatalogue();
  const progress = achievementProgress(await readCareer(userId));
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
    progress: progress[r.code] ?? null,
  }));
}

const POINTS = new Map(ACHIEVEMENT_CATALOGUE.map((a) => [a.code, a.points]));

/**
 * Gives the achievements in `codes`, plus every counted one already reached,
 * and pays for the ones that are new. Safe to call twice.
 */
export async function awardAchievements(
  userId: string,
  codes: string[],
): Promise<{ newCodes: string[]; xpEarned: number }> {
  // The award references the catalogue row, so an unseeded database would
  // refuse it and the run would lose its XP with it.
  await ensureCatalogue();
  const career = await readCareer(userId);
  const newCodes: string[] = [];
  let xpEarned = 0;

  // An achievement pays XP, XP can raise the level, and a level can be an
  // achievement: round again until nothing new comes out.
  let wanted = [...codes, ...reachedAchievements(career)];
  while (wanted.length) {
    // Sorted, so that two of these at once cannot lock each other out.
    const values = [...new Set(wanted)].sort().map((code) => ({ userId, code }));
    const paid = await getDb().transaction(async (tx) => {
      // Only what this call inserted pays: two runs finishing at once can both
      // find the same achievement missing.
      const inserted = await tx.insert(userAchievement).values(values)
        .onConflictDoNothing().returning({ code: userAchievement.code });
      if (!inserted.length) return null;
      const entries = inserted.map(({ code }): XpEntry => (
        { source: "achievement", amount: POINTS.get(code) ?? 0, code }));
      return { entries, ...(await addXp(userId, entries, tx)) };
    });
    if (!paid) break;
    newCodes.push(...paid.entries.map((e) => e.code!));
    xpEarned += paid.entries.reduce((sum, e) => sum + e.amount, 0);
    wanted = paid.level > career.level
      ? reachedAchievements({ ...career, level: paid.level }).filter((c) => !newCodes.includes(c))
      : [];
    career.level = paid.level;
  }
  return { newCodes, xpEarned };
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

/** What the award cards in an album have earned; how many there are is counted in readCareer. */
export async function albumAchievements(userId: string): Promise<string[]> {
  const { premio } = await albumStats(userId);
  const codes: string[] = [];
  if (premio >= 1) codes.push("award_first");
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

// ── Post-run hook ───────────────────────────────────────────────────────────

export type PostRunResult = {
  xpEarned: number;
  /** How that adds up; the zeros are left off the page. */
  parts: { run: number; modifiers: number; daily: number; achievements: number };
  newLevel: number;
  levelUp: boolean;
  newAchievements: string[];
};

/**
 * Called after a run finishes. Awards XP, checks achievements, collects cards.
 * Returns the gamification outcome to show in the UI.
 */
export async function processFinishedRun(
  userId: string,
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

  // 2. Detect achievements — route by mode. The ones that take many runs are
  // counted by awardAchievements, with this one already stored.
  const detected = isLeague
    ? detectLeagueAchievements(result as LeagueSeason, squad)
    : detectAchievements(result as SquadSeason, squad);
  let streakBonus = 0;
  if (mode === "daily") {
    detected.push("daily_first");
    if (result.champion === result.teamName) detected.push("daily_champion");
    streakBonus = streakXp((await challengeStreak(userId)).current);
  }
  detected.push(...await albumAchievements(userId));
  const won = isLeague
    ? result.stage === "Campeón"
    : result.champion === result.teamName;
  const bonus = modifierBonus(modifiers);
  if (modifiers.length >= 2) detected.push("mods_first");
  if (won && bonus >= 75) detected.push("mods_champion");
  if (won && bonus >= 150) detected.push("mods_champion_150");

  // 3. Pay: the run first, so that what it adds up to counts for the rest
  const runXp = xpForRun(result.stage, isLeague ? "league" : undefined);
  const modifierXp = Math.round((runXp * bonus) / 100);
  const dailyXp = mode === "daily" ? CHALLENGE_XP + streakBonus : 0;
  await addXp(userId, [
    { source: "run", amount: runXp },
    { source: "modifiers", amount: modifierXp },
    { source: "daily", amount: dailyXp },
  ]);
  const { newCodes, xpEarned: achievementXp } = await awardAchievements(userId, detected);
  const { level: newLevel } = await readProgress(userId);

  return {
    xpEarned: runXp + modifierXp + dailyXp + achievementXp,
    parts: { run: runXp, modifiers: modifierXp, daily: dailyXp, achievements: achievementXp },
    newLevel,
    levelUp: newLevel > oldProgress.level,
    newAchievements: newCodes,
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
