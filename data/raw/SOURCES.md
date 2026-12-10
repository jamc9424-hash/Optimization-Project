# Data sources (2025-26 NCAA men's basketball season)

Public box-score statistics from ESPN team statistics pages, retrieved December 2026.

| File | Source |
|---|---|
| colorado_2025_26_players.csv | https://africa.espn.com/mens-college-basketball/team/stats/_/id/38 (2025-26 season; per-game MPG and season totals) |
| big12_opponents_2025_26_team_totals.csv | ESPN team stats, 2025-26 season ("Team Total" row): Houston https://africa.espn.com/mens-college-basketball/team/stats/_/id/248 · Iowa State https://africa.espn.com/mens-college-basketball/team/stats/_/id/66 · Arizona https://africa.espn.com/mens-college-basketball/team/stats/_/id/12/season/2026 · BYU https://africa.espn.com/mens-college-basketball/team/stats/_/id/252/season/2026 · Texas Tech https://africa.espn.com/mens-college-basketball/team/stats/_/id/2641/season/2026 |

Only public, aggregate game statistics are used. No private scouting, medical, or recruiting data.
`scripts/build_data.py` converts these files into `data/roster.csv` and `data/opponents.csv`.
