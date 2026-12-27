"use client";

import { Flame } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Link } from "@/i18n/navigation";
import type { DailyChallenge } from "@/lib/squadlab-runs";
import { stageIn } from "@/lib/stage";
import { cn } from "@/lib/utils";

/** The day's table, and the nickname that puts you in it. */
export function ChallengeTable({ daily, signedIn, onChange }: {
  daily: DailyChallenge;
  signedIn: boolean;
  onChange: () => void;
}) {
  const t = useTranslations("squadlab.table");
  const [which, setWhich] = useState<"today" | "yesterday">("today");
  const locale = useLocale();
  const table = daily[which];
  return (
    <section className="mt-6 rounded-[14px] border border-border bg-surface px-4 py-4 sm:px-5" aria-labelledby="table-title">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="table-title" className="text-[0.95rem] font-semibold">{t("title")}</h2>
        <div className="flex gap-1">
          {(["today", "yesterday"] as const).map((key) => (
            <button
              key={key}
              type="button"
              aria-pressed={which === key}
              onClick={() => setWhich(key)}
              className={cn("min-h-9 rounded-[9px] px-3 text-[0.8rem] font-medium",
                which === key ? "bg-brand-ghost text-brand" : "text-muted hover:text-text")}
            >
              {t(key)}
            </button>
          ))}
        </div>
      </div>
      {table.rows.length ? (
        <table className="mt-3 w-full text-[0.85rem]">
          <thead className="text-left text-[0.72rem] text-dim">
            <tr>
              <th scope="col" className="w-8 pb-1.5 font-medium">#</th>
              <th scope="col" className="pb-1.5 font-medium">{t("player")}</th>
              <th scope="col" className="pb-1.5 text-right font-medium">{t("streak")}</th>
              <th scope="col" className="pb-1.5 text-right font-medium">{t("points")}</th>
            </tr>
          </thead>
          <tbody>
            {table.rows.map((row) => (
              <tr key={row.name} className={cn("border-t border-border", row.me && "bg-brand-ghost font-semibold")}>
                <td className="py-2 tabular-nums text-muted">{row.rank}</td>
                <td className="py-2 pr-2">
                  <span className="block break-words">{row.name}</span>
                  <span className="block text-[0.74rem] font-normal text-muted">{stageIn(locale, row.stage)}</span>
                </td>
                <td className="py-2 text-right tabular-nums">
                  {row.streak > 1 ? (
                    <span className="inline-flex items-center gap-1">
                      <Flame className="size-3.5 text-warning" aria-hidden />{row.streak}
                    </span>
                  ) : "—"}
                </td>
                <td className="py-2 text-right font-semibold tabular-nums">{row.score}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : <p className="mt-3 text-[0.85rem] text-muted">{t(table.players ? "unnamed" : "empty")}</p>}
      {table.players ? (
        <p className="mt-3 text-[0.76rem] text-muted">{t("players", { n: table.players })}</p>
      ) : null}
      <Link href="/ranking" className="mt-2 inline-flex min-h-9 items-center text-[0.8rem] font-medium text-brand hover:underline">
        {t("general")}
      </Link>
      {signedIn ? <Nickname onSaved={onChange} /> : null}
    </section>
  );
}

/** The name the public rankings show. Without one you are in none of them. */
export function Nickname({ onSaved }: { onSaved: () => void }) {
  const t = useTranslations("squadlab.table");
  const [saved, setSaved] = useState<string | null | undefined>(undefined);
  const [text, setText] = useState("");
  const [error, setError] = useState<"taken" | "failed" | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetch("/api/user/settings", { cache: "no-store" })
      .then((res) => (res.ok ? res.json() : null))
      .then((settings) => {
        if (cancelled || !settings) return;
        setSaved(settings.nickname);
        setText(settings.nickname ?? "");
      })
      .catch(() => {});
    return () => { cancelled = true; };
  }, []);

  async function save(nickname: string | null) {
    setBusy(true);
    setError(null);
    try {
      const res = await fetch("/api/user/settings", {
        method: "PUT",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ nickname }),
      });
      const body = await res.json();
      if (res.ok) {
        setSaved(body.nickname);
        setText(body.nickname ?? "");
        onSaved();
      } else {
        setError(body.error === "nickname taken" ? "taken" : "failed");
      }
    } catch {
      setError("failed");
    }
    setBusy(false);
  }

  if (saved === undefined) return null;
  return (
    <form
      className="mt-4 border-t border-border pt-4"
      onSubmit={(event) => { event.preventDefault(); void save(text); }}
    >
      <label htmlFor="nickname" className="text-[0.84rem] font-medium">{t(saved ? "nickname" : "join")}</label>
      <p id="nickname-hint" className="mt-0.5 text-[0.76rem] text-muted">{t("hint")}</p>
      <div className="mt-2 flex flex-wrap gap-2">
        <input
          id="nickname" required minLength={2} maxLength={20} autoComplete="off"
          aria-describedby="nickname-hint" value={text} onChange={(e) => setText(e.target.value)}
          className="h-10 min-w-0 flex-1 rounded-[10px] border border-border bg-bg px-3 text-[0.9rem]  focus:border-brand"
        />
        <Button size="md" type="submit" disabled={busy || text.trim() === (saved ?? "")}>{t("save")}</Button>
        {saved ? (
          <Button size="md" type="button" variant="secondary" disabled={busy} onClick={() => save(null)}>
            {t("leave")}
          </Button>
        ) : null}
      </div>
      {error ? <p role="alert" className="mt-2 text-[0.8rem] text-negative">{t(`errors.${error}`)}</p> : null}
    </form>
  );
}
