import { createDuel, listDuels } from "@/lib/duels-data";
import { readJson, withUser } from "@/lib/user-route";

export const dynamic = "force-dynamic";

export const GET = withUser((userId) => listDuels(userId));

export const POST = withUser(async (userId, request) => {
  const { alias } = await readJson(request);
  return createDuel(userId, alias);
});
