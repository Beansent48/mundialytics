import { headers } from "next/headers";
import { NextResponse } from "next/server";

import { api } from "@/lib/api";
import { auth } from "@/lib/auth";
import { readLeaderboard } from "@/lib/challenge-data";
import { dailyModifiers } from "@/lib/modifiers";
import { daysBefore, gameDay } from "@/lib/picks";

/**
 * Today's challenge for anybody: its rules and the tables of today and
 * yesterday. Signed in, it also marks which row is yours, so never cached.
 */
export const dynamic = "force-dynamic";

export async function GET(): Promise<NextResponse> {
  const session = await auth.api.getSession({ headers: await headers() });
  const userId = session?.user.id ?? null;
  const day = gameDay();
  const [today, yesterday, modifiers] = await Promise.all([
    readLeaderboard(day, userId),
    readLeaderboard(daysBefore(day, 1), userId),
    // Without the model server the tables still show.
    api.squadDaily(day).then((d) => dailyModifiers(day, d.hands)).catch(() => []),
  ]);
  return NextResponse.json({ day, modifiers, today, yesterday }, {
    headers: { "cache-control": "no-store, private" },
  });
}
