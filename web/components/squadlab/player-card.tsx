"use client";

import { Info, Star, Trophy } from "lucide-react";
import { useTranslations } from "next-intl";
import { type CSSProperties, useEffect, useRef, useState } from "react";

import { PlayerStatsPanel } from "@/components/squadlab/player-stats-popover";
import { isSpecialEdition, useSpecialReason } from "@/components/squadlab/special";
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
    // Shorter on a phone, where the stats row is dropped: four defenders have
    // to fit across a 360px screen.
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
  roleWeights,
  substatLabels,
}: {
  player: SquadPlayer;
  onClick?: () => void;
  delay?: number;
  selected?: boolean;
  size?: "sm" | "md";
  /** All role formulas; when given (with labels) the card gets a stats popover. */
  roleWeights?: Record<string, Record<string, number>>;
  substatLabels?: Record<string, string>;
}) {
  const overall = Math.round(player.overall);
  const tier = tierOf(overall);
  const s = SIZE[size];
  const Tag = onClick ? "button" : "div";

  // A prime or an icon wears its own design, not the tier colour, so it never
  // reads as an ordinary current card. Primes also show their season on the face.
  const isPrime = player.kind === "prime";
  const isIcono = player.kind === "icono";
  // An award (trophy) or a match (star), with the tag that says which one.
  const special = isSpecialEdition(player.kind) ? player.special ?? null : null;
  const reason = useSpecialReason()(player);
  const SpecialIcon = player.kind === "premio" ? Trophy : Star;
  const kindClass = isPrime
    ? "mv-card-prime"
    : isIcono
      ? "mv-card-icono"
      : special
        ? `mv-card-${player.kind}`
        : `mv-card-${tier}`;
  const kindLabel = isPrime ? "PRIME" : isIcono ? "ICONO" : null;
  const aura = isIcono
    ? "#dfe6f2"
    : isPrime
      ? "#2fe0c6"
      : special ? (player.kind === "premio" ? "#ffcf4a" : "#3fd08a")
      : tier === "elite"
        ? "#8b5cff"
        : null;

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
      if (!wrapRef.current?.contains(e.target as Node)) setPinned(false);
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

  // A keeper's defensive axis *is* their shot-stopping, so showing both would
  // print the same number twice.
  const stats =
    player.position === "Goalkeeper"
      ? ([["GK", player.attack]] as const)
      : ([
          ["ATT", player.attack],
          ["DEF", player.defense],
          ["CRE", player.creation],
        ] as const);

  return (
    <span ref={wrapRef} className="relative block">
      {aura ? (
        <span
          aria-hidden
          className="mv-aura"
          style={
            { "--deal-delay": `${delay}ms`, "--aura": aura } as CSSProperties
          }
        />
      ) : null}
      <Tag
        type={onClick ? "button" : undefined}
        onClick={onClick}
        style={{ animationDelay: `${delay}ms` }}
        className={cn(
          "mv-card animate-deal text-left",
          kindClass,
          s.box,
          selected && "mv-card-selected",
        )}
      >
        <span className="flex items-start justify-between gap-1.5">
          <span className={cn("font-semibold leading-none", s.ovr, overall > 99 && "max-sm:text-[1.05rem] max-sm:tracking-tighter")}>{overall}</span>
          <span className="flex flex-col items-end gap-0.5">
            <span className="rounded-[5px] bg-black/15 px-1.5 py-0.5 text-[0.55rem] font-bold tracking-[0.06em]">
              {POSITION_ABBR[player.position] ??
                player.position.slice(0, 2).toUpperCase()}
            </span>
            {reason?.moment ? (
              // Its own scene says what kind of card it is; this says which one.
              <span
                className={cn(
                  "whitespace-nowrap pt-0.5 font-display text-[0.8rem] tracking-tight leading-none text-[#ffe9b8]",
                  size === "md" && "sm:text-[1.45rem] sm:tracking-normal",
                )}
              >
                {reason.moment.mark}
              </span>
            ) : special ? (
              <span className="flex items-center gap-0.5 whitespace-nowrap rounded-[5px] bg-black/25 px-1 py-0.5 text-[0.5rem] font-bold sm:px-1.5">
                <SpecialIcon className="size-2.5" fill="currentColor" aria-hidden />
                <abbr title={reason?.name} className="no-underline">{special.tag}</abbr>
                <span className="hidden sm:inline">{player.season}</span>
              </span>
            ) : null}
            {kindLabel ? (
              <span className="whitespace-nowrap rounded-[5px] bg-black/20 px-1 py-0.5 text-[0.5rem] font-bold tracking-[0.02em] sm:px-1.5 sm:tracking-[0.08em]">
                {/* On a phone the season alone: the word does not fit, and the
                    card's own design already says it is a prime. */}
                <span className={cn(isPrime && player.season && "sr-only sm:not-sr-only")}>
                  {kindLabel}
                </span>
                {isPrime && player.season ? ` ${player.season}` : ""}
              </span>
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

        {size === "md" ? (
          // Numbers, not bars. On a card this small a bar can only say "about
          // half", and the whole point of a rating is that it is a figure you
          // can compare across two cards side by side.
          <span className="mt-1.5 hidden items-center justify-between gap-1 border-t border-current/20 pt-1.5 sm:flex">
            {stats.map(([label, value]) => (
              <span key={label} className="flex items-baseline gap-0.5">
                <span className="text-[0.5rem] font-bold tracking-[0.04em] opacity-60">
                  {label}
                </span>
                <span className="text-[0.7rem] font-semibold leading-none">
                  {value == null ? "—" : Math.round(value)}
                </span>
              </span>
            ))}
          </span>
        ) : null}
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
            "absolute left-2 top-9 sm:bottom-[25px] sm:left-auto sm:right-1.5 sm:top-auto z-10 flex size-6 items-center justify-center rounded-full",
            "bg-black/45 text-white transition-colors hover:bg-black/70 sm:size-7",
            pinned ? "bg-black/70 ring-1 ring-white/50" : "",
          )}
        >
          <Info className="size-3.5" />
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
  onClick,
  active = false,
  delay = 0,
}: {
  label: string;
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
      <span className="text-[1.4rem] leading-none opacity-60">+</span>
      <span className="mt-1.5 text-[0.6rem] font-semibold uppercase tracking-[0.08em]">
        {label}
      </span>
    </button>
  );
}
