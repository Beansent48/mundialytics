"use client";

import { Bot, Flame, Lock, Minus, Plus, Star } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useCallback, useEffect, useRef, useState } from "react";

import { LeaguesPanel } from "@/components/picks/leagues-panel";
import { buttonStyles } from "@/components/ui/button";
import { FirstVisit } from "@/components/ui/first-visit";
import { Link } from "@/i18n/navigation";
import { useSession } from "@/lib/auth-client";
import {
  BEAT_BONUS, MAX_ANSWER, NUMBER_POINTS, RESULT_POINTS, RESULTS, type Market,
} from "@/lib/picks";
import type { PicksPage, PickView } from "@/lib/picks-data";
import { claimRewards } from "@/lib/rewards-client";
import { cn } from "@/lib/utils";

/** Where the stepper starts: an ordinary match, not the model's number. */
const START: Record<Exclude<Market, "result">, number> = { goals: 2, corners: 9, cards: 4 };

async function load(): Promise<PicksPage | null> {
  try {
    const res = await fetch("/api/picks", { cache: "no-store" });
    return res.ok ? ((await res.json()) as PicksPage) : null;
  } catch {
    return null;
  }
}

export function PicksBoard() {
  const t = useTranslations("picks");
  const { data: session } = useSession();
  const user = session?.user.id ?? null;
  const [tab, setTab] = useState<"play" | "leagues">("play");
  const [page, setPage] = useState<PicksPage | null>(null);
  const [failed, setFailed] = useState(false);
  const [reload, setReload] = useState(0);
  const refresh = useCallback(() => setReload((n) => n + 1), []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      const next = await load();
      if (cancelled) return;
      if (next) setPage(next);
      setFailed(!next);
      // Loading the board is what settles the matches that have finished.
      if (next?.signedIn) void claimRewards();
    })();
    return () => { cancelled = true; };
  }, [user, reload]);

  return (
    <>
      <FirstVisit id="picks" steps={3} />

      <div role="tablist" aria-label={t("title")} className="flex gap-1 border-b border-border">
        {(["play", "leagues"] as const).map((key) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={tab === key}
            onClick={() => setTab(key)}
            className={cn(
              "relative min-h-11 px-4 text-[0.88rem] font-medium transition-colors",
              tab === key ? "text-text" : "text-muted hover:text-text",
            )}
          >
            {t(`tab.${key}`)}
            {tab === key ? <span className="absolute inset-x-4 -bottom-px h-px bg-brand" /> : null}
          </button>
        ))}
      </div>

      {tab === "leagues" ? <LeaguesPanel signedIn={user !== null} /> : null}
      {/* Hidden, not removed: a stepper holds the answer just tapped. */}
      <div hidden={tab !== "play"}>
      {failed && !page ? (
        <div className="mt-8 rounded-[14px] border border-border bg-surface px-6 py-10 text-center">
          <p className="text-[0.9rem] text-muted">{t("failed")}</p>
          <button
            type="button" onClick={refresh}
            className={cn(buttonStyles("secondary", "md"), "mt-4")}
          >
            {t("retry")}
          </button>
        </div>
      ) : !page ? (
        <div className="mt-8 space-y-3" aria-busy="true">
          {[0, 1, 2].map((i) => (
            <div key={i} className="h-32 animate-pulse rounded-[14px] bg-surface-2" />
          ))}
        </div>
      ) : (
        <Play key={user} page={page} onLocked={refresh} />
      )}
      </div>
    </>
  );
}

function Play({ page, onLocked }: { page: PicksPage; onLocked: () => void }) {
  const t = useTranslations("picks");
  const day = useDayLabel();
  const { stats } = page;

  return (
    <>
      {stats ? (
        <dl className="mt-6 grid grid-cols-3 gap-2 sm:gap-3">
          {[
            { label: t("you"), value: stats.points },
            { label: t("model"), value: stats.modelPoints },
            { label: t("streak"), value: stats.streak },
          ].map(({ label, value }) => (
            <div key={label} className="rounded-[12px] border border-border bg-surface px-3 py-3 sm:px-4">
              <dt className="text-[0.7rem] text-muted">{label}</dt>
              <dd className="mt-1 text-[1.35rem] font-semibold tabular-nums">{value}</dd>
            </div>
          ))}
        </dl>
      ) : (
        <div className="mt-6 flex flex-wrap items-center justify-between gap-3 rounded-[14px] border border-border bg-surface px-5 py-4">
          <p className="max-w-md text-[0.87rem] leading-relaxed text-muted">{t("signInBody")}</p>
          <Link href="/sign-in" className={buttonStyles("primary", "md")}>{t("signIn")}</Link>
        </div>
      )}

      {page.days.length === 0 ? (
        <p className="mt-8 rounded-[14px] border border-border bg-surface px-6 py-10 text-center text-[0.9rem] text-muted">
          {page.nextDay ? t("nextDay", { day: day(page.nextDay) }) : t("noDays")}
        </p>
      ) : null}

      {page.days.map((set) => (
        <section key={set.day} className="mt-9">
          <h2 className="font-display text-[1.4rem] first-letter:uppercase">{day(set.day)}</h2>
          <div className="mt-4 grid gap-3">
            {set.questions.map((q) => (
              <Question key={q.id} q={q} signedIn={page.signedIn} onLocked={onLocked} />
            ))}
          </div>
        </section>
      ))}

      <Rules />

      {page.recent.length ? (
        <section className="mt-10">
          <h2 className="font-display text-[1.4rem]">{t("recent")}</h2>
          {page.recent.map((set) => (
            <div key={set.day} className="mt-5">
              <h3 className="text-[0.8rem] font-semibold text-muted first-letter:uppercase">
                {day(set.day)}
              </h3>
              <div className="mt-2 grid gap-3">
                {set.questions.map((q) => (
                  <Question key={q.id} q={q} signedIn={page.signedIn} onLocked={onLocked} />
                ))}
              </div>
            </div>
          ))}
        </section>
      ) : null}
    </>
  );
}

function useDayLabel() {
  const locale = useLocale();
  return (day: string) =>
    new Intl.DateTimeFormat(locale, { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" })
      .format(new Date(`${day}T12:00:00Z`));
}

function Question({ q, signedIn, onLocked }: {
  q: PickView; signedIn: boolean; onLocked: () => void;
}) {
  const t = useTranslations("picks");
  const locale = useLocale();
  const kickoff = new Intl.DateTimeFormat(locale, { hour: "2-digit", minute: "2-digit" })
    .format(new Date(q.kickoff));
  // A pick is drawn as soon as it is made; `saved` is what the server has.
  const [answer, setAnswer] = useState(q.answer);
  const [state, setState] = useState<"idle" | "saving" | "saved" | "failed">("idle");
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const latest = useRef(0);

  const send = useCallback(async (value: string) => {
    const mine = ++latest.current;
    let status = 0;
    try {
      const res = await fetch("/api/user/picks", {
        method: "PUT",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ question: q.id, answer: value }),
        keepalive: true,
      });
      status = res.status;
    } catch { /* Reported as failed below. */ }
    if (mine !== latest.current) return;
    setState(status === 200 ? "saved" : "failed");
    // Refused, which means it kicked off meanwhile: show it closed.
    if (status === 400) onLocked();
  }, [q.id, onLocked]);

  const waiting = useRef<string | null>(null);
  function choose(value: string, delay: number) {
    setAnswer(value);
    setState("saving");
    clearTimeout(timer.current);
    waiting.current = value;
    timer.current = setTimeout(() => { waiting.current = null; void send(value); }, delay);
  }
  // Leaving within the pause must not lose the last tap on the stepper.
  useEffect(() => () => {
    clearTimeout(timer.current);
    if (waiting.current !== null) void send(waiting.current);
  }, [send]);

  const label = (value: string | null) =>
    value === null ? "—"
      : q.market !== "result" ? value
        : value === "home" ? q.home : value === "away" ? q.away : t("draw");
  const closed = q.locked;

  return (
    <article className={cn(
      "rounded-[14px] border bg-surface px-4 py-4 sm:px-5",
      q.featured ? "border-brand/50" : "border-border",
    )}>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[0.73rem] text-muted">
        <span>{q.competitionName}</span>
        <span className="tabular-nums">{kickoff}</span>
        {q.featured ? (
          <span className="inline-flex items-center gap-1 font-semibold text-brand">
            <Star className="size-3" aria-hidden /> {t("featured")}
          </span>
        ) : null}
        {closed && q.status === "open" ? (
          <span className="inline-flex items-center gap-1"><Lock className="size-3" aria-hidden /> {t("closed")}</span>
        ) : null}
        <span role="status" className={cn("ml-auto", state === "failed" && "text-negative")}>
          {!closed && state !== "idle" ? t(`state.${state}`) : null}
        </span>
      </div>

      <h3 className="mt-1.5 text-[1rem] font-semibold leading-snug">{q.home} – {q.away}</h3>
      <p className="mt-0.5 text-[0.87rem] text-muted">{t(`question.${q.market}`)}</p>

      {closed ? (
        <dl className="mt-3 grid grid-cols-3 gap-2 text-[0.8rem]">
          {[
            { label: t("yours"), value: label(q.answer), points: q.points },
            { label: t("model"), value: label(q.modelAnswer), points: q.modelPoints },
            { label: t("actual"), value: q.status === "void" ? t("void") : label(q.actual), points: null },
          ].map((cell) => (
            <div key={cell.label} className="min-w-0 rounded-[10px] bg-surface-2 px-3 py-2">
              <dt className="text-[0.68rem] text-muted">{cell.label}</dt>
              <dd className="mt-0.5 break-words font-semibold">{cell.value}</dd>
              {cell.points !== null ? (
                <dd className={cn("text-[0.72rem]", cell.points > 0 ? "text-positive" : "text-muted")}>
                  {t("points", { n: cell.points })}
                </dd>
              ) : null}
            </div>
          ))}
        </dl>
      ) : q.market === "result" ? (
        <div role="group" aria-label={t("question.result")} className="mt-3 grid grid-cols-3 gap-2">
          {RESULTS.map((value) => (
            <button
              key={value}
              type="button"
              disabled={!signedIn}
              aria-pressed={answer === value}
              onClick={() => choose(value, 0)}
              className={cn(
                "min-h-11 min-w-0 break-words rounded-[10px] border px-2 py-1.5 text-[0.82rem] font-medium leading-tight transition-colors disabled:opacity-50",
                answer === value
                  ? "border-brand bg-brand text-brand-contrast"
                  : "border-border hover:border-border-strong",
              )}
            >
              {label(value)}
            </button>
          ))}
        </div>
      ) : (
        <Stepper
          name={`${q.home} – ${q.away}: ${t(`question.${q.market}`)}`}
          market={q.market}
          value={answer}
          disabled={!signedIn}
          onChange={(value) => choose(value, 600)}
        />
      )}
    </article>
  );
}

function Stepper({ name, market, value, disabled, onChange }: {
  name: string;
  market: Exclude<Market, "result">;
  value: string | null;
  disabled: boolean;
  onChange: (value: string) => void;
}) {
  const t = useTranslations("picks");
  const max = MAX_ANSWER[market];
  const step = (by: number) => {
    // The first tap only puts a number there: it is the one you then move.
    const next = value === null ? START[market] : Number(value) + by;
    onChange(String(Math.max(0, Math.min(max, next))));
  };
  const button =
    "flex size-11 items-center justify-center rounded-full border border-border transition-colors " +
    "hover:border-brand hover:text-brand disabled:pointer-events-none disabled:opacity-40";
  return (
    <div role="group" aria-label={name} className="mt-3 flex items-center gap-4">
      <button type="button" className={button} aria-label={t("less")}
        disabled={disabled || value === "0"} onClick={() => step(-1)}>
        <Minus className="size-4" />
      </button>
      <output aria-live="polite" className={cn(
        "w-10 text-center text-[1.6rem] font-semibold tabular-nums", value === null && "text-dim",
      )}>
        {value ?? "?"}
      </output>
      <button type="button" className={button} aria-label={t("more")}
        disabled={disabled || value === String(max)} onClick={() => step(1)}>
        <Plus className="size-4" />
      </button>
    </div>
  );
}

function Rules() {
  const t = useTranslations("picks");
  const list = (market: Exclude<Market, "result">) => NUMBER_POINTS[market].join(" / ");
  return (
    <details className="mt-8 rounded-[14px] border border-border bg-surface px-5 py-3">
      <summary className="min-h-8 cursor-pointer py-1 text-[0.88rem] font-medium">{t("rules.title")}</summary>
      <ul className="mt-2 space-y-1.5 pb-2 text-[0.84rem] leading-relaxed text-muted">
        <li>{t("rules.result", { n: RESULT_POINTS })}</li>
        <li>{t("rules.numbers", { goals: list("goals"), corners: list("corners"), cards: list("cards") })}</li>
        <li className="flex gap-2"><Bot className="mt-1 size-3.5 shrink-0" aria-hidden />{t("rules.model", { n: BEAT_BONUS })}</li>
        <li className="flex gap-2"><Flame className="mt-1 size-3.5 shrink-0" aria-hidden />{t("rules.xp")}</li>
        <li>{t("rules.when")}</li>
      </ul>
    </details>
  );
}

