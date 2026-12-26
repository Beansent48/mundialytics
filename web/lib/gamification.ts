import type { LeagueSeason, SquadSeason } from "@/lib/api";

// ── Levels ──────────────────────────────────────────────────────────────────

/**
 * XP required to go from level N to N+1.
 *
 * It was 300·N, which put level 10 some 90 runs away and level 20 some 380.
 * Now a run is worth roughly a level at the start and level 20 is about 80. The
 * curve is lower everywhere, so nobody's level goes down with it.
 */
function xpForLevel(n: number): number {
  return 150 + 50 * n;
}

/** Total XP needed to reach a given level (cumulative). */
export function totalXpForLevel(level: number): number {
  if (level <= 1) return 0;
  return 150 * (level - 1) + 25 * (level - 1) * level;
}

/** The level a given amount of total XP corresponds to. */
export function levelFromXp(xp: number): number {
  let level = 1;
  while (xp >= totalXpForLevel(level + 1)) level++;
  return level;
}

/** XP progress within the current level, as [current, needed]. */
export function xpProgress(xp: number): [number, number] {
  const level = levelFromXp(xp);
  return [Math.max(0, xp) - totalXpForLevel(level), xpForLevel(level)];
}

// ── Level rewards ───────────────────────────────────────────────────────────

/** The ring around the level badge. Purely decorative, and only ever earned. */
export type Frame = "plain" | "bronze" | "silver" | "gold" | "emerald" | "diamond";

export type LevelReward = {
  level: number;
  titleKey?: string;
  /** Formations this level adds to the ones before it. */
  formations?: string[];
  maxRerolls?: number;
  frame?: Frame;
};

/**
 * What each level unlocks, in order. The profile page lists it from here, so
 * what is promised and what is given cannot drift apart. `maxRerolls` must not
 * exceed MAX_REROLLS in api/squadlab.py, which refuses the deal beyond it.
 */
export const LEVEL_REWARDS: LevelReward[] = [
  { level: 1, titleKey: "novice", formations: ["4-3-3", "4-4-2", "3-5-2"], maxRerolls: 3, frame: "plain" },
  { level: 2, formations: ["3-4-3"] },
  { level: 3, titleKey: "aspirant", frame: "bronze" },
  { level: 4, formations: ["5-3-2"] },
  { level: 5, titleKey: "competitor", formations: ["5-2-3"] },
  { level: 6, formations: ["4-5-1"] },
  { level: 7, titleKey: "strategist", frame: "silver" },
  { level: 8, maxRerolls: 4 },
  { level: 10, titleKey: "veteran", frame: "gold" },
  { level: 12, maxRerolls: 5 },
  { level: 15, titleKey: "legend", frame: "emerald" },
  { level: 20, titleKey: "master", frame: "diamond" },
  { level: 30, titleKey: "myth" },
];

export type Rewards = {
  titleKey: string;
  formations: string[];
  maxRerolls: number;
  frame: Frame;
};

export function rewardsForLevel(level: number): Rewards {
  const out: Rewards = { titleKey: "novice", formations: [], maxRerolls: 3, frame: "plain" };
  for (const reward of LEVEL_REWARDS) {
    if (reward.level > Math.max(level, 1)) break;
    if (reward.titleKey) out.titleKey = reward.titleKey;
    if (reward.formations) out.formations = [...out.formations, ...reward.formations];
    if (reward.maxRerolls) out.maxRerolls = reward.maxRerolls;
    if (reward.frame) out.frame = reward.frame;
  }
  return out;
}

// ── XP from a run ───────────────────────────────────────────────────────────

const STAGE_XP: Record<string, number> = {
  "Eliminado en fase de liga": 50,
  "Eliminated in league phase": 50,
  "Eliminado en playoff": 100,
  "Eliminated in play-off": 100,
  "Eliminado en octavos": 100,
  "Eliminated in R16": 100,
  "Eliminado en cuartos": 150,
  "Eliminated in QF": 150,
  "Eliminado en semifinales": 200,
  "Eliminated in SF": 200,
  "Finalista": 250,
  "Runner-up": 250,
  "Campeón": 350,
  "Champion": 350,
};

const LEAGUE_POSITION_XP: Record<string, number> = {
  "Campeón": 350, "Champion": 350,
  "Top 4": 200,
  "Europa": 150,
  "Mitad de tabla": 100, "Mid-table": 100,
  "Salvación": 75, "Survived": 75,
  "Descenso": 50, "Relegated": 50,
};

export function xpForRun(stage: string, mode?: string): number {
  if (mode === "league") return LEAGUE_POSITION_XP[stage] ?? 50;
  return STAGE_XP[stage] ?? 50;
}

export type Difficulty = "normal" | "hard" | "legend";

/**
 * How good a squad may be, and what holding back is worth.
 *
 * The caps come from playing elevens of each level through the Champions: at 85
 * they won it 17% of the time, at 82 2% (a third reached the quarters) and at 79
 * hardly ever (one in twenty reached them, a third fell in the league phase).
 */
export const DIFFICULTIES: Record<Difficulty, { cap: number | null; xp: number }> = {
  normal: { cap: null, xp: 1 },
  hard: { cap: 82, xp: 2 },
  legend: { cap: 79, xp: 3 },
};

/** The modes a difficulty can be chosen in: the challenge is one for everybody. */
export const DIFFICULTY_MODES = ["draft", "sandbox", "league"];

export function averageOverall(cards: { overall: number }[]): number {
  return cards.reduce((sum, card) => sum + card.overall, 0) / Math.max(cards.length, 1);
}

/**
 * Whether a squad fits a difficulty. Both the eleven and the whole squad have to:
 * with one of the two alone, the reserves would pay for the starters or would
 * come on better than them.
 */
export function fitsDifficulty(
  difficulty: Difficulty, xi: { overall: number }[], squad: { overall: number }[],
): boolean {
  const { cap } = DIFFICULTIES[difficulty];
  return cap === null || (averageOverall(xi) <= cap && averageOverall(squad) <= cap);
}

/** On top of the run's own XP, for playing the day's challenge. */
export const CHALLENGE_XP = 50;

const CHALLENGE_STAGES: Record<string, number> = {
  "Eliminado en playoff": 100,
  "Eliminado en octavos": 200,
  "Eliminado en cuartos": 300,
  "Eliminado en semifinales": 400,
  "Finalista": 500,
  "Campeón": 700,
};

/**
 * A daily challenge as one number, so that two of them can be compared.
 *
 * How far it went decides; the league-phase points and the goal difference only
 * separate people who went out in the same round (at most 24 points and, in
 * practice, some 50 goals, against 100 between rounds).
 */
export function challengeScore(result: SquadSeason): number {
  const own = result.leaguePhase?.find((row) => row.isSquad);
  const extra = (own?.points ?? 0) * 3 + (own?.goalDiff ?? 0);
  return (CHALLENGE_STAGES[result.stage] ?? 0) + Math.max(0, Math.min(99, extra));
}

// ── Achievement detection ───────────────────────────────────────────────────

export type AchievementCode = string;

type Squad = Record<string, { player: string; kind: string; overall: number; team?: string; league?: string; position?: string }>;

/**
 * Given a finished run's stored data, return the achievement codes it earns.
 * The caller intersects with what the user already has.
 */
export function detectAchievements(
  result: SquadSeason,
  squad: Squad,
  allRuns?: { result: SquadSeason; squad: Squad }[],
): AchievementCode[] {
  const codes: AchievementCode[] = [];
  const matches = result.matches ?? [];
  const teamName = result.teamName;
  const isChampion = Boolean(teamName) && result.champion === teamName;

  // ── Tournament ──
  if (isChampion) codes.push("cl_winner");
  if (result.stage === "Finalista" || result.stage === "Runner-up" || isChampion) {
    codes.push("cl_finalist");
  }
  // Reached SF = made it to at least SF
  const reachedSF = ["Finalista", "Runner-up", "Campeón", "Champion",
    "Eliminado en semifinales", "Eliminated in SF"].includes(result.stage);
  if (reachedSF) codes.push("cl_semifinalist");

  const koStages = new Set(["playoff", "r16", "qf", "sf", "final"]);
  const playedKO = matches.some((m) => koStages.has(m.stage));
  if (playedKO) codes.push("cl_knockout");

  // Unbeaten champion
  if (isChampion) {
    const lost = matches.some((m) => {
      const home = m.home === teamName;
      const us = home ? m.homeGoals : m.awayGoals;
      const them = home ? m.awayGoals : m.homeGoals;
      return us < them;
    });
    if (!lost) codes.push("cl_unbeaten");
  }

  // Comeback from 3+ down in a knockout tie
  const bracket = result.bracket;
  if (bracket) {
    for (const round of Object.values(bracket)) {
      for (const tie of round) {
        if (!tie.isSquad || tie.winner !== teamName) continue;
        // Check if squad was down 3+ after leg1
        const [a, b] = tie.leg1.split("-").map(Number);
        const squadIsA = tie.teamA === teamName;
        const leg1For = squadIsA ? a : b;
        const leg1Against = squadIsA ? b : a;
        if (leg1Against - leg1For >= 3) {
          codes.push("cl_comeback_tie");
          break;
        }
      }
    }
  }

  // ── Match ──
  for (const m of matches) {
    const home = m.home === teamName;
    const us = home ? m.homeGoals : m.awayGoals;
    const them = home ? m.awayGoals : m.homeGoals;

    if (us >= 5) codes.push("five_goals");
    if (us - them >= 4) codes.push("win_by_four");
    if (them === 0 && koStages.has(m.stage)) codes.push("clean_sheet_ko");

    // Comeback from 3+ behind in one match (checking events)
    if (m.events && us > them) {
      let running = 0;
      let maxDeficit = 0;
      for (const ev of m.events) {
        if (ev.type !== "goal") continue;
        const isUs = (home && ev.side === "home") || (!home && ev.side === "away");
        running += isUs ? 1 : -1;
        if (running < maxDeficit) maxDeficit = running;
      }
      if (maxDeficit <= -3) codes.push("comeback_match");
    }
  }

  // ── Squad ──
  const cards = Object.values(squad);
  const xi = cards.filter((_, i) => i < 11);
  const icons = cards.filter((c) => c.kind === "icono");

  if (icons.length >= 1) codes.push("draft_icon");
  if (icons.length >= 2) codes.push("draft_two_icons");

  const avgOverall = cards.reduce((a, c) => a + c.overall, 0) / Math.max(cards.length, 1);
  if (avgOverall >= 85) codes.push("squad_85");
  if (isChampion && avgOverall < 75) codes.push("giant_killer");

  // Mono-league: all XI from the same league
  if (xi.length === 11 && xi.every((c) => c.league)) {
    const leagues = new Set(xi.map((c) => c.league));
    if (leagues.size === 1) codes.push("mono_league");
  }

  // ── Collection (need all runs) ──
  if (allRuns) {
    const allSquads = [...allRuns.map((r) => r.squad), squad];
    const totalRuns = allSquads.length;
    if (totalRuns >= 10) codes.push("runs_10");
    if (totalRuns >= 50) codes.push("runs_50");
    if (totalRuns >= 100) codes.push("runs_100");

    const uniqueIcons = new Set<string>();
    for (const s of allSquads) {
      for (const c of Object.values(s)) {
        if (c.kind === "icono") uniqueIcons.add(c.player);
      }
    }
    if (uniqueIcons.size >= 10) codes.push("icons_10");

    const winFormations = new Set<string>();
    for (const r of allRuns) {
      if (r.result.champion === r.result.teamName) {
        const rXi = Object.values(r.squad).slice(0, 11);
        const f = formationFromXi(rXi);
        if (f) winFormations.add(f);
      }
    }
    // Check current run too
    if (isChampion) {
      const f = formationFromXi(xi);
      if (f) winFormations.add(f);
    }
    if (winFormations.size >= 5) codes.push("formations_5");

    const allLeagues = new Set<string>();
    for (const s of allSquads) {
      for (const c of Object.values(s)) {
        if (c.league) allLeagues.add(c.league);
      }
    }
    if (allLeagues.size >= 10) codes.push("leagues_10");
  }

  // Deduplicate
  return [...new Set(codes)];
}

export function detectLeagueAchievements(
  result: LeagueSeason,
  squad: Squad,
  allRuns?: { result: SquadSeason | LeagueSeason; squad: Squad }[],
): AchievementCode[] {
  const codes: AchievementCode[] = [];
  const matches = result.matches ?? [];
  const teamName = result.teamName;
  const isChampion = Boolean(teamName) && result.champion === teamName;

  if (isChampion) codes.push("league_champion");
  if (result.finalPosition <= 4) codes.push("league_top4");
  if (result.finalPosition <= 6) codes.push("league_europa");

  const squadRow = result.standings?.find((r) => r.isSquad);
  if (squadRow && squadRow.points >= 100) codes.push("league_100pts");

  const lost = matches.some((m) => {
    const home = m.home === teamName;
    const us = home ? m.homeGoals : m.awayGoals;
    const them = home ? m.awayGoals : m.homeGoals;
    return us < them;
  });
  if (isChampion && !lost) codes.push("league_unbeaten");

  // Golden boot: squad player is top scorer
  if (result.scorers.length > 0) {
    const topGoals = result.scorers[0].goals;
    const topSquad = result.scorers.find(
      (s) => s.isSquad && s.goals === topGoals,
    );
    if (topSquad) codes.push("league_golden_boot");
  }

  // 5 consecutive clean sheets
  let cleanStreak = 0;
  for (const m of matches) {
    const home = m.home === teamName;
    const them = home ? m.awayGoals : m.homeGoals;
    if (them === 0) {
      cleanStreak++;
      if (cleanStreak >= 5) { codes.push("league_clean_run"); break; }
    } else {
      cleanStreak = 0;
    }
  }

  // Survived: in the relegation places after matchday 30 and out of them at the
  // end. The bottom three go down whether the league has 18 teams or 20.
  const lastSafe = result.standings.length - 3;
  if (result.finalPosition <= lastSafe) {
    const md30Results = result.allResults.filter((r) => r.matchday <= 30);
    if (md30Results.length > 0) {
      const table = new Map(
        result.standings.map((row) => [row.team, { points: 0, diff: 0, goals: 0 }]),
      );
      for (const r of md30Results) {
        for (const [team, gf, ga] of [
          [r.home, r.homeGoals, r.awayGoals],
          [r.away, r.awayGoals, r.homeGoals],
        ] as [string, number, number][]) {
          const row = table.get(team);
          if (!row) continue;
          row.points += gf > ga ? 3 : gf === ga ? 1 : 0;
          row.diff += gf - ga;
          row.goals += gf;
        }
      }
      const sorted = [...table.entries()].sort(
        ([, a], [, b]) => b.points - a.points || b.diff - a.diff || b.goals - a.goals,
      );
      const pos30 = sorted.findIndex(([team]) => team === teamName) + 1;
      if (pos30 > lastSafe) codes.push("league_survived");
    }
  }

  // Five leagues achievement
  if (allRuns) {
    const leagueComps = new Set<string>();
    for (const r of allRuns) {
      const res = r.result as Record<string, unknown> | null;
      if (res?.mode === "league" && typeof res?.competition === "string") {
        leagueComps.add(res.competition);
      }
    }
    if (result.competition) leagueComps.add(result.competition);
    if (leagueComps.size >= 5) codes.push("five_leagues");
  }

  // Match-level achievements (shared with Champions)
  for (const m of matches) {
    const home = m.home === teamName;
    const us = home ? m.homeGoals : m.awayGoals;
    const them = home ? m.awayGoals : m.homeGoals;
    if (us >= 5) codes.push("five_goals");
    if (us - them >= 4) codes.push("win_by_four");
  }

  // Squad achievements (shared)
  const cards = Object.values(squad);
  const icons = cards.filter((c) => c.kind === "icono");
  if (icons.length >= 1) codes.push("draft_icon");
  if (icons.length >= 2) codes.push("draft_two_icons");
  const avgOverall = cards.reduce((a, c) => a + c.overall, 0) / Math.max(cards.length, 1);
  if (avgOverall >= 85) codes.push("squad_85");
  if (isChampion && avgOverall < 75) codes.push("giant_killer");

  // Collection achievements (shared)
  if (allRuns) {
    const allSquads = [...allRuns.map((r) => r.squad), squad];
    const totalRuns = allSquads.length;
    if (totalRuns >= 10) codes.push("runs_10");
    if (totalRuns >= 50) codes.push("runs_50");
    if (totalRuns >= 100) codes.push("runs_100");
    const uniqueIcons = new Set<string>();
    for (const s of allSquads) {
      for (const c of Object.values(s)) {
        if (c.kind === "icono") uniqueIcons.add(c.player);
      }
    }
    if (uniqueIcons.size >= 10) codes.push("icons_10");
  }

  return [...new Set(codes)];
}

function formationFromXi(
  xi: { position?: string }[],
): string | null {
  const n = (p: string) => xi.filter((x) => x.position === p).length;
  const d = n("Defender");
  const m = n("Midfielder");
  const f = n("Forward");
  if (d + m + f !== 10) return null;
  return `${d}-${m}-${f}`;
}

// ── Achievement catalogue ───────────────────────────────────────────────────

export const ACHIEVEMENT_CATEGORIES = [
  "tournament", "match", "squad", "collection", "picks", "daily", "duel",
] as const;
export type AchievementCategory = (typeof ACHIEVEMENT_CATEGORIES)[number];

export type AchievementDef = {
  code: string;
  nameEs: string;
  nameEn: string;
  descEs: string;
  descEn: string;
  points: number;
  category: AchievementCategory;
  icon: string;
  hidden: number;
};

export const ACHIEVEMENT_CATALOGUE: AchievementDef[] = [
  // ── Tournament ──
  { code: "cl_winner", nameEs: "Campeón", nameEn: "Champion", descEs: "Gana la Champions League", descEn: "Win the Champions League", points: 300, category: "tournament", icon: "trophy", hidden: 0 },
  { code: "cl_finalist", nameEs: "Finalista", nameEn: "Finalist", descEs: "Llega a la final", descEn: "Reach the final", points: 150, category: "tournament", icon: "medal", hidden: 0 },
  { code: "cl_semifinalist", nameEs: "Semifinalista", nameEn: "Semifinalist", descEs: "Llega a semifinales", descEn: "Reach the semifinals", points: 100, category: "tournament", icon: "target", hidden: 0 },
  { code: "cl_knockout", nameEs: "Fase eliminatoria", nameEn: "Knockout Stage", descEs: "Clasifícate para los octavos de final", descEn: "Qualify for the round of 16", points: 50, category: "tournament", icon: "swords", hidden: 0 },
  { code: "cl_unbeaten", nameEs: "Invicto", nameEn: "Unbeaten", descEs: "Gana la Champions sin perder un solo partido", descEn: "Win the Champions League without losing a single match", points: 500, category: "tournament", icon: "shield-check", hidden: 0 },
  { code: "cl_comeback_tie", nameEs: "Noche mágica", nameEn: "Magic Night", descEs: "Remonta una eliminatoria perdiendo 3+ goles en la ida", descEn: "Come back in a knockout tie after trailing 3+ goals on the first leg", points: 200, category: "tournament", icon: "flame", hidden: 1 },

  // ── Match ──
  { code: "five_goals", nameEs: "Goleada", nameEn: "Goal Fest", descEs: "Marca 5 o más goles en un partido", descEn: "Score 5 or more goals in a match", points: 150, category: "match", icon: "zap", hidden: 0 },
  { code: "win_by_four", nameEs: "Paseo", nameEn: "Walkover", descEs: "Gana un partido por 4 o más goles", descEn: "Win a match by 4 or more goals", points: 100, category: "match", icon: "chevrons-up", hidden: 0 },
  { code: "clean_sheet_ko", nameEs: "Muro", nameEn: "Clean Sheet", descEs: "Deja la portería a cero en una eliminatoria", descEn: "Keep a clean sheet in a knockout match", points: 75, category: "match", icon: "shield", hidden: 0 },
  { code: "comeback_match", nameEs: "Remontada", nameEn: "Comeback", descEs: "Remonta un 3-0 en contra y gana el partido", descEn: "Come back from 3-0 down and win the match", points: 200, category: "match", icon: "rotate-ccw", hidden: 1 },

  // ── Squad ──
  { code: "draft_icon", nameEs: "Leyenda en el equipo", nameEn: "A Legend Joins", descEs: "Draftea un ícono", descEn: "Draft an icon card", points: 100, category: "squad", icon: "star", hidden: 0 },
  { code: "draft_two_icons", nameEs: "Panteón", nameEn: "Pantheon", descEs: "Draftea 2 o más íconos en un mismo draft", descEn: "Draft 2 or more icons in the same draft", points: 200, category: "squad", icon: "sparkles", hidden: 0 },
  { code: "squad_85", nameEs: "Dream Team", nameEn: "Dream Team", descEs: "Plantilla con media de 85 o más", descEn: "Build a squad with 85+ average rating", points: 100, category: "squad", icon: "crown", hidden: 0 },
  { code: "giant_killer", nameEs: "Matagigantes", nameEn: "Giant Killer", descEs: "Gana la Champions con una plantilla de media menor a 75", descEn: "Win the Champions League with a squad averaging below 75", points: 500, category: "squad", icon: "siren", hidden: 1 },
  { code: "mono_league", nameEs: "Purista", nameEn: "Purist", descEs: "Titulares de una misma liga", descEn: "All 11 starters from the same league", points: 150, category: "squad", icon: "flag", hidden: 0 },

  // ── Collection ──
  { code: "runs_10", nameEs: "Habitual", nameEn: "Regular", descEs: "Juega 10 partidas de Draft", descEn: "Play 10 Draft runs", points: 100, category: "collection", icon: "repeat", hidden: 0 },
  { code: "runs_50", nameEs: "Adicto", nameEn: "Hooked", descEs: "Juega 50 partidas de Draft", descEn: "Play 50 Draft runs", points: 200, category: "collection", icon: "infinity", hidden: 0 },
  { code: "runs_100", nameEs: "Centenario", nameEn: "Centurion", descEs: "Juega 100 partidas de Draft", descEn: "Play 100 Draft runs", points: 500, category: "collection", icon: "gem", hidden: 0 },
  { code: "icons_10", nameEs: "Coleccionista", nameEn: "Collector", descEs: "Draftea 10 íconos distintos entre todas tus partidas", descEn: "Draft 10 different icons across all your runs", points: 200, category: "collection", icon: "library", hidden: 0 },
  { code: "formations_5", nameEs: "Camaleón", nameEn: "Chameleon", descEs: "Gana la Champions con 5 formaciones distintas", descEn: "Win the Champions League with 5 different formations", points: 300, category: "collection", icon: "layout-grid", hidden: 0 },
  { code: "leagues_10", nameEs: "Cosmopolita", nameEn: "Cosmopolitan", descEs: "Draftea jugadores de 10 ligas distintas", descEn: "Draft players from 10 different leagues", points: 150, category: "collection", icon: "globe", hidden: 0 },

  { code: "award_first", nameEs: "Con premio", nameEn: "Prize Winner", descEs: "Consigue una carta de premio", descEn: "Collect an award card", points: 100, category: "collection", icon: "award", hidden: 0 },
  { code: "award_ballon", nameEs: "Balón de Oro", nameEn: "Ballon d'Or", descEs: "Consigue una carta de Balón de Oro", descEn: "Collect a Ballon d'Or card", points: 300, category: "collection", icon: "trophy", hidden: 0 },
  { code: "special_25", nameEs: "Vitrina", nameEn: "Trophy Cabinet", descEs: "Reúne 25 cartas especiales distintas", descEn: "Collect 25 different special cards", points: 300, category: "collection", icon: "library", hidden: 0 },

  // ── Difficulty ──
  { code: "hard_champion", nameEs: "Con lo puesto", nameEn: "Doing More With Less", descEs: "Gana la Champions o una liga en difícil", descEn: "Win the Champions League or a league on hard", points: 300, category: "tournament", icon: "flame", hidden: 0 },
  { code: "legend_champion", nameEs: "Leyenda", nameEn: "Legend", descEs: "Gana la Champions o una liga en leyenda", descEn: "Win the Champions League or a league on legend", points: 750, category: "tournament", icon: "crown", hidden: 0 },

  // ── Duels ──
  { code: "duel_first", nameEs: "Primer duelo", nameEn: "First Duel", descEs: "Termina un duelo", descEn: "Finish a duel", points: 50, category: "duel", icon: "swords", hidden: 0 },
  { code: "duel_win", nameEs: "Gana la amistad", nameEn: "Friends No More", descEs: "Gana un duelo", descEn: "Win a duel", points: 100, category: "duel", icon: "medal", hidden: 0 },
  { code: "duel_wins_10", nameEs: "Invitación rechazada", nameEn: "Nobody Wants a Rematch", descEs: "Gana 10 duelos", descEn: "Win 10 duels", points: 300, category: "duel", icon: "trophy", hidden: 0 },

  // ── League mode ──
  { code: "league_champion", nameEs: "Campeón de liga", nameEn: "League Champion", descEs: "Gana una liga doméstica", descEn: "Win a domestic league", points: 300, category: "tournament", icon: "trophy", hidden: 0 },
  { code: "league_top4", nameEs: "Top 4", nameEn: "Top 4", descEs: "Termina en los 4 primeros de una liga", descEn: "Finish in the top 4 of a league", points: 100, category: "tournament", icon: "medal", hidden: 0 },
  { code: "league_europa", nameEs: "Puerta europea", nameEn: "European Place", descEs: "Clasifícate para competición europea", descEn: "Qualify for European competition", points: 75, category: "tournament", icon: "target", hidden: 0 },
  { code: "league_survived", nameEs: "Superviviente", nameEn: "Survivor", descEs: "Estando en descenso en la J30, te salvas", descEn: "Be in the relegation zone at MD30 and survive", points: 200, category: "tournament", icon: "heart-pulse", hidden: 1 },
  { code: "league_unbeaten", nameEs: "Invencible", nameEn: "Invincible", descEs: "Gana la liga sin perder un solo partido", descEn: "Win the league without losing a single match", points: 500, category: "tournament", icon: "shield-check", hidden: 0 },
  { code: "league_100pts", nameEs: "Centenario", nameEn: "The Centurion", descEs: "Consigue 100 o más puntos en una liga", descEn: "Reach 100 or more points in a league", points: 400, category: "tournament", icon: "star", hidden: 0 },
  { code: "league_golden_boot", nameEs: "Pichichi", nameEn: "Golden Boot", descEs: "Tu jugador es el máximo goleador de la liga", descEn: "Your player is the league's top scorer", points: 200, category: "tournament", icon: "award", hidden: 0 },
  { code: "league_clean_run", nameEs: "Muralla", nameEn: "Fortress", descEs: "Encadena 5 porterías a cero seguidas", descEn: "Keep 5 consecutive clean sheets", points: 150, category: "match", icon: "shield", hidden: 0 },
  { code: "five_leagues", nameEs: "Trotamundos", nameEn: "Globe-Trotter", descEs: "Juega las 5 grandes ligas", descEn: "Play all 5 major leagues", points: 200, category: "collection", icon: "map", hidden: 0 },

  // ── Daily prediction game (codes awarded in lib/picks-data.ts) ──
  { code: "picks_first", nameEs: "Primer pronóstico", nameEn: "First Call", descEs: "Ten tu primer pronóstico resuelto", descEn: "Have your first prediction settled", points: 25, category: "picks", icon: "crosshair", hidden: 0 },
  { code: "picks_exact", nameEs: "Clavado", nameEn: "Spot On", descEs: "Acierta el número exacto de goles, córners o tarjetas", descEn: "Get the exact number of goals, corners or cards", points: 100, category: "picks", icon: "target", hidden: 0 },
  { code: "picks_beat_model", nameEs: "Más listo que la máquina", nameEn: "Smarter Than the Machine", descEs: "Suma más puntos que el modelo en un día con 3 pronósticos o más", descEn: "Outscore the model on a day with 3 or more predictions", points: 150, category: "picks", icon: "cpu", hidden: 0 },
  { code: "picks_full_day", nameEs: "Pleno", nameEn: "Full House", descEs: "Puntúa en todos los partidos de un día con 5 o más", descEn: "Score on every match of a day with 5 or more", points: 300, category: "picks", icon: "sparkles", hidden: 0 },
  { code: "picks_streak_3", nameEs: "En racha", nameEn: "On a Roll", descEs: "Pronostica 3 días de juego seguidos", descEn: "Predict on 3 game days in a row", points: 50, category: "picks", icon: "flame", hidden: 0 },
  { code: "picks_streak_7", nameEs: "Constancia", nameEn: "Dedicated", descEs: "Pronostica 7 días de juego seguidos", descEn: "Predict on 7 game days in a row", points: 150, category: "picks", icon: "flame", hidden: 0 },
  { code: "picks_streak_30", nameEs: "Inquebrantable", nameEn: "Unbreakable", descEs: "Pronostica 30 días de juego seguidos", descEn: "Predict on 30 game days in a row", points: 500, category: "picks", icon: "flame", hidden: 0 },
  { code: "picks_50", nameEs: "Analista", nameEn: "Analyst", descEs: "50 pronósticos resueltos", descEn: "50 predictions settled", points: 100, category: "picks", icon: "repeat", hidden: 0 },
  { code: "picks_250", nameEs: "Oráculo", nameEn: "Oracle", descEs: "250 pronósticos resueltos", descEn: "250 predictions settled", points: 300, category: "picks", icon: "gem", hidden: 0 },

  // ── SquadLab's daily challenge ──
  { code: "daily_first", nameEs: "Reto aceptado", nameEn: "Challenge Accepted", descEs: "Juega tu primer reto diario", descEn: "Play your first daily challenge", points: 50, category: "daily", icon: "swords", hidden: 0 },
  { code: "daily_streak_7", nameEs: "Semana completa", nameEn: "Full Week", descEs: "Juega el reto diario 7 días seguidos", descEn: "Play the daily challenge 7 days in a row", points: 200, category: "daily", icon: "flame", hidden: 0 },
  { code: "daily_champion", nameEs: "Mismas cartas, otro final", nameEn: "Same Cards, Better Ending", descEs: "Gana la Champions en un reto diario", descEn: "Win the Champions League in a daily challenge", points: 300, category: "daily", icon: "crown", hidden: 0 },
];
