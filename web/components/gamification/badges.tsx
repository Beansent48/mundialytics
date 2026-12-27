"use client";

import {
  Award, ChevronsUp, Cpu, Crosshair, Crown, Flag, Flame, Gem, Globe, HeartPulse, Infinity,
  LayoutGrid, Library, Map as MapIcon, Medal, Repeat, RotateCcw, Shield, ShieldCheck, Siren,
  Sparkles, Star, Swords, Target, Trophy, Zap,
} from "lucide-react";
import { useLocale } from "next-intl";

import { ACHIEVEMENT_CATALOGUE, rewardsForLevel, type Frame, type Tier } from "@/lib/gamification";
import { cn } from "@/lib/utils";

const ICONS: Record<string, React.ElementType> = {
  trophy: Trophy, medal: Medal, target: Target, swords: Swords, "shield-check": ShieldCheck,
  flame: Flame, zap: Zap, "chevrons-up": ChevronsUp, shield: Shield, "rotate-ccw": RotateCcw,
  star: Star, sparkles: Sparkles, crown: Crown, siren: Siren, flag: Flag, repeat: Repeat,
  infinity: Infinity, gem: Gem, library: Library, "layout-grid": LayoutGrid, globe: Globe,
  cpu: Cpu, crosshair: Crosshair, award: Award, map: MapIcon, "heart-pulse": HeartPulse,
};

export function AchievementIcon({ name, className }: { name: string; className?: string }) {
  const Icon = ICONS[name] ?? Trophy;
  return <Icon className={className} aria-hidden />;
}

// The names come from the catalogue in the page's own language: the database
// row holds whichever one it was seeded in.
const CATALOGUE = new Map(ACHIEVEMENT_CATALOGUE.map((a) => [a.code, a]));

export function useAchievement() {
  const en = useLocale() === "en";
  return (code: string) => {
    const def = CATALOGUE.get(code);
    return def
      ? { ...def, name: en ? def.nameEn : def.nameEs, description: en ? def.descEn : def.descEs }
      : null;
  };
}

/** The medal behind an achievement's icon, by what it is worth. */
export const TIER_MEDAL: Record<Tier, string> = {
  bronze: "bg-linear-to-br from-orange-300 to-orange-700 text-orange-950",
  silver: "bg-linear-to-br from-slate-100 to-slate-400 text-slate-800",
  gold: "bg-linear-to-br from-amber-200 to-amber-500 text-amber-950",
  platinum: "bg-linear-to-br from-cyan-100 via-sky-300 to-violet-400 text-slate-900",
};

const FRAMES: Record<Frame, string> = {
  plain: "border-brand",
  bronze: "border-orange-700",
  silver: "border-slate-400",
  gold: "border-amber-400",
  emerald: "border-emerald-500 shadow-[0_0_14px_rgba(16,185,129,0.45)]",
  diamond: "border-cyan-300 shadow-[0_0_18px_rgba(103,232,249,0.6)]",
  ruby: "border-rose-500 shadow-[0_0_18px_rgba(244,63,94,0.55)]",
};

export function LevelBadge({ level, size = "md", className }: {
  level: number;
  size?: "sm" | "md" | "lg";
  className?: string;
}) {
  return (
    <span className={cn(
      "flex shrink-0 items-center justify-center rounded-full bg-bg-elevated font-bold tabular-nums text-brand",
      size === "sm" && "size-7 border-2 text-[0.72rem]",
      size === "md" && "size-11 border-[3px] text-[1rem]",
      size === "lg" && "size-16 border-[3px] text-[1.4rem]",
      FRAMES[rewardsForLevel(level).frame], className,
    )}>
      {level}
    </span>
  );
}

export function XpBar({ value, max, label, className }: {
  value: number; max: number; label: string; className?: string;
}) {
  return (
    <div
      role="progressbar" aria-label={label} aria-valuemin={0} aria-valuemax={max}
      aria-valuenow={Math.round(value)}
      className={cn("h-2 overflow-hidden rounded-full bg-surface-3", className)}
    >
      <div className="h-full rounded-full bg-brand"
        style={{ width: `${max ? Math.min(100, (value / max) * 100) : 100}%` }} />
    </div>
  );
}
