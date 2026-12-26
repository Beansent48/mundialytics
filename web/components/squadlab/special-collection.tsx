"use client";

import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";

import { rarityOf, useSpecialReason } from "@/components/squadlab/special";
import { api, type SpecialReason, type SquadPlayer } from "@/lib/api";
import { cn } from "@/lib/utils";

const TAGS: SpecialReason["tag"][] = ["BD", "GS", "EA", "YT", "MN", "TS", "TA", "GG"];

/** Newest first, whether it says 2005, 98/99 or a full date. */
const played = (c: SquadPlayer) => {
  const when = c.special?.date ?? c.season ?? "";
  return /^\d\d\//.test(when) ? `${when < "60" ? "20" : "19"}${when}` : when;
};

/** Every special card there is, owned or not: what is missing is the point. */
export function SpecialCollection({ owned }: { owned: string[] }) {
  const t = useTranslations("profile.special");
  const s = useTranslations("squadlab.special");
  const reason = useSpecialReason();
  const [cards, setCards] = useState<SquadPlayer[]>([]);

  useEffect(() => {
    let cancelled = false;
    // Without the model server the rest of the album still shows.
    api.specialCards().then((all) => { if (!cancelled) setCards(all); }).catch(() => {});
    return () => { cancelled = true; };
  }, []);

  if (!cards.length) return null;
  const have = new Set(owned);
  const count = (list: SquadPlayer[]) => list.filter((c) => have.has(c.player)).length;
  return (
    <section className="mt-6 rounded-[14px] border border-border bg-surface px-4 py-4 sm:px-5">
      <h3 className="text-[0.92rem] font-semibold">{t("title")}</h3>
      <p className="mt-1 text-[0.82rem] text-muted">{t("lead", { have: count(cards), total: cards.length })}</p>
      {TAGS.map((tag) => {
        const group = cards.filter((c) => c.special?.tag === tag)
          .sort((a, b) => played(b).localeCompare(played(a)));
        return (
          <details key={tag} className="mt-2 border-t border-border pt-2">
            <summary className="flex min-h-10 cursor-pointer items-center gap-2 text-[0.86rem]">
              <span className="w-8 text-[0.7rem] font-bold text-brand">{tag}</span>
              <span className="flex-1">
                {s(`${tag}.name`)}
                <span className="ml-2 text-[0.76rem] text-muted">
                  {s(`rarity.${rarityOf(tag)}`)}
                </span>
              </span>
              <span className="tabular-nums text-muted">{count(group)}/{group.length}</span>
            </summary>
            <ul className="grid gap-1.5 pb-2 sm:grid-cols-2 lg:grid-cols-3">
              {group.map((card) => {
                const got = have.has(card.player);
                const why = reason(card);
                return (
                  <li key={card.player} title={why?.note}
                    className={cn("flex flex-wrap items-center gap-x-2 rounded-[8px] border px-2.5 py-1.5 text-[0.78rem]",
                      got ? "border-brand/40 bg-brand-ghost" : "border-border text-muted")}>
                    <span className="min-w-0 flex-1 truncate font-medium">
                      {got ? null : <span className="sr-only">{t("missing", { name: "" })}</span>}
                      {card.display}
                    </span>
                    <span className="shrink-0 tabular-nums">{card.season}</span>
                    {tag === "MN" && why ? (
                      <span className="mt-0.5 w-full leading-snug">
                        <span className="font-medium text-text">{why.stat}.</span> {why.note}
                      </span>
                    ) : null}
                  </li>
                );
              })}
            </ul>
          </details>
        );
      })}
    </section>
  );
}
