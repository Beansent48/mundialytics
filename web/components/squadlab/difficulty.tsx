"use client";

import { useTranslations } from "next-intl";

import type { SquadPlayer } from "@/lib/api";
import { averageOverall, DIFFICULTIES, type Difficulty } from "@/lib/gamification";
import { cn } from "@/lib/utils";

const LEVELS = Object.keys(DIFFICULTIES) as Difficulty[];

export function DifficultyPicker({ value, onChange }: {
  value: Difficulty;
  onChange: (difficulty: Difficulty) => void;
}) {
  const t = useTranslations("squadlab.difficulty");
  return (
    <fieldset className="mt-6">
      <legend className="text-[0.66rem] font-semibold uppercase tracking-[0.13em] text-dim">
        {t("title")}
      </legend>
      <div className="mt-3 grid grid-cols-3 gap-2">
        {LEVELS.map((level) => (
          <button
            key={level}
            type="button"
            aria-pressed={value === level}
            onClick={() => onChange(level)}
            className={cn(
              "rounded-[12px] border px-2 py-3 text-center transition-colors duration-200",
              value === level ? "border-brand bg-brand-ghost"
                : "border-border bg-surface hover:border-border-strong",
            )}
          >
            <span className="block text-[0.9rem] font-semibold">{t(level)}</span>
            <span className="mt-0.5 block text-[0.74rem] text-muted">
              {DIFFICULTIES[level].cap === null ? t("free") : t("cap", { cap: DIFFICULTIES[level].cap })}
            </span>
            <span className="mt-0.5 block text-[0.74rem] font-medium text-brand">
              {t("xp", { n: DIFFICULTIES[level].xp })}
            </span>
          </button>
        ))}
      </div>
      <p className="mt-2 text-[0.78rem] leading-relaxed text-muted">{t(`${value}Lead`, { cap: DIFFICULTIES[value].cap ?? 0 })}</p>
    </fieldset>
  );
}

/** How close a team is to its cap. Nothing at all in normal. */
export function CapMeter({ difficulty, xi, squad }: {
  difficulty: Difficulty;
  xi: SquadPlayer[];
  squad: SquadPlayer[];
}) {
  const t = useTranslations("squadlab.difficulty");
  const { cap } = DIFFICULTIES[difficulty];
  if (cap === null) return null;
  const rows = [["xi", xi], ["squad", squad]] as const;
  const over = rows.some(([, cards]) => cards.length > 0 && averageOverall(cards) > cap);
  return (
    <div
      role="status"
      className={cn(
        "mt-5 rounded-[12px] border px-4 py-3 text-[0.84rem]",
        over ? "border-negative/50" : "border-border bg-surface",
      )}
    >
      <p className="flex flex-wrap gap-x-5 gap-y-1 tabular-nums">
        <span className="font-semibold">{t(difficulty)} · {t("cap", { cap })}</span>
        {rows.map(([key, cards]) => {
          const avg = averageOverall(cards);
          return (
            <span key={key} className={cn(cards.length > 0 && avg > cap ? "font-semibold text-negative" : "text-muted")}>
              {t(key)}: {cards.length ? avg.toFixed(1) : "—"}
            </span>
          );
        })}
      </p>
      {over ? <p className="mt-1 text-negative">{t("over")}</p> : null}
    </div>
  );
}
