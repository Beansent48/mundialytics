import { api } from "@/lib/api";
import { engineFingerprint } from "@/lib/engine-fingerprint";
import { processFinishedRun } from "@/lib/gamification-data";
import { listRuns, readRun, saveRun, type RunStatus } from "@/lib/user-data";
import { BadRequest, readJson, stringList, withUser } from "@/lib/user-route";

/**
 * A person's SquadLab runs.
 *
 * `GET` is the list for the panel and deliberately leaves `result` out: a
 * played tournament carries every match, the bracket and the scorers, and a
 * handful of them would be megabytes to render four lines. Opening one fetches
 * it by id.
 *
 * `POST` saves, by an id the browser minted, so that saving a draft and later
 * saving the tournament it became are the same row and not two.
 *
 * A finished run is played HERE, not taken from the browser. XP and
 * achievements are awarded on the result, and a result the client sends can say
 * anything: posting `{position: 1}` with an empty squad used to earn four
 * achievements and 1,500 XP. The browser sends the eleven and the bench it
 * picked from its own saved squad; this plays them through the model API and
 * stores and scores that. Gamification runs once per run, on the request that
 * finishes it, so re-posting a finished run earns nothing.
 */
export const dynamic = "force-dynamic";

const MODES = ["draft", "sandbox", "historic", "league"];
const STATUSES = ["in_progress", "finished"];
// Modes whose finished run is a season this route can play.
const PLAYABLE = ["draft", "sandbox", "league"];
const XI = 11;
const MAX_BENCH = 7;

type Lineup = { xi: string[]; bench: string[] };

/** The eleven and the bench, each drawn from the squad saved with the run. */
function lineupFrom(payload: Record<string, unknown>, squad: Record<string, never>): Lineup {
  const raw = payload.lineup;
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    throw new BadRequest("a finished run must carry its lineup");
  }
  const lineup = raw as Record<string, unknown>;
  const xi = stringList(lineup.xi, "lineup.xi");
  const bench = stringList(lineup.bench, "lineup.bench");
  if (xi.length !== XI) throw new BadRequest(`lineup.xi must name ${XI} players`);
  if (bench.length > MAX_BENCH) throw new BadRequest(`lineup.bench takes at most ${MAX_BENCH}`);
  const owned = new Set(
    Object.values(squad).map((card) => (card as { player?: unknown }).player),
  );
  const all = [...xi, ...bench];
  if (new Set(all).size !== all.length) throw new BadRequest("a player appears twice");
  if (all.some((p) => !owned.has(p))) {
    throw new BadRequest("every player in the lineup must be in the run's squad");
  }
  return { xi, bench };
}

function text(payload: Record<string, unknown>, field: string, allowed?: string[]) {
  const value = payload[field];
  if (typeof value !== "string" || !value) {
    throw new BadRequest(`${field} is required`);
  }
  if (allowed && !allowed.includes(value)) {
    throw new BadRequest(`${field} must be one of ${allowed.join(", ")}`);
  }
  if (value.length > 128) throw new BadRequest(`${field} is too long`);
  return value;
}

function record(payload: Record<string, unknown>, field: string) {
  const value = payload[field];
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    throw new BadRequest(`${field} must be an object`);
  }
  return value as Record<string, never>;
}

export const GET = withUser((userId) => listRuns(userId));

export const POST = withUser(async (userId, request) => {
  const payload = await readJson(request);

  const seed = payload.seed;
  // A uint32 from crypto.getRandomValues. Checked rather than trusted: the
  // column is a bigint and a float would be silently truncated by Postgres.
  if (typeof seed !== "number" || !Number.isSafeInteger(seed) || seed < 0) {
    throw new BadRequest("seed must be a non-negative integer");
  }

  const id = text(payload, "id");
  const mode = text(payload, "mode", MODES);
  const status = text(payload, "status", STATUSES) as RunStatus;
  const squad = record(payload, "squad");
  const competition = typeof payload.competition === "string" ? payload.competition : null;

  // Already finished: final, and already scored. Answer with what is stored.
  const existing = await readRun(userId, id);
  if (existing?.status === "finished") {
    return { id: existing.id, status: existing.status, result: existing.result, gamification: null };
  }

  let result: unknown = null;
  if (status === "finished") {
    if (!PLAYABLE.includes(mode)) {
      throw new BadRequest(`a ${mode} run cannot be finished here`);
    }
    const { xi, bench } = lineupFrom(payload, squad);
    if (mode === "league") {
      if (!competition) throw new BadRequest("a league run needs its competition");
      const replaced = typeof payload.replaced === "string" ? payload.replaced : undefined;
      result = await api.playLeague(xi, competition, "draft", bench, replaced);
    } else {
      result = await api.playChampions(xi, mode, bench);
    }
  }

  const run = await saveRun(userId, {
    id,
    mode,
    seed,
    squad,
    rerolls: record(payload, "rerolls") as Record<string, number>,
    status,
    result,
    competition,
    engineFingerprint: await engineFingerprint(),
  });

  // XP, achievements and the album, on the result played above and the mode
  // the run was saved with -- never on anything the client asserted.
  let gamification = null;
  if (status === "finished" && run?.status === "finished") {
    try {
      gamification = await processFinishedRun(
        userId,
        mode,
        result as Parameters<typeof processFinishedRun>[2],
        squad as Parameters<typeof processFinishedRun>[3],
      );
    } catch (err) {
      console.error("[gamification]", err);
    }
  }

  return { id: run?.id ?? null, status: run?.status ?? null, result, gamification };
});
