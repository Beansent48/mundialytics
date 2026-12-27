"use client";

import { useTranslations } from "next-intl";
import { useEffect } from "react";

import { AchievementIcon, LevelBadge, TIER_MEDAL, useAchievement } from "@/components/gamification/badges";
import { XpParts } from "@/components/squadlab/xp-parts";
import { tierOf } from "@/lib/gamification";
import { announceRewards } from "@/lib/rewards-client";
import type { GamificationResult } from "@/lib/squadlab-runs";
import { cn } from "@/lib/utils";

/**
 * What a season paid, left on its page. Shown once the last match is over,
 * which is also when the notice may appear without giving the ending away.
 */
export function RunRewards({ gamification }: { gamification: NonNullable<GamificationResult> }) {
  const t = useTranslations("rewards");
  const achievement = useAchievement();
  useEffect(announceRewards, []);
  return (
    <div className="mt-5 rounded-[14px] border border-brand/30 bg-brand-ghost px-5 py-4">
      <div className="flex items-center gap-3">
        <LevelBadge level={gamification.newLevel} />
        <div>
          <p className="text-[0.95rem] font-semibold tabular-nums">
            +{gamification.xpEarned} XP
            {gamification.levelUp ? <span className="ml-2 text-brand">{t("levelUp", { n: gamification.newLevel })}</span> : null}
          </p>
          <XpParts parts={gamification.parts} />
        </div>
      </div>
      {gamification.newAchievements.length ? (
        <ul className="mt-3 flex flex-wrap gap-2" aria-label={t("achievements")}>
          {gamification.newAchievements.map((code) => {
            const def = achievement(code);
            return def ? (
              <li key={code} className="flex items-center gap-2 rounded-full border border-border bg-bg-elevated py-1 pl-1 pr-3 text-[0.8rem] font-medium">
                <span className={cn("flex size-7 items-center justify-center rounded-full", TIER_MEDAL[tierOf(def.points)])}>
                  <AchievementIcon name={def.icon} className="size-3.5" />
                </span>
                {def.name}
              </li>
            ) : null;
          })}
        </ul>
      ) : null}
    </div>
  );
}
