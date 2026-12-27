"use client";

import { useFormatter, useTranslations } from "next-intl";
import { useCallback, useEffect, useState } from "react";

import { SignInLink } from "@/components/account/sign-in-link";
import { LevelBadge } from "@/components/gamification/badges";
import { Nickname } from "@/components/squadlab/challenge-table";
import { Button } from "@/components/ui/button";
import { useSession } from "@/lib/auth-client";
import type { Board, Period, Ranking } from "@/lib/ranking-data";
import { cn } from "@/lib/utils";

const BOARDS: Board[] = ["xp", "picks", "duels"];
const PERIODS: Period[] = ["week", "month", "all"];
const MEDALS = ["text-amber-500", "text-slate-400", "text-orange-700"];

export function RankingBoard() {
  const t = useTranslations("ranking");
  const format = useFormatter();
  const tTitles = useTranslations("profile.titles");
  const { data: session } = useSession();
  const user = session?.user.id ?? null;
  const [board, setBoard] = useState<Board>("xp");
  const [period, setPeriod] = useState<Period>("week");
  const [reload, setReload] = useState(0);
  const refresh = useCallback(() => setReload((n) => n + 1), []);
  const key = `${board}/${period}`;
  const [loaded, setLoaded] = useState<{ key: string; table: Ranking | null } | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetch(`/api/ranking?board=${board}&period=${period}`, { cache: "no-store" })
      .then((res) => (res.ok ? (res.json() as Promise<Ranking>) : null))
      .catch(() => null)
      .then((table) => { if (!cancelled) setLoaded({ key, table }); });
    return () => { cancelled = true; };
  }, [board, period, key, user, reload]);

  const current = loaded?.key === key ? loaded : null;
  const table = current?.table;
  const outside = table?.me && !table.rows.some((r) => r.me) ? table.me : null;

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-border pb-3">
        <Choice label={t("board")} options={BOARDS} value={board} onChange={setBoard} text={(b) => t(`boards.${b}`)} strong />
        <Choice label={t("period")} options={PERIODS} value={period} onChange={setPeriod} text={(p) => t(`periods.${p}`)} />
      </div>
      <p className="mt-3 text-[0.82rem] text-muted">{t(`about.${board}`)}</p>

      <div className="mt-4 min-h-40" aria-busy={!current}>
        {!current ? (
          <div className="flex animate-pulse flex-col gap-2">
            {[0, 1, 2].map((i) => <div key={i} className="h-14 rounded-[12px] bg-surface-2" />)}
          </div>
        ) : !table ? (
          <div className="rounded-[14px] border border-border bg-surface px-6 py-8 text-center">
            <p className="text-[0.9rem] text-muted">{t("failed")}</p>
            <Button size="md" variant="secondary" className="mt-4" onClick={refresh}>{t("retry")}</Button>
          </div>
        ) : !table.rows.length ? (
          <p className="rounded-[14px] border border-border bg-surface px-6 py-8 text-center text-[0.9rem] text-muted">
            {t(table.players ? "unnamed" : "empty")}
          </p>
        ) : (
          <table className="w-full text-[0.9rem]">
            <thead className="sr-only">
              <tr><th scope="col">{t("rank")}</th><th scope="col">{t("player")}</th><th scope="col">{t(`units.${board}`)}</th></tr>
            </thead>
            <tbody>
              {table.rows.map((row) => (
                <tr key={row.name} className={cn("border-b border-border", row.me && "bg-brand-ghost")}>
                  <td className={cn("w-11 py-2.5 pl-2 text-[1rem] font-bold tabular-nums", MEDALS[row.rank - 1] ?? "text-dim")}>
                    {row.rank}
                  </td>
                  <td className="py-2.5">
                    <div className="flex items-center gap-3">
                      <LevelBadge level={row.level} size="sm" />
                      <div className="min-w-0">
                        <p className="break-words font-semibold leading-tight">
                          {row.name}{row.me ? <span className="font-normal text-brand"> · {t("you")}</span> : null}
                        </p>
                        <p className="text-[0.75rem] text-muted">{tTitles(row.titleKey)}</p>
                      </div>
                    </div>
                  </td>
                  <td className="py-2.5 pr-2 text-right font-semibold tabular-nums">
                    {format.number(row.score)} <span className="text-[0.75rem] font-normal text-muted">{t(`units.${board}`)}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {outside ? (
        <p className="mt-3 rounded-[12px] bg-brand-ghost px-4 py-3 text-[0.86rem]">
          {t(outside.named ? "mine" : "mineUnnamed", { rank: outside.rank, players: table!.players, score: outside.score })}
        </p>
      ) : null}
      {table?.players ? <p className="mt-3 text-[0.78rem] text-muted">{t("players", { n: table.players })}</p> : null}
      {user ? <Nickname onSaved={refresh} /> : (
        <p className="mt-5 text-[0.86rem] text-muted">
          {t.rich("signedOut", {
            link: (text) => <SignInLink className="font-medium text-brand hover:underline">{text}</SignInLink>,
          })}
        </p>
      )}
    </>
  );
}

function Choice<T extends string>({ label, options, value, onChange, text, strong }: {
  label: string; options: T[]; value: T; onChange: (v: T) => void; text: (v: T) => string; strong?: boolean;
}) {
  return (
    <div role="group" aria-label={label} className="flex gap-1">
      {options.map((o) => (
        <button key={o} type="button" aria-pressed={value === o} onClick={() => onChange(o)}
          className={cn("min-h-10 rounded-[9px] px-3 font-medium transition-colors",
            strong ? "text-[0.9rem]" : "text-[0.8rem]",
            value === o ? "bg-brand-ghost text-brand" : "text-muted hover:text-text")}>
          {text(o)}
        </button>
      ))}
    </div>
  );
}
