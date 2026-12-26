"use client";

import { useFormatter, useTranslations } from "next-intl";

import type { SpecialReason, SquadPlayer } from "@/lib/api";

export const isSpecialEdition = (kind: string) => kind === "premio" || kind === "partido";

export type Rarity = "rare" | "epic" | "mythic";

/** The names of special_weight() in squadlab/cards.py: what is dealt less, sounds like it. */
export function rarityOf(tag: SpecialReason["tag"]): Rarity {
  if (tag === "BD") return "mythic";
  if (tag === "TA") return "rare";
  return "epic";
}

type SpecialText = { name: string; stat: string; note: string };

/** Why an award or a historic performance exists, in the reader's language. */
export function useSpecialReason(): (player: SquadPlayer) => SpecialText | null {
  const t = useTranslations("squadlab.special");
  const format = useFormatter();
  return ({ special, season, team }) => {
    if (!special) return null;
    const { tag, value, league, moment, date } = special;
    const n = value ?? 0;
    const when = season ?? "";
    if (tag === "BD") {
      return { name: t("BD.name"), stat: t("BD.stat", { when }), note: t("BD.note", { team }) };
    }
    if (tag === "MN") {
      return {
        name: t("MN.name"),
        stat: moment ? t(`moments.${moment}.title`) : when,
        note: t("MN.note", {
          what: moment ? t(`moments.${moment}.what`) : team,
          // The day it was played, wherever it is read from.
          date: date ? format.dateTime(new Date(`${date}T12:00:00Z`), {
            day: "numeric", month: "long", year: "numeric", timeZone: "UTC",
          }) : when,
        }),
      };
    }
    // The Zamora counts goals conceded; England's trophy, clean sheets.
    const key = tag === "GG" && league === "La Liga" ? "ZM" : tag;
    return {
      name: t(`${key}.name`),
      stat: t(`${key}.stat`, { n }),
      note: t(`${key}.note`, { league: league ?? "", when }),
    };
  };
}
