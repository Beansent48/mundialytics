import { useSyncExternalStore } from "react";

import type { Rewarded } from "@/lib/gamification-data";

/**
 * What the account has just earned, for whatever wants to show it.
 *
 * The server keeps the list (a match can be settled by somebody else's visit),
 * so nothing here is told what was won: a page says "now is a good moment" and
 * the toasts ask. That is what lets SquadLab wait for the final whistle instead
 * of giving the result away.
 */
export type Batch = Rewarded & { id: number };

type State = { xp: number | null; batches: Batch[] };

const EMPTY: State = { xp: null, batches: [] };
let state = EMPTY;
let nextId = 1;
/** Whose rewards these are: an answer for the account before is thrown away. */
let session = 0;
const listeners = new Set<() => void>();

function set(next: State) {
  state = next;
  for (const listener of listeners) listener();
}

export function useRewards(): State {
  return useSyncExternalStore(
    (listener) => { listeners.add(listener); return () => { listeners.delete(listener); }; },
    () => state,
    () => EMPTY,
  );
}

export async function claimRewards(): Promise<void> {
  const mine = session;
  try {
    const res = await fetch("/api/user/rewards", { method: "POST", cache: "no-store" });
    if (!res.ok || mine !== session) return;
    const body = (await res.json()) as Rewarded;
    if (mine !== session) return;
    set({
      xp: body.xp,
      batches: body.events.length ? [...state.batches, { ...body, id: nextId++ }] : state.batches,
    });
  } catch {
    // Still unseen on the server; the next visit gets it.
  }
}

/** For the end of a game. Achievements can land a moment after the result. */
export function announceRewards(): void {
  void claimRewards();
  setTimeout(() => void claimRewards(), 4000);
}

export function dismissBatch(id: number): void {
  set({ ...state, batches: state.batches.filter((b) => b.id !== id) });
}

export function forgetRewards(): void {
  session++;
  set(EMPTY);
}
