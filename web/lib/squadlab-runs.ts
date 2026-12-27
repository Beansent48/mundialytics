"use client";

import type { SquadPlayer } from "@/lib/api";
import type { Leaderboard } from "@/lib/challenge-data";
import type { ModifierCode } from "@/lib/modifiers";

/**
 * Saving a SquadLab run, from the browser.
 *
 * Nothing in SquadLab was stored before this: the component carried the draft
 * in React state and warned you on the way out that leaving would lose the
 * team. So this is not a storage swap like favourites — there was no first
 * backend. Signed out, that is still exactly what happens, because no page may
 * become sign-in-only; signed in, the draft and the tournament it becomes are
 * rows.
 *
 * Never through `lib/api.ts`: that caches under a shared `data` tag, and one
 * person's draft must never be served to another.
 */
export type RunSummary = {
  id: string;
  mode: string;
  seed: number;
  status: "in_progress" | "finished";
  stage: string | null;
  teamName: string | null;
  players: number;
  competition: string | null;
  engineFingerprint: string | null;
  createdAt: string;
  updatedAt: string;
};

export type SavedRun = {
  id: string;
  mode: string;
  seed: number;
  squad: Record<string, SquadPlayer>;
  rerolls: Record<string, number>;
  status: "in_progress" | "finished";
  result: unknown | null;
  competition?: string | null;
  modifiers: ModifierCode[];
  engineFingerprint: string | null;
  createdAt: string;
  updatedAt: string;
};

export type RunInput = {
  id: string;
  mode: string;
  seed: number;
  /**
   * The chosen cards by slot. The whole card, not just the name: the same
   * footballer is in the pool as an "actual", a "prime" and sometimes an
   * "icono", so a name alone would resume a draft showing one you never held.
   */
  squad: Record<string, SquadPlayer>;
  rerolls: Record<string, number>;
  /** A draft. Finishing goes through `finishRun`, which the server plays. */
  status: "in_progress";
  competition: string | null;
  modifiers: ModifierCode[];
};

/**
 * Finishing a run: the server plays the season from this lineup and keeps what
 * it played. The browser never sends a result, because XP and achievements are
 * awarded on it.
 */
export type FinishInput = Omit<RunInput, "status"> & {
  lineup: { xi: string[]; bench: string[] };
  replaced?: string;
  /** For a daily challenge: the day whose cards these are. */
  challengeDay?: string;
};

export type ChallengeStatus = {
  day: string;
  streak: number;
  played: { score: number; stage: string | null; rank: number; players: number } | null;
};

/** What anybody can see of the day's challenge. */
export type DailyChallenge = {
  day: string;
  modifiers: ModifierCode[];
  today: Leaderboard;
  yesterday: Leaderboard;
};

export async function loadDailyChallenge(): Promise<DailyChallenge | null> {
  try {
    const res = await fetch("/api/squadlab/daily", { cache: "no-store" });
    return res.ok ? ((await res.json()) as DailyChallenge) : null;
  } catch {
    return null;
  }
}

export async function loadChallenge(): Promise<ChallengeStatus | null> {
  try {
    const res = await fetch("/api/user/squadlab/daily", { cache: "no-store" });
    return res.ok ? ((await res.json()) as ChallengeStatus) : null;
  } catch {
    return null;
  }
}

const ENDPOINT = "/api/user/squadlab/runs";

/** A run id the browser mints, so a draft and the season it becomes are one row. */
export function mintRunId(): string {
  return crypto.randomUUID();
}

export async function listRuns(): Promise<RunSummary[]> {
  try {
    const res = await fetch(ENDPOINT, { cache: "no-store" });
    if (!res.ok) return [];
    return (await res.json()) as RunSummary[];
  } catch {
    return [];
  }
}

export async function loadRun(id: string): Promise<SavedRun | null> {
  try {
    const res = await fetch(`${ENDPOINT}/${encodeURIComponent(id)}`, {
      cache: "no-store",
    });
    if (!res.ok) return null;
    return (await res.json()) as SavedRun;
  } catch {
    return null;
  }
}

export type GamificationResult = {
  xpEarned: number;
  parts: { run: number; modifiers: number; daily: number; achievements: number };
  newLevel: number;
  levelUp: boolean;
  newAchievements: string[];
} | null;

export type SaveRunResult = {
  ok: boolean;
  gamification: GamificationResult;
};

/**
 * Save, and say whether it landed.
 *
 * The caller decides what a failure means. For an in-progress draft it means
 * nothing — the next edit saves again — which is why the autosave ignores it.
 * For a finished tournament it is worth telling the person, because that one
 * cannot be recreated by playing again.
 */
export async function saveRun(input: RunInput): Promise<SaveRunResult> {
  try {
    const res = await fetch(ENDPOINT, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(input),
      cache: "no-store",
    });
    if (!res.ok) return { ok: false, gamification: null };
    const body = await res.json();
    return { ok: true, gamification: body.gamification ?? null };
  } catch {
    return { ok: false, gamification: null };
  }
}

export type FinishRunResult<R> = {
  ok: boolean;
  result: R | null;
  gamification: GamificationResult;
};

/**
 * Play the season on the server and save it, in one request.
 *
 * `ok: false` means nothing was played or saved here; the caller can still
 * play the season directly, unsaved, so a database outage never stops the game.
 */
export async function finishRun<R>(input: FinishInput): Promise<FinishRunResult<R>> {
  try {
    const res = await fetch(ENDPOINT, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ ...input, status: "finished" }),
      cache: "no-store",
    });
    if (!res.ok) return { ok: false, result: null, gamification: null };
    const body = await res.json();
    if (!body.result) return { ok: false, result: null, gamification: null };
    return { ok: true, result: body.result as R, gamification: body.gamification ?? null };
  } catch {
    return { ok: false, result: null, gamification: null };
  }
}

export async function deleteRun(id: string): Promise<boolean> {
  try {
    const res = await fetch(`${ENDPOINT}/${encodeURIComponent(id)}`, {
      method: "DELETE",
      cache: "no-store",
    });
    return res.ok;
  } catch {
    return false;
  }
}
