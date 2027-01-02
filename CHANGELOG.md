# Changelog

## Unreleased — Silent data faults now make noise (2027-01-02)

### Added
- `scripts/check_data_health.py`, at the end of every refresh: current-season xG coverage,
  player rows without a season, the track record's goals level against this data's, failed
  steps. Clean on the real files; reports the three defects of late 2026 when put back. In
  the cloud an error fails the job after publishing.

### Changed
- The market level is solved by secant instead of bisection: 2.9 s against 11.7 s on 126
  matches, maximum error 6e-9 against 8e-5.
- The cloud summary labels a failed optional step WARN; it said SKIP.

### Fixed
- A visitor arriving just as a model reload ended could start the same reload again. The
  version is checked once more under the lock, and a reload releases the lock it took.

## Unreleased — SquadLab primes are hand-picked and cards keep their id (2027-01-02)

### Changed
- `data/curated/prime_seasons.csv` lists the 71 measured prime seasons; the data still
  rates them. They used to need a club above 1720 Elo today, so Lyon's results in
  December 2026 removed Lacazette 16/17 and six others.
- A card's id comes from its kind, player, club and season, not its row number.

### Fixed
- Height, nationality and foot were joined by card number and belonged to the right
  player on 109 of 5,093 cards. They now follow the ESPN athlete id.
- The API reads cards and their rates again when a refresh rewrites them.

## Unreleased — The market goals level no longer measures itself (2027-01-02)

### Fixed
- The league goals level was validated on uncorrected lambdas but, once live, was measured
  on logged ones that already carried it, so it faded. Un-correcting improves O/U 2.5 log
  loss by 0.000141 +/- 0.000093 on six closed seasons (5/6); 1X2 unchanged.
- The cloud had rebuilt its season backfill on 2026-11-24 with no current-season xG, and it
  outranked the forecasts really served. Cloud and local site applied different levels
  (LaLiga x1.093 and x1.061; now x1.085 in both). The backfill now only fills gaps.

### Added
- `mkt_level` in the prediction log; `data/curated/season_lambdas_2026_2027.csv` with the
  season so far uncorrected; `scripts/market_level/score_feedback.py`.

## Unreleased — Player rows keep their season; new data no longer takes the site down (2027-01-02)

### Fixed
- `fetch_espn_match_events.py` labelled the season only on the first write, so every
  match appended later had none (22,001 of 32,789 rows). The squads dropped them as old
  seasons, and on 2027-01-02 the API could not read the column and lost the player model.
  Rows are labelled by date and old files heal on the next run.
- A player model that fails to fit is no longer written to the disk cache, a stored
  failure is no longer served, and a failed model does not replace a working one.
- While new data is being fitted the API answers with the previous models. It used to
  answer 503 to every page: six minutes on the morning of 2027-01-02.

### Tests
- The season column is read from a file longer than one pandas chunk (32,768 rows at
  18 columns), the size at which the read failed. Removing that fix broke no test before.

## Unreleased — The site says what the model really does (2027-01-02)

### Fixed
- Analysis page: the lambda chart stacked four full estimates as if they added up to
  the served lambda, and drew 6.4 expected goals where the engine served 1.5. It now
  compares the engine's forecast, its two real sources and the goals scored.
- Copy that was not true, in both languages: odds "never an input" (the league goals
  level comes from the market), corners, cards and players "read off one distribution",
  scorers "never above about 35%" (the log reaches 63.6%), the Elo calibration sample,
  the backtest described as forecasts issued before kick-off. Same fix in the README.

## Unreleased — Checked bibliography for the thesis (2027-01-02)

### Added
- `docs/tfg/04-bibliografia.md` and `referencias.bib`: 33 references by chapter, their
  existence and metadata checked in Crossref (30) or on the publisher's page (3).

## Unreleased — An empty market-level cache file is recomputed (2027-01-02)

### Fixed
- `_market_levels` served an empty cache file as if it were a level, so every
  match went out with no market shift. It now recomputes and replaces the file.
  New empty files could not be written since v0.66.4; this covers older ones.

## Unreleased — The prediction log is published by months too (2027-01-02)

### Added
- `scripts/prediction_log_parts.py`: the daily run also commits the log as one file
  per month under `data/processed/logs/predictions/`, and rebuilds the whole from
  them when it starts. At 39.9 MB and 13 MB a month, the single file would reach
  GitHub's 100 MB limit around the end of May 2027.

### Changed
- Over 90 MB the whole file is no longer committed, with a warning. Programs still
  read it whole from disk; the PC's refresh rebuilds it from the months.

## Unreleased — Thesis docs brought up to date (2027-01-02)

### Added
- Annexes C (data schemas) and D (reproducibility), listed as ready but missing.
- `evaluate_lineup_pass.py` prints the slope of the gain on the share of regulars
  missing, with its bootstrap interval.

### Fixed
- README: the deployed engine weights every past match the same; it claimed
  exponential time decay. The lineup pass runs in GitHub Actions, not on the PC.
- Annex G, the defect catalogue (28 to 32) and the thesis outline now include the
  December and January work.

## Unreleased — A test and a fix left behind in old branches (2027-01-02)

### Added
- `tests/test_market_level_cache.py`: an empty market level must not be written to
  the cache. It fails with the guard in `api/engine.py` removed.

### Fixed
- `experiment_bivariate_goals.py` and `draw_deficit/score_trio_forms.py` read
  gamma, rho and temper from the deployed config, so changing it moved their
  baseline. They are pinned now; the output is unchanged.

## Unreleased — The lineup pass, graded live (2027-01-01)

### Changed
- `evaluate_lineup_pass.py` prints 95% margins (it printed standard errors) and
  splits the result by the share of regulars missing. Over 113 matches the pass
  improves RPS by 0.0080 ± 0.0069, all of it where regulars were missing.

## Unreleased — The referee never reached a prediction (2027-01-01)

### Found
- ESPN names referees only after the match, so the referee effect of v0.56, v0.60
  and v0.75 has not acted on any lineup pass (0 of 106) and is absent from the
  morning log (0 of 69 on 2027-01-01).

### Research (nothing deployed)
- football-data lists the Premier League referee before the match (10 of 10), but
  in the served class knowing him makes cards worse: log loss +0.0028
  [+0.0011, +0.0045], 0 of 5 seasons. Fouls are inconclusive. Not wired.
- The referee is informative; switching to the EPL-only model is what costs
  (+0.0020 on cards even with an average referee). Scaling the general model by
  his deviation from his own seasons helps fouls (-0.0041 [-0.0071, -0.0010],
  8 of 10 seasons) but misses the 2026/27 condition, so it stays a candidate.
  Cards: no gain.

## Unreleased — xG in the corners model, reviewed (2027-01-01)

### Research (nothing deployed)
- xG for corners (v0.73.0) was deployed on 4 of 5 seasons; round 8 measured 3 of 5.
  Most of the gap is 27 matches of 2025/26 that round 8 scored in one arm only.
- In the deployed model xG has no measurable effect on corners: log loss -0.00002
  [-0.00011, +0.00007] over 14,382 matches, and 2 of 4 seasons that did not choose it.

## Unreleased — Pending experiments closed (2027-01-01)

### Research (nothing deployed)
- **The evidence for the European yellows blend (v0.75.0) had a leak**: its
  walk-forward fitted the domestic model once, on matches it was then scored on.
  Refitted per season, the deployed blend holds: log loss -0.0045
  [-0.0082, -0.0008] against the plain European mean, 3 of 3 seasons.
- Event features, rounds 7 and 8: home/away rates, fixture congestion, xG for
  shots and shots on target, and squad value are rejected. Squad value for fouls
  improves 5 of 5 past seasons but not 2026/27, the one it had not seen.
- 2026/27 recalibration: retuning gamma, rho and temper, monthly retuning, and a
  faster goals level (K) bring nothing. The deployed values stay.
- The scripts of these and two earlier studies are now in the repository.

## Unreleased — The cloud keeps its data cache (2027-01-01)

### Fixed
- On 2026-12-28 GitHub evicted the daily run's data cache and the run rebuilt
  everything: 2 h 4 min instead of about 12 minutes. CI's Docker layers were
  taking 9 of the repository's 10 GB. CI no longer stores them.

### Added
- The daily run warns when it starts without its data.

### Verified
- The lineup shift reached all 11 Big Five matches from 28 December to 1 January,
  55 minutes before kick-off.

## Unreleased — A European level for shots and corners, tested (2026-12-28)

### Research (nothing deployed)
- The European event mapping is fitted on league matches only. One factor per
  market from earlier European seasons was tested under a criterion committed first.
- Shots on target pass: log loss -0.0073 [-0.0125, -0.0020], 3 of 3 seasons. Candidate.
- Shots (interval includes zero) and corners (worse in 2 of 3) are rejected.

## Unreleased — European event predictions are scored (2026-12-28)

### Fixed
- **No European shots, corners, fouls or cards prediction was ever scored**:
  2,904 of them over 242 ties this season, with ESPN's counts on disk. They
  settle now. Ties with extra time are left out.
- 25 ties of September were logged under two spellings and counted twice. Only
  the first prediction counts.
- The drift report judges Europe apart, since another model prices it.

### Known
- European shots run far too low: over 24.5 is published at 51.5% and happens
  76.9% of the time (n = 242, z = +7.9). Nobody could see it before.

## Unreleased — The cloud lineup pass reaches the matches (2026-12-27)

### Fixed
- **The lineup pass reached 7 of 147 matches since it moved to the cloud**
  (4 to 27 December). It was scheduled 44 times a day with a 75-minute window,
  but GitHub starts two or three of those runs, hours late, and each ended
  green. A start now stays on shift (`scripts/lineup_shift.py`): it waits for
  the lineups, publishes before kick-off and hands over to a new run. The daily
  run, which is on time, starts the first shift. Replayed on the real start
  times of 16 to 27 December, 48 of 49 matches are reached.
- A queued start reads the branch, not the commit that queued it, so it cannot
  log a match twice.

### Added
- The daily run warns about matches played without a lineup pass.

## Unreleased — Why player shots run short (2026-12-27)

Diagnosis (`scripts/player_shots/diagnose.py`) and experiment; no model change.

- Matches have 28.2 shots this season against about 25 before, and players are
  priced mostly on career rates.
- The attack factor multiplies every price by about 0.95 on average, in past
  seasons too: its reference xG averages every season since 2014 (1.40 per
  team) while teams now create about 1.55.
- Removing both takes "over 1.5 shots" from 1.17 observed/published to 1.00.
  Expected minutes and the ESPN source are ruled out.
- Both corrections together pass a criterion fixed beforehand on six seasons
  (`scripts/player_shots/experiment.py`): log loss -0.0052 this season, -0.0002
  in normal ones, assists slightly worse. Not deployed: to be confirmed on
  matches from 28 December to 28 February, once, with
  `scripts/player_shots/confirm.py`, which refuses to run early, twice, or if
  the player model has changed.

## Unreleased — Drift report judges the model in force, and says so (2026-12-27)

### Fixed
- **Nearly every drift verdict was "undecided".** The report judged an alert on
  the newest `model_fp`, which every refit changes, so it never had the 60
  observations it asks for. It now groups by deployment
  (`serving/deployments.py`, shared with the live evaluation): 8 of 10 alerts
  undecided becomes 1. A test fails when the engine's parameters change and
  nobody adds the deployment.
- **A drifting market left the daily run green and silent.** The run now prints
  the alerts of the model in force as annotations. It never fails the run.

### Added
- **A rule for proposing a refit:** |z| >= 4 and at least two points (3% for a
  per-match count). Simulated on this season's log, it is wrong in 3.3% of
  seasons and sees September's shots bias within 250 matches 95% of the time.
  The first version, fixed beforehand, missed both targets and is on record.
- TFG material: source inventory, experiment history, and the live calibration
  and RPS figures (`scripts/tfg/figures.py`).

### Known
- Player shots drift on the deployed model: over 1.5 is published at 22.2% and
  happens 28.8% of the time (n = 833, z = +5.1). Not fixed here.

## Unreleased — Web audit: the visitor's whole path and accessibility (2026-12-27)

### Added
- A "skip to content" link, one-stop tabs moved with the arrows, tables that scroll with the
  keyboard, and goals read out during a live match.
- The profile opens on the achievements, with a filter (all, earned, to earn). Statistics,
  level rewards and activity share a "Progress" tab, and a new account is told where to start.
- The general ranking is in the phone menu.

### Changed
- Text colours of both themes reach the WCAG AA contrast (4.5:1), and the focus ring is solid.
- Signing in goes back to the page it was started from, and an open session skips the form.
- `/account` repeated Settings and now leads there.

### Fixed
- A friend who opened a duel's invitation signed out lost the room's code on signing in.
- With the network down, the sign-in and password buttons kept spinning for ever.
- A profile that failed to load was a blank page, and a loading one said "sign in".
- Finishing a league from second to sixth paid 50 XP, less than mid-table: the web expected
  other names than the engine's. It now pays 200 (Champions places) or 150 (Europa League).
- In the light theme the empty bench slots were white on white.
- The closed phone menu took eight invisible stops of the Tab key.
- Rounds and finishes were in Spanish on the English site.
- Scrolling a card's story on a phone closed it, and its button covered the player's name.
- `/squadlab` could stay on "warming up" for good if it was built before the engine was ready.

## Unreleased — Notices, achievements and a general ranking (2026-12-27)

### Added
- **Notices of what you earn**, on every page: the XP counting up on its bar, where it came
  from, the achievements and, on a new level, what it unlocks. In SquadLab and duels they
  wait for the final whistle. What was earned while away (a prediction settled, a duel
  finished by the rival) is told on the next visit, once.
- **General ranking** (`/ranking`): XP, predictions and duels won, for the week, the month
  or all time. Only people with a public nickname are listed; anyone signed in is told their
  own place.
- **An XP ledger** (migration `0008`): each payment with its source and date. It feeds the
  notices, the weekly and monthly tables and the profile's new activity tab.
- Twelve achievements for the long run (titles, album, exact predictions, duels, levels), and
  a progress bar on all that count something. Medals go from bronze to platinum by their XP.
- Rewards at levels 25, 40 and 50. The account button shows the level, and the profile the
  next reward.

### Changed
- The privacy page and the nickname form say that the nickname is also in the general ranking.

### Fixed
- "Purist" and "Chameleon" took the first eleven cards picked, or in database order, for the
  starting eleven. They now read which slots are the bench's.
- An achievement and its XP are saved together, so a failure cannot leave one without the other.

## Unreleased — Special cards, modifiers and duels in SquadLab (2026-12-26)

### Added
- **Special cards**: 239 extra cards on top of the normal ones. Awards (Ballon d'Or at 100;
  the best in Europe at 99: Golden Shoe, top assister and Yashin Trophy; the best in each
  league at 95) and 24 historic
  performances at 97, chosen by hand and from every line: Casillas's foot, Ramos's 92:48,
  the 2-6... These have their own design, a night match with the figure each one is
  remembered by, and their panel tells the story. Each card says why it exists. The album lists them all, owned or not. They come in
  three rarities: on average a league award every 3 or 4 drafts, a historic performance
  every 11, a European award every 18 and a Ballon d'Or every 47.
- **What an award season was like**: the panel of every award card shows that season's figures
  and tells its story. The 90 Ballon d'Or, European and Yashin cards have a text of their own;
  the league ones are told with facts worked out match by match (lead over the second, hat-tricks,
  scoring runs, favourite partner).
- **Card redesign**: one trait per kind (matte bronze, brushed silver, polished gold, a cut
  gem for 90+, year rings for primes, framed marble for icons, blue steel for
  league awards, black and gold for European ones,
  solid gold for the Ballon d'Or). A good card is dealt with a flash of light, and the
  rarest with rays behind it. The ATT/DEF/CRE row moved to the card's panel.
- **Modifiers** in draft, sandbox and league: seven rules (no icons, one player per club, an
  average of at most 82 or 79, ...) that add between 25% and 150% to the run's XP. They
  combine, except the four that limit how good the cards are. The server checks them.
- **The daily challenge has rules and a leaderboard**: two modifiers a day, the same for
  everyone, always possible with that day's cards; today's and yesterday's top twenty; and
  10 more XP for each day in a row, up to 70. Only a nickname chosen for it is public.
- **Duels** (`/squadlab/duels`): a private room by code, both drafting at once with eight
  minutes and three re-rolls each, then one match with extra time and penalties. The server
  deals, checks and plays; neither player can see the other's cards before the match.
- Eleven achievements for all of it.

### Changed
- The sandbox also offers ordinary cards: with only the best, no squad fitted a cap.
- Prime, icon and special cards name the club as this season's do (Man City, Paris SG).

### Fixed
- The same man under two spellings (Messi's short and full name) could be drafted twice.
- The match statistics had no label for possession.

### Deploying
Migration `0007` (duels, a run's modifiers, nicknames). `data/curated/special_cards.csv` travels with the data directory; without
it SquadLab works as before, with no special cards.

## Unreleased — Daily predictions, a daily challenge and private leagues (2026-12-26)

### Added
- **`/picks`: predictions against the model.** Up to five matches a day from the big five
  leagues, drawn at random and the same for everyone (derbies always in), each asking one
  thing: result, goals, corners or yellow cards. Locked at kick-off, settled from the real
  result. The model's answer is hidden until then. Points only.
- **SquadLab daily challenge**: the same cards for everyone, no re-rolls, one attempt.
- **Private leagues** by code, with the model as one more row. Members see nicknames only.
- **Password recovery and change**, and email over SMTP (`SMTP_URL`, `MAIL_FROM`).
- Twelve achievements, a guide for the first visit, and the two games on the home page.

### Changed
- **Levels come sooner** (level 10 at 3,600 XP instead of 13,500) and reward more often.
  Nobody loses a level.

### Fixed
- **The 4 and 5 re-rolls promised at higher levels were never granted**: the API capped them
  at 3. League drafts had no re-roll button at all.
- **"Survivor" was judged with a 20-team table** in leagues of 18.
- On a phone, SquadLab cards cut off their labels and the table hid the points column.

### Deploying
Migration `0006`. New optional variables: `SMTP_URL`, `MAIL_FROM`, `MAIL_TO_LOG`.

## Unreleased — O5: pre-registered improvement experiments (2026-12-26)

Nothing deployed. Scripts in `scripts/o5/`, results in
`docs/tfg/registro/2026-12-26-o5-resultados.md`.

- **Discounting matches with a red card: rejected.** RPS +0.00003, 1/6 seasons, and the
  interval excludes the gain asked for.
- **Strength updated after every match day: promising, not confirmed.** RPS -0.00078, 6/6,
  on seasons already partly seen. Frozen and to be judged on matches from 2026-12-28.
- **The same idea on matches no arm had seen.** Second divisions, strength layer alone,
  12,330 matches: RPS -0.00518, 6/6 seasons, and better than a plain 730-day half-life.
  2026/27 so far, full chain, 608 matches: inconclusive.
- **Found on the way:** the served attack/defence fit has no time decay and reads every
  match since 2000, while the published walk-forward starts in 2014. No difference on the
  1X2; over/under 2.5 log loss is 0.00103 worse as served, before the market level.

## Unreleased — CI builds and tests the web's account layer (2026-12-25)

### Added
- **A `web-accounts` CI job**: migrations on an empty Postgres, a production build
  and the account tests, with a stand-in for the model API. A skipped test fails
  the job; before, CI ran none of them. `npm test` runs them locally.
- **Monte Carlo states its margin** (95%, worst case) and is reachable from a
  league season, which had no button for it.

### Fixed
- **Club strength in league mode subtracted the defence.** A high defence is a good
  one in this model, so Atlético came out 15th in LaLiga and the club replaced by
  default was not the weakest.
- The league screens said "Play the Champions League" and promised 38 matchdays in
  leagues of 34; "Play the league" now shows it is working; a busy or failed Monte
  Carlo shows its message.

## Unreleased — SquadLab's league mode works, Monte Carlo answers in time (2026-12-25)

### Fixed
- **League mode had never worked.** It read `team_competition_`, an attribute the
  engine does not have, and looked for "La Liga" where the data says "LaLiga".
  The clubs now come from the results the engine was fitted on.
- **A league draft dealt only legends.** The deal filtered current players by the
  site's slug, which matches no league name, so none was left. LaLiga's pool had
  6 cards per position instead of 40 for the same reason.
- **Relegation in 18-team leagues** used the places of a 20-team one.

### Performance
- **A league season takes 6-7 s, from 98 s under the profiler.** It priced the
  shots, corners, fouls and cards of 342 fixtures between real clubs and threw
  them away. Goal lambdas are identical; the engine's code is untouched.
- **Monte Carlo stops after 12 s** and reports how many runs it played (at least
  20). Rival elevens are built once per request, not once per tournament (30 runs:
  8.5 s to 6.0 s, same output). One runs at a time; the next waits 10 s, then 429.
- **The API warms SquadLab after start-up** (37 s in the background, last), so the
  first league does not pay the loading.

### Docs
- `docs/tfg/` brought up to date: figures at the cut and now, 25 corrected defects,
  the submitted 14-chapter index, and the live evaluation re-run (775 matches,
  RPS 0.2008; one of its three criteria is not met).
- `score_live_track_record.py` reads the benchmark from its artifact and also
  groups by deployment.

## Unreleased — accounts: vulnerable packages, forgeable achievements, false privacy text (2026-12-25)

### Security
- `next` 16.3.4 -> 16.5.3 and `better-auth` 1.7.12 -> 1.7.32, plus the
  transitive fixes `npm audit fix` allows. `npm audit` went from 10 findings
  (1 critical, 4 high) to 4 moderate, all `esbuild` under `drizzle-kit`, a
  development tool.

### Fixed
- **Achievements and the album trusted the browser's cards.** The season was
  played on the server, but rating, kind and league came from the request. They
  now come from the catalogue, through the new `POST /squadlab/cards`; an
  unknown or repeated card is a 400.
- **Finishing one run twice at once scored it twice.** The upsert now decides
  which request finished it, and only that one awards XP.
- **A new database could not award anything** until somebody called
  `/api/seed-achievements`. The catalogue now seeds itself.
- **"10 runs" was awarded on the ninth** (also 50 and 100): the run just
  finished was counted twice.
- A best result of "Eliminado en la fase liga" was never shown in the profile.
- **The privacy text was wrong.** It denied storing device data while each
  session kept the IP and browser, denied backups that last 14 days, and named
  a contact that did not exist. Sessions no longer store either field, migration
  `0005` clears the old ones, and the text describes what the code does.

### Added
- `/privacy`, readable signed out and linked from the footer and the sign-up
  form. Its contact is `PRIVACY_CONTACT_EMAIL`; empty leaves the line out.

## Unreleased — the local stack reads the cloud's track record (2026-12-07)

### Fixed
- **The local site's track record stopped at the last `git pull`.** Since the
  refresh container stopped logging (#54), nothing brought the prediction log
  the cloud commits onto the PC's data volume, so the track record, a played
  match's pre-match prediction and the market goals level went stale.
  `refresh_loop.py` now downloads the files the workflows commit from GitHub
  before each run and swaps each in only if it arrived whole and parses.

## Unreleased — one local refresh, and it does not log (2026-12-06)

### Fixed
- **The PC refreshed twice a day and the container still wrote the track
  record.** The `MundialyticsDailyUpdate` scheduled task (09:00) and the stack's
  `refresh` container (10:00) both ran `update_season.py`, and the container ran
  it without `--skip-logging` and started the lineup watcher, so it kept a
  second prediction log and lineup log on the data volume next to the ones the
  cloud run commits. `scripts/refresh_loop.py` now always passes
  `--skip-logging` and leaves the watcher off; `REFRESH_LOGGING=1` and
  `REFRESH_LINEUP_WATCHER=1` turn them back on. The container is the PC's one
  local refresh; the scheduled task is disabled.

## Unreleased — `predictions_latest.json` reduced to predictions and results (2026-12-03)

### Changed
- **`scripts/export_latest_predictions.py` replaces `generate_bot_json.py`.**
  `predictions_latest.json` now carries only the ±3-day window of the headline
  markets, its results, and a new `results_season` section: every match played
  since the log started, keyed `date|home|away`. The daily workflow and
  `run_update.ps1` call the exporter and nothing else; the downstream steps
  that lived next to it (and `fetch_theoddsapi_odds.py`) moved out of this
  repository.

### Fixed
- **Settling by team names alone scored matches not yet played.** A season
  result keyed `home|away` repeats across seasons and competitions, so a
  consumer joining by name matched this week's fixtures to old results.
  `results_season` puts the date in the key for that reason.
- **SquadLab's league mode shipped without its database migration.** The
  league-mode commit (`1404e03`) added `squadlab_run.competition` and `'league'`
  to the `squadlab_run_mode` check in `app-schema.ts` but generated no
  migration. Drizzle names every column in its inserts and `select()`, so on a
  database migrated only up to 0003 every SquadLab save, in any mode, and every
  read of the runs panel failed with `column "competition" does not exist`.
  `0004_squadlab_league_mode.sql` adds the column and widens the check; apply
  it by hand with `npm run db:migrate`.
- **A finished SquadLab run that failed to save was lost silently.** The
  saves after a tournament or a league season only read `res.gamification`
  and never checked `res.ok`. The season screen now says the run was not
  saved and offers to save it again; the retry reuses the run id, so it
  updates the same row.
- **Team and player props were down from 2026-11-25 to 12-04** (#45). The
  v0.71.0 fouls→yellows cross feature built its source rows without the fouls
  model's `lg_lvl`/`ref_dev` columns, so `TeamPropsModel.fit` raised and
  `api/engine.py` served no props: `/awards` answered 503, match pages lost
  their props and the log lost every player market. The fit is fixed and the
  cross feature is **off** (`CROSS_FEAT = {}`): a 3-season walk-forward A/B of
  the production class was worse on 4/5 yellows lines. A failed props fit now
  prints its traceback instead of failing silently (#47).
- **The cloud run never predicted a European tie, and showed green.** See the
  2026-12-04 ops entry below.
- **A fixture postponed by weeks was never predicted again.** Its new rows took
  the round it was first logged with and were deduplicated away
  (vallecano vs ath bilbao, 10-10 → 12-09). The round now carries over only
  to the same match (date within four days).
- **The coverage audit reported a logged European tie as a hole** when the
  calendar renamed a club between runs (csu / universitatea craiova).
- Web (#46, #47): a league run resumes in its own league; a run with no name
  no longer earns champion achievements; the analytics page opens on a
  current team; both operator routes share one secret check, which no longer
  lets `Host: localhost` past a set secret; Spanish strings, the theme
  toggle's label and a 4 px overflow at 375 px.

### Operations (2026-12-04)
- The cloud run is the only writer of the track record: `run_update.ps1` no
  longer commits the prediction log, so the pipeline needs no PC switched on.
- The cloud's predictions went out with no squad-value shift: the values
  script quit without the Kaggle dump, and Transfermarkt refuses GitHub's
  servers. The cloud now downloads the dump each run and values today's ESPN
  rosters from it (players included, for the lineup pass); the Transfermarkt
  club map is tracked.
- The cloud takes the track record from git, not from its cache, and skips
  the web-only steps (`--skip-web`); the PC refreshes its website's data with
  `--skip-logging`, so pulls bring the cloud's log in without a conflict.
- The cloud rolled ClubElo forward at the default K=32 (`local_elo_params.json`
  was PC-only), twice the PC's steps; European 1X2 differed by 0.03 on
  average. The fitted parameters are tracked.
- European fouls and yellows had no UEFA history in the cloud: the script
  that writes `espn_uefa_history.csv` and `espn_uefa_referees.csv` was never
  committed, so they ran on Elo alone, 0.05 from the PC on average. The
  fetcher is tracked and the cloud runs it once (closed seasons, then cached);
  the gap is now 0.003. The frozen Sofascore xG reaches the cloud through the
  `SOFASCORE_XG_GZ_B64` secret: 2026/27 xG is identical to the PC's.
- The lineup pass runs in the cloud (`lineup_pass.yml`, every 15 min from
  10:05 to 20:50 UTC behind a standard-library gate); `run_update.ps1` no
  longer starts the watcher, and the lineup logs have that one writer.
- The cloud never published the drift report (it listed
  `market_drift_report.json`, which does not exist), and committed day-old
  lineup logs from its cache (8 rows lost on 12-02). Both fixed; a run on a
  branch commits nothing.
- The European calibration JSONs are tracked, so the cloud run can price
  European ties. The run fails at the end on exit 2, after publishing, instead
  of stopping at a warning; it saves its cache even when red.
- The "first run only" bootstrap ran on every cloud run (`cache-hit` is only
  true on an exact key); it now keys on `cache-matched-key`.
- The cloud fetches the 2024/25 and 2025/26 ESPN commentary once, which text
  xG trains on. Without it the current season's xG coverage in the cloud was
  0% and the SquadLab dynamics step crashed.
- Only the "X does not have valid feature names" sklearn warning is silenced;
  it printed up to 12,779 lines per run.
- **Published figures re-run** on the deployed engine (xG-rate blend 0.70):
  1X2 RPS 0.1998 → **0.1993** against Bet365's 0.1946, log loss 0.9846 →
  0.9832, O/U 2.5 0.6793 → 0.6791; 87% of the way from base rates to the
  closing line. The calibration figure is redrawn (0.1998 on all 10,403).
  The model itself is unchanged.

### Performance (2026-12-05)
- **A cold `/fixtures/day` took 70.5 s and a cold `/track-record` 60.7 s.** Most
  of that was a wait, not computation: `api.clubelo.com` stopped answering
  (the last snapshot that downloaded is from 2026-07-23). A failed download
  wrote no file, so every call asked again and waited 21 s for the connection
  to fail before falling back to `clubelo_local.csv`. `fetch_current_elo` now
  connects with a 4 s timeout and remembers a failure for an hour. The ratings
  it returns are the same, since it ends up on the same fallback. Measured
  in-process: `/fixtures/day` 70.5 s → 3.0 s, `/track-record` 60.7 s → 22.2 s.
  The daily scripts that read ClubElo (`log_upcoming_round`,
  `audit_prediction_coverage`) stop paying the same wait.
- **The payload cache no longer makes a visitor wait when an entry expires.**
  Every 10 minutes the first request paid the whole rebuild again (22 s for
  `/track-record`). An expired entry under an hour old is now served while
  one background thread rebuilds it. Older than that, the request waits for a
  fresh build as before.
- **The API warms its payloads again after each data reload**, not only at
  start-up. New data means new cache keys, so the first visitors after the
  daily refresh used to pay every cold build again. A fresh API process now
  answers `/track-record`, `/fixtures/day` and the calendar from memory about
  17 s after launch.
- **FBref's current-season player stats (step 7e) are fetched weekly** (on the
  `--full` run), not daily. The step drives Chrome and cost 436 s of a
  22-minute local run. It settles 106 of 47,664 settled player predictions
  (0.22%, players ESPN spells differently), with the same hit rate with and
  without it. Settlement reads the season-long file, so a weekly download
  delays those rows by a few days and loses none.
- **Settling the track record takes 4.1 s instead of 9.1 s** (whole
  `/track-record`, first call in a fresh process, same data). The response is
  byte-for-byte the same, and so is the evaluated log (74,670 rows). Name
  folding (`_fold`) and the Elo name resolver are memoised: they ran 265,588
  and 287,216 times for a few thousand distinct names. `_fill_near_date`
  parses each date once instead of per row and per candidate. The row loops
  no longer read their text through pyarrow one value at a time.

### Fixed (2026-12-06)
- **ESPN missed players whose name it spells differently from the log**, and
  only FBref settled them: "Yeray" for "Yeray Álvarez", "Javi Guerra" for
  "Javier Guerra", "Jeff Chabot" for "Julian Chabot". Settlement now also
  accepts, inside one team's players in one match and only when exactly one
  player fits:
  - a mononym, if that first name belongs to one player only in everything
    the club has on file;
  - the same surname with a shortened first name or a dropped name;
  - a nickname from the new `data/curated/player_name_aliases.csv`, per club.

  ESPN alone now settles 47,850 player predictions, against 47,664 with FBref
  before, and none depends on FBref any more. The hit rate is 0.8963 either
  way, and team markets don't change. Of the 51 player-matches the rules add,
  46 have identical stats in FBref. Two differ in the data, not in the match:
  Reinildo, 0 yellow cards in ESPN and 2 in FBref, and Udogie, whose shots
  FBref leaves blank. Three have no FBref row.

## v0.75.0 — European event markets, referee effect, xG-rate blend 0.70 (2026-11-25 → 11-28)

### Changed
- **1X2 / goals: `xg_rate_weight` 0.60 → 0.70** (`271167f`, 2026-11-28). A
  full-chain re-scan of the xG-rate / attack-defence blend after squad value,
  lineups, market level and contrast-only sharpening had been added: 0.70
  beats 0.60 in 6/6 seasons. This changes the deployed engine's fingerprint;
  the published benchmark was not regenerated until 2026-12-04.
- **European yellows and fouls** (`17d2a91`): `predict_euro_events` blends each
  club's domestic profile 50/50 with the competition's UEFA means, plus the
  fouls signal, for the markets Elo cannot price (−0.0071 binary log-loss,
  3/3 folds).
- **Referee effect on yellows** (`6f2c497`): a post-model adjustment
  (alpha 0.5) on top of the linear `ref_dev` feature domestically, 4/4 folds,
  and a shrunk referee deviation for UEFA matches. Fixed `event_id` read as
  int64 against a string column, which had dropped every UEFA referee.

### Operations
- The daily pipeline also runs in GitHub Actions (`f4bb1bc`, 11-24): 08:00 UTC,
  `--full` on Mondays, data in the Actions cache, prediction log committed
  by the bot. The local Windows task stays as a backup.
- `predictions_latest.json` export for downstream consumers (11-24), and a
  per-match odds fetch (11-26); both were reduced or moved out on 12-03 (see
  Unreleased).

## v0.74.0 — Fouls: dispersion that depends on the matchup (2026-11-25)
- NB dispersion for fouls as a function of |goal supremacy| in three bins
  (close / medium / lopsided): 5/5 folds, −0.003 to −0.006 O/U log-loss per
  fold. Tested and rejected: LightGBM Poisson, the same dispersion for other
  markets, geometric-Poisson corners.

## v0.73.0 — Corners: xG rolling features (2026-11-25)
- Team and opponent xG-for rollings (5/10/19 matches + EWM) for corners,
  4/5 folds. Six other signals were tested and rejected (all under 4/5).

## v0.72.0 — EWMA half-life per market (2026-11-24)
- Yellows 5 → 12, fouls 5 → 8, shots on target 5 → 12 (monotonic search);
  shots stay at 5.
- Also on 11-24: the log records every goal line, 0.5–5.5 total and
  0.5–3.5 per team, with its scope (`1d61d8a`).

## v0.71.0 — Fouls → yellows cross feature, corners half-life 20 (2026-11-24)
- Corners EWMA half-life 12 → 20.
- The fouls → yellows cross feature was validated in a stand-alone script
  (`experiment_event_round3.py`). In production it crashed the props fit
  until 12-04 and is now off (see Unreleased).

## v0.70.0 — Corners and shots (2026-11-19)
- Per-league NB dispersion for corners (5/5 folds on 7.5/8.5), stakes features
  (table position, relegation battle, round fraction) for shots (4/5), and
  Platt recalibration back on for yellows (4/5 with per-league dispersion).

## v0.69.0 — Yellows and shots on target (2026-11-19)
- Per-league NB dispersion for yellows (Ligue 1 ≈1.02 vs Premier League
  ≈1.13) and stakes features for shots on target.

## v0.68.0 — Analytics page, SquadLab league mode and Monte Carlo, accounts (2026-11-11 → 11-19)
- **Analytics page** (`3c7a62a`): model decomposition, error analysis,
  calibration and team profiles.
- **SquadLab**: a domestic league mode (`1404e03`); Monte Carlo over the
  Champions League with stage and position distributions (`23a58cd`),
  player performance and the best composition (`6d92bbf`, `82b4048`); a
  richer player panel (`fb64a8f`); gamification with achievements, a card
  album, XP and levels (`a65fd49`).
- **SquadLab match engine**: shots are now the primary events and resolve
  into goals, saves, blocks and misses, so corners follow from them
  (`0d8fdf9`); fouls drive bookings, shots follow the measured shot clock and
  possession is derived (`1618652`).
- **Site**: dark mode, a settings page (preferences, account, data privacy),
  and a results table that no longer clips on mobile.

## v0.67.2 — Lineup watcher retries the ESPN schedule on network failure (2026-11-11)

### Fixed
- **The lineup watcher died on a DNS or ESPN outage at start-up.**
  `watch()` fetched the day's kick-offs once, outside any retry loop, so a
  transient network failure killed the watcher for the entire day (observed
  2026-09-29, ~1 h DNS outage). A new `_fetch_schedule()` now retries every
  `POLL_MIN` minutes until the schedule arrives or the last known kick-off
  has passed, keeping the lock in the existing `try/finally`.

### Tests
- 4 new tests covering schedule-retry, give-up-after-deadline, last-logged-
  kickoff bound, and no-fixture-logged scenarios.

## v0.67.1 — Seven cold-start findings fixed (2026-11-11)

(Committed as "v0.66.4" in `ed1fcd6`; it is the same change.)

The cold-start review (v0.64.0, PR #29) found eleven issues; four were fixed in
that PR and seven were catalogued without a fix. All seven are fixed here:
five silent defects and two performance wastes.

### Fixed
- **A 503 "warming up" was cached as an ISR page for the whole revalidate
  window.** `request()` in `web/lib/api.ts` now retries up to three times on
  503, honouring the `Retry-After` header, so a page that regenerates while
  the engine is reloading waits for it instead of caching the error.
- **The market-level memo deleted other checkouts' disk caches.** The glob
  `market_level_*.json` hit files from any worktree sharing
  `data/processed/cache`. Scoped to the code fingerprint prefix so each
  checkout manages only its own file.
- **The calendar temp file had a fixed name, so two processes writing the
  same league could interleave.** `refresh_calendar` now writes to a PID-
  and-timestamp-unique `.tmp`, then atomically replaces the snapshot.
- **`_models()` read `data_version()` twice.** A refresh landing between the
  two stat calls made `_ready()` see the old mtime and `club_engine()` the
  new one, causing a full in-line refit. Now reads it once and forwards the
  snapshot.
- **The cached calendar DataFrame was shared without copying.** Any caller
  that mutated it would poison every subsequent read until the mtime changed.
  `season_calendar` now returns `.copy()`.
- **A stale calendar spawned one refresh thread per concurrent request.**
  `_LAST_TRY` is now written before the thread launches, so concurrent
  callers see the refresh in flight.
- **`_CACHE_LOCKS` grew without bound.** Stale lock entries are pruned when
  the dict exceeds 128 keys.

### Tests
- 6 new tests pinning the seven fixes (652 total, 0 failures).

## v0.67.0 — The whole site as one compose stack (2026-11-03)

Task **A2** of [`docs/PLATFORM_ROADMAP.md`](docs/PLATFORM_ROADMAP.md), the last
of the four, on top of v0.66.1. Caddy in front, Next.js, the API, the accounts
Postgres, the Drizzle migrations as a one-shot and the daily refresh as a
service of its own.

Nothing is published: no VPS was rented, no domain bought, nothing deployed.
**No served probability moves** — `src/` is untouched, and the two files under
`api/` that changed are a CORS allow-list and an import.

### Added
- **The serving bundle, measured rather than guessed.**
  `scripts/measure_serving_bundle.py` installs an audit hook on `open` *before*
  the app is imported — pandas, joblib and numpy all open through CPython's
  `open`, so one hook catches everything, module-level reads included — then
  drives a real uvicorn and calls all **17** routes: every competition's
  league, awards and fixture list, the three UEFA ones, three played and three
  upcoming match pages, and the whole of SquadLab including a full Champions
  season. Result: **373 files, 224.5 MB**, of which
  `scripts/build_serving_bundle.py` writes the **277 files and 194.5 MB** a
  deployment mounts. That is **0.7% of a 26.5 GB tree**, and the bundle can be
  mounted on its own (`DATA_DIR=outputs/bundle_data`), which is the test that
  the list is complete.

- **Two images.** `api` on `python:3.14-slim` — the interpreter
  `requirements-lock.txt` is the known-good set for — carrying code and
  dependencies and **no data at all**, with a `refresh` stage on top that adds
  soccerdata. `web` multi-stage on `node:22-alpine`, shipping
  `.next/standalone` only (37 MB against ~500 MB of `node_modules`), built with
  `next build` and never `next dev`.

- **A healthcheck with a 420-second `start_period`**, which is the one number
  in this release that cannot be tuned away. uvicorn runs its lifespan — where
  the models load — *before* it binds the socket, so a probe during a cold fit
  gets a refused connection: not a 503, nothing to answer with. Without the
  grace period the container is marked unhealthy, restarted, and the restart
  begins the same two-minute fit again. It never comes up. 420 s is the 119 s
  measured here, ×3 for two slow vCPUs, plus the payload warm-up — and the
  probe checks `ready`, not just a 200, because a process that answers while
  still loading serves the "model is warming up" box.

- **The daily refresh inside the stack**, which is the user's choice of
  2026-11-02 over the plan's own recommendation.
  `scripts/refresh_loop.py` is `run_update.ps1`'s contract as a process that
  sleeps until `REFRESH_AT`: the light/heavy split, stdout teed and stderr
  filed (a `--full` run emits hundreds of thousands of warning lines),
  `last_run.json` in the same shape, the cache invalidation, the lineup
  watcher, 30 runs of logs. A malformed `REFRESH_AT` falls back instead of
  crash-looping under `restart: unless-stopped`, and it wakes every minute
  rather than sleeping the gap so a suspended host cannot sleep through its
  slot.

- **A nightly `pg_dump`** (`docker/backup-postgres.sh`, one crontab line at
  04:30, 14 days kept, written to a `.part` and renamed). Postgres is the only
  thing here that needs a backup: `data/` is reproducible from the refresh,
  `outputs/` is not served, the images rebuild from the repository — the
  accounts are the only bytes that exist nowhere else.

- **CI builds the images**, and says in the workflow what it cannot build: the
  web image's final stage needs a ready API, which needs ~195 MB of data git
  does not carry. So the API image whole, the web image to `source`, and a
  `docker compose config` check.

- **`robots.txt` and `noindex`** (`web/app/robots.ts` plus the locale layout):
  public but not findable, the user's other decision of 2026-11-02.
  `SITE_INDEXABLE=1` flips both.

- **Nine tests**: the refresh schedule arithmetic and the `last_run.json`
  contract (`tests/test_refresh_loop.py`), and the three CORS cases
  (`tests/test_cors_origins.py`).

### Changed
- **The browser stops calling the API cross-origin.** Five client components
  did — the matchday screen, the competition browser, the awards browser, the
  historic tournament and the POST that plays a Champions season — so the
  deployment plan's open question was a real fork. Taken: one origin,
  terminated at Caddy, which hands `/engine/*` to the API. New
  `web/lib/api-base.ts` answers "where is the API" twice, because the same
  module runs server-side (`API_INTERNAL_URL`, one hop on the container
  network) and in the browser (`NEXT_PUBLIC_API_URL`, a *path* in a
  deployment); with neither set both answer `http://localhost:8000` and
  development is untouched.

- **`MUNDIALYTICS_CORS_ORIGINS`.** The development default — any `localhost:*`
  port — must not ship, and this settles it: unset means development, **set
  and empty** means no cross-origin caller at all (what the container sets), a
  list means exactly those. Empty is not unset, which is what the test pins
  down.

- **`docker-compose.yml`** grew from one service to six, and its project name
  is now pinned to `mundialytics`: A1 found B1's Postgres invisible to
  `docker compose` from the main checkout because it had been started from a
  worktree and the name came from the directory.

- **`.gitattributes`** pins LF for the Dockerfiles, the Caddyfile, the compose
  file and `*.sh`. This machine has `core.autocrlf=true` system-wide and a
  shell script whose shebang ends in CR fails on a server with "bad
  interpreter".

### Fixed
- Two things the deployment plan had wrong, both found by measuring:
  **`data/` is 26.5 GB, not 2.7 GB** (it had omitted `data/raw`, 23.9 GB in
  17,256 files), and **the data mount cannot be read-only** — merely serving a
  page rewrites the UEFA fixture CSVs, the per-league forecast and scorer
  caches, the fixture-calendar snapshots and, on a cold boot, the 28 MB fit.

### Not verified yet
A Claude session cannot start Docker on this machine (`com.docker.service` is
on manual start and `OpenService` is denied without elevation), and it was not
running while this was built. Measured, parsed and tested: the serving bundle
and the write set against the real app, `docker compose config` over the whole
stack, the suite, `npm run lint` and `npx tsc --noEmit`. Still needing one
`docker compose up`: that the images build and how big they are, that the stack
comes up healthy, and that the site works end to end through the proxy with
accounts. Each is a command in
[`docs/DEPLOYMENT_PLAN.md`](docs/DEPLOYMENT_PLAN.md) §6; none is a design
question.
## v0.66.3 — Every prediction whose result we hold now gets checked (2026-11-03)

Scoring the season's live track record for the first time found 220 of 412
logged 1X2 predictions unsettled. Three bugs, none of which raised anything: the
record kept publishing a number over fewer matches than it claimed.

### Fixed
- **Every European prediction was unsettled.** The UEFA results carry ClubElo
  names ("Bayern", "Man United") and the log carries foundation names ("bayern
  munich", "manchester united"), so the join matched 0 of 162 rows. The log side
  is now resolved into Elo space first, which settles all 108 that have a
  result. Canonicalising instead only lowercases, and reaches 15.
- **Fixtures that moved were dropped.** Settlement demanded an exact date, and
  four matches were played a day off the date the calendar promised when the
  prediction was logged: toulouse-troyes, paris sg-lyon, nice-rennes and
  lyon-angers. A two-day window settles them, and only when the pairing is
  unambiguous — a window that tight cannot reach the reverse fixture or another
  season's meeting.
- **The newest round could never settle.** Settlement only read the foundation,
  which trails by a round or two, so the freshest results sat on disk unused:
  lorient vs brest was played 0-2 on 2026-11-02 and settled nowhere. For a live
  record that is a systematic bias, not a delay. The season fixture calendars
  are now a fallback for what the foundation has not ingested — foundation
  first, always, and only goal-outcome markets can settle from there, since the
  calendars carry no shots, cards or half-time goals.
- **A moved fixture settled its 1X2 and nothing else.** The two-day window
  copied only the goals, so a fixture played a day off its logged date had its
  half-time and event markets left unscoreable even though the foundation held
  them in full, one day over. That read as missing coverage rather than as a
  join that stopped early. The window now carries every column the source has,
  which checks **644 more predictions**: corners 3608 → 3762, shots 3280 →
  3420, yellows 2952 → 3078, half-time 1665 → 1735, booking points 984 → 1026.
- **No European tie could settle a half-time market.** The UEFA result files
  carry only the final score, so 172 of 519 settled fixtures had no half-time at
  all. ESPN's key events carry a period per goal, and counting the first-period
  ones reproduces football-data's half-time score on **447 of 447** domestic
  matches of this season — exactly, both sides, with the first-half 1X2 and
  total too. Applied to the European files it checks **760 more predictions**:
  half-time 1735 → 2495, and fixtures with no half-time drop from 172 to 20. The
  UEFA fetch was already step 7d2 of `update_season.py`, so this stays fresh
  without new plumbing; it had simply never been run in this checkout.

- **Seven European clubs were unmatchable by name, so their ties could not
  settle.** ESPN's canonical pass strips accents with NFKD and then turns
  anything still non-ASCII into a space — but NFKD does not decompose `ø` or
  `æ`, so `f.c. københavn` was written to disk as `f c k benhavn` and
  `fc nordsjælland` as `fc nordsj lland`. `ä` came through as a plain `a`,
  because that one *does* decompose, which is what made the failure look
  arbitrary. A new `transliterate()` spells out only the letters NFKD cannot
  handle, applied in the ESPN connector before canonicalisation; `ä`, `ö` and
  `ü` are deliberately left out, since mapping them would rewrite names that
  already resolve. Six aliases cover the clubs whose ClubElo spelling differs
  anyway (`FC Kobenhavn` with a plain `o`, `Mjaellby`, `St Truiden`,
  `St Gillis`, `Beer-Sheva`, `Escaldes`) — the existing entries for those clubs
  were keyed on the spellings that still carry their diacritics, which is what
  the prediction log holds, not what ESPN writes. All 108 European names now
  resolve, and fixtures with no half-time fall from 172 to **5 of 519**.
- **The shared normaliser is still wrong, and on purpose.** The root cause is
  that `normalize_club` carries a transliteration table and `normalize_text`
  does not. Adding one to `normalize_text` is a two-line change and was not
  made: that function also backs `canonical_player_name`, so it would rewrite
  the identity key of every player with one of those letters — Ødegaard,
  Højlund, Sørloth — across files already written. That is a migration, not a
  fix, and it deserves its own change.

### Found along the way
- **Every European fixture of mid-September is in the log twice.** Not two
  fixtures: **25**, each logged once under broadcast short names and once under
  full ones — `fc porto vs manchester city` and `porto vs man city`,
  `real madrid vs inter` and `real madrid vs internazionale`, `liverpool vs
  atleti` and `liverpool vs atlético madrid`. Grouping by the fixture text
  cannot see any of them. The audit now groups by the names resolved into
  ClubElo space, which collapses the spellings onto one club. All 25 predate
  provenance, so no published figure is contaminated and the audit warns
  instead of failing; it fails only on a duplicate from the current logging
  path, because an audit that stays red over unfixable history is noise.
- **ESPN files an own goal under the side it counts for.** Flipping it — the
  obvious reading of the `own_goal` column — moved one goal to the wrong side in
  18 of 447 matches while the first-half *total* stayed correct. A total that
  reconciles while the sides do not is the signature of a misattribution, not of
  missing data. Nothing else in the project reads that column.
Settled 1X2 rows went 192 → 300 → 304 → 309 of 412 across the three fixes. Of
the 103 that remain, 102 are unplayed and one is vallecano vs ath bilbao, logged
for 2026-10-10 and moved by the calendar to 2026-12-09.

### Changed
- "Is there a result for this fixture?" was answered in three places — the
  serving path, the audit and the analysis script — and the audit disagreed with
  the settlement it was auditing, reporting the four moved fixtures as holes.
  One function, `attach_results`, now answers it for all three.

### Added
- `scripts/audit_settlement.py` exits non-zero on any played match whose
  prediction is not checked, which is the opposite question to
  `audit_prediction_coverage.py`. It also reports per-market scoring rates and
  fails outright on a market that scores nothing — the symptom that would have
  caught the European hole on day one. Accepted holes go in
  `data/curated/settlement_known_gaps.csv` with a cause.
- `scripts/tfg/score_live_track_record.py` aggregates the live log by model
  fingerprint: RPS, log loss, bootstrap intervals, per-outcome bias and
  calibration.
- `docs/tfg/` records the starting point of the degree project built on this
  repository (the baseline commit is tagged `tfg-baseline`), the plan of the
  report's sections, and a work log with one entry per piece of work.

### Measured
Live 1X2, 2026/27, over 309 settled predictions logged before kick-off: RPS
0.1990, 95% bootstrap [0.1836, 0.2149], against 0.1998 for the published
backtest and 0.2326 for this sample's own base rates. Domestic 0.2017 on 201,
Europe 0.1939 on 108. Per-outcome bias is inside the noise (draw z = −1.03), so
v0.63.0's draw fix holds up live. ECE 0.0264.

With 309 matches the RPS interval is ±0.016 while the differences between model
eras are around 0.001. The live record cannot discriminate between eras, and
should not be asked to.

### Enforced, not just plausible
The audit works at two levels, because the fixture level on its own is what let
the European hole run for weeks. Level one asks whether a result exists that
settlement failed to use. Level two requires every row that *has* a result and
was still not scored to name the column it is missing, and fails on any row that
cannot. Every market reconciles exactly — scored equals scoreable, shortfall
zero:

| Market | logged | scoreable | scored | unscoreable because |
|---|---|---|---|---|
| 1X2, Goles | 622 | 519 | 519 | — |
| ht_1x2, ht_ft | 622 | 514 | 514 | no half-time goals (5) |
| ht_goles | 1866 | 1542 | 1542 | no half-time goals (15) |
| corners | 5019 | 3762 | 3762 | no `home_corners` (556) |
| shots | 4402 | 3420 | 3420 | no `home_shots` (384) |
| yellows | 4227 | 3078 | 3078 | no `home_yellow_cards` (546) |
| booking_pts | 1188 | 1026 | 1026 | no cards (15) |
| jug_tiros | 18866 | 10361 | 10361 | no player rows (6235) |

A plausible rate is no longer enough, because "explainable" is exactly what the
European rows looked like. The classifier mirrors `evaluate_log`'s own branches,
so whatever makes it skip a row has to name itself here.

### Tests
705 pass, 6 skip.

## v0.66.2 — The card catalogue is reproducible (2026-11-02)

### Fixed
- **Two rebuilds of `squadlab_cards.csv` off identical inputs dealt different
  cards.** Measured by rebuilding twice with nothing changed in between:
  **1,158 of 5,385 cards moved**, 228 of them in the overall (up to 2.1 points),
  and one card flipped its three measured axes to role-derived estimates and
  back (`att_source`/`def_source`/`crea_source` `fbref` ⇄ `rol`, attack 65.3 ⇄
  48.0). With `PYTHONHASHSEED` fixed the two runs came out identical, which
  named the mechanism — string hash order — but not the site. There were two,
  and both are a `set` standing where an order was needed:

  * `NameIndex._contained` chose which posting list to scan with
    `min((self._by_token.get(t, []) for t in set(q)), key=len)`. A tie in
    length was broken by the set's iteration order. Instrumented over a full
    rebuild, **27,881 of 86,229 containment queries hit such a tie** and 31 of
    them (13 names) had tied tokens that disagreed about the answer. In all
    nine queries inspected, the LOSING token's list held no admissible record
    at all: "Tiago Dias Freitas" resolves to Tiago Dias through `dias` and to
    nobody through `freitas`, so the match was a coin flip between the right
    answer and no answer — and in the constructed two-candidate case it is a
    coin flip between two different men. Equal length means equally rare means
    no evidence to prefer either, so `_rarest_postings` now reads every list
    that ties for shortest and lets the existing rank margin arbitrate.
  * `make_resolver` built its lookup table as `{normalize_club(n): n for n in
    set(elo_names)}`. `normalize_club` deletes digits, so **"CSKA Sofia" (Elo
    1355) and "CSKA 1948 Sofia" (1311) both key on "cskasofia"** — the only
    such collision in the 619-club table — and the key went to whichever the
    set iterated last. The Conference League's CSKA Sofia was priced off a club
    44 Elo points away **on about half of all hash seeds** (4 of 8 seeds
    tested), which moved its own 25 cards and, through the median club Elo the
    projection falls back on, 227 overalls across 56 clubs. On a collision the
    shorter spelling now wins — the bare name is what it spells, while the long
    one only reaches the same key because normalisation threw away the token
    that tells them apart — and a name the table lists verbatim resolves to
    itself before any folding, so the other club stays reachable.

  **Verified** by rebuilding the catalogue under hash seeds 0–7 and twice with
  a random seed: all **ten runs byte-identical**. Against the catalogue in
  production, 207 of 5,385 cards change and only one changes face — Tiago Dias
  Freitas (Benfica, overall 76.3 → 74.2), who gains the measured axes; the
  other 206 move 0.1 on a raw axis. The three bounded guardrails are untouched
  (overall-vs-axes correlation 0.6342, 64.41% of big-5 attacking cards measured,
  70.33% of defensive ones — identical to four decimals before and after).
  `tests/test_current_squads.py`, `tests/test_club_resolver.py`.

  Left open: the FBref row behind that one card is a 63-minute 2023/24 cameo
  for Casa Pia and the squad member is a 2006-born Benfica player with no
  appearances, so whether it is the same man is not something the name can
  settle. `_contained` cannot use the birth-year filter `_prefer_birth` applies
  in the other two tiers — `_by_token` does not store a birth year — and
  neither source carries one here anyway.

## v0.66.1 — Source available, not open source (2026-10-27)

No code changed: `src/`, `api/`, `scripts/`, `web/`, the published figures and
the track record are untouched. Only the license terms move, from MIT to
[PolyForm Noncommercial 1.0.0](LICENSE).

MIT granted everyone the right to sell this work, which was never the intent.
Under the new terms every use the repository actually exists for stays
permitted — reading it, cloning it, running it, studying it, and evaluating its
author — while commercial use needs written permission. Commits up to and
including `973e966` were published under MIT and remain available on those
terms.

## v0.66.0 — What the account is for: favourites, settings, SquadLab runs (2026-10-23)

Task **B2** of [`docs/PLATFORM_ROADMAP.md`](docs/PLATFORM_ROADMAP.md), on top of
v0.65.0. The account stops being only a sign-in and starts holding something.

**No file under `src/`, `api/` or `scripts/` changed.** The engine, the
published figures and the track record are untouched, and the API stays
stateless and anonymous — even the engine fingerprint stamped on a saved run is
read from the existing `/health`, so nothing here reaches a served probability.

### Added
- **Six tables**, in `web/lib/db/app-schema.ts` rather than the generated
  `schema.ts`, because `npm run db:schema` overwrites that file and a table
  added there would vanish the next time anyone regenerated the auth schema —
  silently. `user_settings`, `user_favorites` and `squadlab_run` are used;
  `user_progress`, `achievement` and `user_achievement` exist and are written
  by nothing, exactly as the design asks, so the game rules that come later
  need no migration. Everything cascades from `user.id`, so
  `tests/account-cascade.test.mjs` now guards **eight** foreign keys where B1
  had two.

- **Favourites on the server, with two backends and not a replacement.** Signed
  out, `localStorage`, behaving exactly as before accounts existed. Signed in,
  the server is the truth and the local copy is the optimistic cache.
  `useFavorites()` still returns `{favorites, toggle, has, ready}` and **no
  component changed** — which is what the shape in that file was always for.
  First sign-in on a browser is a **union**: follow Valencia on a phone and
  Betis on a laptop, sign in on the laptop, keep both. The local copy is never
  deleted, so signing out is not data loss.

- **Settings that follow the account** — and two preferences treated
  differently on purpose. Theme is applied silently on sign-in. **Language is
  applied only where this device has no opinion of its own**, because
  re-rendering the page somebody is reading into another language is the kind
  of helpful that feels like a bug; next-intl resolves the locale from the URL
  and the cookie, so the cookie stays authoritative for the request in flight.

- **SquadLab runs, which had no storage at all.** The draft lived in React
  state and the component warned you on the way out that leaving would lose the
  team. Signed out that is still true; signed in, the draft autosaves and the
  tournament it becomes is a durable row, so the `beforeunload` warning is now
  conditional. A finished run is **final** — its result cannot be recreated by
  playing again once ratings and pools have moved underneath it — and carries
  the fingerprint it was played against. The saved-runs panel appears on the
  setup screen for somebody signed in and **not at all** otherwise: a
  greyed-out teaser is a gate wearing a disguise.

- **`web/tests/user-data.test.mjs`**: 14 assertions over HTTP with two real
  accounts, because the questions worth answering — does a session reach the
  right rows, can one account see another's — live in the seam between the
  route handler, Better Auth and Postgres, and calling the functions directly
  would skip exactly the part that can be wrong.

### Fixed
- **Two things the design document had wrong about the code**, both caught by
  reading the code rather than the document. SquadLab has **three** modes:
  `sandbox` has been there all along, and a check constraint written from the
  design would have rejected every sandbox run at the database. And **a name
  does not identify a card** — the pool holds the same footballer as an
  "actual", a "prime" and sometimes an "icono", so storing "the chosen names"
  would have resumed a draft showing a card the person never held. The whole
  card is stored instead.
- **Resuming an unusable saved run white-screened SquadLab.** A stored card is
  `SquadPlayer` as it was the day it was saved, and that type belongs to the
  API; a row missing a field the pitch reads threw
  `Cannot read properties of undefined (reading 'slice')` and took the page
  down with nothing but a reload to escape. Found by resuming a deliberately
  partial run. The cards are now checked before they are adopted, and an
  unusable run is refused with a sentence instead.

### Unchanged, on purpose
- **No per-user response goes through `web/lib/api.ts`.** That client caches
  every call under a shared `tags: ["data"]`, which is right for public
  football numbers and would be a disclosure bug here — one person's favourites
  cached and served to the next. User data has its own module, the handlers are
  `force-dynamic`, every response carries `cache-control: no-store, private`,
  and the test asserts those headers, so the rule has a tripwire and not only a
  paragraph.
- **Ownership is a `WHERE` clause, never a check after the fact.** Another
  account's run is a **404, not a 403**, because 403 confirms it exists.
- **Every page is still prerendered.** The build emits
  `en/squadlab.html` and `es/squadlab.html` as before, SquadLab being the page
  this release touched most; `/account` remains the only dynamic route.

## v0.65.0 — User accounts: sign-in, and a database to key them on (2026-10-23)

Task **B1** of [`docs/PLATFORM_ROADMAP.md`](docs/PLATFORM_ROADMAP.md). The
foundation only: somebody can sign in and the app knows who they are. What the
account is *for* — favourites, settings and SquadLab progress moving off
`localStorage` — is B2 and is not in this release.

Stacks on v0.64.0, A1's cold-start work, which landed while this was being
written.

**Nothing a served probability touches is in this diff.** No file under `src/`,
`api/` or `scripts/` changed; the engine, the published figures and the track
record are byte-identical, and the Python suite is green on a clean checkout.

### Added
- **Sign in with Google or with an email address**, through
  [Better Auth](https://www.better-auth.com) 1.7.12 inside the Next.js app,
  over our own Postgres. Two prerendered pages (`/sign-in`, `/sign-up`), an
  account page with sign out and **delete account**, and the header menu's
  sign-in items made real — they had been sitting greyed out with a "coming
  soon" badge since the menu was built. Every string in
  `web/messages/{en,es}.json`, like every other string in the product.

  Why Better Auth and not Auth.js v5, since the brief left the choice open:
  `next-auth` still publishes v5 only under the `beta` tag (`5.0.0-beta.32`,
  with `latest` on 4.24.15), its Credentials provider cannot use database
  sessions — which would have meant two session models in one app, JWT for
  email and database for Google — and it leaves password hashing to the
  application. Better Auth ships `1.7.12` as `latest`, has the Drizzle adapter
  and email+password in core, and **generates the schema its adapter expects**,
  so the four tables are a reviewable diff rather than a hand-copy of a
  documentation page. Recorded, with the cost of the choice, in
  [`docs/USER_ACCOUNTS_DESIGN.md`](docs/USER_ACCOUNTS_DESIGN.md) §8.

- **Postgres and a migration tool.** `docker-compose.yml` at the repo root with
  one `postgres:17-alpine` service, a named volume that survives
  `docker compose down`, a healthcheck a future `depends_on` can wait on, and
  credentials from the environment — the first piece of the stack **A2** will
  finish, written to grow rather than as a stopgap. Drizzle for the schema,
  with `web/lib/db/migrations/0000_accounts.sql` committed and three documented
  commands (`db:schema`, `db:generate`, `db:migrate`) behind it.

  The four tables are `user`, `session`, `account` and `verification`.
  `user.id` is a `text` identifier and **every foreign key cascades**, which is
  the part that matters beyond authentication: B2's favourites, settings and
  SquadLab runs, and the achievements and XP after them, all key on
  `user_id -> user.id ON DELETE CASCADE`, so the schema is born with somewhere
  to hang them and "delete my account" keeps meaning it.
  `web/tests/account-cascade.test.mjs` asserts both the behaviour and the
  constraint — `delete_rule = CASCADE` on *every* foreign key — so a later
  table that forgets it fails a test instead of orphaning rows.

- **`web/.env.example`**, committed with every key and no values:
  `DATABASE_URL`, `BETTER_AUTH_SECRET`, `BETTER_AUTH_URL`, the Google client
  pair and `AUTH_REQUIRE_EMAIL_VERIFICATION`. `web/.gitignore` opts this one
  file out of its `.env*` rule.

### Changed
- `web/README.md` gains an **Accounts** section (what each variable is for, the
  three migration commands, how to run the cascade test) and the root
  `README.md` the three lines that start the database. The design document
  gains §8, what was actually built, and §9, the Google Cloud steps and the
  exact redirect URI — `http://localhost:3000/api/auth/callback/google`, where
  exactly means exactly, since a mismatch is `redirect_uri_mismatch` and
  nothing else.

### Unchanged, on purpose
- **`api/` has no notion of a user and did not grow one.** Accounts live in
  Next.js route handlers against Postgres; the API container will need no
  database in A2. The reasoning is §2 of the design.
- **`web/proxy.ts` is untouched.** This was the trap the roadmap warned about —
  Next.js 16 renamed `middleware.ts` to `proxy.ts`, and every auth guide still
  says `middleware.ts`, so following one gives you a guard Next never runs.
  There is no guard here to get wrong: Next's own documentation says Proxy
  "should not be used as a full session management or authorization solution",
  and **no route on this site is sign-in-only**. The account unlocks saving,
  not seeing.
- **Every football page is still prerendered.** The header reads the session in
  the browser (`useSession`), not on the server: it sits in the locale layout
  above every page, and a server-side read there would make the whole site
  render per request to put one name in a dropdown. `/account` is the only
  route in the app marked `dynamic = "force-dynamic"`. A signed-out visitor
  gets exactly the HTML they got before.
- **No mail transport, and nothing analytics-shaped.** Verification links are
  written to the server log (`web/lib/mail.ts`), which is a real flow for one
  operator and costs nothing against the ~15 €/month the project has budgeted;
  `AUTH_REQUIRE_EMAIL_VERIFICATION` therefore defaults to off, because turning
  it on without a sender would lock every new account out behind a link only
  the terminal can see. The session cookie is strictly necessary, so there is
  still no consent banner to add. Password reset, and deleting a Google account
  whose session is over a day old, both wait on the same transport — §8 lists
  them as open.

## v0.64.0 — The cold start stops being a page load (2026-10-21)

Task **A1** of `docs/PLATFORM_ROADMAP.md`. A latency release: not one served
probability changes, and that is checked rather than asserted — 31 payloads
captured from the endpoint functions before and after (15 match pages across
the five leagues, the rounds, the day, the calendar, the three-week list, the
standings, the scorer races, the catalogue, the track record) are byte-for-byte
identical, and the market-level multipliers printed at startup agree to four
decimals. Every number below was measured with the new
`scripts/measure_cold_start.py`; the before/after tables are in
`docs/COLD_START_DIAGNOSIS.md`.

### Changed
- **The models load before uvicorn binds its port.** There was no startup hook
  anywhere in `api/`, so the first request after a start or a daily refresh paid
  the whole load: 25-55 s per endpoint on a fresh process with the joblib fit
  cache warm, and **115 s** with it cold — against a web client that aborts at
  20 s, which is how a slow start became a 404 (`warm_api_caches.py` records the
  last time that happened). A `lifespan` moves it: on a cache miss the fit is now
  123 s of *boot*, announced as `models ready in 119.6s`, and the first request
  is 0.06 s. Still keyed on `data_version()`, so warming is not
  process-lifetime state and the daily refresh reaches a running API as before.
- **The league calendar is served from disk.** `cat.season_calendar` fetched
  from ESPN on every miss and kept nothing — two HTTP calls per league-season,
  10.4 s for the five leagues, paid again after every restart, with a provider
  ceiling of 45 s x 10 calls and no retry budget. One CSV per league-season
  under `data/processed/fixture_calendars` (~380 rows, 16 KB), written through a
  temporary file and swapped in. ESPN becomes the refresh source and the disk
  the serving source, which is how the UEFA calendar has worked since September.
  Stale-while-revalidate: a fresh snapshot is served outright, an old one is
  served *and* refreshed behind the answer, and only a league with no snapshot
  at all blocks — at most once per window however often the provider fails. An
  empty provider answer never replaces a snapshot, which matters more than the
  speed: `fetch_season_fixtures` returns an empty frame for every failure, and
  that is how a matchday renders blank rather than slow. The daily pass is the
  writer (`warm_api_caches.py`, step 7m) and now reports a league it could not
  refresh. The user asked for exactly this shape, and the measurement agreed.
- **Single-flight everywhere a cache could stampede.** `lru_cache` does not
  de-duplicate calls in flight and FastAPI runs sync endpoints in a threadpool,
  so the two requests the matchday screen fires together each loaded the engine
  and each fetched all five calendars: 14 s of work measured as 83 s of
  contention. One caller loads the models and anything arriving meanwhile gets
  **503 with `Retry-After: 5`** instead of a held connection; one caller builds
  each payload-cache entry; one caller refreshes each calendar.
- **`/fixtures/day` and `/fixtures/calendar` now hit their own cache.** They
  never did. `_cached`'s key includes `european.fixtures_fingerprint()` — the
  mtimes of the UEFA `raw_*.csv` files — and building the payload calls
  `european.fetch_season_fixtures`, which refetches and **rewrites those same
  files**. Computing the value moved the key that was supposed to find it, so
  three identical requests left three cache entries and paid ~4 s for each. The
  European state is now cached for half an hour like the domestic calendar
  (it was not cached at all: 1.2 s per competition per call). Warm, repeated:
  6.67 s -> 0.051 s and 3.58 s -> 0.049 s.
- **The market level is memoised on disk.** `market_level_detail` is **30.8 s**
  — re-pricing every logged lambda of the season against the book's over-2.5
  line, fourteen Newton steps per match — and it cannot live in the engine's
  joblib, because a level frozen into a fit would be served long after the
  matches it was measured on. So it is memoised beside the fit, keyed on
  everything it reads: its own source fingerprint, `k`, the foundation's size
  and last date, both lambda logs and every football-data file. `club_engine()`
  goes from 35 s to 1.6 s. The daily refresh warms it on the way past.
  This item was invisible in the first diagnosis, which measured `joblib.load`
  (0.8 s) and reported it as the whole Python path (3.76 s) rather than timing
  `club_engine()` (35 s).
- **The site runs from a production build.** `npm --prefix web run prod`
  (`next build && next start`) plus a `mundialytics-web-prod` launch
  configuration; `dev` stays for editing the front end. Measured per route,
  first visit then second: `next dev` 1.0-3.9 s then 0.13-0.27 s, `next start`
  0.01-0.19 s then 0.004-0.048 s, for a 35 s build paid once per change. `prod`
  refuses to build while the API is down, because every data page is SSG and a
  build without an API bakes the "model is warming up" box into the static HTML
  — measured, not theorised: /en/leagues built to 52 KB of warming notice
  against 68 KB of real standings.
- **The matchday screen retries by itself.** It fetches from the browser, so a
  cold or restarting API left the panel on "could not load" until the tab
  regained focus. Now every five seconds for two minutes.
- **`/health` is a probe again.** Routing it through the readiness guard made
  it answer 503 for as long as a load took and raise after a failed start,
  which is the opposite of what the lifespan promises and useless as the
  container HEALTHCHECK **A2** plans to point at it. It now answers from
  process state and never triggers a load: 200 whenever the process is up,
  `ready` for whether the models are in, `matches`/`dataThrough` only once they
  are. `web/scripts/require-api.mjs` therefore checks `ready` rather than
  merely that something answered — a loading API now returns 200, and a build
  against one is exactly what that guard exists to prevent.
- **One definition of the season the serving path asks for.** The daily pass
  wrote calendar snapshots for `current_season` (the foundation's newest) while
  `_predict` asked for the season the date implies. The two agree for eleven
  months and diverge in July and August — when the serving path would have
  found no snapshot, fallen back to a blocking provider fetch once per window,
  and the daily log would have reported every calendar fine. `cat.serving_season()`
  is now the single definition, `cat.seasons_to_snapshot()` plans both seasons
  when they differ, and the pass distinguishes "could not refresh, still serving
  yesterday's" from "nothing on disk".

### Added
- `scripts/measure_cold_start.py` — five modes (`imports`, `cold`, `warm`,
  `fanout`, `web`) writing comparable JSON, so a before/after table is evidence
  rather than two sets of hand-timings. `cold` separates *boot* from *first
  request*, which is the whole point once a lifespan exists.
- `output: "standalone"` in `web/next.config.ts`: 37 MB against ~500 MB of
  `node_modules`, for the A2 container image. Not free after all — the build
  goes from 25 s to 35 s for the file tracing — and serving is unaffected.
- `tests/test_calendar_snapshot.py`, `tests/test_cold_start_warmup.py` (25
  tests; the clean-checkout suite goes 605 to 629, and 737 pass with the
  local dataset built). What they pin is the part that could serve wrong
  football rather than slow football: `completed` has to come back off the CSV
  as a **boolean**, because read as the string `"False"` it passes the
  `astype(bool)` that `trusted_calendar` and the Golden Boot race both ask, and
  a settled season would read as 380 fixtures still to play; an empty answer
  from the provider must never replace a good snapshot; and the level memo must
  recompute on a new logged
  lambda, new foundation rows, a different `k` or a new odds file.

### Rejected
- **Batching the matchday predictions.** A ten-fixture round is 0.91 s, and
  94 of the 95 ms per fixture are inside `predict_match_or_proxy` — model code,
  which a latency task may not touch. There is no per-call overhead to batch.
- **A second "warming up" page state.** The pages already carry that copy, and
  in production they are prerendered and do not call the API at request time at
  all. What was missing was recovery, not a state.

## v0.63.0 — The sharpening stops draining the draw (2026-10-18)

### Changed
- **`sharpen_gamma_1x2` now applies to the home-vs-away contrast only.**
  `p_i^gamma` renormalized is exactly `(u, v) -> (gamma*u, gamma*v)` on the two
  log-odds against the draw, so the one exponent that corrects the model's
  under-confidence on the favourite was also draining the draw — which did not
  need it: the raw trio prices draws at 0.2560 against 0.2540 happening. The
  published trio priced them at **0.2318**, a gap of +0.0222 with se 0.0041,
  **z = +5.4 and short in 6 of 6 walk-forward seasons**; the 27-season rate is
  higher still at 0.2587. Since `coherent_markets` (v0.57) reweights every
  outcome region of the scoreline matrix onto the published trio, that deficit
  was being subtracted from every exact score, BTTS and HT/FT number on the
  page as well.

  Applying the same exponent to the contrast alone (`sharpen_contrast_only`,
  new, **defaults to False** so every number scored before today stays
  reproducible) adds no constant and fits nothing, so all six walk-forward
  seasons are out of sample: 1X2 log loss, exact score and HT/FT **−0.00128
  each** and 1X2 RPS **−0.00015**, every one of them in **6 of 6** seasons.
  Draw O/E 1.096 → 1.029; over/under and BTTS flat (−0.00006). For scale that
  is about 40% of what the coherence deployment itself was worth. The engine's
  draw pricing now sits within 0.2 points of Bet365's on the same matches
  (0.2468 against 0.2489, with 0.2529 happening), where it was 1.7 points below
  it. `scripts/draw_deficit/README.md`, `tests/test_sharpen_contrast_only.py`.

  **Scored against γ = 1.3, which this same archaeology showed to be stale.**
  Master has since re-scanned γ to **1.20** at the ρ actually served (`52d94c7`),
  and roughly **46% of the −0.00128 is that re-scan**, not the second axis.
  Re-based on power(1.20), this map is **−0.00066 on 1X2 log loss, exact score
  and HT/FT (4 of 6) and −0.00011 on RPS (5 of 6)**, rising to −0.00071 at its
  own optimum. **The two commits are NOT additive**: 1.20 is the optimum of the
  *power* form, while this form's own LOSO optimum is **1.268** (1.246–1.287
  across folds), so pairing it with 1.20 gives −0.00048 — the weakest of the
  three configurations — and γ = 1.3 is already within 5e-05 of what it wants.
  Change the form, re-scan the parameter: the γ/ρ lesson again. Swept 1.18–1.37
  the mean gain holds everywhere (−0.00023 to −0.00071) but the fold count moves
  5/6 → 6/6 → 5/6 → 4/6 → 3/6, so 3e-05 of log loss flips two folds; against
  power(1.30), the baseline this displaced, it is 5/6 or 6/6 across the whole
  range. Raised and independently reproduced by a parallel session, which then
  reversed its own verdict; re-derived here with `score_trio_forms.py rebase`.

  Why it was stale rather than wrong: `prediction_engine.py` records that
  gamma = 1.3 came from a **joint gamma/rho scan that picked it together with
  rho = −0.17**. rho was later smoothed to −0.06 and gamma was never
  re-scanned. The re-scan confirms the original was self-consistent — at
  rho = −0.17 the best gamma is 1.26, at −0.06 it is 1.20 — so moving rho
  should have moved gamma. **Anything fitted jointly needs re-scanning when its
  partner changes.** rho is itself a partial substitute for the draw axis and
  wants to be weaker now (−0.03), but that is 0.00024 in sample and a second
  change in the same place, so it is left alone.

- **Published figures re-run.** 1X2 RPS 0.1999 → **0.1998**, log loss
  0.9857 → **0.9846**, coverage of the base-rates-to-closing-line span 85% →
  **86%**, O/U 2.5 log loss 0.6794 → 0.6793; every season improves or ties.
  The reliability diagram is regenerated and the draw curve now sits on the
  diagonal with the other two. Scored on the same walk-forward λ as before —
  the sharpening is post-hoc on the trio and does not touch λ — so this
  isolates the change. The λ themselves still predate `market_level_shift`;
  the weekly `--full` refresh regenerates them. The lineup-pass replay figure
  (0.1976) is from its own harness and was not re-run.

- **The replicas call the engine's map instead of copying it.**
  `sharpen_trio` is now importable and takes `(N, 3)`, and the five vectorized
  backtests that each had their own `P ** GAM`
  (`scripts/goals_level/score_level.py`, `scripts/espn_xg/score_xg_source.py`,
  `scripts/squad_value/{lofo,lofo2,retune}.py`) plus the gamma-fitting tool
  (`scripts/fit_calibration.py`) call it. A reimplementation drifting from what
  we serve is the bug the September audit kept finding;
  `score_level.verify()`'s assert against `deployed_markets_from_lambdas` would
  have caught this one and now cannot go stale.

### Note
- The engine fit cache is keyed on a hash of `prediction_engine.py`, so the
  next API start or daily refresh refits. The fits themselves are unchanged —
  the sharpening is post-hoc — but the cache cannot know that.
- `report_market_drift.py` **cannot see this class of problem**:
  `calibration_drift()` opens with `ev[~ev.mercado_id.isin(PICK_ONE)]` and
  `PICK_ONE = {"1X2", "ht_1x2", "ht_ft"}`, because a pick-one market logs one
  selection rather than three probabilities. The 1X2's own per-outcome
  calibration is unmonitored. The log has carried `p_home`/`p_draw`/`p_away`
  since PR #25, so the fix is cheap; it is not in this release.

## v0.62.0 — The record names the model we price with (2026-10-06)

### Fixed
- **The pre-kickoff log recorded a model we do not price with.**
  `log_upcoming_round.py` wrote `exp_*` from the engine's own `EventLambdaModel`
  while the board's event markets were priced by `TeamPropsModel` — so the
  record, the drift report built on it, and the played page's "what we said"
  all described the weaker model (team props wins 5/5 seasons in all five
  markets, `scripts/validate_expected_stats_source.py`). The log now carries
  `tp_*` alongside, and `report_market_drift.py` and
  `logged_prediction.expected_from_row` both prefer it per market. `exp_*` is
  left exactly as it was: it is all the rows logged before 2026-10-06 carry, and
  rewriting its meaning would break every drift series built on it. Verified by
  re-running the report on the current log: byte-identical output while no row
  has a `tp_*` yet. `tests/test_logged_served_model.py`.
- **The lineup pass records them too.** The row that supersedes the match-day
  one an hour before kick-off, priced on the confirmed XI, carried only the goal
  lambdas — so the played page fell back to a recomputation for exactly the
  match whose pre-kickoff expectation was the best one we had. The fixture is
  now priced once in the caller and feeds both the market rows and the row's
  `tp_*` columns, which also removes a second `predict_fixture` call per match.
- **The referee on the web's team-props card: dropped, not forgotten.** A dry
  run of the match-day logger reports ESPN naming the referee in **0 of 48**
  upcoming fixtures 3–8 days out, so the card would price nothing. The lineup
  pass an hour before kick-off stays the only place the referee can be known,
  and it already uses it. This also settles the open question from
  2026-09-30 about whether ESPN names referees before kick-off: not this far out.
- **Season tallies could be poisoned by a file's own history.**
  `build_current_squads.match_tallies` summed every row of the ESPN match-roster
  files, but `fetch_espn_match_events.py` appends over an arbitrary
  `--from/--to` window, so older seasons can sit in them. A historical UEFA
  backfill run for an experiment on 2026-10-06 left two extra seasons behind,
  the daily job rebuilt the squads over them, and `uefa_apps` went from 1 to as
  many as **35** for European players — the figure SquadLab divides its
  per-appearance rates by. Nothing failed; the numbers were simply wrong. The
  tallies now keep only the newest season label in the file, so extra history is
  harmless instead of silently poisonous.
  `tests/test_current_squads.py::test_season_tallies_ignore_rows_from_older_seasons`.

## v0.61.1 — The match page prices its expected stats with the model we serve (2026-10-06)

### Fixed
- **The match page priced its expected shots/corners/cards with a model it does
  not serve.** `api/main.py:_expected_stats` read the engine's own
  `EventLambdaModel` (rolling event form + Elo) while the team-props card
  directly below it read `TeamPropsModel` — the validated recipe, with EWMA
  windows, the ASYM supremacy features built on the engine's lambdas, the
  MLE-strengths prior, league-season level, the running residual and the
  referee. The page therefore showed one quantity twice with two different
  numbers (up to 1.7 shots and 0.9 fouls apart on a side), and the one on
  display was the weaker model — also the only number on the page that never
  saw the squad-value and lineup-absence tilts. The point estimate now comes
  from the team-props lambda, with the engine's kept as the per-market
  fallback, and each row carries a `source` field saying which was used.
  Validated out of sample (`scripts/validate_expected_stats_source.py`): both
  models fitted per season on everything before it, 2021/22-2025/26, 15,708
  side-observations per market. Team props wins **5/5 seasons in all five
  markets**, on MAE and on RMSE — shots −4.6%, SoT −4.5%, corners −4.2%, fouls
  −2.3%, yellows −1.0% — and is better centred (mean bias on corners +0.154 →
  −0.014, SoT +0.187 → +0.041; fouls is the one it reads slightly low, −0.288).
  A first in-sample look had said ~10%: that number flattered the more flexible
  model and is not the one to quote.
- **Expected counts logged before kick-off are never swapped for a recomputed
  one.** `fx` is computed today, so on a played match it has already seen the
  result; serving it in place of the logged number would turn the record into
  hindsight, which is exactly what the track record was fixed for in 2026-09.
  `logged_prediction.as_prediction` now marks which stats came from the log
  (`expected_from_log`) and those are served as logged (`source: "logged"`) —
  the same rule the 1X2 and O/U already follow. `tests/test_expected_stats_source.py`.

## v0.61.0 — SquadLab: a live match played minute by minute, a bench, and the all-time Champions League (2026-09-30)

### Added
- **The live match engine** (`squadlab/match_engine.py`). A SquadLab match used
  to be a Poisson scoreline dressed up afterwards: goals at random minutes, no
  substitutions, penalties with nobody taking them, and a coin toss for a
  shoot-out. Now the team model still sets the expected goals, and the match
  is played one minute at a time. Every rule it uses was measured on ~3,100
  big-five matches of ESPN commentary (2024/25–2026/27,
  `scripts/measure_squadlab_match_dynamics.py`):
  - **Goal clock:** 0.71× the average rate in the first five minutes, 1.49×
    in second-half stoppage.
  - **Game state:** a side one goal up scores 0.93× its rate, one goal down
    1.02×.
  - **Red cards:** the side down to ten scores 0.49× its rate, and the other
    side 1.48×.
  - **Penalties:** 0.137 awarded per side per match, 77% scored. The taker
    is the side's designated one.
  - **Other events:** own goals are 2.9% of goals and fall mostly to
    defenders; assists come on 77% of open-play goals; bookings follow the
    booking clock; a booked player gets a second yellow at the measured rate
    per minute.
  - **Substitutions:** whole real patterns (how many, when, and whether an
    injury forced one), picked by the score at the hour. Who comes off
    depends on position (forwards 51%, keepers 1%).
  - **Keeping the team model's total:** the state and red-card factors move
    goals around within a match. A normalising constant (1.022) keeps the
    average total on the team model's number, and a 3,000-match test holds
    it there.
  - Shots, shots on target and xG are consistent with what happened. xG
    follows our own text-xG fit (0.233 per goal, 0.093 per other shot).
- **Who gets each event comes from the player's own record**
  (`scripts/build_squadlab_card_rates.py` → `squadlab_card_rates.csv`). Each
  card carries per-90 goals, assists, shots, bookings and a penalty-taker
  share. Market value plays no part.
  - **Current cards** use the player-props model's validated recipe.
  - **Primes** use the Understat (or StatsBomb) rows of their own season.
  - **Icons** use their career.
  - **Cards with no rows** read their rates off their own axes.
- **Penalty conversion is the same for every taker:** conversion does not
  persist from season to season (r = −0.065, 66 takers with at least 6 kicks
  in each half). The taker decides whose name goes on the goal, not how often
  it goes in.
- **A seven-man bench** (a keeper and two of each line). It covers bans and
  injuries, and its players come on as substitutes.
  - A substitution changes the side's strength only by the part of the drop
    beyond real clubs' typical starter-to-bench gap (2.5–3.2 overall). That
    ordinary drop is already in the goal clock, which was measured on real
    matches.
- **Discipline and injuries carried through the competition:**
  - UEFA's rules: a one-match ban on the 3rd, 5th and 7th booking, cautions
    wiped after the quarter-finals, and a one-match ban for a sending-off. Two
    yellows in one match count as the red, not towards the tally.
  - An injury keeps a player out for the number of days drawn from a
    Kaplan-Meier curve fitted on 2026/27. Half are back within 8 days and a
    quarter are still out after 28. Follow-up is ~30 days, so the long tail
    is a lower bound that grows as the season does.
  - The calendar is the real one (fixture dates, UEFA's usual knockout
    rhythm). The eleven's Elo is recomputed from whoever actually starts.
- **Extra time and shoot-outs played out** in your ties: aggregate over two
  legs, thirty minutes at the average rate, then kick by kick.
- **The squad's shape counts, with provisional coefficients**
  (`scripts/experiment_squadlab_attack_defense_split.py`). The eleven was one
  number (the mean overall); now attack, defence and keeper beyond that level
  tilt the goals scored and conceded (+0.017 / −0.025 / −0.018 per SD).
  - The coefficients were fitted on 2024/25–2025/26 and judged on 2026/27,
    which no card has seen: −0.0046 NLL per match on 209 matches, 90% CI
    −0.011 to +0.001.
  - The signs held in 5 or 6 of 6 season fits, but the result is small and
    not yet conclusive. Re-check once the season is longer.
  - It replaces the "balance dock", a bounded guess that was never measured.
- **Web.** The draft now deals the bench too. Before kick-off, a team-sheet
  screen lets you swap starters and reserves. A swap across lines reshapes
  the formation if the new one exists (4-3-3, 4-4-2, 3-4-3, 3-5-2, 5-3-2,
  5-2-3, 4-5-1). Other changes:
  - The live match shows every event: substitutions, injuries, missed and
    saved penalties, second yellows and reds, extra time and the shoot-out
    kicks, plus who was unavailable and why.
  - The end of the run shows each player's appearances, minutes, goals,
    assists, cards, injuries and average rating.
  - The opponents now field their real XI with names on both sides.
- **La Champions histórica**, back in the web (`squadlab/historic.py`,
  `GET /squadlab/historic`). Every side enters with its club's **real ClubElo
  on 1 June of the year that season ended**, the same scale and calibration as
  the European layer.
  - The first version rated sides through the player bridge from whatever
    StatsBomb had released, which put Leicester 2016 above Bayern 2013.
  - There are three fields: the 36 strongest European champions since 1956
    (`data/curated/european_champions.csv`), one side per club, and any era.
    Each comes with 600 simulations of the same field, to show who was the
    favourite.
  - Nottingham Forest (1979, 1980) and Steaua (1986) are missing. The local
    ClubElo files do not carry them, and a stand-in would be an invented
    strength.
- Weekly refresh steps **7n** (match dynamics) and **7n2** (card rates), both
  optional.

## v0.60.0 — Real minutes, and the referee on player yellows and in the lineup pass (2026-09-30)

### Added
- **Minutes played read from the commentary**
  (`enrichment/espn_minutes.py`, `PlayerPropsModel.fit(current_minutes=...)`).
  - ESPN says who started and who came on, never for how long. The
    substitutions and red cards in the commentary say when.
  - Understat's clock is kept: first-half stoppage runs into the second half,
    one minute short of all of it. The offset was picked on Aug–Dec 2025 and
    held out on Jan–Jun 2026.
  - Against Understat's minutes on 2025/26 (53k player-matches): MAE 1.6'
    against 9.9' for the role estimate it replaces, with 90% within a minute.
    It covers 100% of 2026/27 appearances.
  - Replayed on 2021/22–2025/26, every prop improves 5/5 on the estimate
    (shots 1.5 −0.0007, anytime −0.0002). Week by week on 2026/27, shots 1.5
    −0.0005.
- **The referee on each player's yellow card** (`REF_YC_B`).
  - mu × exp(0.16 × ref_dev), where ref_dev is the ESPN referee's card
    deviation used by the team models since v0.56.0 (four leagues).
  - b was picked on 2022/23–2023/24 and held out on 2024/25–2025/26:
    −0.0006 there, and 4/4 folds overall.
  - The morning log applies it when ESPN already names the referee.
- **The lineup pass reads the referee** from the summary it fetches for the
  XIs.
  - It re-prices the team event markets with him and with the XI's lambdas,
    logging them to `lineup_pass_team_log.csv`.
  - It applies him to the player yellows. `evaluate_lineup_pass.py` grades
    the team rows against the morning price.
  - This is where the referee feature is sure to have him, whether or not
    ESPN names him by the morning.

### Measured, not shipped
- **Shots relative to the league level:** every count divided by its
  league-season level before the rollings, with lambda = share × level.
  - It fixes 2026/27 (totals −0.025, bias −2.2 → −1.6 shots per match) but is
    worse in all five normal seasons (+0.004, 0/5). SOT and corners behave
    the same.
  - This is the second league-level form to fail history for shots after
    v0.56.0's running correction. The shots bias stays a user decision, now
    watched by the drift report.
  - `scripts/experiment_relative_level.py`.

## v0.59.0 — Market drift report (2026-09-29)

### Added
- **`scripts/report_market_drift.py`, daily step 7b4 (optional,
  informational).** Why: the 2026/27 shots bias sat in the pre-kickoff log
  for three weeks before a one-off scorecard caught it. Hit rates hide a bias
  that pushes every line the same way; this report looks for exactly that.
  - Per-match counts: goals, shots, shots on target, corners, fouls and
    yellows, logged expectation vs result, per league, as a z-score.
  - Calibration: every over/under line and player market, predicted vs
    happened, as a z-score.
  - Windows are the season and the last 28 days. An alert fires at |z| ≥ 3
    on 60+ observations. Output goes to
    `data/processed/logs/market_drift.json`.
  - Replayed as of 2026-09-07, the first date with settled pre-kickoff
    rows, it already flagged player shots (8% said, 14% happened, z = +5.0).
    Today it flags every shots total line and both player-shot lines.
  - The per-match counts start with the next round: the log has carried the
    expected counts only since 2026-09-14.

## v0.58.0 — This season's penalties for the player model (2026-09-29)

### Fixed
- **Penalty takers and team penalty rates use 2026/27 again.**
  - Why: since v0.57.0 the ESPN rows feed the player state, but ESPN's player
    file marks penalty goals and never the misses. Every current row carried
    zero attempts, and the team penalty rate, a mean over the last 38 matches,
    sank a little each week. By mid-season a taker's penalty share of mu
    would have been roughly halved.
  - Attempts now come from the match commentary
    (`text_xg.penalties_from_commentary`, with the shooter from `shooter`).
  - On 2025/26 the commentary gives 552 penalties, exactly Understat's 552,
    with the same takers and counts. The model's xG for a current row now
    counts a penalty at 0.76 rather than at the player's average shot.
- **Text xG counts saved and missed penalties written with a full stop.**
  - "Penalty saved." was dropped by the parser, which only knew "Penalty
    saved!". That was 12 of the 58 penalty attempts of 2026/27.
  - Conversion now reads 79% / 77% / 76% for 2024/25–2026/27, as Understat's
    78%.

## v0.57.0 — Player markets on this season's data (2026-09-29)

Understat, the player model's only source, stopped on 2026-05-24. Every 2026/27
player price therefore came from each player's state at the end of last season:
his form, his minutes, and the "likely XI" we publish. Live, 38% of the
shortlisted players were not even in the matchday squad.

### Added
- **ESPN rows feed the player state** (`PlayerPropsModel.fit(current=...)`).
  - Source: ESPN's 2026/27 player-match file (goals, shots, assists, cards,
    starter/sub), in Understat's shape.
  - Minutes are estimated from the role, xG = shots × the player's xG per
    shot, and xA carries on. Players new to the big five get their own record.
  - Replayed on 2021/22–2025/26, this recovers ~95% of what full data would
    give, with every prop better in 5/5 folds (shots 1.5 −0.019, anytime
    −0.0049, yellow −0.0024).
  - Replayed week by week on 2026/27 (4,945 player-matches): anytime −0.0041,
    shots 1.5 −0.0123.
  - `scripts/experiment_player_fresh_form.py`.
- **`likely_xi`: the shortlist ranks by starts in the team's last five
  matches**, with expected minutes breaking ties.
  - Used by the web, the morning log and `top_scorers_round.py`.
  - Share of shortlisted players who played: 58% → 83% on history, and
    64.6% → 79.8% on 2026/27.

### Fixed
- **Player markets settle under ESPN's spelling of a name**
  ("Kylian Mbappe-Lottin" is ESPN's "Kylian Mbappé").
  - Matching is limited to one team-match.
  - 2026/27 settled player rows went from 1,431 to 1,520 per market.

### Measured, not shipped
- **Sharing the team's expectation among the confirmed XI** (the starting
  striker is out, so the others pick up his share).
  - Goals and assists were only −0.0002 once the XI was all that was
    summed. Understat lists only the subs who came on, so a first pass
    that summed the bench leaked who would enter and showed double.
  - Shots were worse, 0/5.
  - `scripts/experiment_player_team_share.py`.

## v0.56.0 — Event markets: season level, referees, lineup-priced players (2026-09-29)

The live 2026/27 log showed the event markets drifting: shots under-predicted
(63% over said, 77% happened) and cards over-predicted. The season itself moved:
28.2 shots per match against ~25 in every season before, in all five leagues and
in ESPN's counts as well as football-data's, and yellows 3.60 against 3.89. Five
ideas were tested walk-forward. Three shipped, one partly, and one failed.

### Added
- **League-season terms for the team event models** (`props/team_props.py`).
  - Fouls get a `lg_lvl` feature: this league-season's mean so far, shrunk to the
    previous season with 70 matches. −0.0013 log-loss, 5/5 folds.
  - Yellows get a running residual correction: actual/predicted over the season
    so far, shrunk to 1 with 120 matches. −0.0005 on totals and sides, 4/5.
- **Referees for LaLiga, Bundesliga, Serie A and Ligue 1.**
  - Source: `scripts/fetch_espn_referees.py` reads `gameInfo.officials` from
    ESPN's match summary. It holds 9,153 matches since 2021/22, and there is no
    ESPN referee data before that. It runs as daily step 7h (optional,
    incremental).
  - Feature: the referee's shrunk mean deviation from his league's level. It
    improved all 11 card and foul lines in 3/3 folds, stacked on the terms
    above: yellows −0.0018 to −0.0029, fouls −0.0015 to −0.0057.
  - The EPL keeps its football-data referee model; the ESPN feature was mixed
    there.
  - The morning logger passes the referee when ESPN lists it, for fixtures
    within 4 days. An unknown referee is priced as league-typical, as before.
- **Player props priced on the confirmed lineup**
  (`PlayerPropsModel.predict_lineup`).
  - Once the XIs are out, each player is priced on the minutes of his role
    that night, starter or bench, with exponent and scale picked on pre-2021
    seasons.
  - All six props beat the morning price in 5/5 folds: anytime scorer
    −0.0047, shots over 1.5 −0.025, assist −0.0031, yellow −0.0040. Top-1
    scorer picks rose from 37.6% to 39.7%.
  - The lineup pass logs them to `lineup_pass_players_log.csv`, and
    `evaluate_lineup_pass.py` grades them against the morning price.
  - The morning price is unchanged: the new code path only runs when a
    lineup is passed.

### Measured, not shipped
- **Shots/SOT season correction.** It fixes the 2026/27 bias (−0.0096) but
  costs slightly in normal seasons (2/5 folds). Gating it on large deviations
  only switches it off.
- **The same level factor for player shots and cards:** worse on shots (2/5),
  flat on cards. The player's recent-form blend already carries the level.
- **Corners:** no variant moved them.

All scripts are `scripts/experiment_league_level.py`,
`experiment_player_league_level.py`, `experiment_player_lineup_minutes.py` and
`experiment_referee_all_leagues.py`.

## v0.55.0 — Live squad values and the lineup pass (2026-09-29)

Three follow-ups to the squad-value release, each measured before it was built:
fresher values, the team news the market has and we did not, and match context.
Two survived.

### Added
- **Live squad values from transfermarkt.com.** Every Big Five squad is read once
  a week: about 100 pages, 3 s apart, identified as this project, with pages
  `robots.txt` allows. If the site fails, the refresh falls back to ESPN rosters
  × the June dump. The first read mapped 96/96 teams with 98.8% of players
  valued (the fallback reaches 82%).
  - The history now uses each snapshot's own valuations. Fresh values measured
    −0.00109 RPS against −0.00079 June-frozen (5/6 both).
  - β/κ refitted on the fresh history: 0.1337 / −0.2617.
  - `providers/transfermarkt.py`; `build_squad_values.py` refreshes weekly
    (`--force-live`, `--offline`).
- **Pre-kickoff lineup pass** (`scripts/log_lineup_pass.py --watch`, started detached by the daily refresh: it sleeps until 70 min before each kick-off, polls every 5 min until both XIs are out, and exits after the last match -- no all-day polling, no extra scheduled task. It first reads the morning log locally: on a day with no Big Five fixture it exits without a single network request).
  About an hour before kick-off, once both XIs are on ESPN, each Big Five match
  is re-priced. The new input is the share of each side's usual starters (most
  starts in the last 10 league matches) missing from the XI, applied as a
  total-preserving tilt (θ −0.3647).
  - Backtest with production's exact definition, on top of the squad value:
    0.1995 → 0.1989, better in **6 of 6** seasons, O/U unchanged.
  - Logged once per match to `data/processed/logs/lineup_pass_log.csv`. The
    morning log stays the track record, and `scripts/evaluate_lineup_pass.py`
    grades one against the other.
  - The match page serves the lineup price in the last hour and names the
    missing regulars; the API cache follows the log.
- **A production-like replay against Bet365.** Weekly refits, values as each week
  saw them, and the lineup pass score 0.1983 on the 10,080 matches with odds:
  90% of the way to the closing line, 0.0037 behind it. The published
  once-a-season benchmark stays at 0.1999: it fits once before each season, so
  it cannot see fresher values or lineups.

### Measured and rejected
- **Match context without the lineup:** rest days, a Champions League match
  before or after, a new manager, relegation fight, race for Europe, nothing to
  play for, champion already crowned. The market prices several of them, and it
  disagrees with us most in exactly those matches. None held up out of sample
  (at best 4/6 seasons, or a gain near zero). Crowned champions: a large effect
  on 74 matches, too few to validate.
- **The away-favourite calibration miss** is not significant (z −1.5). Bet365
  was less confident than us on those matches. Separate exponents per outcome
  or for strong favourites all lost out of sample; the free away exponent fits
  1.297 against the deployed 1.3.
- **Lesson:** a context adjustment fitted on the 1X2 alone buys RPS by moving
  total goals and wrecks O/U. Test the total-preserving form.

## v0.54.0 — Squad market value (2026-09-29)

The question was whether something was wrong with promoted sides. They are
over-rated, but correcting that makes the 1X2 worse. What the market knows and
we did not is *which* promoted side has spent money. Squad value supplies it.

### Added
- **Squad market value as an engine input.** Each club's value is the sum of its
  18 most valuable players (Transfermarkt), read as of the date being
  predicted. The final lambdas are tilted toward the richer squad, with total
  goals unchanged (`squad_value_shift`, β 0.105 / κ −0.215).
  - Published benchmark: 1X2 RPS 0.2008 → **0.1999**, gap to Bet365 closing
    +0.0062 → +0.0053, 83% → 85% of the way from base rates.
  - Weekly-refit walk-forward, leaving one season out at a time: 0.2006 →
    0.1999 in 5 of 6 seasons, O/U unchanged.
  - Title, top-4 and relegation forecasts from matchday 5 improved in 6, 5 and
    5 of 6 seasons.
  - Home/away calibration through the 30–60% band now sits on the diagonal.
- `src/mundialytics/features/squad_value.py` and `scripts/build_squad_values.py`.
  They build a weekly history from the frozen Kaggle dump and a daily snapshot
  from ESPN rosters, each player carrying his latest value; 82% of roster
  players are matched. The daily refresh gained step 7g.
- `fit(..., squad_value_asof=)`: every fit at a past cutoff reads squads as they
  stood then. A historical fit without it is refused, and the competition
  layer and backtest scripts pass their cutoff.
- `scripts/squad_value/`: the weekly-refit harness and every experiment behind
  this, negative ones included.

### Found along the way
- **The published backtest understates production.** It fits once per season;
  production refits daily. Refitting weekly, the same engine scores 0.2006, not
  0.2013.
- **Handicapping promoted sides fails again**, now on the production-faithful
  harness: +0.0003 RPS (worse). Second-division form adds nothing either.
- **Transfermarkt's league column on valuations is the club's current league,**
  not the league at valuation time. Visibility is rebuilt from match history.
- **Limits:** values are frozen at June 2026 (the dump stopped updating), and
  the Bundesliga gets nothing from the shift.

## v0.53.0 — The track record means what it says (2026-09-23)

An outside review listed six gaps between the data, the predictions, the log and
what the site shows. Each was checked by running the code before anything was
changed. All six were real, and checking turned up more.

### Fixed
- **Played matches were graded on a re-run, not on what was said.** The match
  page said "what our model predicted before the match" but re-ran today's
  engine, which had already been fitted on that result. It now reads the
  pre-kickoff log. On Valencia 2–3 Real Sociedad the log said Valencia 53.8% and
  over 2.5 at 51.2%; the re-run showed 48.1% and 44.9%. Old rows keep only the
  pick, so only the pick is graded. With nothing logged, nothing is graded.
- **A failed step still reported success.** `update_season.py` discarded every
  step's result: ESPN answered 403 on 2026-09-16, 17 and 18 and each run said
  ok. Steps are now recorded, and a failed required step exits 2. Any failure
  between rebuilding the foundation and checking it restores the backup, not
  only a failed check.
- **The running API never saw new data.** The fitted engine was cached for the
  life of the process. It now reloads when the foundation changes, and the
  season calendar expires after 30 minutes.
- **The published RPS was a hand-typed 0.2025.** The deployed engine, scored by
  the same script, was at 0.2008. The per-league gaps and the landing page's
  match count were stale too. Everything now comes from one generated file.
- **The 1X2 and its own scoreline grid disagreed.** The 1X2 is sharpened; the
  matrix was not (84% home win on the page, 75% summing the grid). The matrix
  is now reweighted to the published 1X2. Out of sample this made no market
  worse: exact score improved in 5/6 seasons, HT/FT in 6/6, and O/U 2.5 log loss
  went from 0.6795 to 0.6793 against Bet365.
- **A club was priced with another club's rating.** Substring matching gave
  Iberia 1999 (Georgia) the rating of Ironi Tiberias (Israel). Short names now
  match inside longer ones only on whole words.
- **The Champions and Europa League ran with 35 teams.** Slavia Praha and
  Torreense have no ClubElo rating and were dropped with all their fixtures (8
  of 144 each). They now have documented seeds.
- **The logger lost matches.** It compared kick-offs against midnight, so a
  match that evening was never logged on its own day. It returned before
  logging Europe whenever the league window was empty. And from 2026-09-04 to
  09-14 it found no calendar at all while reporting OK.

### Added
- **Provenance on every prediction:** kick-off (UTC), training cutoff, a model
  fingerprint, both lambdas, the full 1X2 and the expected stats. Enough to
  rebuild the whole prediction from the log.
- **Coverage guarantees.** The logger fails if any fixture in its window has no
  prediction or a league calendar is missing. `audit_prediction_coverage.py`
  fails on any unexplained miss among last week's played matches. Known misses
  live in `data/curated/coverage_known_gaps.csv`, each with its cause.
- **Debutant prices.** A club new to the Big Five is priced from last season's
  relegated clubs instead of being skipped. Walk-forward on 20 debutants: RPS
  0.179, against 0.195 for the engine's silent fallback and 0.223 for base rates.
- **Failure alerts.** `run_update.ps1` shows a Windows notification naming the
  failed steps and the unpredicted matches.
- `benchmark_vs_bet365.py` writes `web/data/benchmark_vs_bet365.json` with a
  hash of what it scored. The walk-forward cache now stores the lambdas, so any
  goal market can be re-scored without refitting.

### Tests
240 pass on a clean checkout (was 204), 102 skip without the local dataset.


## v0.52.0 — Europe gets players, and the draft gets dealt (2026-09-18)

### Fixed
- **ESPN was refusing every request.** Its edge started rejecting browser-shaped
  User-Agents: a call claiming to be Chrome while carrying Python's TLS
  fingerprint reads as a bot and gets a hard 403. The repo sent `Mozilla/5.0`,
  so the fixture calendar, the player stats and the current squads stopped
  arriving at once, and the European page went on serving a cached bracket that
  looked perfectly healthy because the fetch swallowed the error. Measured, three
  tries each: no header and `python-urllib/3.14` succeeded on every endpoint;
  `Mozilla/5.0`, a full Chrome string and `Mundialytics/0.50` failed on every
  one. The three ESPN callers now share one `espn_json()` with no User-Agent, and
  a test fails if one creeps back.
- **The European fetch failed silently**, and the daily update **deleted the
  European fixture cache before refetching it**, so the fallback was gone exactly
  when it was needed. It fetches first now, and says why when it degrades.
- **The European cache never expired on a change of field.** It was keyed on
  matches played and whether the draw was out, neither of which moves when a club
  starts or stops resolving to an Elo — `uefa_champions_2026.json` says 35 teams
  because Slavia Praha has no row in the local ClubElo snapshot.
- **SquadLab printed the final twice** when your squad reached it, once as a tie
  in "your run" and again in the block meant to name the champion when you did
  not get there.
- **The league-phase table was cut to twelve rows** of 36, and sat in a
  half-width column beside the results, which were capped at twelve for the same
  reason.
- **The card's info button** was 16px of 25%-opaque black in the cut-away corner
  of the card's clip-path, opened on hover over the whole card (a 300px panel
  covering the next card on a pitch where they sit 70px apart, and nothing at all
  on a touch screen), and carried a hardcoded Spanish label in a two-locale app.

### Added
- **Squads for all 108 European participants**, Sabah and Lincoln Red Imps
  included: `current_squads.csv` goes from 96 clubs to 166. The domestic half is
  untouched — European appearances and goals land in their own `uefa_*` columns
  rather than being folded into `goals` and `apps`, which the scorer race, the
  props and `squad_share` all read as league numbers. UEFA player-match stats go
  to their own files, because the league files are keyed on (home, away) by their
  consumers and a Champions quarter-final between Real Madrid and Barcelona would
  overwrite the LaLiga clasico.
- **Real scorers for the other 35 clubs** in a SquadLab Champions run. Weighted
  by goals and assists per appearance, pulled towards a positional prior so a
  one-cap youngster does not finish as Europe's top scorer, and anchored on a
  competition-wide ceiling so Bayern's forwards stay more dangerous than Sabah's.
  No ratings are invented: those clubs have never been measured here.
- **European ties on the day screen**, priced by the European Elo model rather
  than the big-five engine, whose strengths are fitted per league.
- **A draft that is actually dealt.** `DraftPool` — kind, then tier, with a
  ladder fallback and uniqueness by person — had been written and tested and
  never called. The pool sampled its primes and icons with a constant MD5 seed
  and the client shuffled the top 18 with a seed made from the slot's name, so
  everybody saw the same five cards in the same hole for ever and the tiers meant
  nothing. Rerolls are capped at three, enforced on the server.

### Changed
- The props model refuses squads from competitions it was not fitted on. One
  coincidental name match was enough to install a "roster" and have
  `predict_fixture` serve an authoritative-looking shortlist of one player for a
  club never measured here; eight clubs were in that state. The exclusion is by
  competition, not by how many names we recognise — a promoted Ligue 1 side
  matched 5 players and European clubs matched up to 10, so a threshold would
  have stripped real big-five clubs of their squads.

## v0.51.1 — Live-pipeline fixes found while verifying (2026-09-17)

### Fixed
- **ESPN calendars were a calendar year, not a season.** The 2026-09-16 fix for
  ESPN's dropped date ranges asked for `dates=<start year>`, which returns
  January–December: the 2026/27 calendar carried the tail of 2025/26 and stopped
  at 31 December. Consequences, all live: September fixtures were numbered round
  26–28 (Espanyol–Elche showed "Round 28"), the league forecast simulated only
  the 113 fixtures left in 2026 instead of 323, and the pre-kickoff logger kept
  reporting fixtures "already logged with another round". Both years are now
  requested and filtered to the July–June window by
  `providers.espn_fixtures.fetch_scoreboard_events`, which the UEFA calendar and
  the player-stats step share. Verified live: 380/306 fixtures per league,
  rounds 4–7 in mid-September.
- **The player-stats step had been failing since 2026-09-16** (HTTP 400 on the
  same date-range form), so the `jug_*` markets went unsettled.
- **No player market had been logged since 2026-09-04.** `update_season` prunes
  the fitted-model caches one step before the pre-kickoff logger reads them, so
  an unattended run always found none. The logger now fits them through the same
  function the app uses: 8,574 rows per round instead of 2,304.
- `scripts/evaluate_european_layer.py` read the fixture columns by position
  (`_5`, `_6`), which only matched fixturedownload's layout and crashed on the
  ESPN-written files. Re-run after the fix: RPS 0.2044 vs 0.2327 base rates on
  the held-out season, exactly as the README reports.

### Added
- `scripts/warm_api_caches.py`, run as step 7m of the refresh: the league
  forecast and Golden Boot race cost ~30 s each and are keyed on matches played,
  so the first visitor after every refresh paid for them — and the web client
  aborts at 20 s, which rendered the league page as a 404 for that visitor.

### Docs
- `scripts/README.md`: the "start here" list no longer points at
  `predict_match.py` (its model bundle no longer unpickles) or the World Cup-era
  matchday runner as the way to price a fixture; script counts re-counted.
- `data/identity/README.md` described an API-Football flow that no longer
  exists; the empty `notebooks/` stub and an unused national-team alias file are
  gone.

### Verified by running
- README numbers reproduced: Bet365 benchmark (0.2008 vs 0.1946, 82.8% of the
  gap), the reliability figure (byte-identical), half-time, national, European,
  league forecast, player props (6 markets, 5/5 folds, ECE 0.0009–0.0130) and
  team props.
- Full refresh (`run_update.ps1`), API endpoints, every web page, and a SquadLab
  Champions season end to end.


## v0.51.0 — Repository cleanup (2026-09-17)

### Fixed
- `data/extra_match_stats.parse_statsbomb_event_json` parsed each match's season
  and then wrote an empty `season` column; it now writes the parsed value.
- Two UEFA clubs had no rating alias (Union SG → St Gillis, Iberia Tbilisi →
  Saburtalo, its pre-2023 name in ClubElo).
- `scripts/evaluate_league_forecast.py` hand-copied the pre-2026-09-14 club
  config; it now builds from `DEPLOYED_CLUB_ENGINE_KWARGS`. Re-run: the Brier
  scores are unchanged to four decimals (0.0168 / 0.0425 / 0.0684).
- Web: `npm run lint` failed with 7 `react-hooks/set-state-in-effect` errors.
  Fetching components now key their result on the request (no synchronous resets
  inside effects); favourites read localStorage through `useSyncExternalStore`;
  hydration guards share a `useMounted` hook. Lint and `tsc` are clean.

### Changed
- `features/team_features.py` and `enrichment/advanced.py` build new columns in
  one concat instead of ~40–100 single inserts — the source of the ~1,100 pandas
  `PerformanceWarning`s in the test run. Output verified identical
  (`assert_frame_equal`, exact) on the deployed engine's 92,070 team rows and on
  47 real provider files.
- Dependencies: dropped `statsmodels` and `plotly` (never imported); declared
  `fastapi`, `uvicorn` and `pydantic` (the API); `pyproject` gains `api`, `data`
  (soccerdata, for the refresh) and `dev` extras. `requirements-lock.txt` is now
  labelled as the known-good version set rather than posing as a lock.
- Removed ~90 unused imports and ~25 unused variables across src/, api/ and
  scripts/ (ruff F401/F841/F811/F541/E712/B904 clean across the repo).
- Comments and docstrings no longer describe the Streamlit app removed on
  2026-09-09.

### Removed
- The legacy chain that had been broken since the initial commit, where several
  base modules arrived as stubs (`data/adapters/espn.py` and `sofascore.py` were
  four lines returning empty frames): the 13 `src/` modules that failed to
  import, the stubs and helpers only they used, 20 scripts that crashed on
  import (each confirmed by running it), and the 21 test files quarantined in
  `tests/conftest.py`, whose ignore list is gone. None of it was reachable from
  the API, the daily refresh or any script the README points to. Every
  remaining `src/` module (130) imports.
- Dead but importable modules: `betting/staking.py`, `data/sources_catalog.py`,
  `evaluation/backtesting.py`, `evaluation/calibration.py`, `simulation/` (a
  second, unused `TournamentSimulator`; the live one is
  `statistical_core/tournament_simulator.py`) and
  `statistical_core/squadlab/goalkeeper_quality.py`, never wired in.
- Web: the unused `components/matchday/upcoming.tsx` and the create-next-app
  SVGs in `public/`.
- Data files nothing reads: smoke fixtures in `data/tmp/`, 2024 generated inputs,
  unused samples and templates, a smoke identity map and a manual provider alias
  seed.

### Docs & CI
- README: current test counts, corrected claims (per-competition shrinkage was
  tried, no goalkeeper-quality layer, ClubElo API outage dated), layout now lists
  `serving/`, `api/` and `web/`.
- The 95 version-era documents moved to `docs/archive/` with an index in
  `docs/README.md`; `web/README.md` replaces the create-next-app template.
- CI runs a second job for the web app: `npm ci`, lint, typecheck.
- `src/*.egg-info` is no longer versioned.


## v0.50.4 — Live current-season xG via Sofascore; ESPN calendar fix

### Added
- `scripts/build_sofascore_xg_matches.py`: current-season match-level team xG from
  Sofascore's per-shot `shotmap` JSON (Opta-grade), aggregated to home/away
  xg/npxg/open-play/set-piece — same schema as the Understat builder. 197/197
  played 2026/27 matches, 100% merge onto the foundation.
- `src/mundialytics/enrichment/sofascore_team_aliases.py`: Sofascore → foundation
  team-name map (52 aliases).

### Changed
- `scripts/update_season.py`: new optional, timeout-capped step 3b runs the
  Sofascore xG build; `augment_foundation_with_xg` now concats Understat (history)
  + Sofascore (current season) before the join, restoring fresh xG-rate form that
  had been frozen since Understat stopped publishing on 2026-05-24.
- `src/mundialytics/providers/espn_fixtures.py`: ESPN dropped the
  `YYYYMMDD-YYYYMMDD` date-range query (now returns 400), which silently emptied
  the whole fixtures calendar (matchday page and `/fixtures` failed). Now requests
  `?dates=<startYear>`; restores 288–379 fixtures per league.

### Validation
- Current-season walk-forward (n=194): 1X2 RPS −0.0014, log-loss −0.0038,
  accuracy +2.1 pts vs frozen xG form (historical form gain remains ~0.0039 RPS,
  5/5 folds).
- Rationale: FBref via soccerdata bypasses its 403 but is served pages stripped of
  xG columns (dead end); Sofascore's JSON API is reachable and carries per-shot xG.
- Test suite green after the soccerdata install (which bumped pytest 9.0.3 → 9.1.1).

### Known Limitations
- `scripts/enrich_matches_with_xg.py` (the `canonical_matches_with_xg` used by the
  `--full` walk-forward cache) still reads Understat-only xG; the deployed engine
  reads the foundation directly and is unaffected.


## Development summary — 2026-06-29 → 2026-09-15 (between v0.50.3 and v0.50.4)

Built commit by commit without per-version entries; grouped here from the git
history.

### Match engine
- `AttackDefenseModel` (per-league Dixon-Coles MLE), `PredictionEngine` as the
  single match/tournament interface, Elo with season reset (0.40, walk-forward
  tuned).
- Dedicated xG-rate predictor with walk-forward form, then EWMA form — the
  largest accuracy gain in the project (5/5 and 6/6 temporal folds).
- 1X2 sharpening (gamma 1.3), xG→goals lambda rescale, draw correction; the
  draw correction was later softened (`outcome_rho` −0.17 → −0.06, `goal_temper`
  1.05) and the deployed configuration moved to one source,
  `DEPLOYED_CLUB_ENGINE_KWARGS` (2026-09-14).
- Negative results recorded: own-xG, GBT stacking, opponent-adjusted form,
  venue-split form, vector calibration, set-piece model, per-competition
  shrinkage, second divisions and early prices as a market edge.

### Validation
- Walk-forward benchmark against Bet365 closing odds on the deployed model
  (RPS 0.2008 vs 0.1946), reliability diagram, and out-of-sample measurement of
  the national, European, league-forecast, half-time and props layers.
- `pytest tests/` became a real gate (11 failures → 0, 3 latent bugs fixed;
  legacy import-broken tests quarantined).

### Markets
- Player props (6 markets, penalty-taker split) and team props (totals, team-side
  lines, booking points, referee effect, Platt calibration).
- Half-time markets: HT result, HT over/under, HT/FT.

### Competitions
- League forecasting from the current table; Champions/Europa/Conference
  simulator (Swiss format), resumable from any bracket state; local ClubElo
  roll-forward after the ClubElo API outage.

### Track record and operations
- Predictions logged before kick-off and settled afterwards (the earlier
  retroactive rows quarantined); player markets logged and settled.
- `scripts/update_season.py` one-command refresh with integrity check and
  rollback; daily Windows task via `scripts/run_update.ps1`.
- ESPN as the fixtures and player-stats backbone after fixturedownload went dark;
  FBref via Kaggle; current squads from ESPN rosters.

### Product
- Streamlit app (June–September), replaced by a Next.js front end over a FastAPI
  service (2026-09-06; Streamlit removed 2026-09-09).
- SquadLab: role-based player ratings, FUT-style card draft, match-by-match
  Champions League simulation, historical all-time sides.
- Played-match page with minute-by-minute timeline and team stats; web cache
  invalidated automatically by the daily refresh.


## v0.50.3 — FBref Team-Match Normalization Repair

- Fixed soccerdata/FBref team-match raw normalization for flattened columns such as `Standard.1` and `Performance.2`.
- Added conservative FBref mappings for:
  - shooting: shots and shots on target
  - misc: yellow/red cards, fouls, interceptions and tackles won
  - keeper: goals against, saves and save percentage
  - schedule: possession
- Kept FBref xG/npxG empty when the raw export does not contain xG columns.
- Added tests for FBref shooting, misc and keeper raw normalization.
- Added spec and next-chat handoff docs for continuing into Understat/Kaggle xG ingestion.


## 0.50.2 — Advanced Join Alias Repair

### Added
- Added manual team-alias support to advanced enrichment via `--manual-aliases`.
- Added alias-aware join logic that maps both Football-Data names and provider names to one canonical join key.
- Added `config/team_aliases/provider_team_aliases_manual.csv` as a seed alias file.
- Added regression coverage for `paris sg` ↔ `Paris Saint-Germain` joins.

### Changed
- Advanced enrichment now computes join keys from alias-normalized home/away team names.
- Enrichment reports include `manual_alias_rows` and `team_join_alias_count`.

### Validation
- `python -m compileall -q src scripts`: passed.
- `python -m pytest -q tests/test_v0500_advanced_football_data_layer.py`: 4 passed.

### Known Limitations
- Current available advanced coverage is still partial; the user diagnostic found 84 alias-joinable matches, mostly StatsBomb Open Data.
- Full Big 5 xG still requires better FBref coverage and/or Kaggle Understat import.
- Fuzzy matching is not enabled in production to avoid false-positive joins.



## 0.50.1 — Maximum Useful Data Ingestion

### Added
- Expanded advanced match contract with neutral venue context, shot location/body-part metrics, set-piece xG, territory/progression/defensive/keeper fields.
- Added generic player-match and shot-event CSV normalization.
- Added StatsBomb lineup export from Open Data.
- Added optional FBref player match stats, lineups and events downloads.
- Added documentation for advanced metrics and player lineup strength rating.

### Changed
- Advanced source merge now fills each metric by provider priority instead of selecting one whole provider row per match.
- Advanced enrichment now preserves existing canonical stats when provider advanced values are missing.
- Model-ready snapshots dynamically roll expanded numeric team metrics while preserving the previous snapshot version contract.

### Known Limitations
- xG coverage still depends on successful Understat/FBref/StatsBomb joins.
- Player lineup strength rating is documented but not implemented yet.
- Market/odds features are intentionally excluded from this ingestion version.


## v0.49.9 — Free StatsBomb Open Data xG Provider

- Added `scripts/import_statsbomb_open_xg.py` to import official free StatsBomb Open Data xG/events from a local open-data checkout.
- Added `src/mundialytics/enrichment/statsbomb_open.py`.
- Produces canonical match-level xG and shot-level xG/event CSVs:
  - `statsbomb_xg_matches.csv`
  - `statsbomb_xg_shots.csv`
  - `statsbomb_xg_import_report.json`
- Keeps Understat as best-effort research fallback only; StatsBomb Open Data is now the preferred free stable xG/event path when no paid API key is available.
- Documents that StatsBomb Open Data coverage is partial and must not be treated as complete Big 5 xG.
- No model logic changed.


## v0.49.8 — xG Provider Fallbacks and Understat Block Handling

- Updated the optional Understat xG downloader to support multiple historic inline JSON formats.
- When direct Understat scraping is blocked, the downloader now still writes an empty canonical `understat_xg_matches.csv` so batch enrichment does not fail with `FileNotFoundError`.
- Added provider/manual CSV import mode to `scripts/download_understat_xg.py` via `--input-csv`.
- Added `scripts/import_xg_csv.py` as a clearer alias for importing any provider/manual xG CSV into the canonical xG contract.
- Updated `scripts/enrich_matches_with_xg.py` with `--allow-missing-xg` so Big 5 batch jobs can continue while xG is unavailable.
- Documented that Understat direct scraping is best-effort and that xG should be sourced via provider/manual CSV when provider markup blocks scraping.
- Added focused tests for blocked Understat downloads, provider CSV import and missing-xG enrichment fallback.
- No model logic changed.


## v0.49.7 — ClubElo Team-History Download Fix

- Changed `scripts/download_clubelo.py` default mode to `team-history`.
- Added one-history-per-team ClubElo cache under `data/external/clubelo/teams/`.
- Kept legacy daily snapshot downloads behind `--mode daily-snapshot`.
- Updated ClubElo enrichment to prefer team histories in `--source-mode auto`.
- Added temporal lookup using ClubElo `From`/`To` intervals.
- Added focused tests for team-history download/enrichment.
- No model logic changed.


## 0.49.6 — External Data Enrichment & Feature Expansion

Implemented:

- Added editable Big 5/team provider registry:
  - `src/mundialytics/data_quality/team_registry.py`
  - `scripts/build_team_registry.py`
- Added ClubElo external rating pipeline:
  - `src/mundialytics/enrichment/clubelo.py`
  - `scripts/download_clubelo.py`
  - `scripts/enrich_matches_with_clubelo.py`
- Added xG enrichment pipeline:
  - `src/mundialytics/enrichment/xg.py`
  - `src/mundialytics/enrichment/understat.py`
  - `scripts/download_understat_xg.py`
  - `scripts/enrich_matches_with_xg.py`
- Expanded model-ready snapshots:
  - rest days,
  - season progress,
  - external Elo/ClubElo features,
  - rolling conversion features,
  - optional xG targets and prior rolling xG features.
- Added spec:
  - `docs/V0496_EXTERNAL_DATA_ENRICHMENT_SPEC.md`
- Added tests:
  - `tests/test_v0496_external_data_enrichment.py`

Validation:

- `compileall` passed for new scripts/modules.
- Focused pytest suite passed.


## v0.49.5 - Hybrid Big 5 data model and model-ready snapshots

- Updated package version metadata to `0.49.5`.
- Added `docs/V0495_HYBRID_BIG5_DATA_MODEL_SPEC.md`.
- Documented the accepted hybrid club architecture:
  - global Big 5 club model,
  - league/context features,
  - league-level diagnostics/calibration,
  - team rolling features,
  - internal Elo,
  - optional ClubElo/external Elo,
  - optional xG/event enrichments.
- Added `src/mundialytics/data_quality/model_ready_snapshots.py`.
- Added `scripts/build_model_ready_dataset.py`.
- Added `model_ready_match_snapshots.csv` output contract with one row per match.
- Added `model_ready_feature_contract.csv` to mark every column as `identity`, `feature` or `target`.
- Added `model_ready_snapshot_report.json`.
- Added leakage-safe league prior features:
  - prior league goal rate,
  - home/away goal rates,
  - draw rate,
  - BTTS rate,
  - over 2.5 rate.
- Added pre-match internal Elo columns to snapshots.
- Added rolling xG support to team rolling features when xG columns are present.
- Kept xG optional and additive; baseline operation still works without xG.
- Documented club/national separation:
  - club data is primary for player/event evidence,
  - national results/Elo remain primary for national-team outcomes.
- Added `tests/test_v0495_hybrid_model_ready_snapshots.py`.

Focused validation:

```text
compileall passed
pytest focused statistical/value/foundation/snapshot tests: 16 passed
script smoke passed
```



## v0.49.4 - Data foundation and match dataset treatment

- Updated package version metadata to `0.49.4`.
- Added `docs/V0494_DATA_FOUNDATION_SPEC.md`.
- Added `src/mundialytics/data_quality/match_dataset_foundation.py`.
- Added `scripts/build_match_dataset.py` to build cleaned, profiled canonical match datasets from one or many input files.
- Added multi-file / glob input support for Football-Data.co.uk, canonical, international-results and OpenFootball sources.
- Added data-foundation outputs:
  - `canonical_matches_raw_combined.csv`
  - `canonical_matches.csv`
  - `match_dataset_foundation_report.json`
  - `match_dataset_feature_coverage.csv`
  - `match_dataset_quality_by_competition_season.csv`
  - `match_dataset_anomalies.csv`
  - `match_dataset_dropped_rows.csv`
- Integrated data-foundation profiling into `scripts/run_historical_validation.py` through the `data_foundation` section in `operational_validation_report.json`.
- Added feature-coverage profiling for goals, shots, shots on target, corners, fouls, yellow cards, red cards, xG, external Elo and ClubElo.
- Added conservative anomaly detection for invalid rows, duplicate identities, impossible/unsafe stat relationships and mixed scopes.
- Preserved model logic: this phase improves data treatment and observability, not model parameters or value-pick behavior.
- Added `tests/test_v0494_match_dataset_foundation.py`.

Focused validation:

```text
compileall passed
pytest focused statistical/value/foundation tests: 14 passed
```



## v0.49.3 - Statistical model calibration foundation

- Updated package version metadata to `0.49.3`.
- Added `docs/V0493_STATISTICAL_MODEL_CALIBRATION_SPEC.md`.
- Documented Elo as a first-class model pillar; internal Elo is already implemented and used in walk-forward validation.
- Added optional external Elo / ClubElo feature support for canonical match rows containing `home_external_elo`, `away_external_elo`, `home_clubelo`, `away_clubelo`, `home_elo` or `away_elo`.
- Added detailed total-goals and BTTS calibration-bin output:
  - `statistical_engine_line_calibration_<model_type>.csv`
- Added offline calibration-layer diagnostics for:
  - 1X2 probabilities,
  - total-goals lines,
  - BTTS.
- Added Dixon-Coles low-score scoreline diagnostics:
  - `statistical_engine_dixon_coles_scorelines_<model_type>.csv`
- Added recency weighting to the goal-lambda model through `time_decay_half_life_days`.
- Added low-sample shrinkage for rolling team features through `rolling_shrinkage_prior_matches`.
- Added CLI parameters:
  - `--poisson-alpha`
  - `--time-decay-half-life-days`
  - `--rolling-shrinkage-prior-matches`
- Documented corners/cards count models, likely Negative Binomial, as the next modelling slice; not falsely marked as complete.

Focused validation:

```text
compileall passed
pytest focused statistical/value tests: 12 passed
```


## v0.49.2 - Statistical engine evaluation foundation

- Updated package version metadata to `0.49.2`.
- Added `src/mundialytics/evaluation/statistical_engine.py` for offline statistical-engine quality evaluation.
- Integrated statistical-engine outputs into `scripts/run_historical_validation.py` for each model type.
- Added outputs for goal errors, total-goals line calibration, BTTS calibration and exact-score diagnostics.
- Added `docs/V0492_STATISTICAL_ENGINE_EVALUATION_SPEC.md`.
- Updated `docs/MODEL_DESIGN.md`, `docs/NEXT_VALIDATION_STEPS.md`, `docs/PROJECT_CONTINUITY.md`, `docs/DECISIONS.md` and `README.md` to document the separation between Statistical Engine and Value Pick Engine.
- Added `tests/test_v0492_statistical_engine_evaluation.py`.
- Added regression coverage for full-season odds files overlapping prediction columns or containing fixtures outside the backtest window.
- Preserved model logic, training logic, calibration logic, API behavior, player-prop behavior and live-betting behavior.
- Clarified that ROI/profit is diagnostic for a later value-pick layer and must not drive core simulator model development.



## v0.49.1 - Entity and squad guardrails

- Updated package version metadata to `0.49.1`.
- Added `src/mundialytics/data_quality/entity_guardrails.py` for offline match identity, provider fixture ID, team scope, fixture-team, squad eligibility and historical-player guardrails.
- Integrated guardrail outputs into `scripts/run_data_audit.py` through `entity_guardrails_report.csv`, `squad_guardrails_report.csv` and `guardrail_summary.json`.
- Added guardrail sections to `data_audit_report.html` and embedded guardrail summary details in `data_audit_summary.json`.
- Added `tests/test_v0491_entity_squad_guardrails.py` and preserved the focused v0.49.0 data-audit regression path.
- Preserved model logic, training logic, API behavior, odds handling, player-prop model behavior and betting/paper-mode behavior.
- Kept unsafe player-prop candidates conservative with explicit reason codes such as `player_not_in_current_squad`, `missing_current_eligibility` and `historical_only_player_for_current_inference`.

## v0.49.0 - Offline data audit report

- Updated package version metadata to `0.49.0`.
- Added `src/mundialytics/data_quality/data_audit.py` for offline schema, coverage, gap and entity-quality audits.
- Added `scripts/run_data_audit.py` as a separate data-quality entrypoint, keeping data audit separate from prediction and simulation evaluation.
- Added `data_audit_summary.json`, `data_audit_report.csv`, `coverage_report.csv`, `data_gaps_report.csv`, `entity_quality_report.csv`, `feature_availability_matrix.csv`, `next_data_requirements.csv` and `data_audit_report.html` outputs.
- Added `docs/V0490_DATA_AUDIT_REPORT_SPEC.md`.
- Added `tests/test_v0490_data_audit.py`.
- Preserved model logic, simulation logic, evaluation logic, odds handling, player-prop logic and betting/paper-mode behavior.
- Kept player props and Golden Boot development conservative by documenting required current squads, expected minutes and player event history before future inference.

## v0.48.4 - Simulation evaluation and baseline report

- Updated package version metadata to `0.48.4`.
- Added `src/mundialytics/statistical_core/simulation_evaluation.py` for offline simulator evaluation.
- Added `scripts/run_simulation_evaluation.py` as a separate evaluation entrypoint, keeping inference and evaluation responsibilities separate.
- Added `simulation_metrics.json`, `simulation_evaluation.csv`, `calibration_1x2.csv`, `goal_error_metrics.csv`, `scoreline_evaluation.csv`, `baseline_comparison.csv`, `line_evaluation.csv` and `simulation_evaluation_report.html` outputs.
- Added diagnostic baselines: uniform 1X2 baseline and empirical-frequency baseline.
- Added missing-data policy: if actual results are unavailable, evaluation outputs are generated with `status = not_available` instead of invented metrics.
- Added `data/sample/sample_actual_results_for_evaluation.csv` as clearly marked smoke-test sample data, not real future results.
- Added `docs/V0484_SIMULATION_EVALUATION_SPEC.md`.
- Added `docs/NEXT_DATA_FOUNDATION_REQUIREMENTS.md` to preserve the required data formats for the upcoming data-foundation phase.
- Added `tests/test_v0484_simulation_evaluation.py`.
- Preserved model logic, calibration logic, odds handling, player-prop logic and tournament simulation behavior.

## v0.48.3 - Tournament visual report

- Updated package version metadata to `0.48.3`.
- Updated the statistical matchday runner audit version to `v0.48.3_tournament_visual_report`.
- Added `src/mundialytics/statistical_core/tournament_report.py` to build a tournament visual report from existing Monte Carlo outputs.
- Added `tournament_report.csv` and `tournament_report.json` outputs.
- Added `Tournament Visual Report` to `daily_report.html` with championship race, qualification race, group winner race, expected group tables, knockout path views, attacking projection, uncertainty watchlist and optional competition/player award context.
- Added lightweight HTML probability bars without new dependencies.
- Added tournament report validation to `simulation_contract_report.json`.
- Added `docs/V0483_TOURNAMENT_VISUAL_REPORT_SPEC.md`.
- Added `tests/test_v0483_tournament_report.py`.
- Preserved model logic, CLI compatibility, optional odds behavior and paper-only betting context.


## v0.48.2 - Matchday summary rankings

- Updated package version metadata to `0.48.2`.
- Updated the statistical matchday runner audit version to `v0.48.2_matchday_summary_rankings`.
- Added `src/mundialytics/statistical_core/matchday_summary.py` to build simulator-first daily rankings from existing outputs.
- Added `matchday_summary.csv` and `matchday_summary.json` outputs.
- Added `Matchday Summary Rankings` to `daily_report.html` with categories for high goal expectation, low goal environment, most balanced matches, strongest favorites, highest uncertainty, BTTS lean, dynamic statistical signals and data-quality watchlist.
- Added matchday summary validation to `simulation_contract_report.json`.
- Added `docs/V0482_MATCHDAY_SUMMARY_RANKINGS_SPEC.md`.
- Added `tests/test_v0482_matchday_summary.py`.
- Preserved existing model logic, CLI compatibility, optional odds behavior and paper-only betting context.

## v0.48.1 - Advanced match report

- Updated package version metadata to `0.48.1`.
- Updated the statistical matchday runner audit version to `v0.48.1_advanced_match_report`.
- Added `docs/V0481_ADVANCED_MATCH_REPORT_SPEC.md` as the accepted v0.48.1 reporting spec.
- Reworked `daily_report.html` into an advanced simulator-first report with executive summary, per-match cards, top scorelines, dynamic goal lines, team/player statistics, data-quality flags and simulation metadata.
- Kept optional paper-value context separated from the statistical report.
- Added HTML section validation to `simulation_contract_report.json`.
- Added `tests/test_v0481_advanced_match_report.py` and updated focused simulator contract validation.
- Preserved the existing CLI flow and avoided new dependencies, API calls or model-training changes.


## v0.48.0 - Statistical simulator upgrade

- Shifted the active roadmap to simulator-first development before expanding betting-pick features.
- Updated package version metadata to `0.48.0`.
- Updated the statistical matchday runner audit version to `v0.48_statistical_simulator_upgrade`.
- Added `docs/V048_STATISTICAL_SIMULATOR_SPEC.md` as the accepted v0.48 simulator contract/spec.
- Added `src/mundialytics/statistical_core/simulation_contract.py` to define expected simulator outputs and key schemas.
- Added `simulation_contract_report.json` as a machine-readable output contract/audit artifact.
- Added `--detail-sample-simulations` to control retained sample rows in `tournament_details.csv`.
- Optimised tournament score sampling by precomputing scoreline distributions per fixture, making large Monte Carlo runs such as 50,000 simulations more practical.
- Updated the HTML report header and audit section for the simulator-first workflow.
- Added a focused v0.48 smoke test for the simulator contract.
- Kept odds comparison optional and kept OddsPapi historical bulk as experimental.

## v0.47.0 - Prediction and simulation consolidation

- Consolidated Mundialytics Betting Engine as a prediction, simulation, dynamic market-line and paper-value engine.
- Kept OddsPapi/RapidAPI as an optional experimental odds layer; historical bulk fixture discovery must not block the statistical core.
- Updated package version metadata to `0.47.0`.
- Updated the statistical matchday runner audit version to `v0.47_prediction_simulation_consolidation`.
- Added `docs/V047_PREDICTION_SIMULATION_CONSOLIDATION.md` as the accepted v0.47 scope/spec.
- Added a focused smoke test for `scripts/run_statistical_matchday.py`.
- Clarified README guidance so the recommended workflow is prediction/simulation-first, not Exchange/live betting.

## v0.43 - OddsPapi RapidAPI training update

- Hardened OddsPapi/RapidAPI client with monthly ledger, cache hits, explicit 429/401/403 errors and free-tier budget guard.
- Added current odds fetcher for mapped fixtures.
- Improved v5 historical odds tree flattening and older RapidAPI bookmakerOdds shape support.
- Added training odds feature builder for 1X2 and market-line devig features.
- Added v0.43 tests for RapidAPI config, historical tree flattening and feature construction.


## v0.40.0 - Odds-ready contract layer

- Added provider-agnostic odds-ready schema for future odds APIs.
- Added compact shortlist/template generation from market-side candidates.
- Added value-edge calculator for historical/bookmaker odds CSVs.
- Added docs/ODDS_READY_CONTRACT.md.
- Does not fetch odds, place bets, or change existing model performance logic.

## v0.38.2 - Event-line backtest robustness fix

- Fixes `TypeError: sequence item 0: expected str instance, float found` when combined team stats contain mixed/NaN `saves_data_quality_flag` values.
- Cleans and joins audit flags safely across Football-Data, StatsBomb raw and derived-save rows.
- Skips dry-run/download summary JSON files when building StatsBomb raw extra stats and goalkeeper stats.
- Reads large combined market stats CSVs with `low_memory=False` to avoid noisy mixed-type warnings.

## v0.36.2 - Full bookmaker-style market side policy

- Generalises pick-policy signals beyond goals/BTTS/1X2 to any settled over/under market.
- Supports typical bookmaker sides for corners, team/player shots, shots on target, cards, fouls and goalkeeper saves once real targets exist.
- Adds `--line-signals` to `scripts/backtest_pick_policy.py` so settled event-line predictions can be evaluated alongside match markets.
- Updates market coverage audit to require both sides for over/under markets and BTTS Yes/No.
- Keeps corners and goalkeeper saves blocked until real targets are present; no proxy saves/corners are invented.


## v0.36.0 - Market model audit and missing-market guardrails

- Added `scripts/audit_market_coverage.py` to explicitly show which markets are trainable/evaluable from the current data.
- Added per-market and per-line model performance outputs to `scripts/backtest_pick_policy.py`:
  - `market_model_performance.csv`
  - `market_line_performance.csv`
  - `market_model_takeaways.json`
- Reinforced that corners and goalkeeper saves must remain `not_available` unless real target data exists.
- Added `goalkeeper_saves_not_available_not_invented` audit warning in the statistical matchday runner.
- Kept console pick viewer showing both overs and unders.


## v0.34.1 - Console matchday viewer

- Added `scripts/show_matchday_console.py` to inspect matchday predictions directly in PowerShell.
- Supports filtering by team or match ID.
- Prints 1X2 probabilities, xG, scorelines, team event projections, dynamic market lines and player prop candidates.


## v0.34.0 - Squad candidate filtering for player props

- Adds candidate ranking for squad/roster fallback player inputs.
- Adds candidate_policy, candidate_reason, candidate_rank_team and candidate_score to player prop outputs.
- Excludes unresolved, zero-sample and very-low-confidence squad players from available player prop lines.
- Keeps confirmed/manual lineups as high-priority candidates while marking squad fallback as lower confidence.
- Blocks low-confidence squad candidates from SOT and higher dynamic lines to reduce noisy player markets before confirmed lineups exist.

## v0.33 - historical position fallback and player input confidence
- Uses matched players' historical most-frequent position when provider roster position is generic (D/M/F).
- Adds input/resolved position columns plus position_source for auditability.
- Adds player_input_source and player_selection_confidence for squad-vs-lineup transparency.
- Keeps goalkeeper attacking prop guardrails and unresolved-player blocks.


## v0.32.2 - player input guardrails

- Fix ESPN roster position parsing so dict positions do not become `unknown_outfield`.
- Map provider position abbreviations (`G`, `F`, `M`, `D`) to role groups.
- Mark unresolved/zero-sample player prop dynamic lines as `not_available` instead of available.
- Add tests for ESPN compact positions, provider dict-string positions and unresolved squad prop blocking.

## v0.32

- Added event/user/UTC date filtering for automatic matchday fixtures via `--date-mode`.
- Added event-local kickoff columns and host-city timezone inference for World Cup fixtures.
- Expanded national-team alias mapping, including Ivory Coast/Côte d'Ivoire -> `cote d ivoire`.
- Added best-effort current lineup/squad ingestion from SofaScore and ESPN public endpoints.
- Added audit fields for player input fetching and lineup/squad fallback quality.
- Added tests for team identity mapping, event-local date filtering, and lineup/squad parsers.


## v0.31

- Added `scripts/build_today_matchday_inputs.py` to generate run-ready `today_fixtures.csv` from today's public/free fixture providers or an already fetched fixture CSV.
- Added `mundialytics.matchday.today_builder` with status filtering, local-date filtering, provider IDs and audit output.
- Demo odds are now labelled `demo_odds_only` in dynamic lines instead of producing real `high_value` labels.
- Added evidence-source columns for recent, similar-Elo and H2H evidence.
- Player prop evidence now falls back from current-team recent sample to canonical-player history when needed.


## v0.26 - Statistical Model Upgrade

- Added optional Dixon-Coles low-score correction to the match scoreline distribution.
- Added Dixon-Coles challenger configs to the automatic match model lab.
- Added starter/substitute-role expected minutes to the player prop champion lab.
- Added optional negative-binomial count probability link for overdispersed prop markets.
- Added optional shots-on-target conditional layer from expected shots and historical SOT conversion.
- Added v0.26 docs and tests for Dixon-Coles and player prop statistical upgrades.


## v0.25.0 - Champion model selection and recovered player-prop architecture

- Added `scripts/run_player_prop_champion_lab.py` to choose the best player-prop architecture per market.
- Added `src/mundialytics/statistical_core/player_prop_champion.py` with v0.16-style expected-minutes, player-rate, team-environment, player-share and hierarchical calibration logic.
- Added `prediction_registry.json` output so markets can be promoted, downgraded or blocked based on validation against baseline.
- Added segment diagnostics by team_type, gender, competition_context, competition, position, sample-size bucket and probability bucket.
- Fixed production matchday runner so `--event-model-config` is actually applied to `PlayerEventModel`.
- Added v0.25 docs and tests.


## v0.24.0 - Market-specific event evaluation and hardening

- Added temporal holdout evaluation for team events and player props.
- Added event model lab to compare team/player event configurations.
- Added configurable TeamStatsModel and PlayerEventModel parameters.
- Added event evaluation reports, market policies and worst-miss audits.
- Added optional --event-model-config support to run_statistical_matchday.py.

## v0.23 - Model Lab Auto Hardening

- Added `scripts/run_model_lab.py` for automatic experiment sweeps over match-model caps, shrinkage, recency and overconfidence controls.
- Added `src/mundialytics/statistical_core/model_lab.py` with leaderboard, best config, calibration export and HTML report.
- Made `MatchOutcomeModel` configurable through auditable kwargs (`goal_cap`, `profile_shrinkage_k`, `low_sample_blend_k`, rating controls, draw lambda blending).
- Added fast precomputed team-goal evaluation path for model-lab iterations.
- Added `--model-config` support to `evaluate_statistical_core.py` and `run_statistical_matchday.py`.
- Ran a real-data model lab on the uploaded StatsBomb event dataset and selected a hardened config that reduced full-holdout raw 1X2 log loss from ~1.213 to ~1.044.


## v0.18.3 - Free current fixture fallback

- Added SofaScore public scheduled-events adapter for free/keyless fixture discovery.
- Added `scripts/fetch_sofascore_fixtures.py` and `scripts/fetch_world_cup_fixtures_free.py`.
- Added local-date post-filtering in an IANA timezone to avoid yesterday/tomorrow slate drift.
- Added senior World Cup convenience filter that excludes Club/Women/U-age/qualifier competitions by default.
- Added tests for SofaScore fixture parsing, World Cup filtering, and local timezone filtering.


## v0.18 - Provider Identity Layer

- Added API-Football/API-Sports adapter for free operational fixtures and lineups.
- Added provider identity mapping: `api_football:<player_id>` -> historical `player_id_global`.
- Added `build_provider_identity_map.py` and `diagnose_provider_identity.py`.
- Safe lineup props now accepts `--identity-map` and preserves provider/canonical/historical identity columns.
- Added tests for provider IDs, identity maps and safe-props identity resolution.


## v0.17.1 - Player identity resolver hardening

- Added conservative fuzzy player identity resolver for current-lineup inference.
- Added resolved identity output columns in safe player props.
- Added `scripts/diagnose_player_identity.py` for operational matching audits.
- Added regression tests for short-name to full-name matching (Morata/Valverde style failures).
- Fixed test path setup so scripts can be imported during full-suite pytest.


## v0.17 - Player props finalization

- Added adaptive hierarchical calibration selection for player props.
- Added per-competition diagnostics in hierarchical calibration reports.
- Added `scripts/finalize_player_props_policy.py` to generate market-level operational policy.
- Added support for `--calibration-policy` in safe lineup inference.
- Lowered default hierarchical group threshold to 200 for available open-data coverage.
- Added tests for adaptive selection, policy generation, and safe inference policy usage.


## v0.16 - Hierarchical prop calibration and club-to-national player evidence

- Added hierarchical player-prop calibration by competition, domain context, team type/gender, then market fallback.
- Added optional `--feature-player-events` for leakage-safe cross-context player features.
- Added `club_minutes_sample`, `national_minutes_sample`, and `cross_context_feature_used` to prop predictions/inference outputs.
- Updated safe lineup inference to select hierarchical calibrators when calibration predictions are supplied.
- Strengthened audits for cross-context feature flags and sample metadata.
- Added v0.16 regression tests and audit documentation.


## v0.14 - Operational hardening

- Fixed prop backtest leakage: target-match observed minutes are no longer used as pre-match expected minutes by default.
- Prop prediction CSVs now preserve competition/team_scope/player identity/position/started metadata.
- Strict audits now fail on missing prediction metadata, date nulls, placeholder competitions, and observed-minute leakage.
- Added current-lineup-only matchday analysis combining ELO+Poisson fixture probabilities with safe calibrated props.
- Added regression tests for metadata preservation, no-minute-leakage, and lineup-only inference.


## v0.11 - Safe lineup-only props and date repair

- Added repair script to fill missing prop prediction dates/competition from player event metadata.
- Added real-date temporal calibration check.
- Added safe lineup-only player prop inference so retired historical players can train the model but cannot appear in current predictions unless supplied in the lineup input.
- Added market-specific probability caps and low-sample warnings.


## v0.10 - Player prop calibration search

- Added `scripts/calibrate_player_props.py` to search calibration methods per market.
- Added `src/mundialytics/evaluation/prop_calibration.py` with identity, rate-shift, Platt/logit, Platt+extra features, and isotonic calibration.
- Added incoherence diagnostics for prop prediction files.
- Added reliability-bin CSV outputs before and after calibration.
- Added optional `--run-calibration` to `scripts/run_player_props_pipeline.py`.
- Added regression tests for calibration and CLI outputs.


## v0.7 - historical validation runner

- Added `scripts/run_historical_validation.py`, a one-command operational check for real historical datasets.
- The script converts raw public datasets when needed, runs data diagnostics, walk-forward backtests, readiness gates, optional historical odds value backtests, and trains a final scoped model bundle.
- Added `docs/NEXT_VALIDATION_STEPS.md` with the recommended local verification flow before using upcoming fixtures.
- Fixed validation readiness to evaluate completed historical matches separately from future fixture rows, so upcoming matches in the same file do not falsely fail the data-quality gate.


## v0.5-data-sources

- Added Wyscout public event-data adapter for player events, team events and lineup/substitution extraction.
- Expanded StatsBomb adapter with lineups, substitutions, tactical shifts, team event aggregation and extra player metrics.
- Added `scripts/build_event_datasets.py` for StatsBomb and Wyscout event ingestion.
- Added event-data sample JSONs and regression tests.
- Added `docs/DATA_SOURCE_STRATEGY.md` and `docs/EVENT_DATA_PIPELINE.md`.


## v0.49.0 - Offline data audit report

- Updated package version metadata to `0.49.0`.
- Added `src/mundialytics/data_quality/data_audit.py` for offline schema, coverage, gap and entity-quality audits.
- Added `scripts/run_data_audit.py` as a separate data-quality entrypoint, keeping data audit separate from prediction and simulation evaluation.
- Added `data_audit_summary.json`, `data_audit_report.csv`, `coverage_report.csv`, `data_gaps_report.csv`, `entity_quality_report.csv`, `feature_availability_matrix.csv`, `next_data_requirements.csv` and `data_audit_report.html` outputs.
- Added `docs/V0490_DATA_AUDIT_REPORT_SPEC.md`.
- Added `tests/test_v0490_data_audit.py`.
- Preserved model logic, simulation logic, evaluation logic, odds handling, player-prop logic and betting/paper-mode behavior.
- Kept player props and Golden Boot development conservative by documenting required current squads, expected minutes and player event history before future inference.

## v0.48.4 - Simulation evaluation and baseline report

- Updated package version metadata to `0.48.4`.
- Added `src/mundialytics/statistical_core/simulation_evaluation.py` for offline simulator evaluation.
- Added `scripts/run_simulation_evaluation.py` as a separate evaluation entrypoint, keeping inference and evaluation responsibilities separate.
- Added `simulation_metrics.json`, `simulation_evaluation.csv`, `calibration_1x2.csv`, `goal_error_metrics.csv`, `scoreline_evaluation.csv`, `baseline_comparison.csv`, `line_evaluation.csv` and `simulation_evaluation_report.html` outputs.
- Added diagnostic baselines: uniform 1X2 baseline and empirical-frequency baseline.
- Added missing-data policy: if actual results are unavailable, evaluation outputs are generated with `status = not_available` instead of invented metrics.
- Added `data/sample/sample_actual_results_for_evaluation.csv` as clearly marked smoke-test sample data, not real future results.
- Added `docs/V0484_SIMULATION_EVALUATION_SPEC.md`.
- Added `docs/NEXT_DATA_FOUNDATION_REQUIREMENTS.md` to preserve the required data formats for the upcoming data-foundation phase.
- Added `tests/test_v0484_simulation_evaluation.py`.
- Preserved model logic, calibration logic, odds handling, player-prop logic and tournament simulation behavior.

## v0.4-agent

- Added match-winner value betting pipeline.
- Added Football-Data.co.uk 1X2 odds extraction.
- Added value backtesting for historical predictions + odds.
- Added readiness/quality gate for cautious production assessment.
- Added reliability bins to walk-forward backtest summaries.
- Fixed `shrink_probability` handling of `pd.NA` and zero-strength shrinkage.
- Fixed sample match odds fixture IDs.
- Added regression tests for all new flows.

## v0.3.1-agent-audit

- Fixed canonical lineup/player replacement normalization.
- Fixed team context mismatch in the demo.
- Fixed identity helper truncation when `team_scope` was absent.
- Fixed paper tracking CLI and ledger stake summaries.
- Fixed Football-Data.co.uk day-first date parsing.
- Fixed stale feature/ELO state in walk-forward backtests with cached models.

## v0.6.0 - Operational audit

- Fixed lineup minutes precedence: observed lineup/substitution minutes now override event-adapter fallback minutes.
- Removed duplicate Wyscout `date` assignment in lineup conversion.
- Added bookmaker-compatible event rules documentation for shots on target, fouls/cards and Sustituto+.
- Added live operation checklist for real fixtures/odds paper-mode workflow.
- Updated model artifact code version to `0.6-operational-audit`.
- Re-ran compile, unit tests, scoped prediction, mismatch guard, backtesting, quality gate and event dataset builds.

## v0.8 - Operational Runtime & Event Validation

- Reworked historical validation to avoid full-history national-team crawls by default.
  - `international-results` now defaults to a modern window from 2010 unless `--full-history` is explicitly passed.
  - Added `--start-date`, `--end-date`, `--max-completed-matches`, and `--max-backtest-predictions`.
  - Backtesting now runs in chunked expanding windows instead of rebuilding ELO/features before every single match.
- Kept both Poisson and Random Forest available in the validation flow; Random Forest is no longer deferred, but its runtime is bounded.
- Goal model now drops all-null event features at fit time, so result-only datasets do not pretend to use shots/corners/cards.
- Added player-prop historical validation:
  - `scripts/validate_player_props.py`
  - `src/mundialytics/evaluation/player_props.py`
  - validates 1+ shots, 1+ shots on target, 1+ fouls committed, 1+ yellow card from processed player-events data.
- Added `data/sample/player_events_synthetic.csv` as a local smoke-test dataset for player-prop validation.
- Added regression tests for chunked backtesting, all-null feature handling, and player-prop backtesting.


## v0.9 - Real event-source gate

- Added a strict event-data readiness diagnostic so empty player-prop columns are no longer silently accepted.
- Added StatsBomb Open Data setup/download helper.
- Added one-command player props pipeline for StatsBomb Open Data.
- Improved StatsBomb event adapter with match metadata scanning and Bad Behaviour card extraction.
- Clarified bookmaker-like SOT rule: Goal, Saved, Saved to Post; ordinary blocks are excluded.
- Added regression tests for event coverage and metadata scanning.


## v0.18.1 — Today fixtures command

Added a real fixture discovery step so examples no longer require an invented `fixture_id`. Use:

```powershell
$env:API_FOOTBALL_KEY="YOUR_KEY"
python scripts/fetch_today_fixtures.py `
  --timezone America/New_York `
  --out outputs/api_football_today_fixtures_et.csv `
  --raw-out outputs/api_football_today_fixtures_et.json
```

The command prints a compact table with real `fixture_id` values. Use one of those IDs in `fetch_api_football_lineups.py`. See `docs/V18_1_TODAY_FIXTURES.md`.

## v0.18.2 — World Cup fixtures command

- Added `scripts/fetch_world_cup_fixtures.py`.
- Added `--world-cup` shortcut to `scripts/fetch_api_football_fixtures.py`, mapping to API-Football `league=1`, `season=2026`.
- Added local calendar-date post-filtering in the requested timezone to avoid yesterday/tomorrow fixture leakage.
- Added tests for the World Cup shortcut and local-date filtering.

## v0.19 — Daily MVP flow, free fixtures and team props baseline

- Replaced the API-Football-only daily fixture path with a free/keyless provider stack:
  - SofaScore scheduled-events as primary.
  - ESPN public scoreboard as fallback.
- Rewrote `scripts/fetch_today_fixtures.py` to support `--competition world_cup`, `--provider auto`, local timezone filtering and raw JSON caching.
- Added ESPN scoreboard adapter.
- Added SofaScore lineup parser and `scripts/fetch_fixture_lineups_free.py` preserving provider player/team IDs.
- Added team/match stats layer:
  - `src/mundialytics/features/team_match_stats.py`
  - `scripts/build_team_match_stats.py`
  - `scripts/validate_team_props.py`
  - `scripts/predict_team_props.py`
  - `scripts/calibrate_team_props.py`
- Added `scripts/build_daily_report.py` for a simple HTML daily product report.
- Integrated optional team props output into `scripts/run_matchday_analysis.py`.
- Added v0.19 docs and audit report.
- Added tests for ESPN fixtures, SofaScore lineups, timezone filtering and team props.

## v0.22.0 - Evaluation, Calibration & Competition Forecast

- Added temporal holdout evaluation for match probabilities.
- Added calibration bins and shrinkage calibration model export.
- Added optional calibration application in `run_statistical_matchday.py`.
- Added `--clean-out-dir` to avoid stale accumulated outputs.
- Added `--no-demo-picks` to block recommendations from demo odds.
- Added football.meets.data-style outputs: top scorer, awards approximation, competition summary.
- Added tests for evaluation/calibration, competition forecast, clean output directory and demo-pick blocking.

## v0.27.0 - Rolling & Segment Hardening
- Added rolling-origin match model validation with train -> calibration -> future test folds.
- Added `scripts/run_rolling_model_lab.py` and rolling reports/leaderboards.
- Added segment-level deployment policies to `prediction_registry.json` for player props.
- Added additional v0.27 player-prop challenger configs.
- Added regression tests for rolling validation and segment policy registry.

## v0.28.0 - Position Groups & Role Guardrails
- Added normalized tactical position keys and coarse position groups for player-prop modelling.
- Added group-level position priors and role-aware calibration levels: competition+position_group, domain+position_group and position_group.
- Added goalkeeper guardrails for attacking player props: goalkeepers are blocked for shots and shots-on-target value.
- Added v0.28 player-prop challenger configs focused on group calibration, winger/forward softening and conservative card behaviour.
- Added regression tests for position grouping and goalkeeper attacking-prop blocking.

## v0.29.0 - Dynamic Lines & Structured Evidence
- Added `src/mundialytics/statistical_core/dynamic_lines.py`.
- Added `dynamic_market_lines.csv` to the statistical matchday output.
- Generates dynamic over/under lines for goals, shots, shots on target, fouls, yellow cards, corners and player props.
- Supports match, team and player scopes instead of forcing one fixed line such as Over 2.5 goals.
- Adds structured evidence columns instead of free-form justifications: recent hit rate, similar-Elo hit rate, recent H2H hit rate, evidence tags, reason codes, data quality flags and value labels.
- Adds configurable recency cutoffs for H2H and similar-Elo evidence.
- Keeps corners as `not_available` unless reliable corner data exists.
- Adds report section for dynamic market lines and tests for structured evidence and goalkeeper attacking-prop guardrails.

## v0.46 - OddsPapi Historical Odds Backfill
- Added historical fixture planning, fetching, matching, raw odds backfill, snapshot odds, training features, and coverage audit scripts.
- Enforced leakage-safe pre-match snapshots before model training/backtesting.
- Added target-market filtering for 1x2, goals, corners, cards, shots, SOT, fouls, saves, and player props.

## v0.50.0 — Advanced Football Data Acquisition Layer

- Added a multi-provider advanced football data layer for xG, npxG, xA, shot quality, possession, progression, defensive actions, goalkeeper fields, player match stats and shot events.
- Added canonical contracts for `canonical_advanced_match_stats.csv`, `canonical_player_match_stats.csv` and `canonical_shot_events.csv`.
- Added best-effort FBref/soccerdata downloader, provider/manual CSV importer, Kaggle Understat CSV importer, StatsBomb Open Data advanced event importer, provider-priority merge, match enrichment and coverage audit scripts.
- Added leakage policy documentation: current-match advanced fields are post-match observations; only prior rolling features may be model inputs.
- Added compatibility data helpers so the ZIP remains importable as a standalone project snapshot.
- Added tests for the v0.50.0 advanced data layer.
