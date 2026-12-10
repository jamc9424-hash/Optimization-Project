# AI-Use Statement

**Tools used:** Claude (Anthropic) for code generation, debugging, and drafting documentation;
[add any other tools the team used].

**What AI helped produce:** the first draft of the Gurobi backend (`model.py`), the Streamlit
interface (`app.py`), the fictional roster and opponent data, the verification tests, and first
drafts of the README, technical memo, and demo script.

**How the team verified the outputs:**
1. **Formulation review:** the team checked each constraint in `model.py` against the written
   formulation in the memo (decision variables, objective, constraints).
2. **Exact benchmark:** Model A's Gurobi optimum is compared with brute-force enumeration of all
   1,287 five-player lineups, for every opponent and with locks/exclusions (`tests/`).
3. **Independent feasibility check:** every rotation, including re-optimized ones, is re-checked by
   a rule checker that does not use the solver; the objective is recomputed from the plan.
4. **Status handling:** infeasible inputs were tested deliberately (e.g. no ball handlers available)
   to confirm the app reports `INFEASIBLE` and the conflicting rules instead of a recommendation.
5. **Reasonableness:** the team reviewed recommended lineups and rotations for basketball sense
   (e.g. a rim protector against the "Big & Physical" opponent, stars available to close games).

The team is responsible for the model, its assumptions, and the interpretation of results.
