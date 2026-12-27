import type { SquadPlayer } from "@/lib/api";

/**
 * SquadLab's modifiers: rules somebody takes on for a run, each for extra XP.
 *
 * Only the cards decide whether a rule is kept, so the server can check every
 * one against the catalogue. That is why there is no "no re-rolls" here.
 *
 * What each pays comes from playing it: 45 drafts per rule, best squad allowed,
 * three Champions each. Without rules that averaged 203 XP a run; a bonus gives
 * back roughly what its rule took away (no icons 166, one per club 170, weak
 * bench 145, cap of 82 127, nobody over 88 103, cap of 79 94, only this
 * season's 93). The four that limit how good the squad is overlap almost
 * entirely, so only one of them can be chosen: paying for two would pay twice.
 */
export type ModifierCode =
  | "cap82" | "stars88" | "cap79" | "current" | "no_icons" | "clubs" | "bench70";

type Card = Pick<SquadPlayer, "kind" | "overall" | "team">;
type Rule = {
  /** Extra XP on the run's own, in percent. */
  bonus: number;
  /** One of these at most. */
  level?: true;
  /** For rules each card keeps or breaks on its own. */
  card?: (card: Card) => boolean;
  /** For averages: the most each may be. */
  cap?: { xi?: number; squad?: number; bench?: number };
};

export const MODIFIERS: Record<ModifierCode, Rule> = {
  cap82: { bonus: 75, level: true, cap: { xi: 82, squad: 82 } },
  stars88: { bonus: 100, level: true, card: (c) => Math.round(c.overall) <= 88 },
  cap79: { bonus: 150, level: true, cap: { xi: 79, squad: 79 } },
  current: { bonus: 150, level: true, card: (c) => c.kind === "actual" },
  no_icons: { bonus: 25, card: (c) => c.kind !== "icono" },
  clubs: { bonus: 25 },
  bench70: { bonus: 40, cap: { bench: 70 } },
};

export const MODIFIER_CODES = Object.keys(MODIFIERS) as ModifierCode[];

/** The modes they can be chosen in. The daily challenge brings its own. */
export const MODIFIER_MODES = ["draft", "sandbox", "league"];

export function averageOverall(cards: { overall: number }[]): number {
  return cards.reduce((sum, card) => sum + card.overall, 0) / Math.max(cards.length, 1);
}

/** "Only this season's cards" already leaves the icons out: it is not paid twice. */
const clash = (a: ModifierCode, b: ModifierCode) =>
  a !== b && Boolean((MODIFIERS[a].level && MODIFIERS[b].level)
    || (a === "current" && b === "no_icons") || (a === "no_icons" && b === "current"));

/** Known, not repeated and compatible with each other. */
export function validModifiers(codes: unknown): codes is ModifierCode[] {
  return Array.isArray(codes)
    && codes.every((c) => MODIFIER_CODES.includes(c))
    && new Set(codes).size === codes.length
    && !codes.some((a) => codes.some((b) => clash(a, b)));
}

/** The choice after pressing one: off if it was on, and its rivals out. */
export function toggleModifier(codes: ModifierCode[], code: ModifierCode): ModifierCode[] {
  if (codes.includes(code)) return codes.filter((c) => c !== code);
  return [...codes.filter((c) => !clash(c, code)), code];
}

export function modifierBonus(codes: ModifierCode[]): number {
  return codes.reduce((sum, code) => sum + MODIFIERS[code].bonus, 0);
}

/** Whether one card can be in a squad under these rules, whoever else is. */
export function allowsCard(codes: ModifierCode[], card: Card): boolean {
  return codes.every((code) => MODIFIERS[code].card?.(card) ?? true);
}

/** The rules a squad breaks. Also for half a squad: an average may still come down. */
export function brokenModifiers(codes: ModifierCode[], xi: Card[], bench: Card[]): ModifierCode[] {
  const squad = [...xi, ...bench];
  return codes.filter((code) => {
    const { card, cap } = MODIFIERS[code];
    if (card && !squad.every(card)) return true;
    if (code === "clubs") return new Set(squad.map((c) => c.team)).size < squad.length;
    const over = (cards: Card[], most?: number) => most !== undefined && averageOverall(cards) > most;
    return over(xi, cap?.xi) || over(squad, cap?.squad) || over(bench, cap?.bench);
  });
}

// ── The daily challenge ─────────────────────────────────────────────────────

const LEVELS = MODIFIER_CODES.filter((c) => MODIFIERS[c].level);
const OTHERS = MODIFIER_CODES.filter((c) => !MODIFIERS[c].level);
const PAIRS = LEVELS.flatMap((a) => OTHERS.filter((b) => !clash(a, b)).map((b) => [a, b]));

/** Small, and the same in every browser and on the server. */
function hash(text: string): number {
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) h = Math.imul(h ^ text.charCodeAt(i), 16777619) >>> 0;
  return h;
}

/**
 * The day's two rules, the same for everybody: one on how good the squad may be
 * and one on something else.
 *
 * Only rules that day's cards can keep. That is shown with a squad that keeps
 * them, so a day can miss a pair that was possible but never offer one that
 * was not.
 */
export function dailyModifiers(day: string, hands: Record<string, SquadPlayer[]>): ModifierCode[] {
  const order = PAIRS
    .map((pair) => ({ pair, at: hash(`${day}|${pair.join("+")}`) }))
    .sort((a, b) => a.at - b.at);
  return order.find(({ pair }) => possible(pair, hands))?.pair ?? [];
}

/** Looks for a squad under the rules: the lowest cards first, for the averages. */
function possible(codes: ModifierCode[], hands: Record<string, SquadPlayer[]>): boolean {
  const slots = Object.entries(hands)
    .map(([slot, cards]) => ({
      bench: slot.startsWith("B_"),
      cards: cards.filter((c) => allowsCard(codes, c)).sort((a, b) => a.overall - b.overall),
    }))
    // The slots with fewest choices first.
    .sort((a, b) => a.cards.length - b.cards.length);
  const chosen: { bench: boolean; card: SquadPlayer }[] = [];
  const clubs = new Set<string>();
  let tries = 0;
  const fill = (i: number): boolean => {
    if (i === slots.length) {
      const side = (bench: boolean) => chosen.filter((c) => c.bench === bench).map((c) => c.card);
      return brokenModifiers(codes, side(false), side(true)).length === 0;
    }
    for (const card of slots[i].cards) {
      if (++tries > 2000) return false;
      const repeats = codes.includes("clubs") && clubs.has(card.team);
      if (repeats) continue;
      chosen.push({ bench: slots[i].bench, card });
      clubs.add(card.team);
      if (fill(i + 1)) return true;
      chosen.pop();
      clubs.delete(card.team);
    }
    return false;
  };
  return fill(0);
}
