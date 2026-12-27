"use client";

import { Bot, Check, Copy, LogOut } from "lucide-react";
import { useTranslations } from "next-intl";
import { useCallback, useEffect, useState } from "react";

import { SignInLink } from "@/components/account/sign-in-link";
import { Button, buttonStyles } from "@/components/ui/button";
import { TableScroll } from "@/components/ui/table-scroll";
import type { LeagueRow, LeagueSummary } from "@/lib/leagues-data";
import { cn } from "@/lib/utils";

const ENDPOINT = "/api/user/leagues";
const inputClass =
  "h-11 w-full rounded-[10px] border border-border bg-bg px-3.5 text-[0.95rem] " +
  "placeholder:text-dim focus:border-brand";

type Table = { id: string; name: string; code: string; rows: LeagueRow[] };

async function get<T>(path: string): Promise<T | null> {
  try {
    const res = await fetch(path, { cache: "no-store" });
    return res.ok ? ((await res.json()) as T) : null;
  } catch {
    return null;
  }
}

/** The server's refusals, as message keys. */
const ERRORS: Record<string, string> = {
  "no league with that code": "badCode",
  "alias taken": "aliasTaken",
  "league is full": "full",
  "too many leagues": "tooMany",
};

export function LeaguesPanel({ signedIn }: { signedIn: boolean }) {
  const t = useTranslations("picks.leagues");
  const [leagues, setLeagues] = useState<LeagueSummary[] | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [table, setTable] = useState<Table | null>(null);
  const [failed, setFailed] = useState(false);
  const [reload, setReload] = useState(0);
  const refresh = useCallback(() => setReload((n) => n + 1), []);

  useEffect(() => {
    if (!signedIn) return;
    let cancelled = false;
    (async () => {
      const list = await get<LeagueSummary[]>(ENDPOINT);
      if (cancelled) return;
      setFailed(!list);
      if (list) setLeagues(list);
    })();
    return () => { cancelled = true; };
  }, [signedIn, reload]);

  const current = leagues?.find((l) => l.id === selected)?.id ?? leagues?.[0]?.id ?? null;
  useEffect(() => {
    if (!current) return;
    let cancelled = false;
    (async () => {
      const next = await get<Table>(`${ENDPOINT}/${current}`);
      if (cancelled) return;
      setFailed(!next);
      if (next) setTable(next);
    })();
    return () => { cancelled = true; };
  }, [current, reload]);

  if (!signedIn) {
    return (
      <div className="mt-8 rounded-[14px] border border-border bg-surface px-6 py-10 text-center">
        <p className="mx-auto max-w-md text-[0.9rem] leading-relaxed text-muted">{t("signedOut")}</p>
        <SignInLink className={cn(buttonStyles("primary", "md"), "mt-5")}>{t("signIn")}</SignInLink>
      </div>
    );
  }

  return (
    <div className="mt-6">
      {failed ? <p role="alert" className="mb-4 text-[0.85rem] text-negative">{t("failed")}</p> : null}
      {leagues && leagues.length > 1 ? (
        <div role="group" aria-label={t("mine")} className="mb-4 flex flex-wrap gap-2">
          {leagues.map((l) => (
            <button
              key={l.id} type="button" aria-pressed={l.id === current}
              onClick={() => setSelected(l.id)}
              className={cn(
                "min-h-10 rounded-full border px-4 text-[0.84rem] font-medium",
                l.id === current ? "border-brand bg-brand-ghost text-brand" : "border-border text-muted",
              )}
            >
              {l.name}
            </button>
          ))}
        </div>
      ) : null}

      {current && table?.id === current ? (
        <LeagueTable table={table} onLeft={() => { setTable(null); setSelected(null); refresh(); }} />
      ) : null}
      {leagues?.length === 0 ? (
        <p className="mb-5 text-[0.9rem] leading-relaxed text-muted">{t("none")}</p>
      ) : null}

      {leagues ? (
        <div className="mt-8 grid gap-4 sm:grid-cols-2">
          <LeagueForm kind="join" onDone={(id) => { setSelected(id); refresh(); }} />
          <LeagueForm kind="create" onDone={(id) => { setSelected(id); refresh(); }} />
        </div>
      ) : null}
    </div>
  );
}

function LeagueTable({ table, onLeft }: { table: Table; onLeft: () => void }) {
  const t = useTranslations("picks.leagues");
  const [copied, setCopied] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const [error, setError] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(table.code);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch { /* The code is on screen to be copied by hand. */ }
  }

  async function leave() {
    try {
      const res = await fetch(`${ENDPOINT}/${table.id}`, { method: "DELETE" });
      if (res.ok) return onLeft();
    } catch { /* Said below. */ }
    setError(true);
  }

  return (
    <section className="rounded-[14px] border border-border bg-surface">
      <div className="flex flex-wrap items-center gap-3 px-4 py-4 sm:px-5">
        <h2 className="font-display min-w-0 flex-1 break-words text-[1.3rem]">{table.name}</h2>
        <button type="button" onClick={copy} className={buttonStyles("secondary", "md")}
          aria-label={t("copy", { code: table.code })}>
          {copied ? <Check className="size-4 text-positive" /> : <Copy className="size-4" />}
          <span className="font-mono tracking-wider">{table.code}</span>
        </button>
      </div>
      <TableScroll label={table.name}>
        <table className="w-full text-[0.86rem]">
          <thead>
            <tr className="border-y border-border text-left text-[0.72rem] text-muted">
              <th scope="col" className="py-2 pl-4 pr-2 font-medium sm:pl-5">#</th>
              <th scope="col" className="px-2 py-2 font-medium">{t("player")}</th>
              <th scope="col" className="px-2 py-2 text-right font-medium">{t("week")}</th>
              <th scope="col" className="hidden px-2 py-2 text-right font-medium sm:table-cell">{t("challenge")}</th>
              <th scope="col" className="py-2 pl-2 pr-4 text-right font-medium sm:pr-5">{t("total")}</th>
            </tr>
          </thead>
          <tbody>
            {table.rows.map((row, i) => (
              <tr key={row.model ? "model" : row.alias}
                className={cn("border-b border-border last:border-0", row.me && "bg-brand-ghost font-semibold")}>
                <td className="py-3 pl-4 pr-2 tabular-nums text-muted sm:pl-5">{i + 1}</td>
                <td className="max-w-[9rem] break-words px-2 py-3 sm:max-w-none">
                  <span className="inline-flex items-center gap-1.5">
                    {row.model ? <Bot className="size-3.5 shrink-0 text-brand" aria-label={t("model")} /> : null}
                    {row.alias}{row.me ? <span className="sr-only"> ({t("you")})</span> : null}
                  </span>
                </td>
                <td className="px-2 py-3 text-right tabular-nums">{row.week}</td>
                <td className="hidden px-2 py-3 text-right tabular-nums sm:table-cell">{row.challenge ?? "—"}</td>
                <td className="py-3 pl-2 pr-4 text-right tabular-nums sm:pr-5">{row.points}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableScroll>
      <div className="flex flex-wrap items-center gap-3 border-t border-border px-4 py-3 sm:px-5">
        <p className="flex-1 text-[0.76rem] text-muted">{t("since")}</p>
        {leaving ? (
          <>
            <Button size="md" variant="secondary" onClick={() => setLeaving(false)}>{t("stay")}</Button>
            <Button size="md" variant="outline" onClick={leave}>{t("leaveConfirm")}</Button>
          </>
        ) : (
          <Button size="md" variant="ghost" onClick={() => setLeaving(true)}>
            <LogOut className="size-4" /> {t("leave")}
          </Button>
        )}
        {error ? <p role="alert" className="w-full text-[0.8rem] text-negative">{t("failed")}</p> : null}
      </div>
    </section>
  );
}

function LeagueForm({ kind, onDone }: { kind: "join" | "create"; onDone: (id: string) => void }) {
  const t = useTranslations("picks.leagues");
  const [main, setMain] = useState("");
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
        body: JSON.stringify({ [kind === "join" ? "code" : "name"]: main, alias }),
      });
      const body = await res.json();
      if (res.ok) {
        setMain("");
        setAlias("");
        setBusy(false);
        onDone(body.id);
        return;
      }
      message = ERRORS[body.error] ?? "unknown";
    } catch { /* Falls through to the general message. */ }
    setError(message);
    setBusy(false);
  }

  return (
    <form onSubmit={submit} className="rounded-[14px] border border-border bg-surface p-4 sm:p-5">
      <h2 className="text-[0.98rem] font-semibold">{t(`${kind}.title`)}</h2>
      <label htmlFor={`${kind}-main`} className="mt-4 block text-[0.78rem] text-muted">{t(`${kind}.main`)}</label>
      <input id={`${kind}-main`} required value={main} onChange={(e) => setMain(e.target.value)}
        minLength={2} maxLength={kind === "join" ? 12 : 40} autoComplete="off"
        autoCapitalize={kind === "join" ? "characters" : undefined}
        className={cn(inputClass, "mt-1", kind === "join" && "font-mono uppercase tracking-wider")} />
      <label htmlFor={`${kind}-alias`} className="mt-3 block text-[0.78rem] text-muted">{t("alias")}</label>
      <input id={`${kind}-alias`} required value={alias} onChange={(e) => setAlias(e.target.value)}
        minLength={2} maxLength={20} autoComplete="off" aria-describedby={`${kind}-hint`}
        className={cn(inputClass, "mt-1")} />
      <p id={`${kind}-hint`} className="mt-1 text-[0.74rem] text-muted">{t("aliasHint")}</p>
      {error ? <p role="alert" className="mt-3 text-[0.82rem] text-negative">{t(`errors.${error}`)}</p> : null}
      <Button type="submit" disabled={busy} className="mt-4 h-11 w-full">{t(`${kind}.submit`)}</Button>
    </form>
  );
}
