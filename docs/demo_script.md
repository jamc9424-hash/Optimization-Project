# Demo Script (target 12–13 minutes)

Record with OBS, Zoom or QuickTime at 1080p, with the browser zoomed to about 90%. Before
recording, click **Run scenarios B and C** in tab ⑤ once so it's ready.

| Time | Speaker | Screen | Say / do |
|---|---|---|---|
| 0:00–1:15 | A | Title + tab ⓘ | The problem: CU's staff picks a five for each Big 12 opponent and plans 200 minutes under caps, rest, roles and fouls. Who uses it: the coaches, before and during games. |
| 1:15–2:45 | A | Tab ① + sidebar | Real 2025-26 data: 11 Colorado players, with grades built from ESPN box scores (show the 2025-26 MPG column). Opponent "Texas Tech": weights come from their stats (48% of shots are threes, so perimeter D gets weight 5). |
| 2:45–4:45 | B | Tab ② | Recommended five vs. Texas Tech, objective, **OPTIMAL**, solve time. The optimal five appears on the court (white rings = changes from the usual starters). On the right, **Pick your own five** starts with the coach's most-used five: 13.6% below optimal. Swap Sanders for Holland live and watch the score and court update. **Switch the opponent to Arizona** → the lineup changes to rebounders. Open the enumeration expander: Gurobi = brute force ✅. |
| 4:45–5:45 | B | Tabs ①, ③ | Back to Texas Tech. In tab ③, Ifaola (a center) plays 12 minutes and Dak 0, because steals inflate Ifaola's perimeter-D grade. **Coach override:** in tab ①, change Ifaola's Perimeter D from 5 to 2 → in tab ③ Ifaola drops to 0 and Dak goes to 12. Then **infeasibility:** uncheck Johnson, Hargress and Sanders (all the handlers) → INFEASIBLE plus the conflicting rules, with no fake plan. Reset the roster. |
| 5:45–8:30 | C | Tab ③ (Houston) | Rotation heatmap (gold = on the floor), the starting and closing fives on the court, minutes vs. caps. Benchmark 1, the coach's actual minutes: optimal +4.7%; show the minutes-change table (Sanders down, Rancik up). Benchmark 2: greedy can't even finish the game (stint 9). Open the rule checker: all rules pass, objective matches. Move λ from 2 to 0 to show more substitutions. |
| 8:30–11:00 | C | Tab ④ | Halftime: set "Next stint" = 6 and give Isaiah Johnson **4 fouls**. The app warns that the pregame plan is invalid and re-optimizes: orange shows the changes, Johnson is saved for the last 8 minutes, and the cost is 3.8%. |
| 11:00–12:15 | D | Tab ⑤ | Cross-table: using the wrong lineup costs 5–9% against Texas Tech. λ: 16 → 13 substitutions at no cost. Gains vs. coach's minutes across all opponents: +3.3% to +6.3%. |
| 12:15–13:15 | D | — | Takeaways: re-allocate Sanders' minutes, tailor lineups against extreme styles, plan the ending. Limitations: box-score proxies, scouting score not points. Future work: train on 2025-26, test on 2026-27 with play-by-play data. |
