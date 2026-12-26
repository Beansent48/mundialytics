"use client";

import { useFormatter, useTranslations } from "next-intl";

import type { AwardStats, SpecialReason, SquadPlayer } from "@/lib/api";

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

/** A score never breaks across two lines: a word joiner on each side of its hyphen. */
const unbroken = (text: string) => text.replace(/(\d)-(?=\d)/g, "$1\u2060-\u2060");

type SpecialText = {
  name: string;
  stat: string;
  note: string;
  /** A historic performance only: the figure it is remembered by, and its story. */
  moment?: { mark: string; match: string; date: string; story: string };
  /** An award only: what that year was like, and its figures. */
  award?: { story: string | null; facts: string[]; season: string; figures: { label: string; value: number }[] };
};

const FIGURES = ["matches", "clean", "conceded", "goals", "leagueGoals", "assists", "leagueAssists", "shots", "chances"] as const;

/** Which of its facts a season is told with, the most telling first. */
function factsOf(tag: SpecialReason["tag"], s: AwardStats): string[] {
  const out: string[] = [];
  const { lead = 0, share = 0, streak = 0, hattricks = 0, best = 0 } = s;
  if (tag === "GG") return streak > 2 ? ["cleanStreak", "clean"] : ["clean"];
  const what = tag === "TA" || tag === "EA" ? "assists" : "goals";
  if (s.lead !== undefined) out.push(lead > 0 ? `lead.${what}` : `shared.${what}`);
  if (what === "goals") {
    if (best > 3) out.push("bestGoals");
    else if (hattricks > 0) out.push("hattricks");
    if (streak > 5) out.push("streakGoals");
    if (share >= 40) out.push("share");
  } else if (best > 2) {
    out.push("bestAssists");
  }
  if (s.partner) out.push(`partner.${what}`);
  // A season nothing else stands out in still says how much of the attack he was.
  if (out.length < 2 && share > 0) out.push(what === "goals" ? "share" : "shareAssists");
  return out.slice(0, 3);
}

/** Why an award or a historic performance exists, in the reader's language. */
export function useSpecialReason(): (player: SquadPlayer) => SpecialText | null {
  const t = useTranslations("squadlab.special");
  const format = useFormatter();
  const awardOf = (id: string, tag: SpecialReason["tag"], s: AwardStats): SpecialText["award"] => {
    // The words are filed under the card's id without its "pre_".
    const key = `stories.${id.replace(/^pre_/, "")}`;
    return {
      story: t.has(key) ? unbroken(t(key)) : null,
      facts: tag === "BD" || tag === "YT" ? [] : factsOf(tag, s).slice(0, t.has(key) ? 2 : 3).map((f) => t(`facts.${f}`, s)),
      season: t(s.scope === "all" ? "seasonAll" : "seasonLeague", { when: s.season, club: s.club ?? "" }),
      figures: FIGURES.flatMap((f) => {
        const value = s[f];
        if (value === undefined) return [];
        // Next to the league's goals, those of the whole season say so.
        const label = f === "goals" && s.scope === "league" && s.leagueGoals !== undefined ? "allGoals" : f;
        return [{ label: t(`figures.${label}`), value }];
      }),
    };
  };
  return ({ player: id, special, season, team }) => {
    if (!special) return null;
    const award = special.stats ? awardOf(id, special.tag, special.stats) : undefined;
    const { tag, value, league, moment, date } = special;
    const n = value ?? 0;
    const when = season ?? "";
    if (tag === "BD") {
      return { name: t("BD.name"), stat: t("BD.stat", { when }), note: t("BD.note", { team }), award };
    }
    if (tag === "YT") {
      return { name: t("YT.name"), stat: t("YT.stat", { when }), note: t("YT.note", { team, when }), award };
    }
    if (tag === "MN") {
      if (!moment) return { name: t("MN.name"), stat: when, note: team };
      const text = (part: string) => t(`moments.${moment}.${part}`);
      // The day it was played, wherever it is read from.
      const day = date ? format.dateTime(new Date(`${date}T12:00:00Z`), {
        day: "numeric", month: "long", year: "numeric", timeZone: "UTC",
      }) : when;
      const story = unbroken(text("story"));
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
      award,
    };
  };
}
