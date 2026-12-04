import { NextResponse } from "next/server";

import { seedAchievements } from "@/lib/gamification-data";
import { authorizedBySecret } from "@/lib/route-secret";

export const dynamic = "force-dynamic";

/**
 * Seed the achievement catalogue. Idempotent: safe to call repeatedly.
 * Same auth as /api/revalidate (lib/route-secret.ts).
 */
export async function POST(request: Request) {
  if (!authorizedBySecret(request)) {
    return NextResponse.json({ error: "unauthorized" }, { status: 401 });
  }

  await seedAchievements("es");
  return NextResponse.json({ ok: true });
}
