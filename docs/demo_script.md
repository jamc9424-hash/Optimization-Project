# Demo Script (target 12 minutes)

Record with OBS, Zoom or QuickTime at 1080p, with the browser zoomed to about 90%. Before
recording, click **Run scenarios B and C** once so tab ⑤ is ready.

| Time | Speaker | Screen | Say / do |
|---|---|---|---|
| 0:00–1:15 | A | Title + tab ⓘ | The problem: a coach must pick a five for each opponent and plan 200 minutes under caps, rest, roles, fouls. Today it's gut feel. Who uses it: the coaching staff, before and during the game. |
| 1:15–2:45 | A | Sidebar + tab ① | Opponent "Big & Physical": its weights, the weakest-link attribute (interior D). Roster grades are fictional 1–5 scouting grades. Show the matchup-score table. |
| 2:45–5:00 | B | Tab ② | Recommended five + 2 alternatives, objective, **OPTIMAL** status, solve time. Contribution chart vs. "best-talent five" (+10 points). **Change the opponent to "Full-Court Pressure"** → lineup changes (adds the press breaker). Open the enumeration expander: Gurobi = brute force ✅. |
| 5:00–6:00 | B | Tab ② | **Infeasibility:** in tab ① uncheck availability for all 4 handlers → app shows INFEASIBLE and the conflicting rules (IIS), with no fake recommendation. Reset the roster. |
| 6:00–8:30 | C | Tab ③ | Back to "Big & Physical". Rotation heatmap, minutes vs. caps, 11 substitutions. Greedy benchmark: −60 points, 18 subs, worse closing five. Open the rule checker: all rules pass, objective matches. **Move the λ slider 2 → 8** to show fewer substitutions. |
| 8:30–11:00 | C | Tab ④ | Halftime: set "Next stint" = 6, give Jalen Price **4 fouls**. App warns the pregame plan is now invalid and re-optimizes: orange cells show the changes, Price saved for the last 8 minutes, cost only 6 points. |
| 11:00–12:30 | D | Tab ⑤ | Cross-table: the wrong lineup costs 9–13% vs. extreme opponents. λ curve: subs 21 → 12 at no cost. Optimal beats greedy by about 2% for every opponent. |
| 12:30–13:30 | D | — | Takeaways + limitations (scouting-score, not points; fictional data; additive value) + future work (real play-by-play data, learned ratings, interactions). |
