# Technical Memo — Basketball Lineup & Rotation Optimizer

**MSBC 5680 · Team Project, Track B** · Team: [names] · December 10, 2026

## 1. Decision problem

A college basketball coach makes two linked decisions every game. **Before the game**, the coach
decides which five players fit the opponent and how to split 200 player-minutes across the roster.
**During the game**, the plan breaks: players pick up fouls, get tired, or play more than planned,
and the coach has to decide whom to substitute next. Today these choices are made by feel. That
works for the starting five, but it is hard to weigh minutes limits, rest, role balance, foul
trouble and the end of the game all at once.

Our app helps the coach (the decision maker) make both decisions. The coach enters scouting
priorities for the opponent and roster restrictions, and gets back an optimal lineup, a full
rotation plan, and a re-optimized plan after any in-game update. The coach can override any
recommendation by locking, excluding, or editing what actually happened.

**Questions the app answers:** (1) Which five best fits this opponent, and how much does the
answer depend on the opponent? (2) How should minutes be spread over the game, given caps, rest and
roles? (3) After foul trouble, how should the rest of the game be re-planned, and what does it cost?
(4) How much do optimization and look-ahead add over simple coaching rules?

## 2. Data and assumptions

All data are **synthetic**, by design: real scouting grades are private, and the guidelines allow
motivated synthetic data. `data/roster.csv` contains 13 fictional players, which is a typical
college roster. Each player has role flags (ball handler, wing, big), 1–5 grades on six attributes
(shooting, shot creation, ball security, perimeter defense, interior defense, rebounding), and a
minutes cap of 12–34. The grades are built to create realistic specialists: a scoring guard who
defends poorly, a defensive guard who can't shoot, a rim-protecting center, a stretch forward.
`data/opponents.csv` defines four opponent styles. Each has attribute weights w_a (0–5) and a
"weakest-link" attribute, i.e. the skill the opponent attacks in your worst player.

Key assumptions: (i) the matchup score s_i = Σ_a w_a r_ia is an explainable **weighted scouting
score**, not a prediction of points or win probability; (ii) contributions are additive across
players, except for the weakest-link term; (iii) substitutions happen at the 10 NCAA media-timeout
boundaries, so each stint is 4 minutes; (iv) the opponent's lineup is summarized by one profile per
game.

## 3. Mathematical formulation

**Sets and parameters.** Players i ∈ I (|I| = 13); stints s ∈ S = {1,…,10} of L = 4 minutes;
ratings r_ia; weights w_a; key attribute k with weight κ; role flags h_i, g_i, b_i (handler, wing,
big); role bounds H, G, B_min, B_max; minutes cap m̄_i; rest limit K; substitution penalty λ;
stint weights ω_s (1.0, or the closing weight for the final two stints).

**Model A: single lineup.** Decision: x_i = 1 if player i is in the five. Auxiliary: z = the
lowest key-attribute rating on the floor.

  max Σ_i s_i x_i + κ z
  s.t. Σ_i x_i = 5; Σ h_i x_i ≥ H; Σ g_i x_i ≥ G; B_min ≤ Σ b_i x_i ≤ B_max;
  z ≤ r_ik + 5(1 − x_i) ∀i; x_i = 0 (unavailable or excluded); x_i = 1 (locked); x_i ∈ {0,1}.

Because the objective rewards z, z rises to the smallest r_ik among the chosen players. This is a
linear max-min that makes the lineup more than a top-5 sort: one bad defender can't be hidden. Two
alternatives are found by re-solving with no-good cuts Σ_{i∈L*} x_i ≤ 4.

**Model B: rotation.** Decisions: x_is = 1 if player i is on the floor in stint s; y_is ≥ 0 counts
a check-in; z_s = the weakest link in stint s.

  max Σ_s ω_s (Σ_i s_i x_is + κ z_s) − λ Σ_i Σ_{s∈S'} y_is
  s.t. Σ_i x_is = 5 and the role constraints, for every s
  z_s ≤ r_ik + 5(1 − x_is) ∀i,s
  L Σ_s x_is ≤ m̄_i (and ≥ the minimum minutes, if set) ∀i
  Σ_{t=s}^{s+K} x_it ≤ K for every window inside one half (rest; K = 3 means at most 12 straight minutes)
  y_is ≥ x_is − x_i,s−1 for s ∈ S' (all stints except the opening tip and the start of the second half)
  x_is ∈ {0,1}, 0 ≤ y_is ≤ 1.

Since λ > 0 penalizes y, each y_is equals 1 exactly when player i checks in. ω_s > 1 at the end of
the game makes the model save minutes so the best players can close.

**Re-optimization.** At stint c, x_is is fixed to what actually happened for s < c, and the minutes
cap becomes max(m̄_i, minutes already played). A foul-trouble policy adds x_is = 0 for future
stints: 5 fouls means fouled out; 2+ fouls sits the rest of the first half; 4 fouls means available
only for the last 8 minutes. These are coach-editable policies, not physical limits.

## 4. Implementation

`model.py` builds both models in **gurobipy**. `app.py` (Streamlit) calls the backend on every
input change, so nothing is hard-coded. The app shows solver status, objective and solve time
next to every recommendation. If Gurobi returns INFEASIBLE, the app shows no plan. Instead it calls
`computeIIS()` and lists the conflicting rules in plain English (e.g. "minimum ball handlers" plus
four "unavailable" constraints). Model B has about 250 variables and 400 constraints, so it fits the
free pip license and solves in well under a second.

## 5. Verification

1. **Exact benchmark:** Model A's optimum equals brute-force enumeration of all C(13,5) = 1,287
   lineups (865 feasible) for all four opponents and with locks/exclusions. The app runs this
   check live (tab ②).
2. **Independent rule checker:** `check_rotation()` re-checks every business rule without the
   solver: five per stint, roles, caps, rest, availability, fouls, unchanged history. It is run on
   every optimal, greedy, and re-optimized plan.
3. **Objective recomputation:** the plan's value, recomputed in plain Python, matches Gurobi's
   objective exactly.
4. **Property tests** (`tests/`, 8 tests): the optimum is never worse than the greedy benchmark;
   substitutions never increase as λ increases (this follows from optimality); re-optimization
   preserves history; deliberately infeasible inputs return INFEASIBLE with the right IIS.
5. **Reasonableness:** against "Big & Physical" the model starts the rim protector and a big wing,
   and gives the best pure shooter no minutes. That is a direct, explainable result of the
   weights (shooting weight 2, interior defense weight 5), and it is exactly the kind of result
   a coach should question by adjusting the weights.

## 6. Scenarios and results

**S1: Does the opponent matter?** Model A gives three different optimal lineups for the four
opponents. "Balanced" and "Pace & Space" share one. Scoring each optimal lineup against every
opponent (tab ⑤) shows the cost of a one-size-fits-all lineup. Playing the Pace & Space/Balanced
lineup against Big & Physical scores 238 vs. 262, 9% worse. The Pressure lineup does 13% worse.
Against the **"best-talent five" benchmark** (the five highest total ratings, ignoring the
opponent), the optimal lineup gains +4.0% (Big & Physical), +3.7% (Pace & Space), +4.5% (Pressure)
and +0.4% (Balanced). Matchup-specific selection matters most against extreme opponents.

**S2: Optimal rotation vs. greedy coaching.** The greedy benchmark plays the best eligible five
each stint with no look-ahead. The optimal rotation beats it for every opponent:

| Opponent | Optimal obj. | Greedy obj. | Gain | Subs (opt / greedy) |
|---|---|---|---|---|
| Big & Physical | 2742 | 2682 | +2.2% | 11 / 18 |
| Pace & Space | 2976 | 2923 | +1.8% | 11 / 18 |
| Full-Court Pressure | 2942 | 2877 | +2.3% | 12 / 17 |
| Balanced | 2947 | 2894 | +1.8% | 12 / 18 |

The gain comes from timing. Greedy spends its stars early and has to close with whoever is left,
while the optimal plan schedules rest so the best matchup five is on the floor for the heavily
weighted final 8 minutes. It also uses about 35% fewer substitutions.

**S3: Continuity trade-off (λ).** Against Big & Physical, raising λ from 0 to 1 cuts
substitutions from 21 to 12 with **no** loss in matchup value (2765). At λ = 8, substitutions fall
to 10 for a loss of only 7 points (0.25%). Many substitutions add nothing, so a coach who values
continuity gives up almost no matchup value.

**S4: Foul trouble (live re-optimization).** At halftime the star guard has 4 fouls, so the policy
keeps him out until the final 8 minutes. The pregame plan is now infeasible: it had him playing
stints 6 and 8. Re-optimizing the second half scores 1497 vs. the original plan's 1503 (−0.4%),
moves the defensive guard and backup point guard into his minutes, and keeps him in the closing
five. A greedy re-plan from the same state scores 1472 (−2.1%).

**Managerial takeaways.** (1) Tailor the lineup when the opponent has an extreme style; against
balanced teams, your best players are close to optimal. (2) Plan rest with the ending in mind;
look-ahead is worth about 2% of matchup value over "best available now." (3) Most substitutions
are unnecessary; a moderate continuity penalty is close to free. (4) Foul trouble is cheap to
absorb when you re-plan the whole remaining game instead of only the next substitution.

## 7. Limitations and future work

The score reflects coaching priorities, not predicted points, so results are only as good as the
grades and weights. Sensitivity sliders exist for this reason. The model assumes additive player
value (no chemistry), one opponent profile per game, and fixed 4-minute stints. It ignores fatigue
within a stint, the score margin, and end-of-game situations (fouling, timeouts). Next steps:
reconstruct real lineups from play-by-play data; estimate opponent-adjusted ratings with
regularized regression; add player-pair interaction terms (linearized products x_i x_j);
use stochastic or robust versions for uncertain opponent lineups; and pilot with coaching staff.
