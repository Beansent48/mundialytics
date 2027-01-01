# Event data: what free sources exist, and what they are worth

Measured 2026-10-19. Build the table with
`scripts/event_data/build_wyscout_features.py`, score it with
`scripts/experiment_event_value.py`.

## The question

The engine has never had event data. The foundation carries goals, shots, shots
on target, corners, fouls, cards and half-time goals, plus Understat xG — so
shot volume and shot quality are covered, but nothing in the chain knows **where
the ball was or how it got there**. Paid feeds (StatsBomb, Opta) are
enterprise-only. The question was whether anything free exists and whether it
would be worth paying for if it did not.

## What is actually free

Two releases, both historical. Checked against their own manifests, not blog
summaries.

| source | coverage | size | licence |
|---|---|---|---|
| **Wyscout / Pappalardo et al. 2019** | all 5 big leagues, 2017/18: **1,826** league matches, ~3.07M events | 77 MB zipped, 921 MB unzipped | **CC BY 4.0** (commercial use allowed, attribution required) |
| **StatsBomb Open Data** | 2015/16 only for the big 5, and not all of it: PL 380, La Liga 380, Serie A 380, Ligue 1 377, **Bundesliga 34** | per-match JSON | non-commercial, attribution |

Read off `competitions.json`, StatsBomb's other 17 La Liga seasons are the Messi
release — **35 matches each, Barcelona only**, not league seasons. Same for
Bundesliga 2023/24 (34). So its usable league coverage is four seasons' worth of
one season.

**There is no free live event feed.** Searched for one specifically.
`football-data.org` has the most stable free tier but is results-level;
API-Football caps the free tier at 100 requests/day; OpenLigaDB is Germany only.
So free event data can answer "would this help?" and can never serve a
prediction.

Wyscout was used here: wider coverage, one download, and the licence that does
not foreclose anything later.

## The join: 1,826 / 1,826, no hand-written aliases

Wyscout team names do not match the foundation's football-data style
(`Celta de Vigo` vs `celta`), so names are not the key:

1. **(competition, date, score)** where unique → **1,434** matched, no names at all.
2. A name map is **learned** from those pairs (98 teams, all of them), then the
   remaining **392** are resolved on (competition, date ±1 day, mapped names).
   Those 392 are same-date same-score collisions, almost all on final matchdays
   where ten matches kick off together.

Total **1,826 / 1,826 (100%)**, and 3,652 / 3,652 team-match feature rows carry
a foundation `match_id`. The ±1 day window is for kickoff timezone slips.

The coordinate convention is **asserted, not assumed**: Wyscout `x` runs 0–100
from the acting team's own goal, so shots must cluster high. Mean shot `x` per
league: 84.9, 85.2, 84.6, 85.1, 84.4. If that ever flips, every feature flips
with it and the build fails loudly.

## The result

Baseline = what the chain already sees as rolling form: goals, shots, SoT,
corners, **xG, npxG and open-play xG**. xG is in the baseline deliberately —
leaving it out would let an event feature win on information the engine already
has. 1,499 modellable matches after a 6-matchday warm-up, four expanding
within-season splits, one feature added at a time at the baseline's own best
regularization (C = 0.02, baseline log loss 1.00237).

| feature | Δ log loss | splits better |
|---|---|---|
| **`pass_into_f3`** — accurate passes into the final third | **−0.00164** | **3/4** |
| **`deep_completion`** — accurate passes ending within ~17m of goal | **−0.00102** | **3/4** |
| **`prog_dist`** — forward distance of accurate passes | **−0.00062** | **3/4** |
| `touch_f3_share` — share of touches in the final third | +0.00039 | 0/4 |
| `pass_acc_opp_half` | +0.00217 | 2/4 |
| `def_act_high` — defensive actions in the attacking 60% | +0.00027 | 2/4 |
| `ppda` — opponent passes per high defensive action | +0.00002 | 1/4 |
| **noise control** — a standard normal column | **+0.00002** | 2/4 |
| all seven at once | +0.00345 | 1/4 |

**Progression carries information. Pressing does not** — `ppda` equals the noise
floor to five decimals. The three that work are 30–80× that floor, which is the
only reason a gain of 0.0016 can be believed: without the control it could not
be told from the cost of a free parameter.

Two traps this ran into, both worth keeping:

* **All seven at once is worse in 0 of 4 splits** (+0.00345), while in sample
  `pass_into_f3` draws the largest weight of all fourteen features. Seven new
  coefficients on ~800 training matches overfit. The first reading of this
  experiment was "event data makes it worse", and it was wrong — the signal was
  there and the dimensionality hid it.
* **Heavier regularization helps the baseline monotonically** (C from 1.0 down
  to 0.02), so the comparison has to be made at the baseline's own optimum or
  the added feature is scored against a handicapped reference.

## Why this is not a deployment

* **One season, four within-season splits.** This project ships on 5 of 6
  seasons. 3 of 4 inside one season is an indication.
* **The baseline is a weak proxy.** This logistic sits at log loss 1.00 where
  the deployed engine is at **0.9846**. A feature can add information to a weak
  model and nothing to a strong one, and the engine already has MLE strengths,
  an xG-rate predictor, squad value, a market level and walk-forward form — any
  of which may already carry progression indirectly.
* **There is no live source.** Even a clean 6/6 could not be served.

## What it is actually worth

A buying specification. If event data is ever paid for, the thing to pay for is
**ball progression into the final third** — passes into it, passes completed
near the box, forward distance — and *not* pressing metrics, which measured as
indistinguishable from random noise here. That is the opposite of how the
category is usually marketed, and it was measured with this project's own
walk-forward discipline rather than assumed.

## Attribution

Pappalardo, L., Cintia, P., Rossi, A. et al. *A public data set of
spatio-temporal match events in soccer competitions.* Scientific Data 6, 236
(2019). CC BY 4.0. The raw data lives in `data/external/wyscout_2017_18/`
(gitignored, 921 MB) and is rebuilt by the build script.
