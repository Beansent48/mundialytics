"use client";

import { Goal, Hand, Handshake, Info, Star, Trophy, type LucideIcon } from "lucide-react";
import { useTranslations } from "next-intl";
import { type CSSProperties, useEffect, useRef, useState } from "react";

import { PlayerStatsPanel } from "@/components/squadlab/player-stats-popover";
import { designOf, isSpecialEdition, rarityOf, useSpecialReason } from "@/components/squadlab/special";
import type { SquadPlayer } from "@/lib/api";
import { cn } from "@/lib/utils";

/**
 * Rating tiers.
 *
 * The thresholds are read off the pool itself: 90+ is the handful of players
 * everybody recognises, 85+ the ones you would build around, 80+ solid, the
 * rest squad filler. Four bands is the most a reader can hold at a glance —
 * six would be a legend to memorise rather than a colour to feel.
 *
 * Pass the *rounded* overall, the one printed on the card: 84.6 shows as 85, and
 * a silver 85 sitting beside a gold 85 reads as a rendering fault.
 */
export function tierOf(overall: number) {
  if (overall >= 90) return "elite";
  if (overall >= 85) return "gold";
  if (overall >= 80) return "silver";
  return "bronze";
}

const POSITION_ABBR: Record<string, string> = {
  Goalkeeper: "GK",
  Defender: "DF",
  Midfielder: "MF",
  Forward: "FW",
};

/** The light behind a card; the kinds that have none are not worth a pause. */
const AURA: Record<string, string | undefined> = {
  elite: "#8b5cff",
  prime: "#2fe0c6",
  icono: "#e3c069",
  liga: "#8fb4e8",
  premio: "#ffcf4a",
  bd: "#ffcf4a",
  partido: "#3fd08a",
};

const AWARD_ICON: Record<string, LucideIcon | undefined> = {
  BD: Trophy,
  GS: Goal,
  EA: Handshake,
  YT: Hand,
  TS: Goal,
  TA: Handshake,
  GG: Hand,
};

/** Every card is the same size, whatever the name — a taller Lucas Vázquez
 *  would break the formation the pitch is trying to draw. */
const SIZE = {
  sm: {
    box: "h-[6.6rem]",
    ovr: "text-[1.3rem]",
    name: "text-[0.72rem]",
    team: "text-[0.58rem]",
  },
  md: {
    // Shorter on a phone: four defenders have to fit across a 360px screen.
    box: "h-[7rem] sm:h-[8.6rem]",
    ovr: "text-[1.45rem] sm:text-[1.75rem]",
    name: "text-[0.76rem] sm:text-[0.84rem]",
    team: "text-[0.6rem] sm:text-[0.64rem]",
  },
} as const;

export function PlayerCard({
  player,
  onClick,
  delay = 0,
  selected = false,
  size = "md",
  dealt = false,
  roleWeights,
  substatLabels,
}: {
  player: SquadPlayer;
  onClick?: () => void;
  delay?: number;
  selected?: boolean;
  size?: "sm" | "md";
  /** Just dealt by chance, so a good card gets its moment. */
  dealt?: boolean;
  /** All role formulas; when given (with labels) the card gets a stats popover. */
  roleWeights?: Record<string, Record<string, number>>;
  substatLabels?: Record<string, string>;
}) {
  const overall = Math.round(player.overall);
  const tier = tierOf(overall);
  const s = SIZE[size];
  const mark = cn(
    "whitespace-nowrap pt-0.5 font-display text-[0.8rem] leading-none tracking-tight",
    size === "md" && "sm:text-[1.45rem] sm:tracking-normal",
  );
  const Tag = onClick ? "button" : "div";

  // Anything but a current card wears its own design, not the tier colour, so it
  // never reads as an ordinary one.
  const special = isSpecialEdition(player.kind) ? player.special ?? null : null;
  const reason = useSpecialReason()(player);
  const AwardIcon = special ? AWARD_ICON[special.tag] : undefined;
  const design = player.kind === "actual" ? tier : designOf(player);
  const aura = AURA[design];
  // What a lucky deal looks like: light for a good card, rays for the rarest.
  const rare = player.kind === "icono" || (special !== null && rarityOf(special.tag) !== "rare");

  const t = useTranslations("squadlab");
  const canInspect = !!substatLabels && !!roleWeights;
  const wrapRef = useRef<HTMLSpanElement>(null);
  const btnRef = useRef<HTMLButtonElement>(null);
  const [anchor, setAnchor] = useState<DOMRect | null>(null);
  const [pinned, setPinned] = useState(false);
  // Click, never hover. On the pitch the cards sit 70px apart and a 300px panel
  // covers the next one, so a passing cursor kept opening stats nobody asked
  // for -- and on a touch screen there is no hover to leave, either.
  const open = canInspect && pinned && anchor != null;

  const capture = () => {
    if (wrapRef.current) setAnchor(wrapRef.current.getBoundingClientRect());
  };

  // An open popover closes on the next click outside the card, or on Escape,
  // which hands the focus back to the button that opened it.
  useEffect(() => {
    if (!pinned) return;
    const onDown = (e: PointerEvent) => {
      const at = e.target as Element;
      // The panel lives in the body, outside the card: touching it to scroll a
      // long story used to close it.
      if (!wrapRef.current?.contains(at) && !at.closest("[data-stats-panel]")) setPinned(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setPinned(false);
        btnRef.current?.focus();
      }
    };
    document.addEventListener("pointerdown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [pinned]);

  return (
    <span
      ref={wrapRef}
      className="relative block"
      style={{ "--deal-delay": `${delay}ms`, "--aura": aura } as CSSProperties}
    >
      {aura ? <span aria-hidden className="mv-aura" /> : null}
      {dealt && rare ? <span aria-hidden className="mv-rays" /> : null}
      <Tag
        type={onClick ? "button" : undefined}
        onClick={onClick}
        style={{ animationDelay: `${delay}ms` }}
        className={cn(
          "mv-card animate-deal text-left",
          `mv-card-${design}`,
          s.box,
          selected && "mv-card-selected",
        )}
      >
        <span className="flex items-start justify-between gap-1.5">
          <span className={cn("font-semibold leading-none", s.ovr, overall > 99 && "max-sm:text-[1.05rem] max-sm:tracking-tighter")}>{overall}</span>
          <span className="flex flex-col items-end gap-1 pt-0.5">
            <span className="text-[0.6rem] font-bold leading-none tracking-[0.06em] opacity-80">
              {POSITION_ABBR[player.position] ??
                player.position.slice(0, 2).toUpperCase()}
            </span>
            {/* One mark under the position: which moment, which award, which season. */}
            {reason?.moment ? (
              <span className={cn(mark, "text-[#ffe9b8]")}>{reason.moment.mark}</span>
            ) : AwardIcon ? (
              <>
                <AwardIcon className={cn("mt-0.5 size-4", size === "md" && "sm:size-5")} aria-hidden />
                <span className="sr-only">{reason?.name} {player.season}</span>
              </>
            ) : player.kind === "prime" ? (
              <span className={mark}>
                <span className="sr-only">Prime </span>{player.season}
              </span>
            ) : player.kind === "icono" ? (
              <>
                <Star className={cn("mt-0.5 size-3.5 text-[#b8892b]", size === "md" && "sm:size-4")} fill="currentColor" aria-hidden />
                <span className="sr-only">Icono</span>
              </>
            ) : null}
          </span>
        </span>

        <span
          className={cn(
            "mt-auto block w-full truncate font-semibold leading-tight",
            s.name,
          )}
        >
          {player.display}
        </span>
        <span className={cn("block w-full truncate opacity-70", s.team)}>
          {player.team}
        </span>

        {dealt && aura ? <span aria-hidden className="mv-shine" /> : null}
      </Tag>

      {canInspect ? (
        <button
          ref={btnRef}
          type="button"
          aria-label={pinned ? t("closeStats") : t("advancedStats")}
          aria-expanded={pinned}
          onClick={(e) => {
            e.stopPropagation();
            capture();
            setPinned((p) => !p);
          }}
          className={cn(
            // Above the bevel, not on it: .mv-card is clipped to a point at
            // 50% 100%, so the old bottom-1 right-1 sat in the cut-away corner.
            // On a phone it goes under the rating, where it covers no name.
            "absolute left-2 top-[2.05rem] sm:bottom-[19px] sm:left-auto sm:right-2 sm:top-auto z-10 flex size-6 items-center justify-center rounded-full",
            "group text-white",
          )}
        >
          {/* 24px to tap, 18 to look at: more would sit on the rating or the name. */}
          <span className={cn(
            "flex size-[1.125rem] items-center justify-center rounded-full bg-black/35 transition-colors group-hover:bg-black/70",
            pinned && "bg-black/70 ring-1 ring-white/50",
          )}>
            <Info className="size-3" aria-hidden />
          </span>
        </button>
      ) : null}

      {open ? (
        <PlayerStatsPanel
          player={player}
          roleWeights={roleWeights![player.role]}
          substatLabels={substatLabels!}
          anchor={anchor!}
        />
      ) : null}
    </span>
  );
}

export function EmptyCard({
  label,
  name,
  onClick,
  active = false,
  delay = 0,
}: {
  label: string;
  /** What a screen reader hears: "DEF" and a plus sign say little on their own. */
  name?: string;
  onClick?: () => void;
  active?: boolean;
  delay?: number;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      style={{ animationDelay: `${delay}ms` }}
      className={cn(
        "mv-card mv-card-empty animate-deal items-center justify-center",
        SIZE.md.box,
        active && "mv-card-selected",
      )}
    >
      <span aria-hidden className="text-[1.4rem] leading-none opacity-60">+</span>
      <span className="mt-1.5 text-[0.6rem] font-semibold uppercase tracking-[0.08em]">
        {label}
        {name ? <span className="sr-only"> · {name}</span> : null}
      </span>
    </button>
  );
}
