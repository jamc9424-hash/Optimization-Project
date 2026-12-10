# AI-Use Statement

**Tools used:** Claude (Anthropic) for code generation, debugging, and drafting documentation;
[add any other tools the team used].

**What AI helped produce:** the first draft of the Gurobi backend (`model.py`), the Streamlit
interface (`app.py`), the data-preparation script that turns public 2025-26 ESPN box scores into
player grades and opponent weights (`scripts/build_data.py`), the verification tests, and first
drafts of the README, technical memo, and demo script.

**How the team verified the outputs:**
1. **Formulation review:** the team checked each constraint in `model.py` against the written
   formulation in the memo (decision variables, objective, constraints).
2. **Exact benchmark:** Model A's Gurobi optimum is compared with brute-force enumeration of all
   462 five-player lineups, for every opponent and with locks/exclusions (`tests/`).
3. **Independent feasibility check:** every rotation, including re-optimized ones, is re-checked by
   a rule checker that does not use the solver; the objective is recomputed from the plan.
4. **Status handling:** infeasible inputs were tested deliberately (e.g. no ball handlers available)
   to confirm the app reports `INFEASIBLE` and the conflicting rules instead of a recommendation.
5. **Data checks:** raw stats were spot-checked against the source pages (e.g. points = 2·FGM +
   3PM + FTM, rebounds = OR + DR), and a test confirms the build script reproduces the CSVs exactly.
6. **Reasonableness:** the team reviewed the grades and recommendations for basketball sense
   (e.g. rebounders against Arizona, perimeter defenders against Texas Tech) and documented where
   the box-score proxies fail (a backup center's perimeter-D grade driven by steals).

The team is responsible for the model, its assumptions, and the interpretation of results.
