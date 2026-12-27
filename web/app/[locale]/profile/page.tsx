"use client";

import { BookOpen, ListOrdered, Lock, Trophy } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useEffect, useState } from "react";

import {
  AchievementIcon, LevelBadge, TIER_MEDAL, useAchievement, XpBar,
} from "@/components/gamification/badges";
import { useRewardText } from "@/components/gamification/level-rewards";
import { SpecialCollection } from "@/components/squadlab/special-collection";
import { Link } from "@/i18n/navigation";
import { useSession } from "@/lib/auth-client";
import {
  ACHIEVEMENT_CATEGORIES, LEVEL_REWARDS, tierOf, totalXpForLevel, type Rewards, type XpEntry,
} from "@/lib/gamification";
import { claimRewards } from "@/lib/rewards-client";
import { cn } from "@/lib/utils";

type ProfileData = {
  progress: {
    xp: number;
    level: number;
    xpInLevel: number;
    xpNeeded: number;
  } & Rewards;
  achievements: {
    code: string;
    name: string;
    description: string;
    points: number;
    category: string;
    icon: string;
    hidden: number;
    awardedAt: string | null;
    progress: { have: number; need: number } | null;
  }[];
  stats: {
    totalRuns: number;
    wins: number;
    winRate: number;
    bestStage: string | null;
    bestSquadRating: number | null;
    totalGoals: number;
    bestMatchGoals: number;
  };
  album: {
    total: number;
    actual: number;
    prime: number;
    icono: number;
    partido: number;
    premio: number;
  };
  history: (XpEntry & { at: string })[];
};

export default function ProfilePage() {
  const t = useTranslations("profile");
  const rewardText = useRewardText();
  const { data: session } = useSession();
  const [data, setData] = useState<ProfileData | null>(null);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState<"achievements" | "album" | "history">("achievements");

  useEffect(() => {
    if (!session) {
      Promise.resolve().then(() => setLoading(false));
      return;
    }
    let cancelled = false;
    fetch("/api/user/profile", { cache: "no-store" })
      .then((res) => (res.ok ? res.json() : null))
      .then((json) => { if (!cancelled && json) setData(json);
        void claimRewards();
      })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [session]);

  if (!session) {
    return (
      <div className="mx-auto max-w-sm px-5 py-20 text-center sm:px-7 sm:py-28">
        <Trophy className="mx-auto size-8 text-warning" />
        <h1 className="font-display mt-4 text-[1.7rem] leading-tight">
          {t("signedOutTitle")}
        </h1>
        <p className="mt-3 text-[0.9rem] leading-relaxed text-muted">
          {t("signedOutBody")}
        </p>
        <Link
          href="/sign-in"
          className="mt-7 inline-flex h-11 items-center rounded-[10px] bg-brand px-6 text-[0.9rem] font-medium text-brand-contrast transition-colors hover:bg-brand-hover"
        >
          {t("signIn")}
        </Link>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="mx-auto max-w-[780px] px-5 py-14 sm:px-7 sm:py-20">
        <div className="animate-pulse space-y-6">
          <div className="h-8 w-48 rounded bg-surface-2" />
          <div className="h-4 w-64 rounded bg-surface-2" />
          <div className="grid grid-cols-3 gap-3">
            {[1, 2, 3].map((i) => (
              <div key={i} className="h-24 rounded-[12px] bg-surface-2" />
            ))}
          </div>
        </div>
      </div>
    );
  }

  if (!data) return null;

  const { progress, achievements, stats, album, history } = data;
  const next = LEVEL_REWARDS.find((r) => r.level > progress.level);

  return (
    <div className="mx-auto max-w-[780px] px-5 py-14 sm:px-7 sm:py-20">
      {/* ── Level + XP header ──────────────────────────────────────────── */}
      <div className="flex items-center gap-4">
        <LevelBadge level={progress.level} size="lg" />
        <div className="min-w-0 flex-1">
          <div className="flex items-baseline gap-2">
            <h1 className="font-display text-[1.7rem] leading-tight">
              {session.user.name}
            </h1>
            <span className="rounded-full bg-brand-ghost px-2.5 py-0.5 text-[0.72rem] font-semibold text-brand">
              {t(`titles.${progress.titleKey}`)}
            </span>
          </div>
          <div className="mt-2 flex items-center gap-3">
            <XpBar value={progress.xpInLevel} max={progress.xpNeeded}
              label={t("level", { n: progress.level })} className="flex-1" />
            <span className="shrink-0 text-[0.72rem] tabular-nums text-dim">
              {progress.xpInLevel} / {progress.xpNeeded} XP
            </span>
          </div>
        </div>
      </div>

      <div className="mt-3 flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-[0.82rem] text-muted">
        {next ? (
          <p>
            {t("nextReward", {
              xp: totalXpForLevel(next.level) - progress.xp, n: next.level,
              reward: rewardText(next).join(", "),
            })}
          </p>
        ) : <span />}
        <Link href="/ranking" className="inline-flex min-h-9 items-center gap-1.5 font-medium text-brand hover:underline">
          <ListOrdered className="size-4" aria-hidden />{t("ranking")}
        </Link>
      </div>

      {/* ── Stats grid ─────────────────────────────────────────────────── */}
      <div className="mt-9 grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          { label: t("statRuns"), value: stats.totalRuns },
          { label: t("statWins"), value: stats.wins },
          { label: t("statWinRate"), value: `${stats.winRate}%` },
          { label: t("statGoals"), value: stats.totalGoals },
          { label: t("statBestStage"), value: stats.bestStage ?? "—" },
          { label: t("statBestRating"), value: stats.bestSquadRating?.toFixed(1) ?? "—" },
          { label: t("statBestGoals"), value: stats.bestMatchGoals },
          { label: t("statLevel"), value: `Lv. ${progress.level}` },
        ].map(({ label, value }) => (
          <div
            key={label}
            className="rounded-[12px] border border-border bg-surface px-4 py-3.5"
          >
            <p className="text-[0.6rem] font-semibold uppercase tracking-[0.1em] text-dim">
              {label}
            </p>
            <p className="mt-1.5 text-[1.1rem] font-semibold tabular-nums">{value}</p>
          </div>
        ))}
      </div>

      {/* ── Album summary ──────────────────────────────────────────────── */}
      <div className="mt-9 rounded-[14px] border border-border bg-surface px-5 py-5">
        <div className="flex items-center gap-2">
          <BookOpen className="size-4 text-brand" />
          <h2 className="text-[0.88rem] font-semibold">{t("album")}</h2>
          <span className="ml-auto text-[0.82rem] tabular-nums text-muted">
            {album.total} {t("albumCards")}
          </span>
        </div>
        <div className="mt-4 grid grid-cols-3 gap-px overflow-hidden rounded-[10px] sm:grid-cols-5 border border-border bg-border">
          {[
            { label: "Actual", count: album.actual, cls: "" },
            { label: "Prime", count: album.prime, cls: "text-teal-400" },
            { label: "Icono", count: album.icono, cls: "text-amber-300" },
            { label: t("kinds.partido"), count: album.partido, cls: "text-emerald-500" },
            { label: t("kinds.premio"), count: album.premio, cls: "text-yellow-400" },
          ].map(({ label, count, cls }) => (
            <div key={label} className="bg-bg-elevated px-3 py-3 text-center">
              <p className={cn("text-[0.65rem] font-semibold uppercase tracking-[0.08em]", cls || "text-dim")}>
                {label}
              </p>
              <p className="mt-1 text-[1.1rem] font-semibold tabular-nums">{count}</p>
            </div>
          ))}
        </div>
      </div>

      {/* ── Tabs: achievements / album ─────────────────────────────────── */}
      <div className="mt-9 flex gap-1 border-b border-border">
        {(["achievements", "album", "history"] as const).map((key) => (
          <button
            key={key}
            type="button"
            onClick={() => setTab(key)}
            className={cn(
              "relative px-4 py-2.5 text-[0.85rem] font-medium transition-colors",
              tab === key ? "text-text" : "text-muted hover:text-text",
            )}
          >
            {t(`tab.${key}`)}
            {tab === key ? (
              <span className="absolute inset-x-4 bottom-0 h-0.5 rounded-full bg-brand" />
            ) : null}
          </button>
        ))}
      </div>

      {tab === "achievements" ? <Achievements list={achievements} /> : null}
      {tab === "album" ? <AlbumView /> : null}
      {tab === "history" ? <History events={history} /> : null}

      {/* ── Unlocks ────────────────────────────────────────────────────── */}
      <section className="mt-10">
        <h2 className="text-[0.66rem] font-semibold uppercase tracking-[0.12em] text-dim">
          {t("levelRewards")}
        </h2>
        <div className="mt-3 flex flex-col gap-1.5">
          {LEVEL_REWARDS.map((reward) => {
            const { level } = reward;
            return (
            <div
              key={level}
              className={cn(
                "flex items-center gap-3 rounded-[11px] border px-4 py-2.5",
                progress.level >= level
                  ? "border-brand/30 bg-brand-ghost"
                  : "border-border bg-surface opacity-50",
              )}
            >
              <span className="w-10 shrink-0 text-center text-[0.75rem] font-bold tabular-nums text-brand">
                Lv.{level}
              </span>
              <span className="flex-1 text-[0.84rem]">{rewardText(reward).join(" · ")}</span>
            </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}

type Earnable = ProfileData["achievements"][number];

const share = (a: Earnable) => (a.progress ? a.progress.have / a.progress.need : 0);

function Achievements({ list }: { list: Earnable[] }) {
  const t = useTranslations("profile");
  const earned = list.filter((a) => a.awardedAt);
  // What is nearest to being earned, once it has been started.
  const close = list.filter((a) => !a.awardedAt && !a.hidden && share(a) > 0)
    .sort((a, b) => share(b) - share(a)).slice(0, 4);
  return (
    <div className="mt-6 space-y-8">
      <div>
        <p className="mb-2 text-[0.86rem] text-muted">{t("earnedOf", { have: earned.length, total: list.length })}</p>
        <XpBar value={earned.length} max={list.length} label={t("tab.achievements")} />
      </div>
      {close.length ? (
        <section>
          <h3 className="text-[0.95rem] font-semibold">{t("almost")}</h3>
          <div className="mt-3 grid gap-2 sm:grid-cols-2">
            {close.map((a) => <Achievement key={a.code} row={a} />)}
          </div>
        </section>
      ) : null}
      {ACHIEVEMENT_CATEGORIES.map((cat) => {
        const inCat = list.filter((a) => a.category === cat);
        if (!inCat.length) return null;
        const have = inCat.filter((a) => a.awardedAt);
        return (
          <section key={cat}>
            <h3 className="text-[0.95rem] font-semibold">
              {t(`category.${cat}`)}{" "}
              <span className="font-normal tabular-nums text-muted">{have.length}/{inCat.length}</span>
            </h3>
            <div className="mt-3 grid gap-2 sm:grid-cols-2">
              {[...have, ...inCat.filter((a) => !a.awardedAt)].map((a) => <Achievement key={a.code} row={a} />)}
            </div>
          </section>
        );
      })}
    </div>
  );
}

function Achievement({ row }: { row: Earnable }) {
  const t = useTranslations("profile");
  const format = useFormatter();
  const def = useAchievement()(row.code);
  const earned = Boolean(row.awardedAt);
  const secret = Boolean(row.hidden) && !earned;
  const { progress } = row;
  return (
    <div className={cn("flex items-start gap-3 rounded-[12px] border px-4 py-3.5",
      earned ? "border-brand/30 bg-brand-ghost" : "border-border bg-surface")}>
      <span className={cn("flex size-10 shrink-0 items-center justify-center rounded-full",
        earned ? TIER_MEDAL[tierOf(row.points)] : "bg-surface-3 text-dim")}>
        {secret ? <Lock className="size-4" aria-hidden /> : <AchievementIcon name={row.icon} className="size-5" />}
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-[0.86rem] font-semibold leading-tight">{secret ? "???" : (def?.name ?? row.name)}</p>
        <p className="mt-0.5 text-[0.77rem] leading-relaxed text-muted">
          {secret ? t("hiddenHint") : (def?.description ?? row.description)}
        </p>
        {earned ? (
          <p className="mt-1 text-[0.74rem] text-brand">
            {t("earnedOn", { date: format.dateTime(new Date(row.awardedAt!), { dateStyle: "medium" }) })}
          </p>
        ) : progress && !secret ? (
          <div className="mt-2 flex items-center gap-2">
            <XpBar value={progress.have} max={progress.need} label={def?.name ?? row.name} className="h-1.5 flex-1" />
            <span className="text-[0.72rem] tabular-nums text-muted">{progress.have}/{progress.need}</span>
          </div>
        ) : null}
      </div>
      <span className="shrink-0 text-[0.74rem] font-semibold tabular-nums text-muted">{row.points} XP</span>
    </div>
  );
}

function History({ events }: { events: ProfileData["history"] }) {
  const t = useTranslations("profile");
  const sources = useTranslations("rewards.sources");
  const format = useFormatter();
  const achievement = useAchievement();
  if (!events.length) {
    return (
      <p className="mt-6 rounded-[12px] border border-border bg-surface px-5 py-10 text-center text-[0.85rem] text-muted">
        {t("historyEmpty")}
      </p>
    );
  }
  return (
    <ul className="mt-4">
      {events.map((e, i) => (
        <li key={i} className="flex items-baseline gap-3 border-b border-border py-2.5 text-[0.86rem]">
          <span className="min-w-0 flex-1">
            {e.code
              ? t("historyAchievement", { name: achievement(e.code)?.name ?? e.code })
              : sources(e.source)}
          </span>
          <time dateTime={e.at} className="shrink-0 text-[0.76rem] text-muted">
            {format.dateTime(new Date(e.at), { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}
          </time>
          <span className="w-16 shrink-0 text-right font-semibold tabular-nums text-brand">+{e.amount}</span>
        </li>
      ))}
    </ul>
  );
}

function AlbumView() {
  const t = useTranslations("profile");
  const [cards, setCards] = useState<
    { cardId: string; kind: string; display: string; position: string; overall: number; count: number }[]
  >([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch("/api/user/album", { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : []))
      .then(setCards)
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="mt-6 grid grid-cols-3 gap-2 sm:grid-cols-5">
        {Array.from({ length: 10 }).map((_, i) => (
          <div key={i} className="h-24 animate-pulse rounded-[10px] bg-surface-2" />
        ))}
      </div>
    );
  }

  const specials = <SpecialCollection owned={cards.map((c) => c.cardId)} />;
  if (!cards.length) {
    return (
      <>
        <p className="mt-6 rounded-[12px] border border-border bg-surface px-5 py-10 text-center text-[0.85rem] text-muted">
          {t("albumEmpty")}
        </p>
        {specials}
      </>
    );
  }

  const kindColor: Record<string, string> = {
    actual: "border-border",
    prime: "border-teal-400/40",
    icono: "border-amber-300/40 bg-amber-300/5",
    partido: "border-emerald-500/50 bg-emerald-500/5",
    premio: "border-yellow-400/60 bg-yellow-400/10",
  };

  return (
    <>
    {specials}
    <div className="mt-6 grid grid-cols-3 gap-2 sm:grid-cols-5 lg:grid-cols-6">
      {cards.map((card) => (
        <div
          key={card.cardId}
          className={cn(
            "rounded-[10px] border bg-surface px-3 py-2.5 text-center",
            kindColor[card.kind] ?? "border-border",
          )}
        >
          <p className="truncate text-[0.78rem] font-semibold leading-tight">
            {card.display}
          </p>
          <p className="mt-0.5 text-[0.65rem] text-dim">{card.position}</p>
          <p className="mt-1 text-[1rem] font-bold tabular-nums">{card.overall}</p>
          {card.count > 1 ? (
            <p className="mt-0.5 text-[0.6rem] text-dim">x{card.count}</p>
          ) : null}
        </div>
      ))}
    </div>
    </>
  );
}
