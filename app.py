"""Basketball Lineup & Rotation Optimizer — Streamlit front end.

Run:  streamlit run app.py
All recommendations are computed live by the Gurobi models in model.py.
"""
import pandas as pd
import streamlit as st

import model as M

st.set_page_config(page_title="Lineup & Rotation Optimizer", page_icon="🏀", layout="wide")

N_STINTS = 10


def stint_label(s: int) -> str:
    k = (s - 1) % 5
    return f"H{1 if s <= 5 else 2} {20 - 4 * k}–{16 - 4 * k}"


LABELS = {s: stint_label(s) for s in range(1, N_STINTS + 1)}

# Plain-English names for constraint families, used to explain infeasibility (IIS).
CONSTRAINT_TEXT = {
    "five_on_floor": "exactly 5 players must be on the floor",
    "min_handlers": "minimum ball handlers",
    "min_wings": "minimum wings",
    "min_bigs": "minimum bigs",
    "max_bigs": "maximum bigs",
    "unavailable": "player marked unavailable",
    "coach_excludes": "coach excluded player",
    "coach_locks": "coach locked player in",
    "max_minutes": "player minutes cap",
    "min_minutes": "player minimum minutes",
    "rest": "rest rule (max consecutive stints)",
    "already_played": "stints already played can't change",
    "fouls": "foul-trouble policy",
    "weakest_link": "weakest-link definition",
    "not_lineup": "excluding previously found lineups",
}


def explain_infeasible(status: str, iis: list, what: str):
    st.error(f"**No feasible {what}** (solver status: `{status}`). "
             "No recommendation is shown, because none satisfies all of your rules.")
    if not iis:
        st.caption("The solver could not isolate the conflict. Try relaxing role rules, locks, or minutes caps.")
        return
    groups = {}
    for name in iis:
        fam = name.split("[")[0].split("(")[0].rstrip("_")
        groups.setdefault(fam, []).append(name)
    st.markdown("**These rules conflict with each other** (an Irreducible Infeasible Subset found by Gurobi). "
                "Relaxing any one of them restores feasibility:")
    for fam, names in groups.items():
        ex = ", ".join(n[len(fam):].replace("_", " ") for n in names[:4]) + (" …" if len(names) > 4 else "")
        st.markdown(f"- **{CONSTRAINT_TEXT.get(fam, fam)}** ({len(names)}): `{ex}`")


def plan_styler(plan: pd.DataFrame, base: pd.DataFrame | None = None, current: int = 1, caps=None):
    order = plan.sum(axis=1).sort_values(ascending=False, kind="stable").index
    plan = plan.loc[order]
    disp = plan.map(lambda v: "●" if v else "")
    css = pd.DataFrame("", index=plan.index, columns=plan.columns)
    for p in plan.index:
        for s in plan.columns:
            on = plan.at[p, s] == 1
            if s < current:
                css.at[p, s] = "background-color:#cfcfcf;color:#444" if on else "background-color:#efefef"
            elif base is not None and base.at[p, s] != plan.at[p, s]:
                css.at[p, s] = "background-color:#e8743b;color:white" if on else "background-color:#fbd9c4"
            elif on:
                css.at[p, s] = "background-color:#1f5fa8;color:white"
    disp.columns = [LABELS[s] for s in plan.columns]
    css.columns = disp.columns
    disp["Minutes"] = (plan.sum(axis=1) * 4).astype(int)
    css["Minutes"] = ""
    if caps is not None:
        disp["Cap"] = [int(caps[p]) for p in plan.index]
        css["Cap"] = ""
    return disp.style.apply(lambda _: css, axis=None)


# ------------------------------------------------------------------ inputs
opponents = M.load_opponents()
if "base_roster" not in st.session_state:
    r = M.load_roster()
    r.insert(1, "lock", False)
    r.insert(2, "exclude", False)
    r = r[["player", "available", "lock", "exclude", "position", "handler", "wing", "big", *M.ATTRS,
           "min_minutes", "max_minutes", "actual_mpg"]]
    st.session_state.base_roster = r

with st.sidebar:
    st.header("1 · Opponent & priorities")
    opp = st.selectbox("Opponent profile", list(opponents["opponent"]))
    w0, k0, kw0 = M.opponent_profile(opponents, opp)
    st.caption(opponents.set_index("opponent").at[opp, "description"])
    st.markdown("**Attribute weights** (how much each skill matters vs. this opponent)")
    weights = {a: st.slider(M.ATTR_LABELS[a], 0.0, 5.0, float(w0[a]), 0.5, key=f"w_{opp}_{a}")
               for a in M.ATTRS}
    key_attr = st.selectbox("Weakest-link attribute", M.ATTRS, index=M.ATTRS.index(k0),
                            format_func=M.ATTR_LABELS.get, key=f"k_{opp}",
                            help="The opponent attacks your worst player in this skill.")
    key_weight = st.slider("Weakest-link weight κ", 0.0, 10.0, float(kw0), 0.5, key=f"kw_{opp}",
                           help="Bonus per rating point of the WEAKEST on-floor player in that skill.")

    st.header("2 · Lineup rules")
    c1, c2 = st.columns(2)
    min_h = c1.number_input("Min handlers", 0, 5, 1)
    min_w = c2.number_input("Min wings", 0, 5, 0)
    min_b = c1.number_input("Min bigs", 0, 5, 1)
    max_b = c2.number_input("Max bigs", 0, 5, 2)

    st.header("3 · Rotation settings")
    max_consec = st.slider("Max consecutive stints (per half)", 1, 5, 3,
                           help="Each stint is 4 minutes, so 3 means at most 12 straight minutes.")
    lam = st.slider("Substitution penalty λ", 0.0, 20.0, 2.0, 0.5,
                    help="Cost per player checking in; higher means more lineup continuity.")
    closing = st.slider("Closing-stint weight", 1.0, 3.0, 1.5, 0.1,
                        help="Importance of the last 8 minutes relative to the rest of the game.")
    foul_policy = st.toggle("Apply foul-trouble policy", value=True,
                            help="2+ fouls: sit rest of 1st half. 4 fouls: only last 8 minutes. 5: out.")

mu = M.Matchup(weights, key_attr, key_weight)
rules = M.RoleRules(int(min_h), int(min_w), int(min_b), int(max_b))
settings = M.RotationSettings(max_consecutive=max_consec, sub_penalty=lam,
                              closing_weight=closing, foul_policy=foul_policy)

st.title("🏀 Lineup & Rotation Optimizer")
st.caption("Decision support for Colorado's coaching staff: pick a matchup-specific lineup and plan a "
           "40-minute rotation in ten 4-minute stints (between media timeouts), using 2025-26 data for "
           "Colorado and five Big 12 opponents. Scores are weighted scouting scores, not predicted points.")

tabs = st.tabs(["① Roster", "② Best lineup", "③ Rotation plan", "④ Game update", "⑤ Scenarios",
                "ⓘ Model"])

# ------------------------------------------------------------------ ① roster
with tabs[0]:
    st.subheader("Roster, availability and coach overrides")
    st.caption("2025-26 Colorado men's basketball (players with 100+ minutes). Ratings are 1–5 grades derived "
               "from public box-score stats (see scripts/build_data.py); edit any cell to apply your own "
               "scouting judgment. Locks/excludes apply to the single lineup; excludes and availability "
               "also apply to the rotation.")
    if st.button("Reset roster to defaults"):
        st.session_state.pop("roster_editor", None)
        st.rerun()
    roster = st.data_editor(
        st.session_state.base_roster, key="roster_editor", hide_index=True, disabled=["player", "actual_mpg"],
        width="stretch",
        column_config={
            "available": st.column_config.CheckboxColumn("Avail."),
            "lock": st.column_config.CheckboxColumn("Lock"),
            "exclude": st.column_config.CheckboxColumn("Exclude"),
            **{a: st.column_config.NumberColumn(M.ATTR_LABELS[a], min_value=1, max_value=5, step=1)
               for a in M.ATTRS},
            **{c: st.column_config.NumberColumn(c.title(), min_value=0, max_value=1, step=1)
               for c in ("handler", "wing", "big")},
            "min_minutes": st.column_config.NumberColumn("Min min", min_value=0, max_value=40, step=4),
            "max_minutes": st.column_config.NumberColumn("Max min", min_value=0, max_value=40, step=1),
            "actual_mpg": st.column_config.NumberColumn("2025-26 MPG", format="%.1f"),
        })
    roster = roster.copy()
    for c in ("available", "lock", "exclude"):
        roster[c] = roster[c].fillna(False).astype(bool)
    for c in [*M.ATTRS, "handler", "wing", "big", "min_minutes", "max_minutes", "actual_mpg"]:
        roster[c] = pd.to_numeric(roster[c], errors="coerce").fillna(0)
    locked = list(roster.loc[roster["lock"], "player"])
    excluded = list(roster.loc[roster["exclude"], "player"])

    scores = M.matchup_scores(roster, weights)
    view = roster[["player", "position"]].copy()
    view["Matchup score sᵢ"] = scores.values
    view[f"{M.ATTR_LABELS[key_attr]} (weakest-link)"] = roster[key_attr].values
    st.markdown(f"**Player matchup scores vs. {opp}**: sᵢ = Σₐ wₐ·rᵢₐ")
    st.dataframe(view.sort_values("Matchup score sᵢ", ascending=False), hide_index=True,
                 width="stretch")

# ------------------------------------------------------------- ② lineup
with tabs[1]:
    st.subheader(f"Best five vs. {opp}  ·  Model A (binary IP)")
    tops = M.top_lineups(roster, mu, rules, k=3, locked=locked, excluded=excluded)
    best = tops[0]
    if not best.ok:
        explain_infeasible(best.status, best.iis, "lineup")
    else:
        c = st.columns(4)
        c[0].metric("Solver status", best.status)
        c[1].metric("Objective", f"{best.objective:.1f}")
        c[2].metric(f"Weakest {M.ATTR_LABELS[key_attr]}", f"{best.key_min:.0f}")
        c[3].metric("Solve time", f"{best.runtime * 1000:.0f} ms")

        cols = st.columns(len(tops))
        for i, (col, res) in enumerate(zip(cols, tops)):
            with col:
                title = "🥇 Recommended" if i == 0 else f"Alternative #{i}"
                delta = "" if i == 0 else f" ({res.objective - best.objective:+.1f})"
                st.markdown(f"**{title}** — {res.objective:.1f}{delta}")
                r = roster.set_index("player").loc[res.lineup]
                st.dataframe(pd.DataFrame({
                    "Player": res.lineup,
                    "Pos": r["position"].values,
                    "sᵢ": scores[res.lineup].values,
                    M.ATTR_LABELS[key_attr]: r[key_attr].values}), hide_index=True,
                    width="stretch")

        st.markdown("#### Why this lineup? Weighted contribution by attribute")
        bench = M.coach_lineup(roster)
        rr = roster.set_index("player")
        contrib = pd.DataFrame({
            "Recommended": [weights[a] * rr.loc[best.lineup, a].sum() for a in M.ATTRS],
            "Coach's most-used five (2025-26)": [weights[a] * rr.loc[bench, a].sum() for a in M.ATTRS],
        }, index=[M.ATTR_LABELS[a] for a in M.ATTRS])
        st.bar_chart(contrib, stack=False)

        st.markdown("#### Benchmark: the coach's five most-used players in 2025-26")
        bval = M.lineup_value(bench, roster, mu)
        bviol = M.lineup_violations(bench, roster, rules, locked, excluded)
        b1, b2 = st.columns([2, 1])
        b1.write(", ".join(bench))
        b2.metric("Benchmark objective", f"{bval:.1f}", f"{bval - best.objective:+.1f} vs. optimal")
        if bviol:
            st.warning("Benchmark lineup breaks your rules: " + "; ".join(bviol))

        with st.expander("✅ Verification: brute-force enumeration of every 5-player lineup"):
            enum = M.enumerate_lineups(roster, mu, rules, locked, excluded)
            match = len(enum) > 0 and abs(enum.at[0, "value"] - best.objective) < 1e-6
            st.write(f"Feasible lineups enumerated: **{len(enum):,}** of "
                     f"{len(roster) * (len(roster) - 1) * (len(roster) - 2) * (len(roster) - 3) * (len(roster) - 4) // 120:,}. "
                     f"Best enumerated value **{enum.at[0, 'value']:.1f}** vs. Gurobi **{best.objective:.1f}** → "
                     + ("**match ✅**" if match else "**MISMATCH ❌**"))
            show = enum.head(5).copy()
            show["lineup"] = show["lineup"].map(", ".join)
            st.dataframe(show, hide_index=True, width="stretch")

# ------------------------------------------------------------ ③ rotation
with tabs[2]:
    st.subheader(f"40-minute rotation vs. {opp}  ·  Model B (multi-period binary IP)")
    rot = M.solve_rotation(roster, mu, rules, settings, excluded=excluded)
    if not rot.ok:
        explain_infeasible(rot.status, rot.iis, "rotation")
    else:
        comp = M.rotation_objective(rot.plan, roster, mu, settings)
        greedy = M.greedy_rotation(roster, mu, rules, settings, excluded=excluded)
        c = st.columns(5)
        c[0].metric("Solver status", rot.status)
        c[1].metric("Objective", f"{rot.objective:.1f}")
        c[2].metric("Matchup value", f"{comp['matchup_value']:.1f}")
        c[3].metric("Substitutions", comp["substitutions"])
        c[4].metric("Solve time", f"{rot.runtime:.2f} s")
        caps = M._caps(roster.set_index("player"), settings, {})
        st.dataframe(plan_styler(rot.plan, caps=caps), width="stretch", height=490)
        st.caption("● = on the floor. Columns are 4-minute stints (H1 20–16 = first half, 20:00 to 16:00).")

        st.markdown("#### Benchmark 1: the coach's actual 2025-26 minutes split")
        st.caption("Each player gets his real 2025-26 minutes per game (rounded to 4-minute stints); "
                   "Gurobi then finds the BEST arrangement of those minutes. The gap below is therefore "
                   "the value of re-allocating minutes, not of better substitution timing.")
        targets = M.coach_minutes_stints(roster, settings, excluded)
        cb = M.solve_rotation(roster, mu, rules, settings, excluded=excluded, fixed_stints=targets)
        if not cb.ok:
            st.warning(f"The coach's minutes split can't be arranged under your current rules ({cb.status}).")
        else:
            ccomp = M.rotation_objective(cb.plan, roster, mu, settings)
            g = st.columns(3)
            g[0].metric("Coach-minutes objective", f"{ccomp['objective']:.1f}",
                        f"{ccomp['objective'] - rot.objective:+.1f} vs. optimal")
            g[1].metric("Optimal gain", f"{100 * (rot.objective / ccomp['objective'] - 1):.1f}%")
            g[2].metric("Coach-minutes substitutions", ccomp["substitutions"])
            mins = pd.DataFrame({
                "2025-26 actual MPG": roster.set_index("player")["actual_mpg"],
                "Coach split (stints×4)": pd.Series({p: 4 * n for p, n in targets.items()}),
                "Optimal minutes": rot.plan.sum(axis=1) * 4,
            }).fillna(0)
            mins["Change"] = mins["Optimal minutes"] - mins["Coach split (stints×4)"]
            st.dataframe(mins.sort_values("Optimal minutes", ascending=False).style.format("{:.1f}")
                         .map(lambda v: "color:#2e7d32" if v > 0 else ("color:#c62828" if v < 0 else ""),
                              subset=["Change"]), width="stretch")

        st.markdown("#### Benchmark 2: greedy coach (best available five each stint, no look-ahead)")
        if greedy.plan is None:
            st.warning(greedy.note)
        else:
            gcomp = M.rotation_objective(greedy.plan, roster, mu, settings)
            g = st.columns(3)
            g[0].metric("Greedy objective", f"{gcomp['objective']:.1f}",
                        f"{gcomp['objective'] - rot.objective:+.1f} vs. optimal")
            g[1].metric("Greedy substitutions", gcomp["substitutions"],
                        f"{gcomp['substitutions'] - comp['substitutions']:+d}", delta_color="inverse")
            closers = list(greedy.plan.index[greedy.plan[N_STINTS] == 1])
            g[2].markdown("**Greedy closing five:**<br>" + ", ".join(closers), unsafe_allow_html=True)
            st.markdown("**Optimal closing five:** " + ", ".join(rot.plan.index[rot.plan[N_STINTS] == 1]))
            with st.expander("Show greedy plan"):
                st.dataframe(plan_styler(greedy.plan, caps=caps), width="stretch", height=490)

        with st.expander("✅ Verification: independent rule checker & objective recomputation"):
            chk = M.check_rotation(rot.plan, roster, rules, settings, excluded=excluded)
            st.dataframe(chk, hide_index=True, width="stretch")
            same = abs(comp["objective"] - rot.objective) < 1e-4
            st.write(f"Objective recomputed from the plan: **{comp['objective']:.2f}** vs. Gurobi "
                     f"**{rot.objective:.2f}** → " + ("match ✅" if same else "MISMATCH ❌"))

# ------------------------------------------------------------ ④ game update
with tabs[3]:
    st.subheader("In-game update → reoptimize the rest of the game")
    if not rot.ok:
        st.info("Fix the pregame rotation first (tab ③).")
    else:
        st.caption("Pick the stint about to start, correct who actually played (pre-filled from the plan), "
                   "and enter current fouls. Already-played stints are locked; the rest is re-solved.")
        cur = st.select_slider("Next stint to play", options=list(range(2, N_STINTS + 1)), value=6,
                               format_func=lambda s: f"{s}: {LABELS[s]}")
        hist_df = pd.DataFrame({"player": rot.plan.index})
        for s in range(1, cur):
            hist_df[f"S{s}"] = rot.plan[s].astype(bool).values
        hist_df["fouls"] = 0
        sig = f"{cur}-{hash(tuple(rot.plan.values.flatten()))}"
        hist = st.data_editor(
            hist_df, key=f"hist_{sig}", hide_index=True, disabled=["player"], width="stretch",
            column_config={**{f"S{s}": st.column_config.CheckboxColumn(LABELS[s]) for s in range(1, cur)},
                           "fouls": st.column_config.NumberColumn("Fouls", min_value=0, max_value=5, step=1)})
        counts = {s: int(hist[f"S{s}"].fillna(False).astype(bool).sum()) for s in range(1, cur)}
        bad = {s: n for s, n in counts.items() if n != 5}
        if bad:
            st.error("Each played stint must have exactly 5 players. Fix: "
                     + ", ".join(f"{LABELS[s]} has {n}" for s, n in bad.items()))
        else:
            history = {row["player"]: [int(bool(row[f"S{s}"])) for s in range(1, cur)]
                       + [0] * (N_STINTS - cur + 1) for _, row in hist.iterrows()}
            fouls = {row["player"]: int(row["fouls"] or 0) for _, row in hist.iterrows()}
            blocked = []
            for p, f in fouls.items():
                why = sorted({M.foul_blocked(p, s, fouls, settings) for s in range(cur, N_STINTS + 1)} - {None})
                if why:
                    blocked.append(f"**{p}** ({f} fouls): {why[0]}")
            if blocked:
                st.info("Foul-trouble restrictions now active: " + " · ".join(blocked))

            new = M.solve_rotation(roster, mu, rules, settings, excluded=excluded, history=history,
                                   current=cur, fouls=fouls)
            old = rot.plan.copy()
            for p in old.index:
                for s in range(1, cur):
                    old.at[p, s] = history[p][s - 1]
            if not new.ok:
                explain_infeasible(new.status, new.iis, "rest-of-game rotation")
            else:
                ncomp = M.rotation_objective(new.plan, roster, mu, settings, current=cur)
                ocomp = M.rotation_objective(old, roster, mu, settings, current=cur)
                c = st.columns(4)
                c[0].metric("Solver status", new.status)
                c[1].metric("Remaining-game objective", f"{ncomp['objective']:.1f}")
                c[2].metric("Substitutions (rest of game)", ncomp["substitutions"])
                c[3].metric("Solve time", f"{new.runtime:.2f} s")
                st.dataframe(plan_styler(new.plan, base=old, current=cur,
                                         caps=M._caps(roster.set_index("player"), settings, history)),
                             width="stretch", height=490)
                st.caption("Grey = already played. Orange = changed from the pregame plan.")
                ochk = M.check_rotation(old, roster, rules, settings, excluded=excluded, history=history,
                                        current=cur, fouls=fouls)
                broken = ochk[~ochk["passed"]]
                if len(broken):
                    st.warning("**The pregame plan is no longer valid:** "
                               + " · ".join(f"{r.rule}: {r.detail}" for r in broken.itertuples()))
                else:
                    st.success(f"The pregame plan is still feasible (objective {ocomp['objective']:.1f}); "
                               f"the re-optimized plan scores {ncomp['objective'] - ocomp['objective']:+.1f}.")
                with st.expander("✅ Verification of the re-optimized plan"):
                    st.dataframe(M.check_rotation(new.plan, roster, rules, settings, excluded=excluded,
                                                  history=history, current=cur, fouls=fouls),
                                 hide_index=True, width="stretch")

# ------------------------------------------------------------ ⑤ scenarios
with tabs[4]:
    st.subheader("Scenario analysis")
    st.markdown("##### A. Does the opponent change the right lineup?")
    st.caption("Each row is the optimal lineup for one opponent; each column scores it against an opponent. "
               "Diagonal = best achievable; the gap below the column maximum is the cost of using a "
               "one-size-fits-all lineup.")
    cross, bests = M.opponent_cross_table(roster, opponents, rules)
    st.dataframe(cross.style.format("{:.1f}").highlight_max(axis=0, color="#2e7d32"),
                 width="stretch")
    st.dataframe(pd.DataFrame({"Opponent": list(bests),
                               "Optimal lineup": [", ".join(b.lineup) if b.ok else b.status
                                                  for b in bests.values()]}),
                 hide_index=True, width="stretch")

    st.markdown("##### B. Continuity vs. matchup value (substitution penalty λ)")
    st.markdown("##### C. Optimal rotation vs. the coach's actual minutes and the greedy policy, every opponent")
    if st.button("Run scenarios B and C", type="primary"):
        rows = []
        for lv in [0, 1, 2, 4, 8, 16]:
            s2 = M.RotationSettings(max_consecutive=max_consec, sub_penalty=lv,
                                    closing_weight=closing, foul_policy=foul_policy)
            res = M.solve_rotation(roster, mu, rules, s2, excluded=excluded)
            if res.ok:
                cm = M.rotation_objective(res.plan, roster, mu, s2)
                rows.append({"λ": lv, "Substitutions": cm["substitutions"],
                             "Matchup value": round(cm["matchup_value"], 1),
                             "Objective": round(res.objective, 1)})
        st.session_state.lam_df = pd.DataFrame(rows)
        rows = []
        for name in opponents["opponent"]:
            w, k, kw = M.opponent_profile(opponents, name)
            m2 = M.Matchup(w, k, kw)
            o = M.solve_rotation(roster, m2, rules, settings, excluded=excluded)
            cbm = M.solve_rotation(roster, m2, rules, settings, excluded=excluded,
                                   fixed_stints=M.coach_minutes_stints(roster, settings, excluded))
            g = M.greedy_rotation(roster, m2, rules, settings, excluded=excluded)
            if o.ok:
                cobj = cbm.objective if cbm.ok else float("nan")
                rows.append({"Opponent": name, "Optimal": round(o.objective, 1),
                             "Coach's minutes": round(cobj, 1),
                             "Gain vs coach (%)": round(100 * (o.objective / cobj - 1), 1),
                             "Greedy": (round(g.objective, 1) if g.plan is not None else g.note),
                             "Optimal lineup (single)": ", ".join(M.solve_lineup(roster, m2, rules).lineup)})
        st.session_state.greedy_df = pd.DataFrame(rows)
    if "lam_df" in st.session_state:
        ld = st.session_state.lam_df
        st.dataframe(ld, hide_index=True, width="stretch")
        st.line_chart(ld.set_index("λ")[["Substitutions"]])
        st.caption("Higher λ trades a little matchup value for far fewer substitutions; the coach picks "
                   "the point on this curve that fits their style.")
    if "greedy_df" in st.session_state:
        st.dataframe(st.session_state.greedy_df, hide_index=True, width="stretch")

# ------------------------------------------------------------ ⓘ model
with tabs[5]:
    st.subheader("Mathematical model")
    st.markdown("**Model A — single lineup.** $x_i\\in\\{0,1\\}$ = player $i$ starts; "
                "$z$ = weakest key-attribute rating on the floor.")
    st.latex(r"\max \sum_i s_i x_i + \kappa z \quad s_i=\sum_a w_a r_{ia}")
    st.latex(r"\sum_i x_i = 5,\quad \sum_i h_i x_i \ge H,\quad B_{\min}\le\sum_i b_i x_i \le B_{\max},"
             r"\quad z \le r_{i,k} + 5(1-x_i)\ \forall i")
    st.markdown("**Model B — rotation.** $x_{is}$ = player $i$ on floor in stint $s$ (10 stints × 4 min); "
                "$y_{is}$ = player checks in; $z_s$ = weakest link in stint $s$; $\\omega_s$ = stint weight.")
    st.latex(r"\max \sum_s \omega_s\Big(\sum_i s_i x_{is} + \kappa z_s\Big) - \lambda \sum_{i,s} y_{is}")
    st.latex(r"\sum_i x_{is}=5,\quad \text{roles each } s,\quad 4\sum_s x_{is}\le \bar m_i,"
             r"\quad \sum_{t=s}^{s+K} x_{it}\le K,\quad y_{is}\ge x_{is}-x_{i,s-1}")
    st.markdown("Reoptimization fixes $x_{is}$ for played stints and adds foul-trouble restrictions. "
                "Infeasible inputs are diagnosed with Gurobi's IIS. Model A is verified against full "
                "enumeration; every rotation is re-checked by an independent rule checker.")
