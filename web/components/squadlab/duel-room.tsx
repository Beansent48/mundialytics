"use client";

import { Check, Clock, Copy, Dices, Link2, Loader2, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { buildSlots, DraftBoard, LineupEditor, type Lineup } from "@/components/squadlab/draft-board";
import { LiveMatch } from "@/components/squadlab/live-match";
import { PlayerCard } from "@/components/squadlab/player-card";
import { Button, buttonStyles } from "@/components/ui/button";
import { api, type SquadPlayer, type SquadPool } from "@/lib/api";
import { rerollsLeft, type DuelDraft, type DuelResult, type DuelView } from "@/lib/duels";
import { announceRewards } from "@/lib/rewards-client";
import { cn } from "@/lib/utils";

const POLL_MS = 3_000;

/**
 * One duel, from the open room to the final whistle.
 *
 * The server holds the draft: every pick is sent as it is made and the answer is
 * what stands. Between moves the page asks every few seconds, lightly, whether
 * the rival has joined, finished, or the match is there.
 */
export function DuelRoom({ id, onLeave }: { id: string; onLeave: () => void }) {
  const t = useTranslations("squadlab.duel");
  const endpoint = `/api/user/squadlab/duels/${encodeURIComponent(id)}`;
  const [view, setView] = useState<DuelView | null>(null);
  const [hands, setHands] = useState<Record<string, SquadPlayer[]> | null>(null);
  const [gone, setGone] = useState(false);
  const [offline, setOffline] = useState(false);
  // When the draft closes, on this device's clock.
  const [closesAt, setClosesAt] = useState<number | null>(null);
  // Whether the match was played while watching, or is an old one reopened.
  const [live, setLive] = useState(false);
  // A poll that left before a move must not bring the draft from before it.
  const moves = useRef(0);

  const refresh = useCallback(async (light: boolean) => {
    const at = moves.current;
    let next: DuelView;
    try {
      const res = await fetch(light ? `${endpoint}?light` : endpoint, { cache: "no-store" });
      if (res.status === 404) return setGone(true);
      if (!res.ok) return setOffline(true);
      next = (await res.json()) as DuelView;
    } catch {
      return setOffline(true);
    }
    setOffline(false);
    setView((prev) => {
      if (prev && prev.status !== "finished" && next.status === "finished") setLive(true);
      return prev && moves.current !== at ? { ...next, mine: prev.mine } : next;
    });
    if (next.hands && moves.current === at) setHands(next.hands);
    setClosesAt(next.secondsLeft === null ? null : Date.now() + next.secondsLeft * 1000);
  }, [endpoint]);

  const status = view?.status;
  const needsHands = status === "drafting" && !hands;
  useEffect(() => {
    if (gone || status === "finished") return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;
    // One request after another, never two at once: settling a match takes seconds.
    const loop = async (light: boolean) => {
      await refresh(light);
      if (!cancelled) timer = setTimeout(() => loop(!needsHands), POLL_MS);
    };
    timer = setTimeout(() => loop(Boolean(status) && !needsHands), status && !needsHands ? POLL_MS : 0);
    return () => { cancelled = true; clearTimeout(timer); };
  }, [refresh, status, needsHands, gone]);

  /** Sends a move; the draft that comes back is the one that counts. */
  async function move(payload: Record<string, unknown>, optimistic?: DuelDraft) {
    moves.current += 1;
    if (optimistic) setView((prev) => prev && { ...prev, mine: optimistic });
    const mine = moves.current;
    try {
      const res = await fetch(endpoint, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!res.ok) throw new Error(String(res.status));
      const body = (await res.json()) as { mine: DuelDraft; hand: SquadPlayer[] | null };
      if (body.hand) setHands((prev) => ({ ...prev, [String(payload.slot)]: body.hand! }));
      // Quick picks overlap: only the answer to the latest one is current.
      if (moves.current === mine) setView((prev) => prev && { ...prev, mine: body.mine });
      return true;
    } catch {
      await refresh(false);
      return false;
    }
  }

  if (gone) {
    return (
      <Panel>
        <p className="text-[0.95rem]">{t("gone")}</p>
        <Button className="mt-5" onClick={onLeave}>{t("again")}</Button>
      </Panel>
    );
  }
  const notice = offline
    ? <p role="alert" className="mt-4 text-[0.85rem] text-negative">{t("offline")}</p> : null;
  if (!view) {
    return <>{notice}<Panel><Waiting text={t("loading")} /></Panel></>;
  }
  if (view.status === "waiting") {
    return (
      <>
        {notice}
        <OpenRoom
          code={view.code}
          onClose={async () => {
            await fetch(endpoint, { method: "DELETE" }).catch(() => null);
            onLeave();
          }}
        />
      </>
    );
  }
  if (view.status === "finished" && view.result) {
    return <Finished view={view} result={view.result} live={live} onLeave={onLeave} />;
  }
  return (
    <>
      {notice}
      {hands ? (
        <Drafting view={view} hands={hands} closesAt={closesAt} move={move} />
      ) : <Panel><Waiting text={t("loading")} /></Panel>}
    </>
  );
}

function Panel({ children }: { children: React.ReactNode }) {
  return (
    <div className="mt-8 rounded-[16px] border border-border bg-surface px-6 py-10 text-center">
      {children}
    </div>
  );
}

function Waiting({ text }: { text: string }) {
  return (
    <p role="status" className="flex items-center justify-center gap-2 text-[0.92rem] text-muted">
      <Loader2 className="size-4 animate-spin" /> {text}
    </p>
  );
}

function OpenRoom({ code, onClose }: { code: string; onClose: () => void }) {
  const t = useTranslations("squadlab.duel");
  const [copied, setCopied] = useState<"code" | "link" | null>(null);

  async function copy(what: "code" | "link") {
    const { origin, pathname } = window.location;
    try {
      await navigator.clipboard.writeText(what === "code" ? code : `${origin}${pathname}?code=${code}`);
      setCopied(what);
      setTimeout(() => setCopied(null), 2000);
    } catch { /* The code is on screen to be copied by hand. */ }
  }

  return (
    <Panel>
      <h2 className="font-display text-[1.6rem]">{t("waitingTitle")}</h2>
      <p className="mx-auto mt-2 max-w-md text-[0.9rem] leading-relaxed text-muted">{t("waitingLead")}</p>
      <p className="mt-6 select-all font-mono text-[2rem] font-semibold tracking-[0.18em] sm:text-[2.6rem]">{code}</p>
      <div className="mt-5 flex flex-wrap justify-center gap-2">
        <button type="button" onClick={() => copy("code")} aria-label={t("copyCode", { code })}
          className={buttonStyles("secondary", "md")}>
          {copied === "code" ? <Check className="size-4 text-positive" /> : <Copy className="size-4" />}
          {copied === "code" ? t("copied") : t("join.main")}
        </button>
        <button type="button" onClick={() => copy("link")} className={buttonStyles("primary", "md")}>
          {copied === "link" ? <Check className="size-4" /> : <Link2 className="size-4" />}
          {copied === "link" ? t("copied") : t("copyLink")}
        </button>
      </div>
      <button type="button" onClick={onClose}
        className="mt-7 min-h-10 text-[0.83rem] text-muted underline underline-offset-4 hover:text-text">
        {t("close")}
      </button>
    </Panel>
  );
}

/** The clock and the rival's count. The last minute is the only one in red. */
function DraftBar({ view, closesAt }: { view: DuelView; closesAt: number | null }) {
  const t = useTranslations("squadlab.duel");
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  const left = closesAt === null ? 0 : Math.max(0, Math.ceil((closesAt - now) / 1000));
  const rival = view.rival!;
  return (
    <div className="sticky top-16 z-30 mt-6 flex items-center gap-4 rounded-[12px] border border-border bg-surface px-4 py-3 text-[0.86rem] shadow-lg">
      <span className={cn("flex items-center gap-1.5 font-semibold tabular-nums", left < 60 && "text-negative")}>
        <Clock className="size-4" aria-hidden />
        <span className="sr-only">{t("timeLeft")}</span>
        {Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")}
      </span>
      <span className="min-w-0 flex-1">
        <span className="block truncate text-right text-muted">
          {rival.ready ? t("rivalReady", { rival: rival.alias })
            : t("rivalPicks", { rival: rival.alias, n: rival.picked })}
        </span>
        <span className="mt-1.5 block h-1 overflow-hidden rounded-full bg-surface-3" aria-hidden>
          <span className="block h-full rounded-full bg-away transition-[width] duration-500"
            style={{ width: `${(rival.picked / 18) * 100}%` }} />
        </span>
      </span>
    </div>
  );
}

function Drafting({ view, hands, closesAt, move }: {
  view: DuelView;
  hands: Record<string, SquadPlayer[]>;
  closesAt: number | null;
  move: (payload: Record<string, unknown>, optimistic?: DuelDraft) => Promise<boolean>;
}) {
  const t = useTranslations("squadlab.duel");
  const s = useTranslations("squadlab");
  const [pool, setPool] = useState<SquadPool | null>(null);
  const [open, setOpen] = useState<string | null>("Forward_0");
  const [lineup, setLineup] = useState<Lineup | null>(null);
  const [busy, setBusy] = useState(false);
  const [rejected, setRejected] = useState(false);

  // Only for the pitch's shape and the stats popover; the cards are the server's.
  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;
    const load = async () => {
      try {
        const next = await api.squadPool();
        if (!cancelled) setPool(next);
      } catch {
        if (!cancelled) timer = setTimeout(load, POLL_MS);
      }
    };
    void load();
    return () => { cancelled = true; clearTimeout(timer); };
  }, []);

  const slots = useMemo(() => (pool ? buildSlots(pool.slots, pool.benchSlots) : []), [pool]);
  const picks = useMemo(() => Object.fromEntries(
    Object.entries(view.mine.picks).flatMap(([slot, card]) => {
      const found = hands[slot]?.find((c) => c.player === card);
      return found ? [[slot, found]] : [];
    }),
  ) as Record<string, SquadPlayer>, [view.mine.picks, hands]);

  const bar = <DraftBar view={view} closesAt={closesAt} />;
  if (view.mine.lineup) {
    const rival = view.rival!;
    return (
      <>
        {bar}
        <Panel><Waiting text={rival.ready ? t("settling") : t("waitRival", { rival: rival.alias })} /></Panel>
      </>
    );
  }
  if (!pool) return <>{bar}<Panel><Waiting text={t("loading")} /></Panel></>;

  async function send(payload: Record<string, unknown>, optimistic?: DuelDraft) {
    setRejected(false);
    setBusy(true);
    const ok = await move(payload, optimistic);
    setBusy(false);
    setRejected(!ok);
    return ok;
  }
  const warning = rejected ? t("rejected") : null;

  if (lineup) {
    return (
      <>
        {bar}
        <div className="mt-6">
          <LineupEditor
            lineup={lineup}
            setLineup={setLineup}
            formations={pool.formations ?? []}
            roleWeights={pool.roleWeights}
            substatLabels={pool.substatLabels}
            onBack={() => setLineup(null)}
            onPlay={() => send({
              action: "ready",
              xi: lineup.xi.map((p) => p.player), bench: lineup.bench.map((p) => p.player),
            })}
            title={t("lineupTitle")}
            playLabel={t("ready")}
            error={warning}
            meter={() => <p className="mt-5 text-[0.83rem] text-muted">{t("readyNote")}</p>}
            blocked={busy}
          />
        </div>
      </>
    );
  }

  const slot = slots.find((x) => x.key === open);
  const left = rerollsLeft(view.mine);
  const complete = slots.every((x) => picks[x.key]);
  return (
    <>
      {bar}
      {/* The hand goes above the pitch: against the clock, nobody should scroll for it. */}
      {slot ? (
        <div className="mt-5 rounded-[var(--radius-card)] border border-brand bg-surface p-4 sm:p-5">
          <div className="flex items-center justify-between gap-3">
            <p className="text-[0.82rem] font-semibold">
              {slot.bench ? `${s("bench")} · ` : ""}{s(`positions.${slot.position}`)} #{slot.index + 1}
            </p>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={left <= 0 || busy}
                onClick={() => send({ action: "reroll", slot: slot.key })}
                className="flex min-h-9 items-center gap-1.5 whitespace-nowrap rounded-lg border border-border px-2.5 text-[0.78rem] text-muted hover:border-border-strong hover:text-text disabled:pointer-events-none disabled:opacity-40"
              >
                <Dices className="size-3.5" /> {t("rerolls", { n: left })}
              </button>
              <button type="button" onClick={() => setOpen(null)} aria-label={s("close")}
                className="flex size-9 items-center justify-center rounded-lg border border-border text-muted hover:text-text">
                <X className="size-3.5" />
              </button>
            </div>
          </div>
          <div key={`${slot.key}-${view.mine.rerolls[slot.key] ?? 0}`}
            className="mt-4 grid grid-cols-3 gap-2.5 sm:grid-cols-5">
            {(hands[slot.key] ?? []).map((card, i) => (
              <PlayerCard
                key={card.player} player={card} delay={i * 70} dealt
                selected={picks[slot.key]?.player === card.player}
                roleWeights={pool.roleWeights} substatLabels={pool.substatLabels}
                onClick={() => {
                  const next = slots.find((x) => x.key !== slot.key && !picks[x.key]);
                  setOpen(next?.key ?? null);
                  void send({ action: "pick", slot: slot.key, card: card.player }, {
                    ...view.mine, picks: { ...view.mine.picks, [slot.key]: card.player },
                  });
                }}
              />
            ))}
          </div>
        </div>
      ) : null}
      {warning ? <p role="alert" className="mt-4 text-[0.85rem] text-negative">{warning}</p> : null}
      <div className="mt-5 flex flex-wrap items-center gap-3">
        <Button
          className="h-12 px-6"
          disabled={!complete || busy}
          onClick={() => setLineup({
            xi: slots.filter((x) => !x.bench).map((x) => picks[x.key]),
            bench: slots.filter((x) => x.bench).map((x) => picks[x.key]),
          })}
        >
          {s("toLineup")}
        </Button>
        <span className="text-[0.8rem] text-dim">
          {s("picked", { n: Object.keys(picks).length, total: slots.length })}
        </span>
      </div>
      <DraftBoard slots={slots} picks={picks} openSlot={open} onOpen={setOpen}
        roleWeights={pool.roleWeights} substatLabels={pool.substatLabels} />
    </>
  );
}

function Finished({ view, result, live, onLeave }: {
  view: DuelView;
  result: DuelResult;
  live: boolean;
  onLeave: () => void;
}) {
  const t = useTranslations("squadlab.duel");
  const [running, setRunning] = useState(live);
  const [round, setRound] = useState(0);
  const stop = useCallback(() => setRunning(false), []);
  const mine = view.side === "host" ? "home" : "away";
  const theirs = mine === "home" ? "away" : "home";
  const won = result.winner === mine;
  // Not while the match runs: the notice would say who won.
  useEffect(() => { if (!running) announceRewards(); }, [running]);
  const xp = result.xp[mine];
  const fixture = useMemo(
    () => ({ ...result.fixture, ratings: result.ratings[mine] }), [result, mine]);

  return (
    <div className="mt-8">
      {running ? null : (
        <div className="mb-5 rounded-[16px] border border-border bg-surface px-6 py-7 text-center" role="status">
          <p className={cn("font-display text-[2rem] leading-tight", won ? "text-positive" : "text-negative")}>
            {t(won ? "winTitle" : "loseTitle")}
          </p>
          <p className={cn("mt-2 text-[0.9rem]", xp ? "font-semibold text-brand" : "text-muted")}>
            {xp ? t("earned", { xp }) : t("noXp")}
          </p>
          <div className="mt-5 flex flex-wrap justify-center gap-2">
            <Button size="md" onClick={onLeave}>{t("again")}</Button>
            <Button size="md" variant="secondary" onClick={() => { setRound((n) => n + 1); setRunning(true); }}>
              {t("replay")}
            </Button>
          </div>
        </div>
      )}
      <LiveMatch key={round} fixture={fixture} label={t("matchLabel")} teamName={view.alias}
        squadLabel={view.alias} running={running} onFinish={stop} />
      {([mine, theirs] as const).map((side) => (
        <section key={side} className="mt-7">
          <h2 className="text-[0.9rem] font-semibold">{t("squadOf", { name: result.fixture[side] })}</h2>
          <div className="mt-3 grid grid-cols-4 gap-2 sm:grid-cols-6">
            {result.squads[side].map((card, i) => <PlayerCard key={card.player} player={card} size="sm" delay={i * 40} />)}
          </div>
        </section>
      ))}
    </div>
  );
}
