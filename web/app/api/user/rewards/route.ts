import { claimRewards } from "@/lib/gamification-data";
import { withUser } from "@/lib/user-route";

export const dynamic = "force-dynamic";

/** What was earned and not announced yet. A POST because asking changes it. */
export const POST = withUser((userId) => claimRewards(userId));
