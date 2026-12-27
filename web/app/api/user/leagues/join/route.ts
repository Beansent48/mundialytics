import { joinLeague } from "@/lib/leagues-data";
import { readJson, withUser } from "@/lib/user-route";

export const dynamic = "force-dynamic";

export const POST = withUser(async (userId, request) => {
  const { code, alias } = await readJson(request);
  return joinLeague(userId, code, alias);
});
