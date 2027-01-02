# Mundialytics

[![tests](https://github.com/Beansent48/mundialytics/actions/workflows/tests.yml/badge.svg)](https://github.com/Beansent48/mundialytics/actions/workflows/tests.yml)
![python](https://img.shields.io/badge/python-3.10%2B-blue)
![license](https://img.shields.io/badge/license-PolyForm%20Noncommercial-blue)

A football match-prediction engine: probabilistic forecasts for 1X2, over/under,
BTTS, half-time markets and player/team props, fitted on **more than 46,000
matches across 27 seasons (2000/01–2026/27)** of the Big 5 European leagues — England, Spain,
Italy, Germany, France — and benchmarked against bookmaker closing odds. A
second engine covers national teams on international results from 2010.

Built and operated solo. It runs a live forward test: every prediction is written
to [`predictions_log.csv`](data/processed/logs/predictions_log.csv) **before
kick-off** and settled against the real result afterwards, so the track record
cannot be back-fitted.

![Match view](docs/img/app.png)

*One fixture in the web app: 1X2, expected goals, likely scorers, goal markets and
the likeliest scorelines. The match markets are all read off the same score
distribution, so they cannot disagree with each other.*

## The headline result

Measured on **10,080 Big 5 matches, 2020/21–2025/26**, against Bet365's
**closing** odds (100% closing coverage, proportionally de-vigged). The price of
a match never enters its own forecast. One thing does come from the market: the
goals level of each league-season, from matches already played, which leaves the
1X2 unchanged.

Where the engine sits, in ranked probability score (lower is better):

| Predictor | RPS (1X2) |
|---|---|
| Uniform 1/3 — no information at all | 0.2356 |
| League base rates — home advantage only | 0.2308 |
| **This engine** | **0.1993** |
| Bet365 closing odds | 0.1946 |

Between home advantage alone and the best-informed price on the market there
is 0.0362 of RPS. **The engine covers 87% of it** (89% of the 0.0410 from
knowing nothing at all).

Head to head with the closing line:

| | RPS (1X2) | Log loss (1X2) | Log loss (O/U 2.5) |
|---|---|---|---|
| This engine | 0.1993 | 0.9832 | 0.6791 |
| Bet365 closing | **0.1946** | **0.9680** | **0.6710** |
| gap | +0.0048 | +0.0152 | +0.0081 |

It does **not** beat the closing line — about 2.5% behind, and the gap holds in
every season and every league (worst Premier League +0.0056, best LaLiga
+0.0040), which is what makes it a ceiling rather than noise. Bet365's
closing price carries injury news, confirmed lineups and the weight of informed
money; this engine has public data and nothing else.

This figure is deliberately conservative: the published walk-forward fits the
engine once, before each season, so it cannot see what production does during
one. Production refits daily, reads squad values weekly and re-prices each match
once the squads are out. Replayed that way on the same 10,080 matches — weekly
refits, values as each week saw them, the lineup pass — the engine scores
**0.1976**, 92% of the way to the closing line and 0.0030 behind it
(`scripts/lineup_pass/eval_signals.py`, `scripts/squad_value/`).

Reproduce all of it (the benchmark scores the deployed walk-forward cache, so
generate it first):

```bash
python scripts/generate_deployed_walkforward.py   # writes the deployed cache
python scripts/benchmark_vs_bet365.py
```

The benchmark script also writes `web/data/benchmark_vs_bet365.json`, with a
hash of the predictions it scored. The site reads its figures from that file,
so the page and this README quote the same run; a test fails if they drift.

## Is it calibrated?

Being close to the market is one question; saying 30% and being right 30% of
the time is another. It is:

![1X2 reliability diagram](docs/img/calibration_1x2.png)

All three curves track the diagonal. Before squad values went in, the home
curve sat below it and the away curve above it through the 30–60% band; both now
sit on it. The draw curve joined them on 2026-10-18, when the 1X2 sharpening
stopped being applied to the draw axis: it used to run about two points low
everywhere (0.2318 priced against 0.2540 happening), and now prices draws at
0.2470 — within 0.2 points of Bet365's own 0.2489 on the same matches. The top
away bin (~83% said, 69% seen) is no longer drawn: it holds 39 matches, under
the 40-match cut. Taken alone it is a miss (z = −2.2), but it is one bin of
about two dozen, Bet365 was less confident than us on those same matches (74%),
and every recalibration tried for it lost out of sample, so it is left alone.
Draws never get predicted above ~35% — a known property of the sport, not a
defect: draws are genuinely rarely the favourite. The figure scores all 10,403 walk-forward
predictions, so its RPS reads 0.1998; the benchmark above uses the 10,080 of them
that have Bet365 odds attached. Regenerate with
`python scripts/plot_calibration.py`.

## Keeping the track record honest

A backtest can be tuned until it flatters; a forward test cannot, provided the
predictions really were made before the matches and the page shows those and
nothing else. Four rules, each added after finding it broken:

- **Graded against what was logged, not what the model says now.** A played
  match's page reads the prediction written before kick-off. Re-running today's
  engine would grade a model already fitted on that very result. On Valencia
  2–3 Real Sociedad the log said Valencia 53.8%; a re-run said 48.1%. Where the
  log only kept the pick (rows before 2026-09-23), only the pick is graded.
  Where nothing was logged, the numbers are shown and not graded.
- **Every prediction is reproducible.** Each logged row carries the kick-off
  time (UTC), the training cutoff, a fingerprint of the code, parameters and
  data behind the fit, both lambdas and the full 1X2. The whole prediction can
  be rebuilt from the row without refitting anything.
- **No fixture goes unpredicted.** The logger lists every fixture in its
  eight-day window before anything can skip it. The daily run fails if one ends
  up without a prediction, or a league's calendar goes missing in season. A
  second check looks back at what was actually played in the last week, which
  catches days the logger never ran (`scripts/audit_prediction_coverage.py`).
  A failure pops up as a Windows notification naming the matches. Misses whose
  cause is known and fixed are listed with that cause in
  `data/curated/coverage_known_gaps.csv`; any other miss fails the run.
- **Newcomers get a fair price, not someone else's.** A club new to the Big
  Five has no history until its first match lands, and the engine would
  silently price an unknown name as another club. It is priced from last
  season's relegated clubs instead. Walk-forward on 20 debutants' first three
  matches: RPS 0.179, against 0.195 for the silent fallback and 0.223 for base
  rates (`scripts/experiment_debutant_proxy.py`).

The log itself started on 2026-09-03. The 97 matches played before that have no
pre-kickoff prediction and never will, because one made now would not be one.

## How it works

```
football-data.co.uk ──┐
Understat / ESPN text  ├─→ canonical match schema ─→ features ─→ models ─→ markets
StatsBomb / ClubElo    │      (entity resolution)        │          │
FBref / ESPN ──────────┘                                 │          ├─ 1X2 / O-U / BTTS
Transfermarkt ───────────── squad market value ──────────┤          │
                             internal Elo ───────────────┤          ├─ half-time markets
                             walk-forward form ──────────┤          ├─ team props
                             xG-rate predictor ──────────┘          └─ player props
```

- **Goal model** — Dixon-Coles double Poisson: per-team attack/defence strengths
  fitted jointly by maximum likelihood, every past match weighted the same (time
  decay is an option of the class, off in the deployed engine), plus the Dixon-Coles low-score correction and an internal Elo prior. The low-score
  correction (and a light sub-Poisson temper) are tuned walk-forward to the
  exact-score distribution rather than hand-set — a milder draw correction fits
  the real scorelines better on all 5 folds (scoreline log-loss 2.926 → 2.916,
  1X2 RPS and O/U 2.5 nudged the same way, none regressing;
  `scripts/experiment_scoreline_calibration.py`).
- **Form** — rolling team features computed strictly walk-forward: at every
  point in the backtest, only matches already played are visible. The single
  biggest accuracy gain in the project — roughly 0.004 of RPS, improving in 5 of
  5 temporal folds.
- **xG** — a dedicated model predicts each side's expected-goal *rate* rather
  than using raw historical xG as a feature; the raw feature turned out to be
  largely redundant with the strength estimates.
- **Squad value** — the one team signal not derived from results, so it knows
  about summer signings, and about which promoted side has money, before
  either shows on the pitch. Each club's value is the sum of its 18 most
  valuable players, read as of the date being predicted. Every Big Five squad
  is read from Transfermarkt once a week (about 100 pages, 3 s apart,
  identified as this project; `robots.txt` allows them), and the history
  comes from its public data dump. The final lambdas are tilted toward the
  richer squad, total goals unchanged. On a weekly-refit walk-forward,
  leaving one season out at a time, 1X2 RPS fell 0.2006 → 0.1995 in 5 of 6
  seasons, with O/U unchanged. The gain is largest early in the season and
  in matches with a promoted side, where our gap to Bet365 had been 50%
  larger. Title, top-4 and relegation forecasts from matchday 5 improved too
  (`scripts/squad_value/README.md`).
- **Lineup pass** — the first logged prediction is made before anyone knows
  who plays. About an hour before kick-off, once both squads are out on ESPN,
  the match is priced again (a shift in GitHub Actions that waits for each
  kick-off, `scripts/lineup_shift.py`). The input is the market value share of
  each side's usual starters (the 11 with most starts in the last 10 league
  matches) who are **not even in the matchday squad**, applied as another
  total-preserving tilt. Backtest on top of the squad value: −0.00118 RPS,
  better in **6 of 6** seasons, O/U not worse. The first version counted
  regulars not *starting* and was worth half as much (−0.00052): a regular on
  the bench is rotation, which the market already expects, and on its own it
  carries nothing (0 of 6). The match page switches to this price in the last
  hour and names the missing regulars. Live, over 113 matches to 30 December
  2026, RPS fell 0.0080 ± 0.0069 against the first logged prediction, and the
  gain grows with the share of regulars missing. Part of it is fresher data, so
  expect less than that from the lineups alone.
- **Morning pass** — on matchday morning, a regular who was not in the squad
  for the previous league match and was not serving a ban there is most likely
  still injured. Pricing that in is worth −0.00026 (6 of 6), known days before
  the lineups. Bans alone, rebuilt from each league's card rules, carry nothing
  (3 of 6). Both passes are logged separately
  (`data/processed/logs/lineup_pass_log.csv`, `morning_pass_log.csv`); the first
  logged prediction stays the track record, and `scripts/evaluate_lineup_pass.py`
  grades each against it on the same matches.
- **Goals level from the market** — the engine's own in-season residual is a
  useless detector of a league-wide shift: in a normal season it wobbles ±2%
  with no persistence, so any correction fast enough to catch a real one buys
  that noise instead (measured twice — shots 2/5 folds, goals 1/6). The betting
  market's implied level is not: inverting the closing over/under 2.5 line gives
  a level that is unbiased in every season from 2020/21 to 2025/26
  (0.989–1.019), and in 2026/27 it is 4.5% short where the engine is 12.9%
  short. Both λ are multiplied by that level for their league-season, measured
  on matches **already played** and shrunk to 1 with 70 pseudo-matches. Six
  historical folds: O/U 2.5 log loss −0.00047 ± 0.00025 (t −1.90) in **5 of 6**,
  1X2 untouched; 2026/27 −0.00538. Flat over K=40–400 and 5/6 on the closing
  line, the opening line and the market average alike. Only the *level* comes
  from outside, never the price of the match being predicted — the per-match
  judgement is the model's (`scripts/market_level/README.md`).
- **Calibration** — Platt scaling per market, validated on held-out seasons.
- **Scopes** — club and national-team models are fitted and used separately.
  Strength parameters are not comparable across contexts, so mixing them would
  quietly corrupt both.
- **Markets** — the score matrix is derived once and every market (totals,
  BTTS, half-time, correct score) is read off it. The 1X2 is sharpened after
  the fact (the raw model is under-confident), **on the home-vs-away contrast
  only**: `p^gamma` scales both log-odds against the draw, so one exponent was
  also draining draw mass the model had got right, and since the matrix is
  reweighted onto the published 1X2 that deficit reached every goal market too.
  Splitting the two axes fixed it in 6 of 6 seasons on 1X2 log loss, exact
  score, HT/FT and 1X2 RPS alike; against a power baseline whose exponent is
  itself re-scanned, about half that gain remains and the fold count is
  knife-edge (`scripts/draw_deficit/README.md`). The matrix
  is reweighted so each outcome region carries exactly that 1X2, so no page can
  show a 1X2 its own scoreline grid contradicts. Scored out of sample before it was switched
  on: no market got worse, and exact score and HT/FT improved in 5 of 6 and 6
  of 6 seasons (`scripts/experiment_market_coherence.py`). The headline "likely
  score" is reported *per outcome* (most likely home win, draw, away win),
  because the single global modal score of a product-Poisson matrix is a
  near-constant low draw and says little about who is favoured.

Validation is **temporal out-of-sample throughout**: train on seasons up to
year *N*, test on *N+1*. Never k-fold — shuffled folds leak the future into the
training set and inflate football models badly.

## What didn't work

Recorded because negative results are the expensive part of the project:

- **Beating the closing line.** Four experiments across price levels, leagues,
  seasons and divisions. Not a calibration problem, not home advantage, not
  missing lineups (oracle-capped at ~3% gain), not lower divisions, not opening
  prices. Bet365 was ahead everywhere. Conclusion: stop.
- **xG as a direct feature.** Redundant with the maximum-likelihood strength
  estimates. Only the derived xG-*rate* predictor added signal.
- **Handicapping promoted sides.** They really are over-rated: about 7% fewer
  goals scored and 7% more conceded than the model expects, all season. But
  lowering their lambdas makes the 1X2 *worse* (+0.0003 RPS, 3 of 6 seasons),
  and second-division form adds nothing. The gap to the market there is about
  telling promoted sides apart, not about their average, which is why squad
  value works where this failed (`scripts/squad_value/lofo.py`).
- **Match context without the lineup.** Rest days, a Champions League match
  just before or after, a new manager, and what is at stake in the table
  (relegation fight, race for Europe, nothing left to play for, champion
  already crowned). The market prices several of them, and we disagree with it
  most in exactly those matches, but as model adjustments none held up out of
  sample (at best 4 of 6 seasons, or a gain near zero). Crowned champions are
  a large effect on only 74 matches — too few to validate. The squad itself
  carries what rotation does, which is why the lineup pass works where the
  Champions League flags did not.
- **ClubElo on top of the engine.** Its pre-match rating, as a tilt with and
  without handing over part of the model's own strength gap: −0.00004 at best,
  2 of 6 seasons. The engine already holds what a results-based rating knows
  (`scripts/elo_blend/`).
- **Modelling the goals correlation properly.** A Karlis-Ntzoufras bivariate
  Poisson and Frank and Gaussian copulas, against the Dixon-Coles patch, on the
  markets that read the scoreline matrix. The dependence is not there to model:
  the observed −0.053 correlation between home and away goals is almost all
  *mismatch* (strong sides face weak ones, corr(λ_h, λ_a) = −0.57), and
  conditional on the λ actually served the covariance is +0.0138 at t = 1.10,
  negative in two of six seasons, while the deployed matrix already implies
  +0.0152. Out of sample no market clears 5 of 6 folds in any arm, BTTS is
  worse in 5 of 6 in every arm, and no family prices the 1X2 better than the
  patch in **zero** of six folds. Fitted on the same data with the same single
  parameter, Dixon-Coles takes 2–5× the exact-score likelihood gain of any of
  them. `scripts/bivariate_goals/README.md`.
- **The referee, for cards and fouls.** He does carry information, but ESPN names
  him only after the match, so the adjustment in the code has never acted on a
  live prediction. football-data lists him beforehand for the Premier League;
  wired into the served model he makes cards worse (log loss +0.0028, 0 of 5
  seasons). The fault is that knowing him switches to a model trained on that
  league alone. Scaling the general model instead helps fouls (−0.0041, 8 of 10
  seasons) but missed the condition set for 2026/27, so it is not deployed
  (`scripts/referee/`).
- **Per-team first-half share.** Measured correlation r = −0.118 — noise. The
  half-time markets use a global scaling instead.
- **Shrinking per-competition parameters.** `AttackDefenseModel` fits μ and home
  advantage independently per competition, so small ones over-fit: held out on
  internationals since 2023, the AFC Asian Cup over-predicted both sides by
  ~0.9 goals off ~115 training matches. Credibility-shrinking each competition
  toward the sample-weighted pooled fit does exactly what it was designed to do
  — Asian Cup bias +0.92 → +0.05 — and looked like a small RPS gain on that one
  window. Across five temporal folds it does not survive: one better, two worse,
  two tied, with the away-goal bias improving in two and worsening in two. Kept
  as an opt-in `competition_shrinkage_k`, defaulting to 0, and not deployed.
  Sweep it with `scripts/experiment_competition_shrinkage.py`.

## Conclusions

- **The club engine works.** Calibrated 1X2 probabilities, 87% of the way from
  an uninformed baseline to the closing line, validated out-of-sample in time.
  That is the part with an external yardstick behind it.
- **As a betting edge, it does not.** That question was asked properly and the
  answer was no, so that line of work is closed.
- **What it is now:** an analytics engine — simulate a season from the current
  table, price a hypothetical squad, quantify the uncertainty in a fixture —
  shipped with a measured statement of how far to trust it.

## SquadLab

A football sandbox built on top of the prediction engine. Open packs, draft a
squad, pick a formation and play a full Champions League — or simulate any league
season match by match.

### The match engine

Every match is played **minute by minute**, with rules measured on ~3,100 matches
of ESPN commentary (`scripts/measure_squadlab_match_dynamics.py`):

- **Shot-first generation.** Each minute draws a Poisson number of shots from the
  side's expected count, spread by the measured shot clock. Each shot resolves as
  goal (10%), saved (23%), blocked (29%) or missed (38%); the goal share is
  calibrated per side so total goals = λ by construction. Saved and blocked shots
  can produce corners at measured rates.
- **Foul-first bookings.** Fouls are Poisson events drawn from the foul clock;
  each foul produces a yellow card with P = yellows / fouls. The timing of
  yellows matches the observed distribution (heavily back-loaded: 72% of yellows
  fall in the second half), while second yellows and direct reds follow their own
  measured hazard rates.
- **Game state.** A side that is trailing shoots more and concedes less (and vice
  versa), following the measured intensity curve by goal difference. Down to ten
  men, a side scores 49% of its rate and concedes 148%.
- **Derived possession.** A heuristic from the shot, corner and foul balance of
  each match, so possession is a consequence of play rather than an input.
- **Penalties** (~10% of expected goals), **own goals** (2.9% of goals),
  **substitutions** (whole real patterns chosen by score at the hour), and
  **injuries** calibrated on 2026/27 durations.

The engine's strength-to-lambda calibration is precise on attack (R² = 0.68) and
modest on defence (R² = 0.35): public stats support a narrower defensive spread,
so closing that gap needs better data rather than a better fit. Reasoning in
[`calibration_constants.py`](src/mundialytics/statistical_core/squadlab/calibration_constants.py).

### Draft mode

Open tiered packs, draft an eleven from **ACTUAL / PRIME / ICON** player cards,
pick one of six formations, and play the **real Champions League** with your side
dropped into the actual bracket. Each slot is dealt by rolling card kind and then
tier (primes ~10%, icons ~2%, three re-rolls), and the other 35 clubs field their
real current squads, so the tournament's top scorers are real players rather than
only your own. Card axes are mapped per position-quantile (attack, defence and
creation live on different scales).

### League season simulation

Simulate any Big 5 season from the current table: standings, expected points,
title / top-4 / relegation probabilities, all from 10,000 Monte Carlo runs in
0.17 seconds. Matches are resolved by the same minute-by-minute engine, with a
seven-man bench covering bans (UEFA's accumulation rules) and injuries.

### Historical Champions League

The all-time mode rates every side by its real ClubElo at the end of that season.
The roster catalogue is built from season, career and curated files, with three
StatsBomb coverage-bias fixes (roster-vs-quality split, axis imputation, curated
legend XIs for sides like Ajax '95 and Porto '04).

## Known limitations

- Goals are modelled as **independent** Poisson with the Dixon-Coles correction
  applied to the low-score cells only. That is a patch, not a correlation model
  — but it is no longer an open item: a bivariate Poisson and two copulas were
  measured against it and none of them pays (see What didn't work).
- **Little injury news before the lineups.** Until the squads are announced the
  model only knows who missed the previous match; a player injured in training
  this week, or back from injury, is invisible until the lineup pass.
- **One bookmaker.** Bet365 alone. A multi-book consensus, or Pinnacle, would be
  a harder yardstick.
- **Big 5 leagues only** for the trained model; no cross-league scale.
- **Squad values depend on one site.** If Transfermarkt changes its pages or
  refuses the requests, the refresh falls back to ESPN rosters with values from
  the June 2026 data dump, which cover about 82% of players and age through the
  season. The Bundesliga gets nothing from the squad-value shift (its best
  coefficients are zero in every season); a per-league version was tried and
  did not hold up.

## Status

Split by how strong the evidence is, because "it works" means three different
things below and collapsing them would be dishonest.

### Measured out-of-sample

| Area | Evidence |
|---|---|
| Club match prediction — 1X2, O/U 2.5 | 10,080 matches against Bet365 closing odds · `scripts/benchmark_vs_bet365.py` |
| Club 1X2 calibration | reliability diagram over 10,403 walk-forward predictions · `scripts/plot_calibration.py` |
| European competitions | held-out season, RPS 0.2044 vs 0.2327 base rates · `scripts/evaluate_european_layer.py` |
| National teams | 1,425 internationals held out, RPS 0.1725 vs 0.2317 base rates; calibrated on the bulk, with a small-sample competition bias · `scripts/evaluate_national_engine.py` |
| Player props — 6 markets | 263,551 player-matches, beats naive and position baselines in 5 of 5 temporal folds, ECE 0.0009–0.0130 · `scripts/backtest_player_props.py` |
| League forecasting | 388 team-seasons forecast from matchday 19; Brier 0.0168 / 0.0425 / 0.0684 for champion / top 4 / relegation against 0.0489 / 0.1637 / 0.1307 base rates · `scripts/evaluate_league_forecast.py` |
| Half-time markets | 10,403 walk-forward matches; HT 1X2 RPS 0.1968 vs 0.2084 base rates, ECE 0.008–0.013 on the totals · `scripts/evaluate_half_time.py` |
| Team props — 5 event totals | 8,844 matches; beats the league base rate in 4–5 of 5 folds depending on market, ECE 0.007–0.048 · `scripts/backtest_team_props.py` |

The club rows are the strongest evidence in the project: the yardstick is a
sharp bookmaker's closing price, not a baseline.

The European layer is an Elo→λ model, and its shipped calibration was fitted on
most of the results available, so scoring it on those would be in-sample. The
script refits on the earlier seasons only and scores the held-out one (410
Champions and Europa League matches, priced with point-in-time ClubElo).
Goal levels come out close — mean λ 1.72–1.31 against 1.82–1.33 actual — while
the outcome split leans slightly wrong: 20.8% draws predicted against 17.6%
actual, 46.6% home wins against 51.5%. On one season that gap is about two
standard errors, so treat it as a lead rather than an established bias. It is
also measured on the 84% of fixtures both of whose clubs have a ClubElo history
— see [European fixture coverage](docs/EUROPEAN_ELO_COVERAGE.md).

Player props are scored on appearances, bookmaker-style, against three baselines
— a global rate, a position-group rate, and a naive career-rate model. All six
markets (anytime scorer, 2+ goals, shots 1.5/2.5, assist, yellow card) beat all
three in every one of the five temporal folds, and the calibration error stays
under 1.3% everywhere. This is the best-validated layer after the club engine.

League forecasts are scored by stopping four Big 5 seasons at matchday 19 and
simulating the rest. Leakage is controlled twice: the engine is fitted only on
matches played before that season started, and the league state only sees
results before the cutoff. Against the base rate a table gives you for free
(1/20 champion, 4/20 top four, 3/20 relegated) the Brier score is 66%, 74% and
48% lower. Mean predicted probability matches the realised rate to three
decimals in all three events, though that part is partly structural — each
simulated season awards exactly one title, four top-four places and three
relegations — so read it as a sanity check rather than as calibration evidence.

Half-time markets are a stateless transformation of the full-time lambdas — a
global first-half share, because a per-team share was measured and turned out to
be noise (r = −0.118). Fed the same walk-forward lambdas the club benchmark
uses, HT 1X2 lands at RPS 0.1968 against 0.2084 for the base rates, with the
aggregate split almost exact (0.343/0.399/0.258 predicted, 0.338/0.401/0.262
actual). The over/under gains are small — 0.005 of log loss — which is what a
global share should be expected to deliver.

The national engine is scored the same way: trained to 2022, held out on the
1,425 internationals since. RPS 0.1725 against 0.2317 for the base rates, draws
at 23.0% predicted against 22.5% actual, and home λ exact at 1.63.

Away λ is not: 1.28 predicted against 1.16 actual, roughly four standard errors,
so a real bias rather than noise. Decomposing it is more useful than the
aggregate. World Cup qualification, 63% of the sample, is well calibrated
(−0.13 home, −0.01 away), as is the Nations League. The bias concentrates in
competitions with small fits: Euro qualification runs +0.31/+0.42 and the AFC
Asian Cup +0.92/+0.94 on 51 matches. `AttackDefenseModel` fits μ and home
advantage *per competition*, and the Asian Cup gets about 115 training matches
to do it with — small-sample over-fitting, not a broken home-advantage term.
Shrinking those per-competition parameters toward the pooled fit was the obvious
next experiment; it fixes the Asian Cup but does not survive five temporal folds
(see What didn't work).

One caveat that cost a day to learn: `AttackDefenseModel` keeps a
per-competition μ and home advantage, and an unrecognised competition name falls
silently to index 0. Price an international as `"unknown"` and it is scored with
AFC Asian Cup parameters — λ near 3.0 and the home/away order inverted. Always
pass the real competition.

Team props are the weakest of the measured rows.
They do beat the league base rate, but by less: log-loss deltas run from −0.056
on fouls down to −0.003 on corners, and the calibration error, 0.007 to 0.048,
is several times the player-props level. **Corners specifically are marginal** —
a ~0.004 edge that survives only 4 of 5 folds. Treat those lines as barely
better than the base rate.

### Infrastructure — exercised and tested, nothing to score

These emit no probabilities of their own, so there is nothing to score the way
the rows above are scored. They run, and the test suite covers them. Player
ratings are the one partial exception: they are validated indirectly, through
the SquadLab calibration reported in its own section.

| Area | What works |
|---|---|
| Player ratings | 13,297 rated players, position-scoped roles, cross-era baseline |
| Data quality | canonical team registry, entity guardrails, leakage-safe snapshots |
| Odds layer | odds contract and readiness checks, de-vigging, value, pick policy |
| Evaluation | RPS, Brier, log loss, walk-forward backtesting, calibration search |
| Live logging | every prediction written pre-kickoff with its provenance, settled afterwards; coverage checked forward and back every day |
| Accounts | optional sign-in (Google or email) over our own Postgres; favourites, settings and SquadLab runs follow the user across devices |
| Analytics | per-team lambda decomposition (4 sub-models), prediction-error breakdown, enhanced calibration with Brier decomposition, Elo trajectory and attack/defence radar |
| Deployment | one compose stack — proxy, web, API, database, migrations, daily refresh — with the serving bundle measured at 194.5 MB of a 26.5 GB tree |

The odds layer is dormant by choice: built while the betting question was still
open, kept because the benchmark above depends on it.

### In progress

Listed because half-finished work is normal and hiding it helps nobody.

- **SquadLab** — described in its own section above. What is still in progress:
  the defensive calibration gap (R² = 0.35 vs 0.68 on attack), which needs
  richer data rather than a better fit.
- **Competition layer** — leagues are done. Other tournament formats, and props
  aggregated over a whole competition, are not.
- **European fixture coverage** — this season's 108 participants are all
  priced. Three had no ClubElo rating at all (Slavia Praha, Torreense, Iberia
  1999) and carry an explicit seed with its rule and peer in
  `data/curated/clubelo_manual_seeds.csv`; Slavia's is probably low until the
  ClubElo API is back. Historically, 84% of UEFA fixtures have a ClubElo history
  for both clubs; the other 16% cannot be priced for evaluation. This is **not** an alias
  problem, which was the first guess and was wrong: none of the 46 blocked clubs
  is present on disk under any spelling. They are champions of smaller
  associations — Cyprus, Israel, Bulgaria, Czechia, the Nordics — whose Elo
  histories were never downloaded, and the ClubElo API has been returning 502
  since early September (still down on 2026-09-21). Audit it with `python scripts/audit_european_elo_coverage.py`; full
  write-up in [`docs/EUROPEAN_ELO_COVERAGE.md`](docs/EUROPEAN_ELO_COVERAGE.md).
- **xG coverage** — 97% of matches since 2014/15, where Understat's data starts
  (Bundesliga 2024/25 is the notable hole, an upstream scraper bug rather than a
  missing source). Understat stopped publishing after 2025/26, and Sofascore,
  which carried the first weeks of 2026/27, answers 403 since 2026-09-26. So
  current-season xG is now **our own, read from ESPN's match commentary**: every
  attempt is described in the Opta standard ("left footed shot from the left
  side of the six yard box … with a cross"), and a logistic shot model on zone,
  body part, situation and assist turns it into xG (penalties at 0.76). Trained on
  2024/25 and applied to 2025/26, it correlates 0.83 with Understat per
  team-match, and 0.86 with Sofascore on the live 2026/27 matches. In the weekly-
  refit walk-forward it keeps all but +0.0003 RPS of Understat's value (not
  significant), where having no fresh xG would cost +0.0026: about 89% recovered
  (`scripts/build_espn_text_xg.py`, `scripts/espn_xg/`). Real xG wins wherever a
  match has both, and text xG is put on the level of the real source it continues.

## Running it

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -e .
pytest tests/                    # clean-checkout suite

# Only for the daily data refresh (brings soccerdata + Selenium):
pip install -e ".[data]"

# The UI is a web app (Next.js in web/) over the FastAPI in api/ — two processes.
# Start the API first and let it finish: it loads the 29 MB fit and measures the
# market level before it reports ready, so no page load ever pays for them.
uvicorn api.main:app --port 8000

npm --prefix web install
npm --prefix web run prod        # http://localhost:3000 — build, then serve it
npm --prefix web run dev         # ...or dev mode, only while editing web/
```

`prod` is the normal way to run the site: it builds once (~35 s) and then every
page answers in milliseconds. `dev` recompiles each route the first time it is
visited, which costs a second or four per page and is paid again after every
restart — worth it only while you are changing the front end. `prod` refuses to
build while the API is down, because the data pages are prerendered: a build
without an API bakes the "model is warming up" notice into them and then serves
it as static HTML.

`.claude/launch.json` is untracked, so if you use it, the production mode needs
a second configuration of its own next to `mundialytics-web`:

```json
{
  "name": "mundialytics-web-prod",
  "runtimeExecutable": "npm",
  "runtimeArgs": ["run", "prod", "--prefix", "web"],
  "port": 3000,
  "autoPort": true
}
```

Start-up costs, measured on this machine and recorded with the before/after
table in [docs/COLD_START_DIAGNOSIS.md](docs/COLD_START_DIAGNOSIS.md):
`uvicorn` reports ready in about five seconds with its fit cache warm, and in
about two minutes when a change to the engine code has invalidated it — a
startup log line either way, never a page load. While it is still loading it
answers `503` with a `Retry-After` rather than holding the connection open, and
the matchday screen retries by itself.

Accounts are optional, for both the visitor and whoever runs this. Every page
renders without one; signing in exists so that what you follow can be saved.
If you want that part working, the web app needs a Postgres and a few keys —
one compose service, a copied `.env`, one migration:

```bash
docker compose up -d postgres        # postgres:17-alpine, named volume
cp web/.env.example web/.env.local   # DATABASE_URL, session secret, Google keys
npm --prefix web run db:migrate      # creates the four account tables
```

[`web/README.md`](web/README.md#accounts) lists what each variable is for, and
[`docs/USER_ACCOUNTS_DESIGN.md`](docs/USER_ACCOUNTS_DESIGN.md) has the design,
the schema and the Google Cloud steps. The API never sees any of it: it stays
stateless and anonymous, and the account layer lives entirely in Next.js.

The web app has pages for matchday (the five leagues and the three UEFA
competitions, each priced by its own model), single-competition simulation, league
forecasting from the current table, player and team props, European
competitions, results and track record, model analytics (lambda decomposition,
error analysis, calibration and team profiles), individual awards, and SquadLab —
where you draft an eleven and play the real Champions League.

Keeping it fresh is one command — `python scripts/update_season.py` downloads new
results, rebuilds the modelling foundation (with an integrity check and rollback),
settles the logged markets and writes the upcoming round's predictions before
kick-off. `scripts/run_update.ps1` wraps it for a daily Windows scheduled task, so
results and forward predictions stay current without a manual run.

A run never fails quietly. Each step is recorded in
`data/processed/logs/last_steps.json`; exit code 0 is clean, 1 means the
foundation failed its checks and was restored, and 2 means the run finished but
a required step failed (a missing prediction counts). The wrapper copies the
failures into `last_run.json` and shows a Windows notification. Data files are
written to a temporary file and swapped in, and the API reloads its models when
the foundation changes, so a refresh reaches the site without a restart.

## All of it in containers

The two processes above are how this is developed. For a server — or to run the
whole site locally without a venv and a node install — there is a compose stack:
Caddy in front, Next.js, the API, the accounts Postgres, the Drizzle migrations
as a one-shot, and the daily refresh as a service of its own.

```bash
cp .env.example .env                        # fill BETTER_AUTH_SECRET and REVALIDATE_SECRET
docker compose up -d --wait postgres api    # the API is "healthy" once its models are in
docker buildx bake -f docker-compose.yml web --allow=network.host --load
docker compose up -d                        # http://localhost
```

**Why the build is a separate move, and why that third line is not
`docker compose build web`.** Every data page is prerendered, so `next build`
renders each one against whatever the API answers *at build time* — and the
builder has no route to the compose network, so it borrows the host's and talks
to the port the API publishes on loopback. The API therefore has to be up and
ready *before* the web image is built, and it refuses to build otherwise rather
than baking the "model is warming up" box into static HTML. Host networking in
a build is a BuildKit *entitlement* and compose has no flag to grant one, so
that step goes through `buildx bake`, which does. After the first time,
`docker compose up -d` is the whole command.

**The first start is slow, once.** On a freshly seeded data directory there are
no caches, so the API fits the engine, recomputes the market level and refits
the prop models before it binds its port: **394.7 s measured** in the container.
That is what the healthcheck's `start_period` covers. With
`data/processed/cache` warm the same start is seconds.

**The data is a mount, never a layer** (`DATA_DIR`, `./data` by default): the
refresh rewrites it daily, so an image with a CSV inside would have to be
rebuilt once a day. And it does not need all of it —
`scripts/measure_serving_bundle.py` records every file the API opens while all
17 routes are called, which is **277 files and 194.5 MB of a 26.5 GB tree**:

```bash
python scripts/measure_serving_bundle.py --out outputs/serving_bundle
python scripts/build_serving_bundle.py --to outputs/bundle_data --clean
DATA_DIR=outputs/bundle_data docker compose up -d --wait api    # serves from the bundle alone
```

The healthcheck on the API carries a **420-second `start_period`**, and that is
not padding: uvicorn runs its lifespan — where the models load — before it binds
the socket, so a probe during a cold fit gets a refused connection. Without the
grace period the container is marked unhealthy, restarted, and the restart
begins the same two-minute fit again.

Caddy serves everything on one origin: `/engine/*` goes to the API, everything
else to Next. So the browser never calls the API cross-origin, the API publishes
nothing to the world, and TLS is automatic the moment `SITE_ADDRESS` is a real
hostname instead of `:80`.

[`docs/DEPLOYMENT_PLAN.md`](docs/DEPLOYMENT_PLAN.md) has the rest: what the
measurement found, why the data mount cannot be read-only, where the daily
refresh runs and what that choice costs, the nightly `pg_dump`, and the
step-by-step for putting it on a VPS.

## Layout

```
src/mundialytics/
├── statistical_core/   probability engine, simulators, squadlab, competitions
├── models/             goal, result and minutes models, xG rate
├── features/           rolling team features, team match stats
├── ratings/            internal Elo, local ClubElo
├── props/              player, team and half-time markets
├── evaluation/         RPS, Brier, log loss, walk-forward backtesting
├── serving/            logged predictions, provenance, debutant prices,
│                       track record, scorer race, SquadLab rosters
├── artifacts/          model bundle serialisation (fit cache for cold start)
├── betting/            odds contract, de-vig, value, pick policy (dormant)
├── data/               canonical schema, provider adapters, loaders
├── data_quality/       team registry, entity guardrails, leakage-safe snapshots
├── identity/           player and team identity, current squads
├── enrichment/         xG, ClubElo and advanced-stat joins
├── providers/          ESPN fixtures, external API configuration
└── matchday/, reports/ earlier matchday builder and paper-ledger reports

api/                    FastAPI service the web app reads from, and its Dockerfile
web/                    Next.js front end — see web/README.md
docker/                 Caddyfile (the reverse proxy) and the nightly pg_dump
scripts/                ~320 files, most of them one-off runs — see scripts/README.md
tests/                  more than 900 tests; 135 skip in a clean checkout,
                        which has no dataset
docs/                   README figures, one current note, archived history
```

## Scope and data

Research project, run in **paper mode** — no money has ever been staked on it.
Everything comes from free public sources: football-data.co.uk (results and
odds), Understat and StatsBomb Open Data (historical xG and events), ESPN's
public JSON (current-season fixtures, per-player match stats, and the match
commentary our own xG is read from), Transfermarkt (squad market values, read
weekly), Sofascore (the first weeks of 2026/27's xG, until it began refusing
requests), ClubElo and FBref.

No source is trusted alone. Every one of them has failed at some point — an API
returning 502 for days, a season never published, a scraper stalling mid-fetch,
a fixture host going dark — so the fixture calendar and the player-settlement
layer each read from two providers, and cross-source agreement is a test rather
than an assumption.

Release notes: [`CHANGELOG.md`](CHANGELOG.md). The earlier design notes,
per-version specs and the long chronological README are kept, partly in Spanish,
under [`docs/archive/`](docs/README.md#archive).

## License

[PolyForm Noncommercial 1.0.0](LICENSE) — source available, not open source.

Any noncommercial purpose is permitted: read it, clone it, run it, study it,
teach with it, write about it. So is use by educational, nonprofit, research and
government organisations, and so is evaluating this repository and its author —
including a company reading it to assess a job candidate.

Commercial use needs written permission: selling this code, the fitted models or
their forecasts, or running any of it inside a commercial product or service.
Open an issue to ask.

Commits up to and including `973e966` were published under the MIT License and
remain available on those terms.
