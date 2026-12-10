# Demo Script (target 12–13 minutes)

Record with OBS, Zoom or QuickTime at 1080p, with the browser zoomed to about 90%. Before recording,
open tab ⑤ and click **Run scenarios B and C** once so it's ready. Start on tab ① with the
"How to use" panel collapsed.

| Time | Speaker | Screen | Say / do |
|---|---|---|---|
| 0:00–1:00 | A | Banner + "📋 How to use" | The problem: CU's staff picks a five for each Big 12 opponent and plans 200 minutes under caps, rest, roles and fouls. The tool: Gurobi re-solves everything live. Open the How-to panel for 5 seconds, then close it. |
| 1:00–2:30 | A | Sidebar + tab ① | Real 2025-26 data: 11 Colorado players, with grades built from ESPN box scores (show the 2025-26 MPG column and the gold matchup-score bars). Pick **Texas Tech**: 48% of their shots are threes, so perimeter D gets weight 5. |
| 2:30–5:00 | B | Tab ② | The optimal five on the court (white rings = not the usual starters). **Pick your own five** starts as the coach's most-used five: 13.6% below optimal. Swap Sanders for Holland live and watch the court and score update. Show the **Lineup comparison** chart (optimal vs. alternatives vs. yours vs. coach's) and the attribute chart. **Switch the opponent to Arizona** → the lineup changes to rebounders. Open the enumeration check: Gurobi = brute force ✅. |
| 5:00–6:00 | B | Tabs ①, ③ | Still on Texas Tech, in ③ → 📋 Game plan: Ifaola (a center) plays 12 minutes because steals inflate his perimeter-D grade. **Coach override:** in ① set his Perimeter D to 2 → in ③ he drops to 0 and Dak returns. Then **infeasibility:** in ① untick Johnson, Hargress and Sanders (all the handlers) → INFEASIBLE plus the conflicting rules, with no fake plan. Reset the roster. |
| 6:00–8:30 | C | Tab ③ (Houston) | Top metrics: OPTIMAL, +4.7% vs. the coach's minutes. **📋 Game plan:** halves, ★ closing stints, minutes bars with cap ticks. **⏱️ Minutes:** gray (coach) vs. gold (optimal) bars, with who gains and who loses minutes. **🏀 Start & close:** the opening and closing fives on the court. **📊 Benchmarks:** greedy can't finish the game. **✅ Verification:** all rules pass, objective matches. Move λ from 2 to 0 and point out the extra substitutions. |
| 8:30–11:00 | C | Tab ④ | Halftime: set "Next stint" = 6 and give Isaiah Johnson **4 fouls**. The app warns that the pregame plan is invalid and re-optimizes: gray = already played, IN/OUT = changes, Johnson saved for the ★ closing stints, cost 3.8%. |
| 11:00–12:15 | D | Tab ⑤ | A: per-opponent chart, optimal vs. coach's five (+8% to +14%), and the cross-table cost of the wrong lineup. B: λ curve, 16 → 13 substitutions at no cost. C: gain vs. coach's minutes for every opponent (+3.3% to +6.3%). |
| 12:15–13:15 | D | — | Takeaways: re-allocate Sanders' minutes, tailor lineups against extreme styles, plan the ending. Limitations: box-score proxies, a scouting score rather than points. Future work: train on 2025-26, test on 2026-27 with play-by-play data. |
