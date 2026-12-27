"use client";

import { useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { SignInLink } from "@/components/account/sign-in-link";
import { DuelRoom } from "@/components/squadlab/duel-room";
import { Button, buttonStyles } from "@/components/ui/button";
import { usePathname, useRouter } from "@/i18n/navigation";
import { useSession } from "@/lib/auth-client";
import {
  DRAFT_MINUTES, DUEL_REROLLS, DUEL_XP, PAID_DUELS_A_DAY, type DuelSummary,
} from "@/lib/duels";
import { cn } from "@/lib/utils";

const ENDPOINT = "/api/user/squadlab/duels";
const inputClass =
  "mt-1 h-11 w-full rounded-[10px] border border-border bg-bg px-3.5 text-[0.95rem] " +
  "placeholder:text-dim focus:border-brand";

/** The server's refusals, as message keys. */
const ERRORS: Record<string, string> = {
  "no duel with that code": "badCode",
  "alias taken": "aliasTaken",
  "duel is full": "full",
};

/** The rooms you have, or the one you are in: `?room=` survives a reload. */
export function Duels() {
  const t = useTranslations("squadlab.duel");
  const { data: session, isPending } = useSession();
  const query = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const room = query.get("room");
  const [rooms, setRooms] = useState<DuelSummary[] | null>(null);
  const signedIn = Boolean(session);

  useEffect(() => {
    if (!signedIn || room) return;
    let cancelled = false;
    (async () => {
      const res = await fetch(ENDPOINT, { cache: "no-store" }).catch(() => null);
      const list = res?.ok ? ((await res.json()) as DuelSummary[]) : [];
      if (!cancelled) setRooms(list);
    })();
    return () => { cancelled = true; };
  }, [signedIn, room]);

  const enter = (id: string) => router.push(`${pathname}?room=${id}`);

  if (isPending) return null;
  if (!signedIn) {
    return (
      <div className="mt-8 rounded-[14px] border border-border bg-surface px-6 py-10 text-center">
        <p className="mx-auto max-w-md text-[0.9rem] leading-relaxed text-muted">{t("signedOut")}</p>
        <SignInLink className={cn(buttonStyles("primary", "md"), "mt-5")}>{t("signIn")}</SignInLink>
      </div>
    );
  }
  if (room) return <DuelRoom key={room} id={room} onLeave={() => router.push(pathname)} />;

  return (
    <div className="mt-4 max-w-2xl">
      <p className="text-[0.95rem] leading-relaxed text-muted">{t("lead")}</p>
      <div className="mt-6 grid gap-4 sm:grid-cols-2">
        <RoomForm kind="create" onDone={enter} />
        <RoomForm kind="join" code={query.get("code") ?? ""} onDone={enter} />
      </div>
      <p className="mt-4 text-[0.8rem] leading-relaxed text-muted">
        {t("rules", {
          minutes: DRAFT_MINUTES, rerolls: DUEL_REROLLS,
          win: DUEL_XP.win, loss: DUEL_XP.loss, paid: PAID_DUELS_A_DAY,
        })}
      </p>

      {rooms?.length ? (
        <section className="mt-9">
          <h2 className="text-[0.66rem] font-semibold uppercase tracking-[0.13em] text-dim">{t("mine")}</h2>
          <ul className="mt-3 flex flex-col gap-2">
            {rooms.map((duel) => (
              <li key={duel.id}>
                <button
                  type="button"
                  onClick={() => enter(duel.id)}
                  className="flex min-h-12 w-full items-center gap-3 rounded-[12px] border border-border bg-surface px-4 py-3 text-left hover:border-border-strong"
                >
                  <span className="min-w-0 flex-1 break-words text-[0.88rem]">
                    {duel.outcome ? (
                      <>
                        <span className={cn("font-semibold", duel.outcome.won ? "text-positive" : "text-negative")}>
                          {t(duel.outcome.won ? "won" : "lost")}
                        </span>{" "}
                        <span className="tabular-nums">{duel.outcome.score}</span>{" "}
                        <span className="text-muted">{t("versus", { rival: duel.rival ?? "" })}</span>
                      </>
                    ) : t(`status.${duel.status}`, { code: duel.code, rival: duel.rival ?? "" })}
                  </span>
                  <span className="shrink-0 text-[0.8rem] font-medium text-brand">{t("open")}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </div>
  );
}

function RoomForm({ kind, code: given = "", onDone }: {
  kind: "create" | "join";
  code?: string;
  onDone: (id: string) => void;
}) {
  const t = useTranslations("squadlab.duel");
  const [code, setCode] = useState(given);
  const [alias, setAlias] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    let message = "unknown";
    try {
      const res = await fetch(kind === "join" ? `${ENDPOINT}/join` : ENDPOINT, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(kind === "join" ? { code, alias } : { alias }),
      });
      const body = await res.json();
      if (res.ok) return onDone(body.id);
      message = ERRORS[body.error] ?? "unknown";
    } catch { /* Falls through to the general message. */ }
    setError(message);
    setBusy(false);
  }

  return (
    <form onSubmit={submit} className="flex flex-col rounded-[14px] border border-border bg-surface p-4 sm:p-5">
      <h2 className="text-[0.98rem] font-semibold">{t(`${kind}.title`)}</h2>
      <p className="mb-4 mt-1 text-[0.8rem] text-muted">{t(`${kind}.lead`)}</p>
      {kind === "join" ? (
        <>
          <label htmlFor="duel-code" className="text-[0.78rem] text-muted">{t("join.main")}</label>
          <input id="duel-code" required value={code} onChange={(e) => setCode(e.target.value)}
            maxLength={12} autoComplete="off" autoCapitalize="characters"
            className={cn(inputClass, "mb-3 font-mono uppercase tracking-wider")} />
        </>
      ) : null}
      <label htmlFor={`duel-${kind}-alias`} className="text-[0.78rem] text-muted">{t("alias")}</label>
      <input id={`duel-${kind}-alias`} required value={alias} onChange={(e) => setAlias(e.target.value)}
        minLength={2} maxLength={20} autoComplete="off" aria-describedby={`duel-${kind}-hint`} className={inputClass} />
      <p id={`duel-${kind}-hint`} className="mt-1 text-[0.74rem] text-muted">{t("aliasHint")}</p>
      {error ? <p role="alert" className="mt-3 text-[0.82rem] text-negative">{t(`errors.${error}`)}</p> : null}
      <Button type="submit" disabled={busy} className="mt-auto h-11 w-full">{t(`${kind}.submit`)}</Button>
    </form>
  );
}
