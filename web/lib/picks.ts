/**
 * The rules of the daily prediction game, and nothing else: no database, no
 * network. The server scores with these and the page explains with them.
 */
export type Market = "result" | "goals" | "corners" | "cards";
export type PickStatus = "open" | "settled" | "void";

export const RESULTS = ["home", "draw", "away"] as const;

/** Points by how far off a number was: exact, one off, two off… */
export const NUMBER_POINTS: Record<Exclude<Market, "result">, number[]> = {
  goals: [40, 15],
  cards: [40, 25, 10],
  corners: [40, 30, 20, 10],
};
export const RESULT_POINTS = 25;
/** On top, for being closer than the model was. */
export const BEAT_BONUS = 10;

/** The highest answer accepted; also where the stepper on the page stops. */
export const MAX_ANSWER: Record<Exclude<Market, "result">, number> = {
  goals: 15,
  cards: 20,
  corners: 30,
};

export function validAnswer(market: Market, answer: unknown): answer is string {
  if (typeof answer !== "string") return false;
  if (market === "result") return (RESULTS as readonly string[]).includes(answer);
  return /^\d{1,2}$/.test(answer) && Number(answer) <= MAX_ANSWER[market]
    // One spelling per number: "07" and "7" are not two answers.
    && String(Number(answer)) === answer;
}

/** What an answer is worth by itself, bonus aside. */
export function basePoints(market: Market, answer: string, actual: string): number {
  if (market === "result") return answer === actual ? RESULT_POINTS : 0;
  return NUMBER_POINTS[market][Math.abs(Number(answer) - Number(actual))] ?? 0;
}

function error(market: Market, answer: string, actual: string): number {
  if (market === "result") return answer === actual ? 0 : 1;
  return Math.abs(Number(answer) - Number(actual));
}

/**
 * The points for one pick. The bonus needs the pick to score by itself: being
 * six corners out when the model was seven out is not beating anybody.
 */
export function pickPoints(
  market: Market, answer: string, actual: string, modelAnswer: string,
): number {
  const base = basePoints(market, answer, actual);
  const beat = error(market, answer, actual) < error(market, modelAnswer, actual);
  return base + (base > 0 && beat ? BEAT_BONUS : 0);
}

export type SettledPick = {
  day: string;
  market: Market;
  answer: string;
  actual: string;
  points: number;
  modelPoints: number;
};

/**
 * Achievement codes earned by everything settled so far.
 *
 * `daySizes` counts each finished day's questions; a day still being played is
 * left out, since neither "every match" nor "more than the model" is known.
 */
export function detectPickAchievements(
  settled: SettledPick[],
  daySizes: Map<string, number>,
  bestStreak: number,
): string[] {
  const codes: string[] = [];
  if (settled.length >= 1) codes.push("picks_first");
  if (settled.length >= 50) codes.push("picks_50");
  if (settled.length >= 250) codes.push("picks_250");
  if (settled.some((p) => p.market !== "result" && p.answer === p.actual)) codes.push("picks_exact");
  if (bestStreak >= 3) codes.push("picks_streak_3");
  if (bestStreak >= 7) codes.push("picks_streak_7");
  if (bestStreak >= 30) codes.push("picks_streak_30");

  const byDay = new Map<string, SettledPick[]>();
  for (const p of settled) byDay.set(p.day, [...(byDay.get(p.day) ?? []), p]);
  for (const [day, picks] of byDay) {
    const size = daySizes.get(day);
    if (!size) continue;
    const mine = picks.reduce((sum, p) => sum + p.points, 0);
    const model = picks.reduce((sum, p) => sum + p.modelPoints, 0);
    if (picks.length >= 3 && mine > model) codes.push("picks_beat_model");
    if (size >= 5 && picks.length === size && picks.every((p) => p.points > 0)) {
      codes.push("picks_full_day");
    }
  }
  return [...new Set(codes)];
}

/**
 * Consecutive game days played: the run still alive, and the best ever.
 *
 * `days` are the days that HAD questions, oldest first, so a week without
 * football breaks nothing. Today only counts once it has been played: until
 * then it is not a miss.
 */
export function streaks(
  days: string[], played: Set<string>, today: string,
): { current: number; best: number } {
  let current = 0;
  let best = 0;
  for (const day of days) {
    if (played.has(day)) best = Math.max(best, ++current);
    else if (day < today) current = 0;
  }
  return { current, best };
}

/** The day it is for the game, which runs on Madrid's clock. */
export function gameDay(at: Date = new Date()): string {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Europe/Madrid", year: "numeric", month: "2-digit", day: "2-digit",
  }).format(at);
}

/** Calendar days before, for a "YYYY-MM-DD". */
export function daysBefore(day: string, n: number): string {
  const d = new Date(`${day}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() - n);
  return d.toISOString().slice(0, 10);
}
