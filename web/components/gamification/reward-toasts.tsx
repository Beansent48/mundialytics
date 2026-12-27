"use client";

import { Check, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useRef, useState } from "react";

import {
  AchievementIcon, LevelBadge, TIER_MEDAL, useAchievement, XpBar,
} from "@/components/gamification/badges";
import { useRewardText } from "@/components/gamification/level-rewards";
import { Link } from "@/i18n/navigation";
import { useSession } from "@/lib/auth-client";
import { LEVEL_REWARDS, levelFromXp, tierOf, xpProgress, XP_SOURCES, type LevelReward } from "@/lib/gamification";
import {
  claimRewards, dismissBatch, forgetRewards, useRewards, type Batch,
} from "@/lib/rewards-client";
import { cn } from "@/lib/utils";

/** Achievements with a card of their own; any more are a line and a link. */
const SHOWN = 3;
const STAY_MS = 8000;
const COUNT_MS = 1800;

/**
 * Site-wide notices of what was earned. One batch at a time: the experience,
 * the level if it went up, and the achievements, together in one panel, so that
 * closing it is one click and not five.
 */
export function RewardToasts() {
  const { data: session } = useSession();
  const user = session?.user.id ?? null;
  const { batches } = useRewards();

  useEffect(() => {
    if (!user) return;
    void claimRewards();
    return forgetRewards;
  }, [user]);

  const batch = batches[0];
  return (
    // Always in the page: a live region only speaks of what changes inside it.
    <div
      role="status"
      className="pointer-events-none fixed inset-x-3 bottom-3 z-50 flex justify-end sm:inset-x-auto sm:right-5 sm:bottom-5"
    >
      {batch ? <Notice key={batch.id} batch={batch} /> : null}
    </div>
  );
}

const reduced = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Counts from one number to another; the bar and the level follow from it. */
function useCount(from: number, to: number): number {
  const [value, setValue] = useState(from);
  useEffect(() => {
    let frame = 0;
    const start = performance.now();
    const step = (now: number) => {
      const p = reduced() ? 1 : Math.min(1, Math.max(0, now - start - 350) / COUNT_MS);
      setValue(from + (to - from) * (1 - (1 - p) ** 3));
      if (p < 1) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [from, to]);
  return value;
}

function Notice({ batch }: { batch: Batch }) {
  const t = useTranslations("rewards");
  const tProfile = useTranslations("profile");
  const achievement = useAchievement();
  const rewardText = useRewardText();
  const [held, setHeld] = useState(false);
  const closed = useRef(false);

  const earned = batch.events.reduce((sum, e) => sum + e.amount, 0);
  const from = Math.max(0, batch.xp - earned);
  const xp = useCount(from, batch.xp);
  const level = levelFromXp(xp);
  const [inLevel, needed] = xpProgress(xp);
  const before = levelFromXp(from);
  const after = levelFromXp(batch.xp);
  const levelled = after > before;
  // Several levels at once read as one: all the formations, the latest title.
  const unlocked = rewardText(LEVEL_REWARDS.filter((r) => r.level > before && r.level <= after).reduce(
    (sum, r) => ({ ...sum, ...r, formations: [...(sum.formations ?? []), ...(r.formations ?? [])] }),
    { level: after } as LevelReward));
  // The best first: they are the ones with a card when there are many.
  const won = batch.events.flatMap((e) => (e.code && achievement(e.code)) || [])
    .sort((a, b) => b.points - a.points);
  const shown = won.slice(0, levelled ? SHOWN - 1 : SHOWN);
  const parts = XP_SOURCES.flatMap((source) => {
    const amount = batch.events.filter((e) => e.source === source).reduce((sum, e) => sum + e.amount, 0);
    return amount ? [`${t(`sources.${source}`)} ${amount}`] : [];
  });

  const close = () => {
    if (closed.current) return;
    closed.current = true;
    dismissBatch(batch.id);
  };
  // More to read, more time to read it; none of it passes under the pointer.
  const stay = STAY_MS + 1500 * shown.length + (levelled ? 3000 : 0);
  useEffect(() => {
    if (held) return;
    const timer = setTimeout(close, stay);
    return () => clearTimeout(timer);
  });

  return (
    <section
      aria-label={t("title")}
      onPointerEnter={() => setHeld(true)}
      onPointerLeave={() => setHeld(false)}
      onFocus={() => setHeld(true)}
      onBlur={() => setHeld(false)}
      onKeyDown={(e) => { if (e.key === "Escape") close(); }}
      className="animate-notice pointer-events-auto relative max-h-[80dvh] w-full overflow-y-auto rounded-[18px] [scrollbar-width:thin] border border-border-strong bg-bg-elevated p-4 shadow-[var(--shadow-lg)] sm:w-[23rem]"
    >
      <button
        type="button" onClick={close} aria-label={t("close")}
        className="absolute right-1 top-1 flex size-11 items-center justify-center rounded-full text-dim transition-colors hover:text-text"
      >
        <X className="size-4" />
      </button>

      {levelled && level > before ? (
        <div className="mv-levelup relative -mx-4 -mt-4 mb-4 overflow-hidden rounded-t-[17px] bg-brand-ghost px-4 pb-4 pt-5 text-center">
          <LevelBadge key={level} level={level} size="lg" className="animate-pop relative mx-auto" />
          <p className="font-display relative mt-2.5 text-[1.45rem] leading-tight">{t("levelUp", { n: level })}</p>
          {level === after && unlocked.length ? (
            <ul className="relative mt-2 inline-flex flex-col gap-1 text-left text-[0.8rem] text-muted">
              {unlocked.map((text) => (
                <li key={text} className="flex items-start gap-1.5">
                  <Check className="mt-0.5 size-3.5 shrink-0 text-brand" aria-hidden />{text}
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : null}

      {/* The numbers run by; what is read aloud is only where they end. */}
      <p className="sr-only">{t("spoken", { xp: earned, level: after })}</p>
      <div className="flex items-center gap-3" aria-hidden>
        {levelled ? null : <LevelBadge level={level} />}
        <div className={cn("min-w-0 flex-1", !levelled && "pr-7")}>
          <p className="text-[1.05rem] font-bold tabular-nums text-brand">+{Math.round(xp - from)} XP</p>
          <XpBar value={inLevel} max={needed} label={t("title")} className="mt-1.5" />
          <p className="mt-1 text-right text-[0.7rem] tabular-nums text-dim">{Math.floor(inLevel)} / {needed}</p>
        </div>
      </div>
      {parts.length > 1 ? (
        <p className="mt-1.5 text-[0.76rem] tabular-nums text-muted">{parts.join(" · ")}</p>
      ) : null}

      {won.length ? (
        <>
          <p className="mt-3 text-[0.78rem] font-medium text-muted">{t("achievement", { n: won.length })}</p>
          <ul className="mt-1.5 flex flex-col gap-2">
            {shown.map((def, i) => (
              <li key={def.code}
                className="animate-notice flex items-center gap-3 rounded-[12px] border border-border bg-surface px-3 py-2.5"
                style={{ animationDelay: `${500 + i * 350}ms` }}
              >
                <span className={cn("flex size-10 shrink-0 items-center justify-center rounded-full", TIER_MEDAL[tierOf(def.points)])}>
                  <AchievementIcon name={def.icon} className="size-5" />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block text-[0.88rem] font-semibold leading-tight">{def.name}</span>
                  <span className="mt-0.5 block text-[0.75rem] leading-snug text-muted">{def.description}</span>
                </span>
                <span className="shrink-0 text-[0.76rem] font-semibold tabular-nums text-brand">+{def.points}</span>
              </li>
            ))}
          </ul>
          <Link href="/profile" onClick={close}
            className="mt-1 inline-flex min-h-9 items-center text-[0.8rem] font-medium text-brand hover:underline">
            {won.length > shown.length ? t("more", { n: won.length - shown.length }) : tProfile("seeAll")}
          </Link>
        </>
      ) : null}
    </section>
  );
}
