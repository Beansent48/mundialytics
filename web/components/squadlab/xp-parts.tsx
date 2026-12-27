"use client";

import { useTranslations } from "next-intl";

import type { GamificationResult } from "@/lib/squadlab-runs";

const PARTS = ["run", "modifiers", "daily", "achievements"] as const;

/** Where a run's XP came from. Nothing to break down with a single source. */
export function XpParts({ parts }: { parts: NonNullable<GamificationResult>["parts"] }) {
  const t = useTranslations("squadlab.xpParts");
  const shown = PARTS.filter((key) => parts[key] > 0);
  if (shown.length < 2) return null;
  return (
    <p className="mt-0.5 text-[0.78rem] tabular-nums text-muted">
      {shown.map((key) => `${t(key)} ${parts[key]}`).join(" + ")}
    </p>
  );
}
