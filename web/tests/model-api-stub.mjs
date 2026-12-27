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
    // From the ninth on, stars: a squad of them is over every cap a modifier sets.
    Array.from({ length: 14 }, (_, i) => ({
      player: `stub_${position.toLowerCase()}_${i}`,
      display: `${position} ${i}`,
      // A club each, until the ninth repeats the first's.
      team: `${position} FC ${i % 8}`,
      league: "LaLiga",
      kind: KINDS[i % KINDS.length],
      position,
      overall: i < 8 ? 70 + i : 90,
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

// The daily games. Fixtures are named after what the test needs of them.
const madrid = () =>
  new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Madrid" }).format(new Date());
const MARKETS = ["result", "goals", "corners", "cards"];

function picks() {
  const question = (name, market, hours) => ({
    fixture: `laliga/stub/${name}`, slug: name, competition: "laliga", competitionName: "LaLiga",
    home: `Home ${name}`, away: `Away ${name}`,
    kickoff: new Date(Date.now() + hours * 3_600_000).toISOString(),
    market, featured: false, model: { answer: market === "result" ? "home" : "9", expected: 9 },
  });
  return {
    sets: [{
      day: madrid(),
      questions: [
        ...MARKETS.map((m) => question(`open-${m}`, m, 48)),
        question("started", "goals", -0.5),
      ],
    }],
    next: madrid(),
  };
}

function dailyHands(day) {
  const used = {};
  const slots = [...Object.entries(SLOTS).map((e) => ["", ...e]),
    ...Object.entries(BENCH).map((e) => ["B_", ...e])];
  const hands = {};
  for (const [prefix, position, n] of slots) {
    for (let i = 0; i < n; i++) {
      const k = (used[position] = (used[position] ?? -1) + 1);
      hands[`${prefix}${position}_${i}`] = [players[position][k]];
    }
  }
  // One card that no squad under the day's rules can hold: a star, and from the
  // reserve keeper's club.
  hands.Goalkeeper_0.push(players.Goalkeeper[9]);
  return { day, hands };
}

/** Every slot's hand and its rerolls: other cards for another seed. */
function duelHands(seed) {
  const hands = {};
  for (const [prefix, slots] of [["", SLOTS], ["B_", BENCH]]) {
    for (const [position, n] of Object.entries(slots)) {
      for (let i = 0; i < n; i++) {
        const slot = `${prefix}${position}_${i}`;
        hands[slot] = [0, 1, 2, 3].map((variant) => [0, 1, 2, 3, 4].map((k) => ({
          ...players[position][0], kind: "actual", overall: 80 - k,
          player: `duel_${seed}_${slot}_${variant}_${k}`,
        })));
      }
    }
  }
  Object.assign(hands.Forward_0[0][0], { player: "pre_bd_stub_2020", kind: "premio", overall: 100 });
  return hands;
}

/** The home side always wins, 2-1. */
function duel({ home, away }) {
  if ([home, away].some((t) => t.xi.length !== 11 || t.bench.length !== 7)) {
    return [400, { detail: "not a team" }];
  }
  return [200, {
    fixture: { stage: "duel", home: home.name, away: away.name, homeGoals: 2, awayGoals: 1, events: [] },
    ratings: { home: [], away: [] }, winner: "home",
  }];
}

const routes = {
  "GET /squadlab/duel/hands": (_, url) => [200, { hands: duelHands(url.searchParams.get("seed")) }],
  "POST /squadlab/duel": duel,
  "GET /picks/upcoming": () => [200, picks()],
  "GET /picks/results": (_, url) => [200, {
    results: Object.fromEntries(url.searchParams.getAll("fixture")
      .filter((f) => f.includes("finished"))
      .map((f) => [f, { result: "home", goals: "3", corners: "11", cards: "4" }])),
  }],
  "GET /squadlab/daily": (_, url) => [200, dailyHands(url.searchParams.get("day") ?? madrid())],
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
  const url = new URL(req.url, "http://stub");
  const route = routes[`${req.method} ${url.pathname}`];
  const [status, body] = route
    ? route(raw ? JSON.parse(raw) : {}, url)
    : [404, { detail: "Not in the stub" }];
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
}).listen(Number(process.env.PORT ?? 8000), () => console.log("stub model API ready"));
