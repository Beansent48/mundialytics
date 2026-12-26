import { closeDuel, playDuelTurn, readDuel } from "@/lib/duels-data";
import { readJson, withUser } from "@/lib/user-route";

export const dynamic = "force-dynamic";

function idFrom(request: Request): string {
  const { pathname } = new URL(request.url);
  return decodeURIComponent(pathname.slice(pathname.lastIndexOf("/") + 1));
}

export const GET = withUser((userId, request) =>
  readDuel(userId, idFrom(request), new URL(request.url).searchParams.has("light")));

export const POST = withUser(async (userId, request) =>
  playDuelTurn(userId, idFrom(request), await readJson(request)));

export const DELETE = withUser(async (userId, request) => {
  await closeDuel(userId, idFrom(request));
  return { closed: true };
});
