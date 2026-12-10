# Technical Memo — Basketball Lineup & Rotation Optimizer

**MSBC 5680 · Team Project, Track B** · Team: [names] · December 10, 2026

## 1. Decision problem

A college basketball coach makes two linked decisions every game. **Before the game**, the coach
decides which five players fit the opponent and how to split 200 player-minutes across the roster.
**During the game**, the plan breaks: players pick up fouls or play more than planned, and the coach
has to decide whom to use next. These choices are usually made by feel, and it is hard to weigh
minutes limits, rest, role balance, foul trouble and the end of the game all at once.

We built the tool for Colorado's men's basketball staff, using real 2025-26 data for Colorado and
five Big 12 opponents. The coach enters opponent priorities and roster restrictions, and gets back
an optimal lineup, a full rotation plan, and a re-optimized plan after any in-game update. The coach
can override any recommendation by locking or excluding players, editing ratings, or recording what
actually happened.

**Questions:** (1) Which five best fits a given opponent, and how different is it from the five
the coach actually used most? (2) How should minutes be split over a game, given caps, rest and
roles, and how does that compare with the coach's real minutes split? (3) After foul trouble, how
should the rest of the game be re-planned, and what does it cost?

## 2. Data and assumptions

**Players:** box-score totals for Colorado's 2025-26 season (17-16, 33 games) from ESPN. We keep the
11 players with at least 100 minutes. `scripts/build_data.py` reproducibly converts the stats into
1–5 grades on six attributes. First, every rate is shrunk toward the team average (a prior of 200
minutes, 30 three-point attempts, 20 free throws, 30 possessions), so low-minute players aren't
graded on a handful of plays. Then the stats are combined and turned into a within-team percentile,
with grade = round(1 + 4·percentile):

| Attribute | Box-score basis |
|---|---|
| Shooting | 50% shrunk 3P%, 30% 3PA per 40, 20% shrunk FT% |
| Shot creation | 60% points per 40, 40% assists per 40 |
| Ball security | shrunk turnover rate TO/(FGA + 0.44·FTA + TO), reversed |
| Perimeter D | steals per 40 (weak proxy, see §7) |
| Interior D | blocks per 40 |
| Rebounding | rebounds per 40 |

Roles come from position plus usage. Guards with ≥ 3 assists per 40 are handlers. Other guards, and
forwards with ≥ 4 three-point attempts per 40, are wings. Centers, and forwards with ≥ 7.5 rebounds
per 40, are bigs. A player's minutes cap is his 2025-26 minutes per game + 4 (at most 36).

**Opponents:** 2025-26 team totals for Houston, Iowa State, Arizona, BYU and Texas Tech, plus a
neutral "Big 12 average." Each weight says how much one of *our* attributes matters against that
team. It is set from the opponent's style relative to the five-team average, using
w = clip(3 + 1.5z, 1, 5):

| Our attribute | Driven by opponent's |
|---|---|
| Perimeter D | three-point attempt share |
| Interior D | free-throw rate and two-point attempt share |
| Rebounding | offensive rebound rate |
| Ball security | steals per game |
| Shooting | blocks per game (beat rim protection from outside) |

Shot creation is fixed at 3. The weakest-link attribute is the opponent's highest-weighted
defensive need. For example, Texas Tech takes 48% of its shots from three, so perimeter D gets
weight 5; Arizona takes only 27% from three, so interior D and rebounding get weight 5.

**Assumptions:** (i) the score s_i = Σ_a w_a r_ia is an explainable **scouting score**, not a
prediction of points or win probability; (ii) player value is additive except for the weakest-link
term; (iii) substitutions happen at the 10 NCAA media-timeout boundaries (4-minute stints);
(iv) each opponent is summarized by one season-level profile.

## 3. Mathematical formulation

**Sets and parameters.** Players i ∈ I (|I| = 11); stints s ∈ S = {1,…,10} of L = 4 minutes;
grades r_ia; weights w_a; key attribute k with weight κ; role flags h_i, g_i, b_i (handler, wing,
big); role bounds H, G, B_min, B_max; minutes cap m̄_i; rest limit K; substitution penalty λ;
stint weights ω_s (1.0, or 1.5 for the final two stints).

**Model A: single lineup.** Decision: x_i = 1 if player i is in the five. Auxiliary: z = the
lowest key-attribute grade on the floor.

  max Σ_i s_i x_i + κ z
  s.t. Σ_i x_i = 5; Σ h_i x_i ≥ H; Σ g_i x_i ≥ G; B_min ≤ Σ b_i x_i ≤ B_max;
  z ≤ r_ik + 5(1 − x_i) ∀i; x_i = 0 (unavailable or excluded); x_i = 1 (locked); x_i ∈ {0,1}.

Because the objective rewards z, it rises to the smallest r_ik among the chosen players. This is a
linear max-min, so the model can't hide one bad defender. Two alternatives are found by re-solving
with no-good cuts Σ_{i∈L*} x_i ≤ 4.

**Model B: rotation.** Decisions: x_is = 1 if player i plays stint s; y_is ≥ 0 counts check-ins;
z_s = the weakest link in stint s.

  max Σ_s ω_s (Σ_i s_i x_is + κ z_s) − λ Σ_i Σ_{s∈S'} y_is
  s.t. Σ_i x_is = 5 and the role constraints, for every s
  z_s ≤ r_ik + 5(1 − x_is) ∀i,s
  L Σ_s x_is ≤ m̄_i ∀i
  Σ_{t=s}^{s+K} x_it ≤ K for every window inside one half (rest; K = 3 means at most 12 straight minutes)
  y_is ≥ x_is − x_i,s−1 for s ∈ S' (all stints except the opening tip and the start of the second half)
  x_is ∈ {0,1}, 0 ≤ y_is ≤ 1.

With λ > 0, each y_is equals 1 exactly when player i checks in. The closing weight ω_s > 1 makes
the model save minutes so the best matchup five can finish the game.

**Re-optimization.** At stint c, x_is is fixed to what actually happened for s < c, and the cap
becomes max(m̄_i, minutes already played). A coach-editable foul policy adds x_is = 0 for future
stints: 5 fouls means out; 2+ fouls sits the rest of the first half; 4 fouls means available only
for the last 8 minutes.

## 4. Implementation

`model.py` builds both models in **gurobipy**. `app.py` (Streamlit, CU black-and-gold theme)
re-solves on every input change, so no results are hard-coded. Lineups are drawn on a half-court
graphic where the coach can also build their own five and compare it with the optimum. Rotations
appear as a stint-by-stint heatmap, alongside a chart of the coach's minutes vs. the optimal
minutes. Next to every recommendation the app shows solver status,
objective, and solve time. If Gurobi returns INFEASIBLE, the app shows no plan; it calls
`computeIIS()` and explains the conflicting rules (e.g. "minimum ball handlers" plus three
"unavailable" constraints). Model B has about 210 variables and 350 constraints and solves in well
under a second.

## 5. Verification

1. **Exact benchmark:** Model A's optimum equals brute-force enumeration of all C(11,5) = 462
   lineups (265 feasible) for all six opponents, and with locks/exclusions. The app runs this check
   live.
2. **Independent rule checker:** `check_rotation()` re-checks every business rule without the
   solver on every optimal, benchmark, and re-optimized plan.
3. **Objective recomputation:** the plan's value, recomputed in plain Python, matches Gurobi's
   objective.
4. **Tests** (`tests/`, 9 tests): the optimum is never worse than either benchmark; substitutions
   never increase as λ increases (this follows from optimality); re-optimization preserves history;
   infeasible inputs return INFEASIBLE with the right IIS; `build_data.py` regenerates the exact
   CSVs from the raw stats.
5. **Reasonableness:** every optimal lineup includes Colorado's two leading scorers (Johnson,
   Hargress). Against Arizona the model chooses rebounders (Dak, Michaeli); against Texas Tech it
   chooses perimeter defenders (Holland) and sits Dak (perimeter grade 1). It also flags a proxy
   problem: backup center Ifaola gets a perimeter-D grade of 5 because of his steal rate. A coach
   would correct that in the ratings editor (§7).

## 6. Scenarios and results

**Benchmarks (current practice).** (a) The coach's **five most-used players** in 2025-26
(Hargress, Johnson, Dak, Rancik, Sanders). (b) The coach's **actual minutes split**, rounded to
stints, with Gurobi then finding the *best possible* arrangement of those minutes. Because the
arrangement is already optimized, the gap measures only the value of re-allocating minutes. (c) A
**greedy** coach: the best eligible five each stint, with no look-ahead.

**S1: Lineup by opponent.** All scores are in scouting-score units, so the gains reflect our
weights, not proven wins.

| Opponent | Optimal five | Optimal | Coach's top five | Gain |
|---|---|---|---|---|
| Houston | Johnson, Hargress, Rancik, Dak, Inman | 307.0 | 281.5 | +9.1% |
| Iowa State | same as Houston | 311.0 | 287.0 | +8.4% |
| Arizona | Johnson, Hargress, Dak, Michaeli, Inman | 359.5 | 334.0 | +7.6% |
| BYU | Johnson, Hargress, Rancik, Michaeli, Inman | 324.5 | 298.5 | +8.7% |
| Texas Tech | Johnson, Hargress, Rancik, Michaeli, Holland | 250.0 | 220.0 | +13.6% |

The consistent change is replacing Sanders, a 17.9-minute guard with low shooting and perimeter-D
grades, with a better matchup fit. The opponent matters too: against Texas Tech, using the default
(Houston) lineup scores 237 vs. 250 (−5%), and the Arizona lineup scores 228 (−9%).

**S2: Rotation vs. the coach's minutes split.** The optimal plan beats the best arrangement of the
coach's real minutes by +4.7% (Houston), +4.6% (Iowa State), +3.3% (Arizona), +3.9% (BYU), +6.3%
(Texas Tech) and +4.1% (Big 12 average). Against Arizona the optimal plan cuts Sanders from 20 to 4
minutes and Malone from 12 to 0. Those minutes go to Rancik (+8), Johnson, Dak, Holland, Kossaras,
Michaeli and Inman (+4 each). The **greedy** coach can't finish a legal game against any opponent: by
stint 9 it has used up the handlers' minutes and rest allowance. Look-ahead is needed for
feasibility, not just for value.

**S3: Continuity (λ).** Against Houston, raising λ from 0 to 1 cuts substitutions from 16 to 13
with no loss in matchup value (3220). Above that the plan doesn't change, because 13 is the minimum
the rest rule and minutes caps allow. Extra substitutions are free to remove.

**S4: Foul trouble.** Against Houston, Johnson has 4 fouls at halftime, so the policy keeps him out
until the final 8 minutes. That makes the pregame plan invalid: it had him playing stints 6 and 8.
Re-optimizing the second half costs 3.8% of the remaining-game value (1772 → 1704). The new plan
keeps him in the closing five.

**Managerial takeaways.** (1) Redistribute the 4th–5th starter minutes based on matchup. The data
consistently prefer Inman, Michaeli or Holland over Sanders. (2) Tailor the lineup most against
extreme styles (Texas Tech's threes, Arizona's size). (3) Plan rest with the ending in mind; a
myopic "best five now" rule can't even complete the game. (4) Foul trouble is manageable when the
whole remaining game is re-planned.

## 7. Limitations and future work

Grades are percentile proxies from box scores, and the objective is a scouting score, so gains are
relative to our weights, not predicted points. Box scores measure perimeter defense poorly, since
steals reward gambling. Sample sizes are small for bench players even after shrinkage. The model
assumes additive value (no chemistry), one profile per opponent, and fixed 4-minute stints, and it
ignores score, fatigue within a stint, and end-game tactics. **Next step (train/test):** fit the
grades and weights on 2025-26 (training) and test whether recommended lineups outperform this season
(2026-27, test) using lineup plus-minus from play-by-play data. Further steps: opponent-adjusted
regularized ratings, player-pair interaction terms, and robust optimization over uncertain opponent
lineups.

**Sources.** ESPN team statistics pages, 2025-26 season (Colorado, Houston, Iowa State, Arizona,
BYU, Texas Tech); URLs in `data/raw/SOURCES.md`.
