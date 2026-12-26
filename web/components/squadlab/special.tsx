"use client";

import { useFormatter, useTranslations } from "next-intl";

import type { SpecialReason, SquadPlayer } from "@/lib/api";

export const isSpecialEdition = (kind: string) => kind === "premio" || kind === "partido";

export type Rarity = "rare" | "epic" | "mythic";

/** The names of special_weight() in squadlab/cards.py: what is dealt less, sounds like it. */
export function rarityOf(tag: SpecialReason["tag"]): Rarity {
  if (tag === "BD") return "mythic";
  return isLeagueAward(tag) ? "rare" : "epic";
}

/** Best in a league (95). The other awards are for the best in Europe or beyond. */
const isLeagueAward = (tag: SpecialReason["tag"]) => tag === "TS" || tag === "TA" || tag === "GG";

/** The look of a card that is not an ordinary current one: a class, .mv-card-*. */
export function designOf({ kind, special }: SquadPlayer): string {
  if (kind !== "premio" || !special) return kind;
  if (special.tag === "BD") return "bd";
  return isLeagueAward(special.tag) ? "liga" : "premio";
}

type SpecialText = {
  name: string;
  stat: string;
  note: string;
  /** A historic performance only: the figure it is remembered by, and its story. */
  moment?: { mark: string; match: string; date: string; story: string };
};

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
    if (tag === "YT") {
      return { name: t("YT.name"), stat: t("YT.stat", { when }), note: t("YT.note", { team, when }) };
    }
    if (tag === "MN") {
      if (!moment) return { name: t("MN.name"), stat: when, note: team };
      const text = (part: string) => t(`moments.${moment}.${part}`);
      // The day it was played, wherever it is read from.
      const day = date ? format.dateTime(new Date(`${date}T12:00:00Z`), {
        day: "numeric", month: "long", year: "numeric", timeZone: "UTC",
      }) : when;
      // A score never breaks across two lines: a word joiner on each side of its hyphen.
      const story = text("story").replace(/(\d)-(?=\d)/g, "$1\u2060-\u2060");
      return {
        name: t("MN.name"),
        stat: text("title"),
        note: t("MN.note", { match: text("match"), what: text("what"), date: day }),
        moment: { mark: text("mark"), match: text("match"), date: day, story },
      };
    }
    // The Zamora counts goals conceded; England's trophy, clean sheets.
    const key = tag === "GG" && league === "La Liga" ? "ZM" : tag;
    return {
      name: t(`${key}.name`),
      stat: t(`${key}.stat`, { n }),
      note: t(`${key}.note`, { league: league ?? "", when, team }),
    };
  };
}
