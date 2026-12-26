import { challengeStreak } from "@/lib/gamification-data";
import { gameDay } from "@/lib/picks";
import { readChallenge } from "@/lib/user-data";
import { withUser } from "@/lib/user-route";

export const dynamic = "force-dynamic";

/** Whether today's challenge has been played, and how it went. */
export const GET = withUser(async (userId) => {
  const day = gameDay();
  const [played, streak] = await Promise.all([readChallenge(userId, day), challengeStreak(userId)]);
  return { day, played, streak: streak.current };
});
