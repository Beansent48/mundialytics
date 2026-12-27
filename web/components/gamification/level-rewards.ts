import { useTranslations } from "next-intl";

import type { LevelReward } from "@/lib/gamification";

/** What a level gives, in words. */
export function useRewardText() {
  const t = useTranslations("profile");
  return ({ titleKey, formations, maxRerolls, frame }: LevelReward): string[] => [
    titleKey ? t("rewardTitle", { title: t(`titles.${titleKey}`) }) : null,
    formations?.length ? t("rewardFormation", { n: formations.length, list: formations.join(", ") }) : null,
    maxRerolls ? t("rerolls", { n: maxRerolls }) : null,
    frame && frame !== "plain" ? t(`frames.${frame}`) : null,
  ].filter((x): x is string => x !== null);
}
