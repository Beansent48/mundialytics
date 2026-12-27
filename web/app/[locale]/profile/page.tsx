"use client";

import { Check, LayoutGrid, ListOrdered, Lock, Swords, Target, Trophy } from "lucide-react";
import { useFormatter, useLocale, useTranslations } from "next-intl";
import { useEffect, useState } from "react";

import { SignInLink } from "@/components/account/sign-in-link";
import {
  AchievementIcon, LevelBadge, TIER_MEDAL, useAchievement, XpBar,
} from "@/components/gamification/badges";
import { useRewardText } from "@/components/gamification/level-rewards";
import { SpecialCollection } from "@/components/squadlab/special-collection";
import { Button, buttonStyles } from "@/components/ui/button";
import { panelProps, Tabs } from "@/components/ui/tabs";
import { Link } from "@/i18n/navigation";
import { useSession } from "@/lib/auth-client";
import {
  ACHIEVEMENT_CATEGORIES, LEVEL_REWARDS, tierOf, totalXpForLevel, type Rewards, type XpEntry,
} from "@/lib/gamification";
import { claimRewards } from "@/lib/rewards-client";
import { stageIn } from "@/lib/stage";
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

const TABS = ["achievements", "album", "progress"] as const;

export default function ProfilePage() {
  const t = useTranslations("profile");
  const locale = useLocale();
  const rewardText = useRewardText();
  const { data: session, isPending } = useSession();
  const user = session?.user.id ?? null;
  const [data, setData] = useState<ProfileData | null>(null);
  const [failed, setFailed] = useState(false);
  const [reload, setReload] = useState(0);
  const [tab, setTab] = useState<(typeof TABS)[number]>("achievements");

  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    fetch("/api/user/profile", { cache: "no-store" })
      .then((res) => (res.ok ? (res.json() as Promise<ProfileData>) : null))
      .catch(() => null)
      .then((json) => {
        if (cancelled) return;
        setFailed(!json);
        if (json) setData(json);
        void claimRewards();
      });
    return () => { cancelled = true; };
  }, [user, reload]);

  if (!session && !isPending) {
    return (
      <div className="mx-auto max-w-sm px-5 py-20 text-center sm:px-7 sm:py-28">
        <Trophy className="mx-auto size-8 text-warning" aria-hidden />
        <h1 className="font-display mt-4 text-[1.7rem] leading-tight">{t("signedOutTitle")}</h1>
        <p className="mt-3 text-[0.9rem] leading-relaxed text-muted">{t("signedOutBody")}</p>
        <SignInLink className={cn(buttonStyles("primary", "lg"), "mt-7")}>{t("signIn")}</SignInLink>
      </div>
    );
  }

  if (!session || !data) {
    return (
      <div className="mx-auto max-w-[780px] px-5 py-14 sm:px-7 sm:py-20" aria-busy={!failed}>
        <h1 className="sr-only">{t("signedOutTitle")}</h1>
        {failed ? (
          <div role="alert" className="rounded-[14px] border border-border bg-surface px-6 py-10 text-center">
            <p className="text-[0.92rem] text-muted">{t("failed")}</p>
            <Button variant="secondary" className="mt-4"
              onClick={() => { setFailed(false); setReload((n) => n + 1); }}>
              {t("retry")}
            </Button>
          </div>
        ) : (
          <div className="animate-pulse space-y-6">
            <div className="h-16 w-64 rounded bg-surface-2" />
            <div className="h-4 w-48 rounded bg-surface-2" />
            <div className="grid gap-2 sm:grid-cols-2">
              {[1, 2, 3, 4].map((i) => <div key={i} className="h-20 rounded-[12px] bg-surface-2" />)}
            </div>
          </div>
        )}
      </div>
    );
  }

  const { progress, achievements, stats, album, history } = data;
  const next = LEVEL_REWARDS.find((r) => r.level > progress.level);
  const isNew = !stats.totalRuns && !history.length;

  return (
    <div className="mx-auto max-w-[780px] px-5 py-14 sm:px-7 sm:py-20">
      {/* ── Level + XP header ──────────────────────────────────────────── */}
      <div className="flex items-center gap-4">
        <LevelBadge level={progress.level} size="lg" />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-baseline gap-x-2 gap-y-1">
            <h1 className="font-display min-w-0 break-words text-[1.7rem] leading-tight">{session.user.name}</h1>
            <span className="rounded-full bg-brand-ghost px-2.5 py-0.5 text-[0.75rem] font-semibold text-brand">
              {t(`titles.${progress.titleKey}`)}
            </span>
          </div>
          <div className="mt-2 flex items-center gap-3">
            <XpBar value={progress.xpInLevel} max={progress.xpNeeded}
              label={t("level", { n: progress.level })} className="flex-1" />
            <span className="shrink-0 text-[0.76rem] tabular-nums text-muted">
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

      {isNew ? (
        <section className="mt-7 rounded-[14px] border border-brand/30 bg-brand-ghost p-5">
          <h2 className="text-[1rem] font-semibold">{t("start.title")}</h2>
          <p className="mt-1 text-[0.86rem] text-muted">{t("start.lead")}</p>
          <ul className="mt-4 grid gap-2 sm:grid-cols-3">
            {([["picks", "/picks", Target], ["lab", "/squadlab", LayoutGrid], ["duel", "/squadlab/duels", Swords]] as const)
              .map(([key, href, Icon]) => (
                <li key={key}>
                  <Link href={href}
                    className="flex h-full items-start gap-3 rounded-[11px] border border-border bg-surface px-4 py-3 transition-colors hover:border-brand">
                    <Icon className="mt-0.5 size-4 shrink-0 text-brand" aria-hidden />
                    <span>
                      <span className="block text-[0.88rem] font-semibold">{t(`start.${key}`)}</span>
                      <span className="mt-0.5 block text-[0.78rem] leading-snug text-muted">{t(`start.${key}Lead`)}</span>
                    </span>
                  </Link>
                </li>
              ))}
          </ul>
        </section>
      ) : null}

      <Tabs id="profile" className="mt-8" label={t("signedOutTitle")} tabs={TABS} value={tab}
        onChange={setTab} text={(key) => t(`tab.${key}`)} />

      <div {...panelProps("profile", tab)}>
        {tab === "achievements" ? <Achievements list={achievements} /> : null}

        {tab === "album" ? (
          <>
            <dl className="mt-6 grid grid-cols-3 gap-px overflow-hidden rounded-[12px] border border-border bg-border sm:grid-cols-6">
              {([
                [t("albumTotal"), album.total, "bg-brand"],
                [t("kinds.actual"), album.actual, "bg-border-strong"],
                ["Prime", album.prime, "bg-teal-500"],
                [t("kinds.icono"), album.icono, "bg-amber-400"],
                [t("kinds.partido"), album.partido, "bg-emerald-600"],
                [t("kinds.premio"), album.premio, "bg-yellow-500"],
              ] as const).map(([label, count, dot]) => (
                <div key={label} className="bg-surface px-2 py-3 text-center">
                  <dt className="flex items-center justify-center gap-1.5 text-[0.76rem] text-muted">
                    <span aria-hidden className={cn("size-2 rounded-full", dot)} />{label}
                  </dt>
                  <dd className="mt-1 text-[1.1rem] font-semibold tabular-nums">{count}</dd>
                </div>
              ))}
            </dl>
            <AlbumView />
          </>
        ) : null}

        {tab === "progress" ? (
          <>
            <dl className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
              {([
                ["statRuns", stats.totalRuns],
                ["statWins", stats.wins],
                ["statWinRate", `${stats.winRate}%`],
                ["statGoals", stats.totalGoals],
                ["statBestStage", stats.bestStage ? stageIn(locale, stats.bestStage) : "—"],
                ["statBestRating", stats.bestSquadRating?.toFixed(1) ?? "—"],
                ["statBestGoals", stats.bestMatchGoals],
                ["statXp", progress.xp],
              ] as const).map(([key, value]) => (
                <div key={key} className="rounded-[12px] border border-border bg-surface px-4 py-3">
                  <dt className="text-[0.76rem] text-muted">{t(key)}</dt>
                  <dd className="mt-1 text-[1.1rem] font-semibold leading-tight tabular-nums">{value}</dd>
                </div>
              ))}
            </dl>

            <h2 className="mt-9 text-[0.95rem] font-semibold">{t("levelRewards")}</h2>
            <ul className="mt-3 flex flex-col gap-1.5">
              {LEVEL_REWARDS.map((reward) => {
                const have = progress.level >= reward.level;
                return (
                  <li key={reward.level} className={cn("flex items-center gap-3 rounded-[11px] border px-4 py-2.5",
                    have ? "border-brand/30 bg-brand-ghost" : "border-border bg-surface text-muted")}>
                    <span className="w-16 shrink-0 text-[0.8rem] font-semibold tabular-nums">
                      {t("level", { n: reward.level })}
                    </span>
                    <span className="flex-1 text-[0.84rem]">{rewardText(reward).join(" · ")}</span>
                    {have ? <Check className="size-4 shrink-0 text-brand" aria-label={t("unlocked")} />
                      : <Lock className="size-3.5 shrink-0" aria-label={t("locked")} />}
                  </li>
                );
              })}
            </ul>

            <h2 className="mt-9 text-[0.95rem] font-semibold">{t("activity")}</h2>
            <History events={history} />
          </>
        ) : null}
      </div>
    </div>
  );
}

type Earnable = ProfileData["achievements"][number];

const share = (a: Earnable) => (a.progress ? a.progress.have / a.progress.need : 0);

function Achievements({ list }: { list: Earnable[] }) {
  const t = useTranslations("profile");
  const [show, setShow] = useState<"all" | "earned" | "missing">("all");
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
      <div role="group" aria-label={t("filter.label")} className="flex flex-wrap gap-1">
        {(["all", "earned", "missing"] as const).map((key) => (
          <button key={key} type="button" aria-pressed={show === key} onClick={() => setShow(key)}
            className={cn("min-h-9 rounded-[9px] px-3 text-[0.82rem] font-medium transition-colors",
              show === key ? "bg-brand-ghost text-brand" : "text-muted hover:text-text")}>
            {t(`filter.${key}`)}
          </button>
        ))}
      </div>
      {show === "earned" && !earned.length ? <p className="text-[0.88rem] text-muted">{t("noneEarned")}</p> : null}
      {close.length && show !== "earned" ? (
        <section>
          <h2 className="text-[0.95rem] font-semibold">{t("almost")}</h2>
          <ul className="mt-3 grid gap-2 sm:grid-cols-2">
            {close.map((a) => <Achievement key={a.code} row={a} />)}
          </ul>
        </section>
      ) : null}
      {ACHIEVEMENT_CATEGORIES.map((cat) => {
        const inCat = list.filter((a) => a.category === cat);
        if (!inCat.length) return null;
        const have = inCat.filter((a) => a.awardedAt);
        const rows = [...(show === "missing" ? [] : have),
          ...(show === "earned" ? [] : inCat.filter((a) => !a.awardedAt))];
        if (!rows.length) return null;
        return (
          <section key={cat}>
            <h2 className="text-[0.95rem] font-semibold">
              {t(`category.${cat}`)}{" "}
              <span className="font-normal tabular-nums text-muted">{have.length}/{inCat.length}</span>
            </h2>
            <ul className="mt-3 grid gap-2 sm:grid-cols-2">
              {rows.map((a) => <Achievement key={a.code} row={a} />)}
            </ul>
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
    <li className={cn("flex items-start gap-3 rounded-[12px] border px-4 py-3.5",
      earned ? "border-brand/30 bg-brand-ghost" : "border-border bg-surface")}>
      <span className={cn("flex size-10 shrink-0 items-center justify-center rounded-full",
        earned ? TIER_MEDAL[tierOf(row.points)] : "bg-surface-3 text-dim")}>
        {secret ? <Lock className="size-4" aria-hidden /> : <AchievementIcon name={row.icon} className="size-5" />}
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-[0.86rem] font-semibold leading-tight">{secret ? t("secret") : (def?.name ?? row.name)}</p>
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
    </li>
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
  const tPosition = useTranslations("squadlab.positionsShort");
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    fetch("/api/user/album", { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : null))
      .catch(() => null)
      .then((list) => { setFailed(!list); setCards(list ?? []); setLoading(false); });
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

  // An album that did not load is not an empty one.
  if (failed) return <p role="alert" className="mt-6 text-[0.86rem] text-muted">{t("failed")}</p>;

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
          <p className="mt-0.5 text-[0.72rem] text-muted">{tPosition.has(card.position) ? tPosition(card.position) : card.position}</p>
          <p className="mt-1 text-[1rem] font-bold tabular-nums">{card.overall}</p>
          {card.count > 1 ? (
            <p className="mt-0.5 text-[0.72rem] text-muted">×{card.count}</p>
          ) : null}
        </div>
      ))}
    </div>
    </>
  );
}
