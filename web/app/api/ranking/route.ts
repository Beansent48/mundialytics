import { headers } from "next/headers";
import { NextResponse } from "next/server";

import { auth } from "@/lib/auth";
import { BOARDS, PERIODS, readRanking, type Board, type Period } from "@/lib/ranking-data";

/** The public ranking. Signed in, it also says where you are, so never cached. */
export const dynamic = "force-dynamic";

export async function GET(request: Request): Promise<NextResponse> {
  const params = new URL(request.url).searchParams;
  const board = (params.get("board") ?? "xp") as Board;
  const period = (params.get("period") ?? "week") as Period;
  if (!BOARDS.includes(board) || !PERIODS.includes(period)) {
    return NextResponse.json({ error: "no such ranking" }, { status: 400 });
  }
  const session = await auth.api.getSession({ headers: await headers() });
  return NextResponse.json(await readRanking(board, period, session?.user.id ?? null), {
    headers: { "cache-control": "no-store, private" },
  });
}
