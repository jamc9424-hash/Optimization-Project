"""Verification tests.  Run:  python -m pytest -q   (or: python tests/test_model.py)"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import model as M  # noqa: E402
import pandas as pd  # noqa: E402

R = M.load_roster()
O = M.load_opponents()
RULES = M.RoleRules()


def mu(name):
    w, k, kw = M.opponent_profile(O, name)
    return M.Matchup(w, k, kw)


def test_lineup_matches_enumeration_for_every_opponent():
    for name in O["opponent"]:
        res = M.solve_lineup(R, mu(name), RULES)
        enum = M.enumerate_lineups(R, mu(name), RULES)
        assert res.ok
        assert abs(res.objective - enum.at[0, "value"]) < 1e-6, name
        assert not M.lineup_violations(res.lineup, R, RULES)


def test_lineup_with_locks_and_exclusions_matches_enumeration():
    m = mu(O["opponent"].iloc[0])
    best = M.solve_lineup(R, m, RULES).lineup
    lk = [p for p in R["player"] if p not in best][:1]      # force in a player the model left out
    ex = best[:1]                                           # and remove its top choice
    res = M.solve_lineup(R, m, RULES, locked=lk, excluded=ex)
    enum = M.enumerate_lineups(R, m, RULES, locked=lk, excluded=ex)
    assert res.ok and lk[0] in res.lineup and ex[0] not in res.lineup
    assert abs(res.objective - enum.at[0, "value"]) < 1e-6


def test_top_k_are_distinct_and_sorted():
    tops = M.top_lineups(R, mu(O["opponent"].iloc[-1]), RULES, k=3)
    assert len({tuple(t.lineup) for t in tops}) == 3
    assert tops[0].objective >= tops[1].objective >= tops[2].objective
    enum = M.enumerate_lineups(R, mu(O["opponent"].iloc[-1]), RULES)
    assert abs(tops[2].objective - enum.at[2, "value"]) < 1e-6


def test_infeasible_lineup_is_reported_with_iis():
    r = R.copy()
    r.loc[r["handler"] == 1, "available"] = False
    res = M.solve_lineup(r, mu(O["opponent"].iloc[-1]), RULES)
    assert not res.ok and res.status == "INFEASIBLE"
    assert "min_handlers" in res.iis


def test_rotation_feasible_and_objective_recomputes():
    st = M.RotationSettings()
    rot = M.solve_rotation(R, mu(O["opponent"].iloc[0]), RULES, st)
    assert rot.ok
    chk = M.check_rotation(rot.plan, R, RULES, st)
    assert chk["passed"].all(), chk
    assert abs(M.rotation_objective(rot.plan, R, mu(O["opponent"].iloc[0]), st)["objective"] - rot.objective) < 1e-4


def test_optimal_rotation_beats_benchmarks():
    st = M.RotationSettings()
    for name in O["opponent"]:
        rot = M.solve_rotation(R, mu(name), RULES, st)
        targets = M.coach_minutes_stints(R, st)
        assert sum(targets.values()) == 5 * st.n_stints
        cb = M.solve_rotation(R, mu(name), RULES, st, fixed_stints=targets)
        assert cb.ok and M.check_rotation(cb.plan, R, RULES, st)["passed"].all()
        assert (cb.plan.sum(axis=1) == pd.Series(targets)).all()
        assert rot.objective >= cb.objective - 1e-6
        g = M.greedy_rotation(R, mu(name), RULES, st)
        if g.plan is not None:  # the myopic policy may fail to finish the game legally
            assert M.check_rotation(g.plan, R, RULES, st)["passed"].all()
            assert rot.objective >= g.objective - 1e-6


def test_data_build_is_reproducible():
    import importlib.util
    spec = importlib.util.spec_from_file_location("bd", Path(__file__).resolve().parents[1] / "scripts" / "build_data.py")
    bd = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bd)
    pd.testing.assert_frame_equal(bd.build_roster().reset_index(drop=True),
                                  pd.read_csv(M.DATA_DIR / "roster.csv"), check_dtype=False)
    pd.testing.assert_frame_equal(bd.build_opponents().reset_index(drop=True),
                                  pd.read_csv(M.DATA_DIR / "opponents.csv"), check_dtype=False)


def test_reoptimization_keeps_history_and_obeys_fouls():
    st = M.RotationSettings()
    m = mu(O["opponent"].iloc[0])
    base = M.solve_rotation(R, m, RULES, st)
    star = base.plan.sum(axis=1).idxmax()
    cur = 6
    history = {p: list(base.plan.loc[p, :cur - 1]) + [0] * (st.n_stints - cur + 1) for p in base.plan.index}
    fouls = {star: 4}
    new = M.solve_rotation(R, m, RULES, st, history=history, current=cur, fouls=fouls)
    assert new.ok
    assert (new.plan.loc[:, :cur - 1] == base.plan.loc[:, :cur - 1]).all().all()
    assert new.plan.loc[star, [6, 7, 8]].sum() == 0
    chk = M.check_rotation(new.plan, R, RULES, st, history=history, current=cur, fouls=fouls)
    assert chk["passed"].all(), chk


def test_higher_sub_penalty_never_increases_substitutions():
    prev = None
    for lam in [0, 2, 8]:
        st = M.RotationSettings(sub_penalty=lam)
        rot = M.solve_rotation(R, mu(O["opponent"].iloc[-1]), RULES, st)
        n = M.rotation_objective(rot.plan, R, mu(O["opponent"].iloc[-1]), st)["substitutions"]
        assert prev is None or n <= prev
        prev = n


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print(f"All {len(tests)} tests passed.")
