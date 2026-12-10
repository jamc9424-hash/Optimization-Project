# Basketball Lineup & Rotation Optimizer

MSBC 5680 Optimization Modeling — Team Project, **Track B (Optimization Decision-Support App)**

A Streamlit app that helps a basketball coach (1) choose a matchup-specific five-player lineup and
(2) plan a full 40-minute rotation, then **re-optimize mid-game** after foul trouble or deviations
from the plan. Every recommendation is computed live by Gurobi binary integer programs in `model.py`.

An independent project inspired by CU basketball. Not affiliated with or endorsed by CU Athletics.
All player data are fictional.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py                                     # opens http://localhost:8501
python -m pytest -q                                      # verification tests (8)
```

`pip install gurobipy` includes a free size-limited license (≤2,000 variables/constraints), which
is enough for this app (the rotation model has ~250 variables and ~400 constraints). A full
academic license also works.

## What the app does

| Tab | Purpose |
|---|---|
| ① Roster | Edit ratings, roles, availability, minutes caps; lock/exclude players |
| ② Best lineup | Model A: optimal five + 2 alternatives, attribute breakdown, "best-talent" benchmark, enumeration check |
| ③ Rotation plan | Model B: 10 stints × 4 min, minutes, substitutions, greedy benchmark, rule checker |
| ④ Game update | Enter who actually played + fouls → re-optimize the rest of the game; changes highlighted |
| ⑤ Scenarios | Opponent cross-evaluation, substitution-penalty (λ) trade-off, optimal vs. greedy for all opponents |
| ⓘ Model | The formulation |

Sidebar inputs: opponent profile, attribute weights, weakest-link attribute and weight, role
rules, max consecutive stints, substitution penalty λ, closing-stint weight, foul policy.

Infeasible inputs (e.g. every ball handler unavailable) produce **no** recommendation; the app
shows the solver status and the conflicting rules from Gurobi's Irreducible Infeasible Subset.

## Repository layout

```
app.py              Streamlit interface (calls model.py on every change)
model.py            Gurobi models, benchmarks, independent rule checker
data/roster.csv     13 fictional players: roles, 1–5 ratings, minutes caps
data/opponents.csv  4 opponent profiles: attribute weights, weakest-link attribute
tests/              Verification tests (enumeration, rule checks, reoptimization)
docs/               Technical memo, AI-use statement, demo script
```

## Models (summary — full detail in `docs/technical_memo.md`)

**Model A (lineup):** `x_i ∈ {0,1}`. Maximize Σ s_i x_i + κ z, where s_i = Σ_a w_a r_ia is a
weighted scouting score and z is the weakest on-floor rating in the opponent's key attribute.
Constraints: exactly 5, role coverage, availability, locks/exclusions.

**Model B (rotation):** `x_is`, `y_is ∈ {0,1}` for 13 players × 10 stints. Maximize
Σ_s ω_s(Σ_i s_i x_is + κ z_s) − λ Σ y_is subject to 5 on the floor, roles every stint, minutes caps,
rest (≤ K consecutive stints within a half), substitution linking, fixed history and foul policy
when re-optimizing.

## Verification

* Model A optimum equals brute-force enumeration of all 1,287 lineups (every opponent; with locks).
* Every rotation is re-checked by `check_rotation()`, which does not use the solver.
* The objective is recomputed from the plan and compared with Gurobi's value.
* The optimal rotation is never worse than the greedy benchmark; reoptimization preserves history.

## Roadmap (future work)

Real data (play-by-play lineup reconstruction), opponent-adjusted learned player ratings,
player-pair interaction terms, uncertainty in opponent lineups, and staff review. See the memo.
