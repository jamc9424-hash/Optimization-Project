"""Optimization backend for the Basketball Lineup & Rotation decision-support app.

Two Gurobi models (both binary integer programs):

  Model A - Single lineup:   choose the best 5 players for a given opponent.
  Model B - Rotation plan:   choose who is on the floor in each of 10 four-minute
                             stints (one per NCAA media-timeout segment), subject to
                             minutes caps, rest rules, role coverage and foul trouble.

Plus two benchmarks and an independent checker used for verification:
  * enumerate_lineups()  - brute-force all 5-player lineups (exact check for Model A)
  * greedy_rotation()    - "best available five each stint, no look-ahead" policy
  * check_rotation()     - re-checks every business rule on any plan, solver-free
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
import gurobipy as gp
from gurobipy import GRB

DATA_DIR = Path(__file__).parent / "data"

ATTRS = ["shooting", "creation", "ball_security", "perimeter_d", "interior_d", "rebounding"]
ATTR_LABELS = {
    "shooting": "Shooting",
    "creation": "Shot creation",
    "ball_security": "Ball security",
    "perimeter_d": "Perimeter D",
    "interior_d": "Interior D",
    "rebounding": "Rebounding",
}
ROLES = ["handler", "wing", "big"]
TOL = 1e-6


# --------------------------------------------------------------------------- data
def load_roster(path: Path | str = DATA_DIR / "roster.csv") -> pd.DataFrame:
    df = pd.read_csv(path)
    df["available"] = True
    df["min_minutes"] = 0
    return df


def load_opponents(path: Path | str = DATA_DIR / "opponents.csv") -> pd.DataFrame:
    return pd.read_csv(path)


def opponent_profile(opponents: pd.DataFrame, name: str) -> tuple[dict, str, float]:
    row = opponents.set_index("opponent").loc[name]
    return {a: float(row[a]) for a in ATTRS}, str(row["key_attribute"]), float(row["key_weight"])


def matchup_scores(roster: pd.DataFrame, weights: dict) -> pd.Series:
    """Player matchup score s_i = sum_a w_a * r_ia (a weighted scouting score, not points)."""
    s = sum(roster[a] * weights[a] for a in ATTRS)
    return pd.Series(s.values, index=roster["player"].values, dtype=float)


# --------------------------------------------------------------------- settings
@dataclass
class RoleRules:
    min_handlers: int = 1
    min_wings: int = 0
    min_bigs: int = 1
    max_bigs: int = 2


@dataclass
class Matchup:
    weights: dict
    key_attr: str
    key_weight: float  # weight on the lineup's WEAKEST rating in key_attr ("weakest link")


@dataclass
class RotationSettings:
    n_stints: int = 10
    stint_minutes: int = 4
    max_consecutive: int = 3      # max stints in a row within a half (3 = 12 minutes)
    sub_penalty: float = 2.0      # lambda: penalty per player checking in (continuity)
    closing_weight: float = 1.5   # weight on the final stints vs. 1.0 elsewhere
    closing_stints: int = 2
    foul_policy: bool = True

    @property
    def half_end(self) -> int:
        return self.n_stints // 2

    def stint_weights(self) -> dict:
        return {s: (self.closing_weight if s > self.n_stints - self.closing_stints else 1.0)
                for s in range(1, self.n_stints + 1)}

    def half_of(self, s: int) -> int:
        return 1 if s <= self.half_end else 2

    def sub_stints(self, current: int = 1) -> list[int]:
        """Stints where a check-in counts as a substitution (not the opening tip, not halftime)."""
        return [s for s in range(max(2, current), self.n_stints + 1) if s != self.half_end + 1]


def _status_text(code: int) -> str:
    return {GRB.OPTIMAL: "OPTIMAL", GRB.INFEASIBLE: "INFEASIBLE",
            GRB.INF_OR_UNBD: "INFEASIBLE", GRB.UNBOUNDED: "UNBOUNDED",
            GRB.TIME_LIMIT: "TIME_LIMIT"}.get(code, f"STATUS_{code}")


def _solve(m) -> tuple[str, list[str]]:
    """Optimize; on infeasibility compute an IIS so the app can explain the conflict."""
    m.setParam("TimeLimit", 30)
    m.optimize()
    if m.Status == GRB.INF_OR_UNBD:
        m.setParam("DualReductions", 0)
        m.optimize()
    iis = []
    if m.Status == GRB.INFEASIBLE:
        try:
            m.computeIIS()
            iis = [c.ConstrName for c in m.getConstrs() if c.IISConstr]
        except Exception:  # IIS is a diagnostic only
            iis = []
    return _status_text(m.Status), iis


def _n(text: str) -> str:
    """Gurobi-safe constraint/variable name (no spaces or colons)."""
    return text.replace(" ", "_").replace(":", "")


def _new_model(name: str):
    m = gp.Model(name)
    m.setParam("OutputFlag", 0)
    return m


# ===================================================================== MODEL A
@dataclass
class LineupResult:
    status: str
    lineup: list = field(default_factory=list)
    objective: float | None = None
    base_score: float | None = None
    key_min: float | None = None
    iis: list = field(default_factory=list)
    runtime: float = 0.0

    @property
    def ok(self) -> bool:
        return self.status == "OPTIMAL"


def solve_lineup(roster: pd.DataFrame, mu: Matchup, rules: RoleRules,
                 locked=(), excluded=(), cut_lineups=(), unavailable=()) -> LineupResult:
    """Model A.

    max  sum_i s_i x_i + kappa * z
    s.t. sum_i x_i = 5
         role coverage (handlers, wings, bigs)
         z <= r_i,key + 5 (1 - x_i)        for all i   (z = weakest key rating on floor)
         x_i = 0 unavailable/excluded,  x_i = 1 locked
         sum_{i in L} x_i <= 4              for previously found lineups L (top-k)
    """
    players = list(roster["player"])
    r = roster.set_index("player")
    s = matchup_scores(roster, mu.weights)
    unavailable = set(unavailable) | set(r.index[~r["available"].astype(bool)])

    m = _new_model("lineup")
    x = {p: m.addVar(vtype=GRB.BINARY, name=_n(f"x[{p}]")) for p in players}
    z = m.addVar(lb=0.0, ub=5.0, name="z_weakest")

    m.addConstr(gp.quicksum(x.values()) == 5, name="five_on_floor")
    _role_constraints(m, {p: x[p] for p in players}, r, rules, tag="")
    for p in players:
        if p in unavailable:
            m.addConstr(x[p] == 0, name=_n(f"unavailable[{p}]"))
        if p in excluded:
            m.addConstr(x[p] == 0, name=_n(f"coach_excludes[{p}]"))
        if p in locked:
            m.addConstr(x[p] == 1, name=_n(f"coach_locks[{p}]"))
        m.addConstr(z <= float(r.at[p, mu.key_attr]) + 5 * (1 - x[p]), name=_n(f"weakest_link[{p}]"))
    for k, lineup in enumerate(cut_lineups):
        m.addConstr(gp.quicksum(x[p] for p in lineup) <= 4, name=_n(f"not_lineup_{k + 1}"))

    m.setObjective(gp.quicksum(s[p] * x[p] for p in players) + mu.key_weight * z, GRB.MAXIMIZE)
    status, iis = _solve(m)
    res = LineupResult(status=status, iis=iis, runtime=m.Runtime)
    if res.ok:
        res.lineup = [p for p in players if x[p].X > 0.5]
        res.objective = m.ObjVal
        res.base_score = float(s[res.lineup].sum())
        res.key_min = float(r.loc[res.lineup, mu.key_attr].min())
    return res


def _role_constraints(m, xs: dict, r: pd.DataFrame, rules: RoleRules, tag: str):
    ps = list(xs)
    m.addConstr(gp.quicksum(int(r.at[p, "handler"]) * xs[p] for p in ps) >= rules.min_handlers,
                name=_n(f"min_handlers{tag}"))
    m.addConstr(gp.quicksum(int(r.at[p, "wing"]) * xs[p] for p in ps) >= rules.min_wings,
                name=_n(f"min_wings{tag}"))
    m.addConstr(gp.quicksum(int(r.at[p, "big"]) * xs[p] for p in ps) >= rules.min_bigs,
                name=_n(f"min_bigs{tag}"))
    m.addConstr(gp.quicksum(int(r.at[p, "big"]) * xs[p] for p in ps) <= rules.max_bigs,
                name=_n(f"max_bigs{tag}"))


def top_lineups(roster, mu, rules, k=3, locked=(), excluded=()) -> list[LineupResult]:
    """Best k distinct lineups via repeated solves with 'no-good' cuts."""
    out, cuts = [], []
    for _ in range(k):
        res = solve_lineup(roster, mu, rules, locked, excluded, cut_lineups=cuts)
        if not res.ok:
            if not out:
                out.append(res)
            break
        out.append(res)
        cuts.append(res.lineup)
    return out


def lineup_value(lineup, roster, mu) -> float:
    r = roster.set_index("player")
    s = matchup_scores(roster, mu.weights)
    return float(s[list(lineup)].sum() + mu.key_weight * r.loc[list(lineup), mu.key_attr].min())


def lineup_violations(lineup, roster, rules, locked=(), excluded=()) -> list[str]:
    r = roster.set_index("player")
    L = list(lineup)
    v = []
    if len(L) != 5:
        v.append(f"{len(L)} players instead of 5")
    if r.loc[L, "handler"].sum() < rules.min_handlers:
        v.append("too few ball handlers")
    if r.loc[L, "wing"].sum() < rules.min_wings:
        v.append("too few wings")
    if r.loc[L, "big"].sum() < rules.min_bigs:
        v.append("too few bigs")
    if r.loc[L, "big"].sum() > rules.max_bigs:
        v.append("too many bigs")
    for p in L:
        if not bool(r.at[p, "available"]):
            v.append(f"{p} unavailable")
        if p in excluded:
            v.append(f"{p} excluded by coach")
    for p in locked:
        if p not in L:
            v.append(f"locked player {p} missing")
    return v


def enumerate_lineups(roster, mu, rules, locked=(), excluded=()) -> pd.DataFrame:
    """Brute-force benchmark: score every feasible 5-player lineup (independent of Gurobi)."""
    names = list(roster["player"])
    s = matchup_scores(roster, mu.weights).values
    key = roster[mu.key_attr].to_numpy(float)
    hd, wg, bg = (roster[c].to_numpy(int) for c in ("handler", "wing", "big"))
    ok = roster["available"].astype(bool).to_numpy() & ~roster["player"].isin(list(excluded)).to_numpy()
    lock_idx = {i for i, p in enumerate(names) if p in set(locked)}
    rows = []
    for c in itertools.combinations(range(len(names)), 5):
        c = list(c)
        if not ok[c].all() or not lock_idx <= set(c):
            continue
        if hd[c].sum() < rules.min_handlers or wg[c].sum() < rules.min_wings:
            continue
        if not rules.min_bigs <= bg[c].sum() <= rules.max_bigs:
            continue
        rows.append({"lineup": tuple(names[i] for i in c),
                     "value": float(s[c].sum() + mu.key_weight * key[c].min())})
    df = pd.DataFrame(rows, columns=["lineup", "value"])
    return df.sort_values("value", ascending=False, ignore_index=True)


def coach_lineup(roster) -> list:
    """Benchmark 'current practice': the coach's five most-used available players in 2025-26
    (highest actual minutes per game). Falls back to total rating if no minutes data."""
    r = roster[roster["available"].astype(bool)].copy()
    key = "actual_mpg" if "actual_mpg" in r else None
    if key is None:
        r["actual_mpg"] = r[ATTRS].sum(axis=1)
    return list(r.sort_values("actual_mpg", ascending=False)["player"].head(5))


def coach_minutes_stints(roster, st: "RotationSettings", excluded=()) -> dict:
    """Coach's actual 2025-26 minutes distribution, rounded to whole stints (largest remainder)
    so the team total is exactly 5 * n_stints."""
    r = roster[roster["available"].astype(bool) & ~roster["player"].isin(list(excluded))]
    mpg = r.set_index("player")["actual_mpg"].astype(float)
    target = mpg / mpg.sum() * 5 * st.n_stints
    base = target.astype(int)
    left = 5 * st.n_stints - int(base.sum())
    extra = (target - base).sort_values(ascending=False).index[:left]
    base[extra] += 1
    return base.to_dict()


# ===================================================================== MODEL B
@dataclass
class RotationResult:
    status: str
    plan: pd.DataFrame | None = None        # players x stints, 0/1
    objective: float | None = None
    iis: list = field(default_factory=list)
    runtime: float = 0.0
    note: str = ""

    @property
    def ok(self) -> bool:
        return self.status == "OPTIMAL"


def _caps(r: pd.DataFrame, st: RotationSettings, history: dict) -> dict:
    """Minutes cap; never below minutes already played (history can't be undone)."""
    caps = {}
    for p in r.index:
        played = st.stint_minutes * sum(history.get(p, []))
        caps[p] = max(float(r.at[p, "max_minutes"]), played)
    return caps


def foul_blocked(p: str, s: int, fouls: dict, st: RotationSettings) -> str | None:
    """Coach foul-trouble policy for a FUTURE stint s. Returns the reason if blocked."""
    f = int(fouls.get(p, 0))
    if f >= 5:
        return "fouled out"
    if not st.foul_policy:
        return None
    if f >= 2 and s <= st.half_end:
        return "2+ fouls: sits rest of 1st half"
    if f >= 4 and s <= st.n_stints - 2:
        return "4 fouls: saved for last 8 minutes"
    return None


def solve_rotation(roster: pd.DataFrame, mu: Matchup, rules: RoleRules, st: RotationSettings,
                   excluded=(), history: dict | None = None, current: int = 1,
                   fouls: dict | None = None, fixed_stints: dict | None = None) -> RotationResult:
    """Model B.  (fixed_stints: optional {player: n} forcing each player's number of stints,
    used for the "coach's actual minutes" benchmark.)

    x[i,s] = 1 if player i is on the floor in stint s;  y[i,s] = 1 if i checks in at s.

    max  sum_s w_s ( sum_i s_i x[i,s] + kappa z_s )  -  lambda sum_{i,s} y[i,s]
    s.t. sum_i x[i,s] = 5                                       every stint
         role coverage                                          every stint
         sum_s L x[i,s] <= cap_i  (and >= min_i)                minutes
         sum_{t=s..s+K} x[i,t] <= K   (windows inside a half)   rest
         y[i,s] >= x[i,s] - x[i,s-1]                            substitutions
         z_s <= r_i,key + 5 (1 - x[i,s])                        weakest link
         x[i,s] fixed to history for s < current                reoptimization
         availability / exclusions / foul-trouble policy
    """
    history = history or {}
    fouls = fouls or {}
    players = list(roster["player"])
    r = roster.set_index("player")
    sc = matchup_scores(roster, mu.weights)
    S = list(range(1, st.n_stints + 1))
    future = [s for s in S if s >= current]
    w = st.stint_weights()
    caps = _caps(r, st, history)

    m = _new_model("rotation")
    x = {(p, s): m.addVar(vtype=GRB.BINARY, name=_n(f"x[{p},{s}]")) for p in players for s in S}
    z = {s: m.addVar(lb=0.0, ub=5.0, name=_n(f"z[{s}]")) for s in S}
    subs = st.sub_stints(current)
    y = {(p, s): m.addVar(lb=0.0, ub=1.0, name=_n(f"y[{p},{s}]")) for p in players for s in subs}

    for s in S:
        m.addConstr(gp.quicksum(x[p, s] for p in players) == 5, name=_n(f"five_on_floor[{s}]"))
        _role_constraints(m, {p: x[p, s] for p in players}, r, rules, tag=f"[{s}]")
        for p in players:
            m.addConstr(z[s] <= float(r.at[p, mu.key_attr]) + 5 * (1 - x[p, s]),
                        name=_n(f"weakest_link[{p},{s}]"))

    for p in players:
        mins = gp.quicksum(st.stint_minutes * x[p, s] for s in S)
        if fixed_stints is not None:
            m.addConstr(gp.quicksum(x[p, s] for s in S) == int(fixed_stints.get(p, 0)),
                        name=_n(f"coach_minutes[{p}]"))
        else:
            m.addConstr(mins <= caps[p], name=_n(f"max_minutes[{p}]"))
        if float(r.at[p, "min_minutes"]) > 0 and bool(r.at[p, "available"]) and p not in excluded:
            m.addConstr(mins >= float(r.at[p, "min_minutes"]), name=_n(f"min_minutes[{p}]"))
        for s in S:
            if s < current:
                hv = int(history.get(p, [0] * st.n_stints)[s - 1])
                m.addConstr(x[p, s] == hv, name=_n(f"already_played[{p},{s}]"))
                continue
            if not bool(r.at[p, "available"]):
                m.addConstr(x[p, s] == 0, name=_n(f"unavailable[{p},{s}]"))
            elif p in excluded:
                m.addConstr(x[p, s] == 0, name=_n(f"coach_excludes[{p},{s}]"))
            else:
                why = foul_blocked(p, s, fouls, st)
                if why:
                    m.addConstr(x[p, s] == 0, name=_n(f"fouls({why})[{p},{s}]"))
        # rest windows (do not cross halftime); only windows touching the future matter
        K = st.max_consecutive
        for start in S:
            win = list(range(start, start + K + 1))
            if win[-1] > st.n_stints or st.half_of(win[0]) != st.half_of(win[-1]):
                continue
            if win[-1] < current:
                continue
            m.addConstr(gp.quicksum(x[p, t] for t in win) <= K, name=_n(f"rest[{p},{start}-{win[-1]}]"))
        for s in subs:
            m.addConstr(y[p, s] >= x[p, s] - x[p, s - 1], name=_n(f"check_in[{p},{s}]"))

    value = gp.quicksum(w[s] * (gp.quicksum(sc[p] * x[p, s] for p in players) + mu.key_weight * z[s])
                        for s in future)
    m.setObjective(value - st.sub_penalty * gp.quicksum(y.values()), GRB.MAXIMIZE)

    status, iis = _solve(m)
    res = RotationResult(status=status, iis=iis, runtime=m.Runtime)
    if res.ok:
        res.plan = pd.DataFrame([[int(round(x[p, s].X)) for s in S] for p in players],
                                index=players, columns=S)
        res.objective = m.ObjVal
    return res


def greedy_rotation(roster, mu, rules, st: RotationSettings, excluded=(),
                    history: dict | None = None, current: int = 1,
                    fouls: dict | None = None) -> RotationResult:
    """Benchmark policy: each stint, play the best feasible five RIGHT NOW (Model A with the
    players who still have minutes and rest), with no look-ahead to later stints."""
    history = history or {}
    fouls = fouls or {}
    players = list(roster["player"])
    r = roster.set_index("player")
    caps = _caps(r, st, history)
    S = list(range(1, st.n_stints + 1))
    plan = pd.DataFrame(0, index=players, columns=S)
    for s in S:
        if s < current:
            for p in players:
                plan.at[p, s] = int(history.get(p, [0] * st.n_stints)[s - 1])
            continue
        blocked = set()
        for p in players:
            if plan.loc[p].sum() * st.stint_minutes + st.stint_minutes > caps[p] + TOL:
                blocked.add(p)
            prev = [t for t in range(s - st.max_consecutive, s) if t >= 1 and st.half_of(t) == st.half_of(s)]
            if len(prev) == st.max_consecutive and all(plan.at[p, t] == 1 for t in prev):
                blocked.add(p)
            if foul_blocked(p, s, fouls, st):
                blocked.add(p)
        res = solve_lineup(roster, mu, rules, excluded=excluded, unavailable=blocked)
        if not res.ok:
            return RotationResult(status="INFEASIBLE", plan=None,
                                  note=f"Greedy policy ran out of eligible players at stint {s}.")
        for p in res.lineup:
            plan.at[p, s] = 1
    obj = rotation_objective(plan, roster, mu, st, current)
    return RotationResult(status="FEASIBLE (heuristic)", plan=plan, objective=obj["objective"])


def rotation_objective(plan: pd.DataFrame, roster, mu, st: RotationSettings, current: int = 1) -> dict:
    """Recompute the Model B objective from a plan, independently of the solver."""
    r = roster.set_index("player")
    sc = matchup_scores(roster, mu.weights)
    w = st.stint_weights()
    value = 0.0
    for s in plan.columns:
        if s < current:
            continue
        on = list(plan.index[plan[s] == 1])
        value += w[s] * (sc[on].sum() + mu.key_weight * r.loc[on, mu.key_attr].min())
    n_subs = 0
    for s in st.sub_stints(current):
        n_subs += int(((plan[s] == 1) & (plan[s - 1] == 0)).sum())
    return {"matchup_value": float(value), "substitutions": n_subs,
            "objective": float(value - st.sub_penalty * n_subs)}


def check_rotation(plan: pd.DataFrame, roster, rules, st: RotationSettings, excluded=(),
                   history: dict | None = None, current: int = 1, fouls: dict | None = None) -> pd.DataFrame:
    """Solver-free verification of every business rule. Returns one row per rule."""
    history = history or {}
    fouls = fouls or {}
    r = roster.set_index("player")
    caps = _caps(r, st, history)
    S = list(plan.columns)
    out = []

    def add(rule, bad):
        out.append({"rule": rule, "passed": not bad, "detail": "; ".join(bad[:4]) if bad else "OK"})

    add("Exactly 5 players every stint", [f"stint {s}: {plan[s].sum()}" for s in S if plan[s].sum() != 5])
    bad = []
    for s in S:
        v = lineup_violations(list(plan.index[plan[s] == 1]), roster.assign(available=True), rules)
        bad += [f"stint {s}: {m}" for m in v if "players instead" not in m]
    add("Role coverage every stint", bad)
    mins = plan.sum(axis=1) * st.stint_minutes
    add("Minutes caps", [f"{p}: {mins[p]} > {caps[p]:g}" for p in plan.index if mins[p] > caps[p] + TOL])
    add("Minimum minutes", [f"{p}: {mins[p]} < {r.at[p, 'min_minutes']}" for p in plan.index
                            if bool(r.at[p, "available"]) and p not in excluded
                            and mins[p] < float(r.at[p, "min_minutes"]) - TOL])
    bad = []
    K = st.max_consecutive
    for p in plan.index:
        for start in S:
            win = list(range(start, start + K + 1))
            if win[-1] > st.n_stints or st.half_of(win[0]) != st.half_of(win[-1]) or win[-1] < current:
                continue
            if all(plan.at[p, t] == 1 for t in win):
                bad.append(f"{p}: stints {win[0]}-{win[-1]}")
    add(f"Rest: at most {K} straight stints in a half", bad)
    bad = []
    for p in plan.index:
        for s in S:
            if s < current or plan.at[p, s] == 0:
                continue
            if not bool(r.at[p, "available"]):
                bad.append(f"{p} unavailable (stint {s})")
            elif p in excluded:
                bad.append(f"{p} excluded (stint {s})")
            elif foul_blocked(p, s, fouls, st):
                bad.append(f"{p}: {foul_blocked(p, s, fouls, st)} (stint {s})")
    add("Availability, exclusions, foul policy", bad)
    bad = [f"{p} stint {s}" for p in plan.index for s in S
           if s < current and plan.at[p, s] != int(history.get(p, [0] * st.n_stints)[s - 1])]
    add("Already-played stints unchanged", bad)
    return pd.DataFrame(out)


# ================================================================== scenarios
def opponent_cross_table(roster, opponents, rules) -> tuple[pd.DataFrame, dict]:
    """Solve Model A for each opponent, then score every optimal lineup against every
    opponent. Diagonal = best possible; off-diagonal = cost of using the 'wrong' lineup."""
    best = {}
    for name in opponents["opponent"]:
        w, k, kw = opponent_profile(opponents, name)
        best[name] = solve_lineup(roster, Matchup(w, k, kw), rules)
    names = list(opponents["opponent"])
    table = pd.DataFrame(index=[f"Lineup for {n}" for n in names], columns=names, dtype=float)
    for a in names:
        if not best[a].ok:
            continue
        for b in names:
            w, k, kw = opponent_profile(opponents, b)
            table.at[f"Lineup for {a}", b] = lineup_value(best[a].lineup, roster, Matchup(w, k, kw))
    return table, best
