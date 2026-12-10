# Basketball Lineup & Rotation Optimizer

MSBC 5680 Optimization Modeling — Team Project, **Track B (Optimization Decision-Support App)**

A Streamlit app that helps a basketball coach (1) choose a matchup-specific five-player lineup and
(2) plan a full 40-minute rotation, then **re-optimize mid-game** after foul trouble or deviations
from the plan. Every recommendation is computed live by Gurobi binary integer programs in `model.py`.

Built on **real 2025-26 public box-score data** for Colorado men's basketball and five Big 12
opponents (Houston, Iowa State, Arizona, BYU, Texas Tech). An independent student project, not
affiliated with or endorsed by CU Athletics.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py                                     # opens http://localhost:8501
python -m pytest -q                                      # verification tests (9)
```

`pip install gurobipy` includes a free size-limited license (≤2,000 variables/constraints), which
is enough for this app (the rotation model has ~210 variables and ~350 constraints). With an
academic license, install the gurobipy major version that matches it (pinned to 13.x here).

To rebuild the model inputs from the raw stats: `python scripts/build_data.py`.

## What the app does

| Tab | Purpose |
|---|---|
| ① Roster | Edit ratings, roles, availability, minutes caps; lock/exclude players |
| ② Best lineup | Model A: optimal five on a CU-themed court, **pick-your-own-five** comparison, 2 alternatives, attribute breakdown, coach's most-used five benchmark, enumeration check |
| ③ Rotation plan | Model B: 10 stints × 4 min. Sub-tabs: game-plan heatmap, coach vs. optimal minutes chart, starting/closing fives on court, benchmarks (coach's real minutes, greedy), verification |
| ④ Game update | Enter who actually played + fouls → re-optimize the rest of the game; changes highlighted |
| ⑤ Scenarios | Opponent cross-evaluation, substitution-penalty (λ) trade-off, optimal vs. coach's minutes for all opponents |
| ⓘ Model | The formulation |

Sidebar inputs: opponent profile, attribute weights, weakest-link attribute and weight, role
rules, max consecutive stints, substitution penalty λ, closing-stint weight, foul policy.

Infeasible inputs (e.g. every ball handler unavailable) produce **no** recommendation; the app
shows the solver status and the conflicting rules from Gurobi's Irreducible Infeasible Subset.

## Repository layout

```
app.py              Streamlit interface (calls model.py on every change)
court.py            CU-themed half-court SVG used to display lineups
viz.py              Rotation heatmap (HTML) and Vega-Lite chart specs
.streamlit/         Black-and-gold app theme
assets/             CU logo (cu_logo.png) shown in the header
model.py            Gurobi models, benchmarks, independent rule checker
data/raw/           Raw 2025-26 ESPN box-score totals + SOURCES.md
scripts/build_data.py  Converts raw stats → roster.csv and opponents.csv (reproducible)
data/roster.csv     11 Colorado players (100+ min): roles, stat-derived 1–5 grades, caps, actual MPG
data/opponents.csv  5 Big 12 opponents + league-average profile: attribute weights from team stats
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

* Model A optimum equals brute-force enumeration of all 462 lineups (every opponent; with locks).
* Every rotation is re-checked by `check_rotation()`, which does not use the solver.
* The objective is recomputed from the plan and compared with Gurobi's value.
* The optimal rotation is never worse than the benchmarks; reoptimization preserves history.
* `build_data.py` regenerates exactly the committed CSVs from the raw data.

## Roadmap (future work)

Train on 2025-26, test on 2026-27 with play-by-play lineup data; opponent-adjusted learned ratings,
player-pair interaction terms, uncertainty in opponent lineups, and staff review. See the memo.
