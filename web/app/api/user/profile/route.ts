import {
  albumStats,
  awardAchievements,
  readAchievements,
  readProfileStats,
  readProgress,
  readXpHistory,
} from "@/lib/gamification-data";
import { withUser } from "@/lib/user-route";

export const dynamic = "force-dynamic";

export const GET = withUser(async (userId) => {
  // Achievements added after somebody had already reached them: given here,
  // where a full bar without its medal would be seen.
  await awardAchievements(userId, []);
  const [progress, achievements, stats, album, history] = await Promise.all([
    readProgress(userId),
    readAchievements(userId),
    readProfileStats(userId),
    albumStats(userId),
    readXpHistory(userId),
  ]);

  return { progress, achievements, stats, album, history };
});
