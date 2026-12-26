import { leaveLeague, readLeague } from "@/lib/leagues-data";
import { withUser } from "@/lib/user-route";

export const dynamic = "force-dynamic";

function idFrom(request: Request): string {
  const { pathname } = new URL(request.url);
  return decodeURIComponent(pathname.slice(pathname.lastIndexOf("/") + 1));
}

export const GET = withUser((userId, request) => readLeague(userId, idFrom(request)));

export const DELETE = withUser(async (userId, request) => {
  await leaveLeague(userId, idFrom(request));
  return { left: true };
});
