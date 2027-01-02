/**
 * Typed client for the Mundialytics API.
 *
 * Every call goes through `request`, which is where the two things that will
 * bite in production live: a timeout (the engine can be cold) and a revalidate
 * window (fixtures change when a match kicks off, not on every page view).
 */
import { apiBase } from "@/lib/api-base";
import type { Market } from "@/lib/picks";

export type Probabilities = { home: number; draw: number; away: number };

export type Fixture = {
  slug: string;
  competition: string;
  competitionName: string;
  season: string;
  matchday: number | null;
  kickoff: string | null;
  home: string;
  away: string;
  homeSlug: string;
  awaySlug: string;
  played: boolean;
  score: { home: number; away: number } | null;
  probabilities: Probabilities | null;
  /** False for a fixture with no match page of its own (the European ties). */
  analysis?: boolean;
  /** Which model priced it: the big-five engine, or the European Elo scale. */
  model?: string;
};

export type Outcome = "home" | "draw" | "away";

export type MatchHeadline = {
  modalOutcome: Outcome;
  modalOutcomeProbability: number;
  expectedScore: string;
  likelyScore: string;
  byOutcome: Record<
    Outcome,
    { score: string; outcomeProbability: number; conditionalProbability: number }
  >;
};

export type MatchPrediction = {
  headline: MatchHeadline;
  probabilities: Probabilities;
  expectedGoals: { home: number; away: number };
  goals: {
    over15: number;
    over25: number;
    over35: number;
    under25: number;
    btts: number;
  };
  scorelines: { score: string; p: number }[];
  scoreMatrix: number[][];
  expectedStats: ExpectedStat[];
  /**
   * Played matches only: where these numbers come from. "logged" = rebuilt from
   * the pre-kickoff log; "logged-partial" = the log holds only the 1X2 pick (and
   * the O/U 2.5 call), the rest is recomputed; "recomputed" = nothing was logged,
   * everything comes from the current engine, which has already seen the match.
   */
  source?: PredictionSource | null;
  /**
   * Upcoming matches only, in the last hour before kick-off: the prediction was
   * re-priced with the confirmed squads (scripts/log_lineup_pass.py).
   * `missing*` are the team's usual starters left out of the matchday squad.
   */
  lineupPass?: LineupPass | null;
  /**
   * Upcoming matches only, on matchday before the lineups: re-priced with the usual
   * starters who missed the team's previous squad without a ban, i.e. likely still
   * injured (scripts/log_morning_pass.py). Replaced by `lineupPass` once it exists.
   */
  morningPass?: LineupPass | null;
};

export type LineupPass = {
  loggedAtUtc: string;
  kickoffUtc: string;
  absentHome: number | null;
  absentAway: number | null;
  missingHome: string[];
  missingAway: string[];
};

export type PredictionSource =
  | { kind: "recomputed" }
  | {
      kind: "logged" | "logged-partial";
      loggedAt: string;
      modelFingerprint: string | null;
      trainCutoff: string | null;
      pick: "1" | "X" | "2";
      pickProbability: number;
      over25: number | null;
    };

/** Most-probable integer band [lo, hi] and the probability the count lands in it. */
export type StatRange = { lo: number; hi: number; p: number };

export type ExpectedStat = {
  key: string;
  home: number;
  away: number;
  /**
   * Where the number comes from: "logged" is the pre-kickoff number as it was
   * recorded (played matches, never recomputed); "team_props" is the recipe the
   * props card is built from (the normal case for an upcoming match); "engine"
   * is the fallback when the props models aren't loaded or dropped that market.
   */
  source?: "logged" | "team_props" | "engine";
  /** Most-probable range per side; null when the model can't price the stat. */
  homeRange: StatRange | null;
  awayRange: StatRange | null;
};

export type Scorer = { player: string; p: number; minutes: number };

export type TeamMarket = {
  key: string;
  lambdaHome: number | null;
  lambdaAway: number | null;
  lambdaTotal: number | null;
  /** Headline: the range the match total most likely falls in. */
  range: StatRange | null;
  lines: { line: number; over: number; side: "over" | "under"; p: number }[];
};

export type ActualStats = {
  goals: { home: number; away: number };
  stats: { key: string; home: number; away: number }[];
};

/** Who did what, grouped per side. No minutes — the aggregated source has none. */
export type SideEvents = {
  goals: { player: string; count: number }[];
  assists: { player: string; count: number }[];
  yellows: string[];
  /** Goals with no attributed scorer (own goals, unmapped names). */
  unattributed: number;
};

export type TimelineEventType =
  | "goal"
  | "own_goal"
  | "penalty"
  | "yellow"
  | "red";

/** One event on the minute-by-minute timeline, when ESPN supplied the clock. */
export type TimelineEvent = {
  /** Match clock as shown, stoppage included ("45'+2'"). */
  minute: string;
  side: "home" | "away";
  type: TimelineEventType;
  player: string;
  /** Assister, for goals that had one. */
  assist: string | null;
};

export type MatchEvents = {
  home: SideEvents;
  away: SideEvents;
  /** Minute-ordered feed; null when the match has no per-event source. */
  timeline: TimelineEvent[] | null;
};

export type Match = Fixture & {
  prediction: MatchPrediction;
  scorers: { home?: Scorer[]; away?: Scorer[] } | null;
  teamProps: TeamMarket[] | null;
  /** Real shots, corners and cards — null until the data refresh ingests them. */
  actual: ActualStats | null;
  /** Real goals/assists/cards per side — null until the refresh ingests them. */
  events: MatchEvents | null;
};

export type Competition = {
  slug: string;
  name: string;
  country: string;
  type: string;
  seasons: string[];
  currentSeason: string;
};

export type Benchmark = {
  sample: number;
  window: string;
  rows: { key: string; rps: number }[];
  byLeague: { league: string; gap: number }[];
};

export type CalibrationBin = { announced: number; observed: number; n: number };

export type TrackRecord = {
  /**
   * Null when `web/data/benchmark_vs_bet365.json` is not where the API can read
   * it — `_benchmark()` in api/main.py is deliberately fail-soft. This type used
   * to say `Benchmark`, which is why nothing guarded it and why the results page
   * crashed the moment it really was null: the API image did not carry the file
   * (found 2026-11-03, building the container).
   */
  benchmark: Benchmark | null;
  calibration: CalibrationBin[] | null;
  live: {
    count: number;
    matches: number;
    hitRate: number;
    announced: number;
    byMarket: { key: string; n: number; hitRate: number; announced: number }[];
  } | null;
  dataThrough: string;
};

export type LeagueCard = {
  slug: string;
  name: string;
  country: string;
  season: string;
  played: number;
  leader: { team: string; points: number } | null;
  favourite: string | null;
  pTitle: number | null;
};

export type LeagueRow = {
  rank: number;
  team: string;
  played: number;
  won: number;
  drawn: number;
  lost: number;
  goalsFor: number;
  goalsAgainst: number;
  points: number;
  pTitle: number | null;
  pTop4: number | null;
  pRelegation: number | null;
  expectedPoints: number | null;
};

export type LeagueForecast = {
  competition: string;
  competitionName: string;
  season: string;
  matchday: number | null;
  remaining: number;
  standings: LeagueRow[];
  positionMatrix: { teams: string[]; positions: number[]; values: number[][] };
  upcoming: {
    home: string; away: string; date: string;
    pHome: number; pDraw: number; pAway: number; slug: string;
  }[];
};

export type UefaCard = {
  slug: string;
  name: string;
  season: string;
  favourite: string | null;
  pChampion: number | null;
  teams: number | null;
  played: number | null;
};

export type UefaRow = {
  team: string;
  elo: number;
  leaguePhase: number | null;
  topEight: number | null;
  playoff: number | null;
  roundOf16: number | null;
  quarterFinal: number | null;
  semiFinal: number | null;
  final: number | null;
  champion: number | null;
};

export type UefaFixture = {
  home: string;
  away: string;
  slug: string;
  date: string | null;
  played: boolean;
  result: string | null;
  probabilities: Probabilities | null;
  over25: number | null;
};

export type UefaCompetition = {
  slug: string;
  name: string;
  season: string;
  teams: number;
  played: number;
  leaguePhaseTotal: number;
  preDraw: boolean;
  simulations: number;
  standings: UefaRow[];
  phase: { rounds: number[]; round: number | null; fixtures: UefaFixture[] };
};

export type ScorerRace = {
  competition: string;
  competitionName: string;
  season: string;
  leader: { player: string; goals: number } | null;
  inTheRace: number;
  players: {
    player: string;
    team: string;
    goals: number;
    expected: number;
    p: number;
  }[];
};

/** The season that won an award. What a card has depends on the award and the year. */
export type AwardStats = {
  /** Whether `matches` and `goals` count every competition or only the league. */
  scope: "all" | "league";
  season: string;
  /** Only when it can differ from the club on the card. */
  club?: string;
  matches?: number;
  goals?: number;
  assists?: number;
  shots?: number;
  chances?: number;
  leagueGoals?: number;
  leagueAssists?: number;
  conceded?: number;
  clean?: number;
  /** Ahead of the second in that league; 0 when shared. */
  lead?: number;
  /** % of his team's goals in the matches he played. */
  share?: number;
  streak?: number;
  hattricks?: number;
  best?: number;
  rival?: string;
  partner?: string;
  together?: number;
};

export type SpecialReason = {
  /** BD Ballon d'Or, TS top scorer, TA top assister, GG best keeper, MN a historic performance. */
  tag: "BD" | "GS" | "EA" | "YT" | "TS" | "TA" | "GG" | "MN";
  /** Its figure: goals, assists, goals conceded (Zamora) or clean sheets. */
  value: number | null;
  league: string | null;
  /** MN only. */
  /** Which one: its words are in messages, squadlab.special.moments. */
  moment: string | null;
  date: string | null;
  /** An award's season in figures; null for a historic performance. */
  stats: AwardStats | null;
};

export type SquadPlayer = {
  player: string;
  display: string;
  team: string;
  position: string;
  role: string;
  /** "actual" | "prime" | "icono" | "partido" | "premio" — drives the card's design. */
  kind: string;
  /** Prime season label (e.g. "23/24"); null for actual/icono. */
  season: string | null;
  overall: number;
  /** Shot-stopping for keepers, offensive strength for everyone else. */
  attack: number;
  defense: number;
  creation: number;
  matches: number;
  /** Measured sub-stat percentiles (0-100) behind the rating; ACTUAL only. */
  substats: Record<string, number> | null;
  /** Curated "why this card" line for prime/icono; null for actual. */
  highlight: { stat: string; note: string } | null;
  /** Why an award or match card exists; null for the rest. */
  special?: SpecialReason | null;
  /** The league the card belongs to (e.g. "LaLiga", "Premier League"). */
  league: string | null;
  /** Full name when different from display (e.g. "Lionel Andrés Messi Cuccittini"). */
  fullName: string | null;
  /** Physical/biographical data from ESPN + Transfermarkt. */
  enrichment: {
    espnId?: number;
    heightCm?: number;
    age?: number;
    ageAtSeason?: number;
    dob?: string;
    nationality?: string;
    foot?: string;
  } | null;
};

export type SquadPool = {
  competition: string;
  competitionName: string;
  slots: Record<string, number>;
  /** The seven reserves: a keeper and two of each outfield line. */
  benchSlots?: Record<string, number>;
  /** Shapes the eleven may be rearranged into, "DEF-MID-FWD" ("4-3-3"). */
  formations?: string[];
  positions: string[];
  players: Record<string, SquadPlayer[]>;
  /** Per-role sub-stat weight formula, /100. */
  roleWeights: Record<string, Record<string, number>>;
  /** Human labels for the sub-stat codes. */
  substatLabels: Record<string, string>;
  /** How many times a slot may be dealt again. Served, not hardcoded. */
  maxRerolls: number;
};

/** One slot's candidates, dealt by the server against the card rarities. */
export type SquadDeal = {
  seed: number;
  position: string;
  index: number;
  reroll: number;
  maxRerolls: number;
  candidates: SquadPlayer[];
};

/** One event of the live match, on the minute it happened. */
export type SquadMatchEvent = {
  type: "goal" | "card" | "red" | "penMiss" | "sub" | "injury";
  /** goal: "pen" | "og"; penMiss: "saved" | "missed"; red: "2y" (second yellow). */
  detail?: string | null;
  side: "home" | "away";
  player: string;
  /** The assister; for a saved penalty, the keeper who saved it. */
  assist: string | null;
  /** For a substitution, the man coming on (`player` goes off). */
  playerIn?: string | null;
  /** Where the live clock stops: 45'+2 is 45, extra time runs to 120. */
  minute: number;
  /** As printed: "45+2", "90+4", "105". */
  minuteLabel?: string;
};

export type SquadPlayerRating = {
  player: string;
  rating: number;
  goals: number;
  assists: number;
  cards: number;
  red?: boolean;
  minutes?: number;
  started?: boolean;
  injured?: boolean;
};

export type SquadAbsence = {
  player: string;
  /** "sancion" | "lesion" */
  reason: string;
  detail: string;
};

/** One of the squad's own matches. Only the squad's matches carry detail. */
export type SquadFixture = {
  /** "liga" | "playoff" | "r16" | "qf" | "sf" | "final" */
  stage: string;
  stageLabel: string;
  home: string;
  away: string;
  homeGoals: number;
  awayGoals: number;
  isSquad: boolean;
  events: SquadMatchEvent[] | null;
  stats: { key: string; home: number; away: number }[] | null;
  ratings: SquadPlayerRating[] | null;
  extraTime?: boolean;
  shootout?: {
    home: number;
    away: number;
    kicks: { side: "home" | "away"; player: string; scored: boolean }[];
  } | null;
  /** The eleven that actually started (bans and injuries covered). */
  lineup?: string[];
  absences?: SquadAbsence[];
  date?: string | null;
};

export type LeaguePhaseRow = {
  rank: number;
  team: string;
  played: number;
  points: number;
  goalsFor: number;
  goalsAgainst: number;
  goalDiff: number;
  isSquad: boolean;
};

/** A two-legged knockout tie (the final is a single leg, leg2 empty). */
export type BracketTie = {
  round: string;
  roundLabel: string;
  teamA: string;
  teamB: string;
  leg1: string;
  leg2: string;
  agg: string;
  winner: string;
  /** "" | "pró." (extra time) | "pen." (penalties) */
  note: string;
  isSquad: boolean;
};

export type SquadBracket = {
  playoff: BracketTie[];
  r16: BracketTie[];
  qf: BracketTie[];
  sf: BracketTie[];
  final: BracketTie[];
};

/** The result of one Champions run with the drafted eleven. */
export type SquadSeason = {
  teamName: string;
  /** The real club whose slot in the draw the squad took. */
  replaced: string | null;
  squadElo: number;
  seed: number;
  champion: string;
  runnerUp: string;
  /** e.g. "Campeón", "Finalista", "Eliminado en octavos". */
  stage: string;
  /** Finishing position in the 36-team league phase. */
  leaguePhaseRank: number;
  leaguePhase: LeaguePhaseRow[];
  /** The squad's own matches, chronological: league phase then knockout. */
  matches: SquadFixture[];
  bracket: SquadBracket;
  /** The tournament's scorers, not just yours: every club fields real players. */
  scorers: {
    player: string;
    team: string;
    goals: number;
    assists: number;
    isSquad: boolean;
  }[];
  /** Your players over the whole competition, most used first. */
  squadTotals?: {
    player: string;
    apps: number;
    minutes: number;
    goals: number;
    assists: number;
    yellows: number;
    reds: number;
    injuries: number;
    rating: number | null;
  }[];
};

/** One row of a domestic league table. */
export type LeagueStandingsRow = {
  rank: number;
  team: string;
  played: number;
  won: number;
  drawn: number;
  lost: number;
  goalsFor: number;
  goalsAgainst: number;
  goalDiff: number;
  points: number;
  isSquad: boolean;
};

/** A matchday result (all 10 fixtures). */
export type LeagueMatchdayResult = {
  matchday: number;
  home: string;
  away: string;
  homeGoals: number;
  awayGoals: number;
};

/** The result of one domestic league run. */
export type LeagueSeason = {
  mode: "league";
  teamName: string;
  replaced: string;
  competition: string;
  competitionName: string;
  seed: number;
  champion: string;
  stage: string;
  finalPosition: number;
  standings: LeagueStandingsRow[];
  matches: SquadFixture[];
  allResults: LeagueMatchdayResult[];
  scorers: {
    player: string;
    team: string;
    goals: number;
    assists: number;
    isSquad: boolean;
  }[];
  squadTotals?: SquadSeason["squadTotals"];
};

// ── Monte Carlo ────────────────────────────────────────────────────────────

export type StageProb = {
  stage: string;
  count: number;
  probability: number;
};

export type RoundProb = {
  round: string;
  probability: number;
};

export type PositionProb = {
  position: number;
  count: number;
  probability: number;
};

export type TeamProb = {
  team: string;
  count: number;
  probability: number;
  isSquad: boolean;
};

export type MonteCarloChampions = {
  n: number;
  squadElo: number;
  narrativeSeed: number;
  narrative: SquadSeason;
  stages: StageProb[];
  reachProbabilities: RoundProb[];
  leaguePhasePositions: PositionProb[];
  averagePoints: number;
  averageGoalsFor: number;
  averageGoalsAgainst: number;
  topChampions: TeamProb[];
  playerPerformance: PlayerPerf[];
  squadAnalysis: SquadAnalysis;
};

export type MonteCarloLeague = {
  mode: "league";
  n: number;
  competition: string;
  narrativeSeed: number;
  narrative: LeagueSeason;
  positions: PositionProb[];
  averagePoints: number;
  pChampion: number;
  pTop4: number;
  pRelegation: number;
  topChampions: TeamProb[];
  playerPerformance: PlayerPerf[];
};

export type PlayerPerf = {
  player: string;
  avgGoals: number;
  avgAssists: number;
  avgApps: number;
  avgMinutes: number;
  avgRating: number | null;
  totalGoals: number;
};

export type PlayerImpact = {
  player: string;
  cardId: string;
  overall: number;
  position: string;
  eloImpact: number;
  bestReplacement: string | null;
  replacementOvr: number | null;
};

export type OptimalPlayer = {
  player: string;
  overall: number;
  position: string;
  isNew: boolean;
};

export type RecommendedSwap = {
  playerIn: string;
  playerInOvr: number;
  playerInPos: string;
  playerOut: string;
  playerOutOvr: number;
  playerOutPos: string;
  eloDelta: number;
};

export type SquadAnalysis = {
  currentElo: number;
  optimalElo: number;
  eloDelta: number;
  isOptimal: boolean;
  bestFormation: string | null;
  playerImpacts: PlayerImpact[];
  optimalXI: OptimalPlayer[];
  recommendedSwaps: RecommendedSwap[];
};

export type MonteCarloResult = MonteCarloChampions | MonteCarloLeague;

/** A team available for replacement in a domestic league. */
export type LeagueTeam = {
  team: string;
  teamId: string;
  attack: number;
  defense: number;
  strength: number;
  rank: number;
};

/** A Champions League of sides from any era, rated by their real ClubElo. */
export type HistoricChampions = {
  /** "campeones" | "variado" | "cualquiera" */
  pool: string;
  seed: number;
  champion: string;
  runnerUp: string;
  /** How often the champion won the same field over 600 simulations. */
  championOdds: number | null;
  entrants: { team: string; elo: number; year: number; europeanChampion: boolean }[];
  leaguePhase: { rank: number; team: string; points: number; elo: number }[];
  bracket: SquadBracket;
  favourites: { team: string; elo: number; pChampion: number; pFinal: number }[];
};

export type DayFixtures = {
  date: string;
  count: number;
  competitions: {
    slug: string;
    name: string;
    country: string;
    fixtures: Fixture[];
  }[];
};

export type FixtureCalendar = {
  today: string;
  from: string;
  to: string;
  counts: Record<string, number>;
};

export type UpcomingDay = { date: string; fixtures: Fixture[] };

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

async function request<T>(path: string, revalidate = 300): Promise<T> {
  const maxAttempts = 3;
  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 20_000);
    try {
      const res = await fetch(`${apiBase()}${path}`, {
        signal: controller.signal,
        // One shared tag on every cached response so the daily data refresh can
        // invalidate them all at once (see app/api/revalidate). The per-call
        // `revalidate` still bounds staleness on its own; the tag is what lets an
        // out-of-band refresh push fresh fixtures, timelines and standings the
        // moment they land instead of waiting for the window to lapse.
        next: { revalidate, tags: ["data"] },
      });
      if (res.status === 503 && attempt < maxAttempts) {
        const delay = parseInt(res.headers.get("Retry-After") ?? "5", 10);
        await new Promise((r) => setTimeout(r, delay * 1000));
        continue;
      }
      if (!res.ok) {
        throw new ApiError(`${path} returned ${res.status}`, res.status);
      }
      return (await res.json()) as T;
    } finally {
      clearTimeout(timeout);
    }
  }
  throw new ApiError(`${path} returned 503 after ${maxAttempts} attempts`, 503);
}

/** Never cached: for what the game settles points on, a stale answer is wrong. */
async function fresh<T>(path: string): Promise<T> {
  const res = await fetch(`${apiBase()}${path}`, {
    cache: "no-store",
    signal: AbortSignal.timeout(8_000),
  });
  if (!res.ok) throw new ApiError(`${path} returned ${res.status}`, res.status);
  return (await res.json()) as T;
}

export type PickSet = {
  day: string;
  questions: {
    fixture: string;
    slug: string;
    competition: string;
    competitionName: string;
    home: string;
    away: string;
    kickoff: string;
    market: Market;
    featured: boolean;
    model: { answer: string; expected: number };
  }[];
};

/** Per match, the right answer to each question already known. */
export type PickOutcomes = Record<string, Partial<Record<Market, string>>>;

/** The daily challenge's five cards per slot, the same for everybody. */
export type DailyHands = { day: string; hands: Record<string, SquadPlayer[]> };

/** One player's cards in a duel: per slot, the first hand and its rerolls. */
export type DuelHands = Record<string, SquadPlayer[][]>;

export type DuelMatch = {
  fixture: SquadFixture;
  ratings: { home: SquadPlayerRating[]; away: SquadPlayerRating[] };
  winner: "home" | "away";
};

export const api = {
  specialCards: async () =>
    (await request<{ cards: SquadPlayer[] }>("/squadlab/specials", 3600)).cards,
  duelHands: async (seed: number) =>
    (await fresh<{ hands: DuelHands }>(`/squadlab/duel/hands?seed=${seed}`)).hands,
  playDuel: async (
    home: { name: string; xi: string[]; bench: string[] },
    away: { name: string; xi: string[]; bench: string[] },
    seed: number,
  ) => {
    const res = await fetch(`${apiBase()}/squadlab/duel`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ home, away, seed }),
      cache: "no-store",
    });
    if (!res.ok) throw new ApiError(`duel returned ${res.status}`, res.status);
    return (await res.json()) as DuelMatch;
  },
  picksUpcoming: () => fresh<{ sets: PickSet[]; next: string | null }>("/picks/upcoming"),
  picksResults: async (fixtures: string[]) => {
    const query = new URLSearchParams(fixtures.map((f) => ["fixture", f]));
    return (await fresh<{ results: PickOutcomes }>(`/picks/results?${query}`)).results;
  },
  squadDaily: (day?: string) =>
    fresh<DailyHands>(`/squadlab/daily${day ? `?day=${encodeURIComponent(day)}` : ""}`),
  health: () =>
    request<{ status: string; matches: number; dataThrough: string }>("/health", 3600),
  competitions: () => request<Competition[]>("/catalogue", 3600),
  fixturesDay: (day: string) => request<DayFixtures>(`/fixtures/day?day=${day}`, 300),
  fixturesCalendar: () =>
    request<FixtureCalendar>("/fixtures/calendar?days_back=14&days_forward=21", 900),
  upcoming: (days = 8) =>
    request<{ days: UpcomingDay[]; count: number }>(
      `/fixtures/upcoming?days=${days}`,
      300,
    ),
  round: (competition: string, season?: string, matchday?: number) => {
    const q = new URLSearchParams({ competition });
    if (season) q.set("season", season);
    if (matchday != null) q.set("matchday", String(matchday));
    return request<{
      competition: string;
      competitionName: string;
      season: string;
      matchday: number;
      rounds: number[];
      fixtures: Fixture[];
    }>(`/fixtures?${q}`, 300);
  },
  match: (competition: string, fixture: string) =>
    request<Match>(`/match/${competition}/${fixture}`, 300),
  trackRecord: () => request<TrackRecord>("/track-record", 600),
  leagues: () => request<LeagueCard[]>("/leagues", 600),
  league: (slug: string) => request<LeagueForecast>(`/league/${slug}`, 600),
  uefa: () => request<UefaCard[]>("/competitions", 600),
  awards: (slug: string) => request<ScorerRace>(`/awards/${slug}`, 1800),
  squadPool: (competition?: string) =>
    request<SquadPool>(
      competition ? `/squadlab/pool?competition=${competition}` : `/squadlab/pool`,
      3600,
    ),
  leagueTeams: (competition: string) =>
    request<{ competition: string; teams: LeagueTeam[] }>(
      `/squadlab/league/teams?competition=${competition}`,
      3600,
    ),
  // A POST because the body carries the draft's own seed and everything taken
  // so far. Uncached on purpose: the answer is already reproducible from the
  // body, so a cache would only add a way for it to go stale.
  dealSlot: async (
    seed: number,
    position: string,
    index: number,
    reroll: number,
    taken: string[],
    competition?: string,
  ) => {
    const res = await fetch(`${apiBase()}/squadlab/deal`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ seed, position, index, reroll, taken, competition: competition ?? null }),
      cache: "no-store",
    });
    if (!res.ok) {
      throw new ApiError(`deal returned ${res.status}`, res.status);
    }
    return (await res.json()) as SquadDeal;
  },
  // The catalogue's own cards, by id: what the server scores a finished run on.
  squadCards: async (cards: string[]) => {
    const res = await fetch(`${apiBase()}/squadlab/cards`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ cards }),
      cache: "no-store",
    });
    if (!res.ok) {
      throw new ApiError(`cards returned ${res.status}`, res.status);
    }
    return ((await res.json()) as { cards: SquadPlayer[] }).cards;
  },
  playChampions: async (squad: string[], mode: string, bench: string[] = [], seed?: number) => {
    // A POST carrying a squad the user just invented: nothing to cache, since
    // no two visitors send the same body, and each play takes a random slot in
    // the draw. Playing the whole tournament takes real seconds, so this
    // deliberately skips `request`'s 20s abort.
    const res = await fetch(`${apiBase()}/squadlab/season`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ squad, bench, mode, seed }),
      cache: "no-store",
    });
    if (!res.ok) {
      throw new ApiError(`season returned ${res.status}`, res.status);
    }
    return (await res.json()) as SquadSeason;
  },
  playLeague: async (
    squad: string[],
    competition: string,
    mode: string,
    bench: string[] = [],
    replaced?: string,
    seed?: number,
  ) => {
    const res = await fetch(`${apiBase()}/squadlab/league`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ squad, bench, competition, replaced, mode, seed }),
      cache: "no-store",
    });
    if (!res.ok) {
      throw new ApiError(`league returned ${res.status}`, res.status);
    }
    return (await res.json()) as LeagueSeason;
  },
  monteCarlo: async (
    squad: string[],
    mode: string,
    bench: string[] = [],
    n: number = 200,
    seed?: number,
    competition?: string,
    replaced?: string,
  ) => {
    const res = await fetch(`${apiBase()}/squadlab/montecarlo`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ squad, bench, mode, seed, n, competition, replaced }),
      cache: "no-store",
    });
    if (!res.ok) {
      throw new ApiError(`montecarlo returned ${res.status}`, res.status);
    }
    return (await res.json()) as MonteCarloResult;
  },
  // Deterministic in (pool, seed), so it can be cached like any other page.
  historicChampions: (pool: string, seed: number) =>
    request<HistoricChampions>(`/squadlab/historic?pool=${pool}&seed=${seed}`, 3600),
  uefaCompetition: (slug: string, matchday?: number) =>
    request<UefaCompetition>(
      `/competition/${slug}${matchday != null ? `?matchday=${matchday}` : ""}`,
      600,
    ),

  // ── Analytics ───────────────────────────────────────────────────────────
  analyticsTeams: () => request<string[]>("/analytics/teams", 3600),
  analyticsDecomposition: (team: string) =>
    request<DecompositionResponse>(`/analytics/decomposition?team=${encodeURIComponent(team)}`, 600),
  analyticsErrors: () => request<ErrorAnalysisResponse>("/analytics/errors", 600),
  analyticsTeamProfile: (team: string) =>
    request<TeamProfileResponse>(`/analytics/team-profile?team=${encodeURIComponent(team)}`, 600),
  analyticsCalibration: () =>
    request<EnhancedCalibrationResponse>("/analytics/calibration", 600),
};

// ── Analytics types ──────────────────────────────────────────────────────────

export type DecompositionMatch = {
  date: string;
  opponent: string;
  venue: "home" | "away";
  goals: number;
  conceded: number;
  served: number;
  /** The engine's two estimates; null where they were never rebuilt (2025/26). */
  ad: number | null;
  xr: number | null;
};

export type DecompositionResponse = {
  team: string;
  matches: DecompositionMatch[];
};

export type ErrorAnalysisResponse = {
  total_rps: number | null;
  n: number;
  by_season: { season: string; rps: number; n: number }[];
  by_league: { league: string; rps: number; n: number }[];
  by_tier: { tier: string; rps: number; n: number }[];
  scoreline_gof: {
    chi2: number;
    p: number;
    df: number;
    bins: { score: string; observed: number; expected: number }[];
  } | null;
};

export type TeamProfileResponse = {
  team: string;
  elo: {
    current: number | null;
    peak: number | null;
    trajectory: {
      date: string;
      elo: number;
      opponent: string;
      venue: "home" | "away";
      goals: number;
      conceded: number;
    }[];
  };
  profile: {
    attack: number;
    defense: number;
    strength: number;
    attack_balance: number;
    league_avg_attack: number;
    league_avg_defense: number;
    league_max_strength: number;
    league_min_strength: number;
  } | null;
  h2h: {
    rival: string;
    total: number;
    matches: {
      date: string;
      venue: "home" | "away";
      goals: number;
      conceded: number;
    }[];
  }[];
};

export type EnhancedCalibrationBin = {
  announced: number;
  observed: number;
  n: number;
  ci_lo: number;
  ci_hi: number;
};

export type EnhancedCalibrationResponse = {
  bins: EnhancedCalibrationBin[];
  brier: number;
  reliability: number;
  resolution: number;
  uncertainty: number;
  n: number;
};
