import type { DuelHands, DuelMatch, SquadPlayer } from "@/lib/api";

/**
 * The rules of a duel, apart from the database so that they can be tested and
 * so that the page can count with the same numbers as the server.
 */
export const DRAFT_MINUTES = 8;
/** For the whole draft, not per slot. */
export const DUEL_REROLLS = 3;
export const DUEL_XP = { win: 150, loss: 75 };
/** Two accounts can play each other all day long; past these there is no XP. */
export const PAID_DUELS_A_DAY = 3;
/** Fewer than this and the clock drafted the team, so there is no XP either. */
export const PICKS_FOR_XP = 11;

export type DuelDraft = {
  /** Card ids by slot. */
  picks: Record<string, string>;
  /** Rerolls spent by slot, which is also the hand that slot is showing. */
  rerolls: Record<string, number>;
  /** Set when its owner says they are done; nothing changes after. */
  lineup: { xi: string[]; bench: string[] } | null;
};

export const EMPTY_DRAFT: DuelDraft = { picks: {}, rerolls: {}, lineup: null };

const SHAPES = ["4-3-3", "4-4-2", "3-4-3", "3-5-2", "5-2-3", "5-3-2"];

export function rerollsLeft(draft: DuelDraft): number {
  return DUEL_REROLLS - Object.values(draft.rerolls).reduce((sum, n) => sum + n, 0);
}

/** The five cards a slot is showing. */
export function handOf(hands: DuelHands, draft: DuelDraft, slot: string): SquadPlayer[] {
  return hands[slot]?.[draft.rerolls[slot] ?? 0] ?? [];
}

/** The draft after a pick, or null when that card was not on the table. */
export function withPick(
  hands: DuelHands, draft: DuelDraft, slot: string, card: string,
): DuelDraft | null {
  if (draft.lineup || !handOf(hands, draft, slot).some((c) => c.player === card)) return null;
  return { ...draft, picks: { ...draft.picks, [slot]: card } };
}

/** The draft after changing a slot's hand: what was picked from it goes too. */
export function withReroll(hands: DuelHands, draft: DuelDraft, slot: string): DuelDraft | null {
  if (draft.lineup || !Object.hasOwn(hands, slot) || rerollsLeft(draft) <= 0) return null;
  const picks = { ...draft.picks };
  delete picks[slot];
  return { ...draft, picks, rerolls: { ...draft.rerolls, [slot]: (draft.rerolls[slot] ?? 0) + 1 } };
}

/** The cards a draft holds, by slot. */
export function pickedCards(hands: DuelHands, draft: DuelDraft): Record<string, SquadPlayer> {
  const out: Record<string, SquadPlayer> = {};
  for (const [slot, id] of Object.entries(draft.picks)) {
    const card = handOf(hands, draft, slot).find((c) => c.player === id);
    if (card) out[slot] = card;
  }
  return out;
}

/** The finished draft, or null when that is not a team made of what was picked. */
export function withLineup(
  hands: DuelHands, draft: DuelDraft, xi: string[], bench: string[],
): DuelDraft | null {
  const cards = new Map(Object.values(pickedCards(hands, draft)).map((c) => [c.player, c]));
  const all = [...xi, ...bench];
  if (draft.lineup || cards.size !== Object.keys(hands).length || xi.length !== 11
    || all.length !== cards.size || new Set(all).size !== all.length
    || !all.every((id) => cards.has(id))) return null;
  const n = (p: string) => xi.filter((id) => cards.get(id)?.position === p).length;
  const shape = `${n("Defender")}-${n("Midfielder")}-${n("Forward")}`;
  if (n("Goalkeeper") !== 1 || !SHAPES.includes(shape)) return null;
  return { ...draft, lineup: { xi, bench } };
}

/**
 * What takes the field when the clock runs out: empty slots get the worst card
 * they were showing, so walking away is never the way to draft best.
 */
export function closeDraft(hands: DuelHands, draft: DuelDraft): DuelDraft & {
  lineup: { xi: string[]; bench: string[] };
} {
  // Read against the hands, not trusted: the catalogue is rebuilt weekly, and a
  // duel left open over that would hold cards that are no longer dealt.
  const held = pickedCards(hands, draft);
  const picks = Object.fromEntries(Object.entries(held).map(([slot, c]) => [slot, c.player]));
  if (draft.lineup && Object.keys(held).length === Object.keys(hands).length) {
    return { ...draft, lineup: draft.lineup };
  }
  for (const slot of Object.keys(hands)) {
    picks[slot] ??= handOf(hands, draft, slot).at(-1)!.player;
  }
  const slots = Object.keys(hands);
  return {
    ...draft,
    picks,
    lineup: {
      xi: slots.filter((s) => !s.startsWith("B_")).map((s) => picks[s]),
      bench: slots.filter((s) => s.startsWith("B_")).map((s) => picks[s]),
    },
  };
}

export type DuelSide = "host" | "guest";

/** What is stored once it is played. The host is the home side. */
export type DuelResult = DuelMatch & {
  squads: { home: SquadPlayer[]; away: SquadPlayer[] };
  xp: { home: number; away: number };
};

export type DuelSummary = {
  id: string;
  code: string;
  status: "waiting" | "drafting" | "finished";
  rival: string | null;
  /** From the reader's side; null until it is played. */
  outcome: { won: boolean; score: string } | null;
  createdAt: string;
};

export type DuelView = {
  id: string;
  code: string;
  status: DuelSummary["status"];
  side: DuelSide;
  alias: string;
  rival: { alias: string; picked: number; ready: boolean } | null;
  /** Seconds left, counted by the server: a phone's clock can be minutes off. */
  secondsLeft: number | null;
  mine: DuelDraft;
  /** The hand each slot is showing. Absent from the light polls. */
  hands?: Record<string, SquadPlayer[]>;
  result: DuelResult | null;
};
