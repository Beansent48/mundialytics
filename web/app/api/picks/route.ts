import { headers } from "next/headers";
import { NextResponse } from "next/server";

import { auth } from "@/lib/auth";
import { readPicks } from "@/lib/picks-data";

/**
 * The daily prediction game, for anybody.
 *
 * Not under `/api/user`: the questions are public, and signed in the same
 * answer also carries that person's picks. So it is never cached.
 */
export const dynamic = "force-dynamic";

export async function GET(): Promise<NextResponse> {
  const session = await auth.api.getSession({ headers: await headers() });
  return NextResponse.json(await readPicks(session?.user.id ?? null), {
    headers: { "cache-control": "no-store, private" },
  });
}
