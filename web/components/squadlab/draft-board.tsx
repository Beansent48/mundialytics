"use client";

import { ArrowLeftRight, ChevronLeft, ChevronRight } from "lucide-react";
import { useTranslations } from "next-intl";
import { type ReactNode, useState } from "react";

import { EmptyCard, PlayerCard } from "@/components/squadlab/player-card";
import type { SquadPlayer, SquadPool } from "@/lib/api";
import { averageOverall } from "@/lib/modifiers";

/** `bench` slots are the seven reserves; `dealIndex` seeds the server's deal
 *  (0-10 the eleven, 11-17 the bench) so no two slots are dealt alike. */
export type Slot = { position: string; index: number; key: string; bench: boolean; dealIndex: number };
export type Lineup = { xi: SquadPlayer[]; bench: SquadPlayer[] };

/** Attack at the top, keeper at the bottom — the way a formation is written. */
const PITCH_ROWS = ["Forward", "Midfielder", "Defender", "Goalkeeper"] as const;

export function buildSlots(
  slots: Record<string, number>,
  benchSlots: Record<string, number> = {},
): Slot[] {
  const out: Slot[] = [];
  let n = 0;
  for (const position of PITCH_ROWS) {
    for (let i = 0; i < (slots[position] ?? 0); i++) {
      out.push({ position, index: i, key: `${position}_${i}`, bench: false, dealIndex: n });
      n += 1;
    }
  }
  // the bench, keeper first, as a matchday sheet lists it
  let b = 0;
  for (const position of [...PITCH_ROWS].reverse()) {
    for (let i = 0; i < (benchSlots[position] ?? 0); i++) {
      out.push({ position, index: i, key: `B_${position}_${i}`, bench: true, dealIndex: 11 + b });
      b += 1;
    }
  }
  return out;
}

/** "4-3-3" for an eleven, keeper left out, the way a formation is written. */
export function formationOf(xi: SquadPlayer[]): string {
  const n = (p: string) => xi.filter((x) => x.position === p).length;
  return `${n("Defender")}-${n("Midfielder")}-${n("Forward")}`;
}

/** The pitch and the bench while a team is being drafted. */
export function DraftBoard({
  slots, picks, openSlot, onOpen, roleWeights, substatLabels,
}: {
  slots: Slot[];
  picks: Record<string, SquadPlayer>;
  openSlot: string | null;
  onOpen: (slot: string | null) => void;
  roleWeights: SquadPool["roleWeights"];
  substatLabels: SquadPool["substatLabels"];
}) {
  const t = useTranslations("squadlab");
  return (
    <>
      <div className="mv-pitch mt-8 px-4 py-6 sm:px-8 sm:py-9">
        <div className="relative flex flex-col gap-5">
          {PITCH_ROWS.map((position, rowIndex) => {
            const row = slots.filter((s) => s.position === position && !s.bench);
            if (!row.length) return null;
            return (
              <div
                key={position}
                className="mx-auto flex w-full max-w-[42rem] justify-center gap-2 sm:gap-3"
              >
                {row.map((slot, i) => {
                  const p = picks[slot.key];
                  const delay = rowIndex * 90 + i * 70;
                  return (
                    <div key={slot.key} className="w-[4.9rem] sm:w-[7rem]">
                      {p ? (
                        <PlayerCard
                          player={p}
                          delay={delay}
                          selected={openSlot === slot.key}
                          roleWeights={roleWeights}
                          substatLabels={substatLabels}
                          onClick={() =>
                            onOpen(openSlot === slot.key ? null : slot.key)
                          }
                        />
                      ) : (
                        <EmptyCard
                          label={t(`positionsShort.${position}`)}
                          name={t("chooseFor", { position: t(`positions.${position}`), n: slot.index + 1 })}
                          delay={delay}
                          active={openSlot === slot.key}
                          onClick={() =>
                            onOpen(openSlot === slot.key ? null : slot.key)
                          }
                        />
                      )}
                    </div>
                  );
                })}
              </div>
            );
          })}
        </div>
      </div>

      <div className="mt-4 rounded-[var(--radius-card)] border border-border bg-surface px-4 py-4 sm:px-6">
        <p className="text-[0.62rem] font-semibold uppercase tracking-[0.13em] text-muted">
          {t("bench")}
        </p>
        <p className="mt-1 text-[0.78rem] text-dim">{t("benchLead")}</p>
        <div className="mt-3 grid grid-cols-4 gap-2 sm:grid-cols-7 sm:gap-3">
          {slots
            .filter((s) => s.bench)
            .map((slot, i) => {
              const p = picks[slot.key];
              return (
                <div key={slot.key}>
                  {p ? (
                    <PlayerCard
                      player={p}
                      delay={i * 50}
                      selected={openSlot === slot.key}
                      roleWeights={roleWeights}
                      substatLabels={substatLabels}
                      onClick={() =>
                        onOpen(openSlot === slot.key ? null : slot.key)
                      }
                    />
                  ) : (
                    <EmptyCard
                      label={t(`positionsShort.${slot.position}`)}
                          name={t("chooseFor", { position: t(`positions.${slot.position}`), n: slot.index + 1 })}
                      delay={i * 50}
                      active={openSlot === slot.key}
                      onClick={() =>
                        onOpen(openSlot === slot.key ? null : slot.key)
                      }
                    />
                  )}
                </div>
              );
            })}
        </div>
      </div>
    </>
  );
}

/* ── The team sheet before kick-off ────────────────────────────────────────── */

/**
 * Your eleven and your bench, swappable. Tap a starter and a reserve (either
 * order) to swap them. A swap across lines is allowed when it leaves a real
 * formation — a defender for a forward turns 4-3-3 into 5-3-2 — and refused
 * when it would not (two keepers, six at the back).
 */
export function LineupEditor({
  lineup,
  setLineup,
  formations,
  roleWeights,
  substatLabels,
  onBack,
  onPlay,
  title,
  playLabel,
  error,
  meter,
  blocked = false,
}: {
  lineup: Lineup;
  setLineup: (l: Lineup) => void;
  formations: string[];
  roleWeights: SquadPool["roleWeights"];
  substatLabels: SquadPool["substatLabels"];
  onBack: () => void;
  onPlay: () => void;
  title: string;
  playLabel: string;
  error: string | null;
  /** Shown over the button: the run's rules, or the duel's clock. */
  meter?: (lineup: Lineup) => ReactNode;
  blocked?: boolean;
}) {
  const t = useTranslations("squadlab");
  const [picked, setPicked] = useState<{ group: "xi" | "bench"; i: number } | null>(null);
  const [refused, setRefused] = useState(false);

  const shape = formationOf(lineup.xi);
  const avg = Math.round(averageOverall(lineup.xi));

  function tap(group: "xi" | "bench", i: number) {
    setRefused(false);
    if (!picked || picked.group === group) {
      setPicked(picked && picked.group === group && picked.i === i ? null : { group, i });
      return;
    }
    const xiIdx = group === "xi" ? i : picked.i;
    const benchIdx = group === "bench" ? i : picked.i;
    const xi = lineup.xi.slice();
    const bench = lineup.bench.slice();
    const out = xi[xiIdx];
    xi[xiIdx] = bench[benchIdx];
    bench[benchIdx] = out;
    const keepers = xi.filter((p) => p.position === "Goalkeeper").length;
    if (keepers !== 1 || !formations.includes(formationOf(xi))) {
      setRefused(true);
      setPicked(null);
      return;
    }
    setLineup({ xi, bench });
    setPicked(null);
  }

  const card = (p: SquadPlayer, group: "xi" | "bench", i: number, delay: number) => (
    <PlayerCard
      player={p}
      delay={delay}
      selected={picked?.group === group && picked.i === i}
      roleWeights={roleWeights}
      substatLabels={substatLabels}
      onClick={() => tap(group, i)}
    />
  );

  return (
    <div>
      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={onBack}
          className="inline-flex h-9 items-center gap-2 rounded-[10px] border border-border px-3.5 text-[0.83rem] text-muted transition-colors hover:border-border-strong hover:text-text"
        >
          <ChevronLeft className="size-3.5" />
          {t("backToDraft")}
        </button>
        <span className="text-[0.8rem] text-dim">
          {t("formation", { f: shape })} · {t("sheetOverall")} {avg}
        </span>
      </div>

      <div className="mt-5 max-w-2xl">
        <p className="font-display text-[1.5rem] leading-tight">{title}</p>
        <p className="mt-1.5 flex items-start gap-2 text-[0.85rem] leading-relaxed text-muted">
          <ArrowLeftRight className="mt-0.5 size-4 shrink-0 text-brand" />
          {t("lineupLead")}
        </p>
      </div>

      <div className="mv-pitch mt-6 px-4 py-6 sm:px-8 sm:py-9">
        <div className="relative flex flex-col gap-5">
          {PITCH_ROWS.map((position, rowIndex) => {
            const row = lineup.xi
              .map((p, i) => ({ p, i }))
              .filter(({ p }) => p.position === position);
            if (!row.length) return null;
            return (
              <div
                key={position}
                className="mx-auto flex w-full max-w-[42rem] justify-center gap-2 sm:gap-3"
              >
                {row.map(({ p, i }, k) => (
                  <div key={p.player} className="w-[4.9rem] sm:w-[7rem]">
                    {card(p, "xi", i, rowIndex * 90 + k * 70)}
                  </div>
                ))}
              </div>
            );
          })}
        </div>
      </div>

      <div className="mt-4 rounded-[var(--radius-card)] border border-border bg-surface px-4 py-4 sm:px-6">
        <p className="text-[0.62rem] font-semibold uppercase tracking-[0.13em] text-muted">
          {t("bench")}
        </p>
        <div className="mt-3 grid grid-cols-4 gap-2 sm:grid-cols-7 sm:gap-3">
          {lineup.bench.map((p, i) => (
            <div key={p.player}>{card(p, "bench", i, i * 50)}</div>
          ))}
        </div>
      </div>

      {refused ? (
        <p className="mt-3 text-[0.83rem] text-negative">{t("invalidSwap")}</p>
      ) : null}

      {meter?.(lineup)}

      <div className="mt-8 flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={onPlay}
          disabled={blocked}
          className="disabled:pointer-events-none disabled:opacity-40 inline-flex h-12 items-center gap-2 rounded-[10px] bg-brand px-6 text-[0.95rem] font-medium text-brand-contrast transition-all duration-200 hover:bg-brand-hover"
        >
          {playLabel}
          <ChevronRight className="size-4" />
        </button>
      </div>
      {error ? <p className="mt-4 text-[0.85rem] text-negative">{error}</p> : null}
    </div>
  );
}
