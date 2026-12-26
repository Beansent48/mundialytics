"use client";

import { Check } from "lucide-react";
import { useTranslations } from "next-intl";

import type { SquadPlayer } from "@/lib/api";
import {
  averageOverall, brokenModifiers, MODIFIER_CODES, modifierBonus, MODIFIERS, toggleModifier,
  type ModifierCode,
} from "@/lib/modifiers";
import { cn } from "@/lib/utils";

const GROUPS = [
  { key: "level", codes: MODIFIER_CODES.filter((c) => MODIFIERS[c].level) },
  { key: "others", codes: MODIFIER_CODES.filter((c) => !MODIFIERS[c].level) },
] as const;

export function ModifierPicker({ value, onChange }: {
  value: ModifierCode[];
  onChange: (codes: ModifierCode[]) => void;
}) {
  const t = useTranslations("squadlab.modifiers");
  return (
    <section className="mt-6" aria-labelledby="modifiers-title">
      <div className="flex items-baseline justify-between gap-3">
        <h2 id="modifiers-title" className="text-[0.66rem] font-semibold uppercase tracking-[0.13em] text-dim">
          {t("title")}
        </h2>
        <p role="status" className="text-[0.88rem] font-semibold tabular-nums text-brand">
          {t("total", { n: modifierBonus(value) })}
        </p>
      </div>
      <p className="mt-1.5 text-[0.82rem] leading-relaxed text-muted">{t("lead")}</p>
      {GROUPS.map(({ key, codes }) => (
        <div key={key} role="group" aria-label={t(key)} className="mt-4">
          <p className="text-[0.78rem] text-muted">{t(key)}</p>
          <div className="mt-2 grid gap-2 sm:grid-cols-2">
            {codes.map((code) => {
              const on = value.includes(code);
              return (
                <button
                  key={code}
                  type="button"
                  aria-pressed={on}
                  onClick={() => onChange(toggleModifier(value, code))}
                  className={cn(
                    "flex items-start gap-3 rounded-[12px] border px-4 py-3 text-left transition-colors duration-200",
                    on ? "border-brand bg-brand-ghost" : "border-border bg-surface hover:border-border-strong",
                  )}
                >
                  <span className={cn(
                    "mt-0.5 flex size-4 shrink-0 items-center justify-center rounded-[5px] border",
                    on ? "border-brand bg-brand text-brand-contrast" : "border-border-strong",
                  )}>
                    {on ? <Check className="size-3" aria-hidden /> : null}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block text-[0.88rem] font-semibold">{t(`${code}.name`)}</span>
                    <span className="mt-0.5 block text-[0.78rem] leading-snug text-muted">{t(`${code}.rule`)}</span>
                  </span>
                  <span className="shrink-0 text-[0.8rem] font-semibold tabular-nums text-brand">
                    +{MODIFIERS[code].bonus} %
                  </span>
                </button>
              );
            })}
          </div>
        </div>
      ))}
    </section>
  );
}

/** The rules in play, and how the squad stands on each. Nothing without rules. */
export function ModifierStatus({ codes, xi, bench }: {
  codes: ModifierCode[];
  xi: SquadPlayer[];
  bench: SquadPlayer[];
}) {
  const t = useTranslations("squadlab.modifiers");
  if (!codes.length) return null;
  const broken = brokenModifiers(codes, xi, bench);
  const figures = (code: ModifierCode) => {
    const { cap } = MODIFIERS[code];
    const parts: string[] = [];
    const add = (key: "xi" | "squad" | "bench", cards: SquadPlayer[]) => {
      if (cap?.[key] !== undefined) {
        parts.push(`${t(key)} ${cards.length ? averageOverall(cards).toFixed(1) : "—"}`);
      }
    };
    add("xi", xi);
    add("squad", [...xi, ...bench]);
    add("bench", bench);
    return parts.join(" · ");
  };
  return (
    <div
      role="status"
      className={cn("mt-5 rounded-[12px] border bg-surface px-4 py-3 text-[0.84rem]",
        broken.length ? "border-negative/50" : "border-border")}
    >
      <ul className="flex flex-col gap-1.5">
        {codes.map((code) => (
          <li key={code} className="flex flex-wrap items-baseline gap-x-3">
            <span className={cn("font-semibold", broken.includes(code) && "text-negative")}>
              {t(`${code}.name`)}
            </span>
            <span className="text-muted">{t(`${code}.rule`)}</span>
            <span className={cn("tabular-nums", broken.includes(code) ? "text-negative" : "text-muted")}>
              {figures(code)}
            </span>
          </li>
        ))}
      </ul>
      {broken.length ? <p className="mt-1.5 text-negative">{t("broken")}</p> : null}
    </div>
  );
}

/** The day's rules on the challenge's button, before anybody starts it. */
export function DayRules({ codes }: { codes: ModifierCode[] }) {
  const t = useTranslations("squadlab.modifiers");
  if (!codes.length) return null;
  return (
    <span className="mt-2.5 flex flex-col gap-1 text-[0.8rem] leading-snug">
      {codes.map((code) => (
        <span key={code}>
          <span className="font-semibold">{t(`${code}.name`)}</span>
          <span className="ml-1.5 tabular-nums text-brand">+{MODIFIERS[code].bonus} %</span>
          <span className="block text-muted">{t(`${code}.rule`)}</span>
        </span>
      ))}
    </span>
  );
}
