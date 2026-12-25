/**
 * A stand-in for the model API, for CI.
 *
 * The real one needs data git does not carry (the card catalogue, the fitted
 * engine), and the account tests are not about it: they ask whether the web app
 * keeps each account to its rows and scores a run on the server's season and
 * the catalogue's cards. This answers those few endpoints with invented players
 * and 404s the rest, so the data pages build from their "no data" branch.
 *
 *   node web/tests/model-api-stub.mjs        # port 8000, or PORT
 */
import { createServer } from "node:http";

const SLOTS = { Goalkeeper: 1, Defender: 4, Midfielder: 3, Forward: 3 };
const BENCH = { Goalkeeper: 1, Defender: 2, Midfielder: 2, Forward: 2 };
const KINDS = ["actual", "prime", "icono"];

const players = Object.fromEntries(
  Object.keys(SLOTS).map((position) => [
    position,
    Array.from({ length: 8 }, (_, i) => ({
      player: `stub_${position.toLowerCase()}_${i}`,
      display: `${position} ${i}`,
      team: "Stub FC",
      league: "LaLiga",
      kind: KINDS[i % KINDS.length],
      position,
      overall: 70 + i,
    })),
  ]),
);
const cards = new Map(Object.values(players).flat().map((card) => [card.player, card]));

// A different season every time, so a test that expects ONE stored season
// notices when two were.
const STAGES = ["Eliminado en octavos", "Eliminado en cuartos", "Eliminado en semifinales"];
let played = 0;

function season() {
  const stage = STAGES[played++ % STAGES.length];
  return {
    teamName: "Stub XI",
    champion: "Rival FC",
    stage,
    position: 9,
    matches: [{ stage: "league", home: "Stub XI", away: "Rival FC", homeGoals: 2, awayGoals: 1 }],
  };
}

const routes = {
  "GET /health": () => [200, { status: "ok", ready: true, matches: 1, dataThrough: "2026-01-01" }],
  "GET /squadlab/pool": () => [200, { slots: SLOTS, benchSlots: BENCH, players }],
  "POST /squadlab/season": () => [200, season()],
  "POST /squadlab/cards": (body) =>
    body.cards.every((id) => cards.has(id))
      ? [200, { cards: body.cards.map((id) => cards.get(id)) }]
      : [400, { detail: "Unknown card" }],
};

createServer(async (req, res) => {
  let raw = "";
  for await (const chunk of req) raw += chunk;
  const route = routes[`${req.method} ${new URL(req.url, "http://stub").pathname}`];
  const [status, body] = route
    ? route(raw ? JSON.parse(raw) : {})
    : [404, { detail: "Not in the stub" }];
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
}).listen(Number(process.env.PORT ?? 8000), () => console.log("stub model API ready"));
