import { eq, notExists, sql } from "drizzle-orm";

import { pickLeague, pickLeagueMember } from "@/lib/db/app-schema";
import { getDb } from "@/lib/db/client";

// Apart from leagues-data.ts because lib/auth.ts needs it, and everything there
// reaches lib/user-route.ts, which imports lib/auth.ts back.
/** Also runs after an account is deleted: its memberships went with it. */
export async function deleteEmptyLeagues(): Promise<void> {
  await getDb().delete(pickLeague).where(notExists(
    getDb().select({ one: sql`1` }).from(pickLeagueMember)
      .where(eq(pickLeagueMember.leagueId, pickLeague.id)),
  ));
}
