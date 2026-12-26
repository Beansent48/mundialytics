import { createLeague, listLeagues } from "@/lib/leagues-data";
import { readJson, withUser } from "@/lib/user-route";

export const dynamic = "force-dynamic";

export const GET = withUser((userId) => listLeagues(userId));

export const POST = withUser(async (userId, request) => {
  const { name, alias } = await readJson(request);
  return createLeague(userId, name, alias);
});
