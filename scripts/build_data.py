"""Build model inputs from real 2025-26 box-score data.

    python scripts/build_data.py

Reads  data/raw/colorado_2025_26_players.csv and data/raw/big12_opponents_2025_26_team_totals.csv
Writes data/roster.csv and data/opponents.csv

Player ratings (1-5) are STAT-BASED PROXIES for scouting grades:
  1. Keep players with >= 100 minutes (small samples are too noisy).
  2. Shrink every rate toward the team average (empirical-Bayes style, prior = 200 minutes,
     30 three-point attempts, 20 free throws, 30 possessions) so low-minute players are not
     rated on a handful of plays.
  3. Combine stats into six attributes and convert each to a within-team percentile rank,
     then to a 1-5 grade:  grade = round(1 + 4 * percentile).

Opponent weights (0-5, "how much this attribute of OUR lineup matters against them") come from
each opponent's style relative to the average of the five opponents:  w = clip(3 + 1.5 z, 1, 5).
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
ATTRS = ["shooting", "creation", "ball_security", "perimeter_d", "interior_d", "rebounding"]

MIN_MINUTES = 100
PRIOR_MIN = 200      # minutes of "team-average" play added to each per-40 rate
PRIOR_3PA, PRIOR_FTA, PRIOR_POSS = 30, 20, 30
TEAM_GAMES = 33       # Colorado played 33 games in 2025-26 (17-16)


def z(s: pd.Series) -> pd.Series:
    return (s - s.mean()) / s.std(ddof=0)


def grade(score: pd.Series) -> pd.Series:
    pct = (score.rank(method="average") - 1) / (len(score) - 1)
    return (1 + 4 * pct).round().astype(int)


def build_roster() -> pd.DataFrame:
    p = pd.read_csv(RAW / "colorado_2025_26_players.csv")
    p = p[p["MIN"] >= MIN_MINUTES].reset_index(drop=True)
    team = p.sum(numeric_only=True)

    def per40(col):  # shrunk per-40-minute rate
        team_rate = team[col] / team["MIN"]
        return 40 * (p[col] + team_rate * PRIOR_MIN) / (p["MIN"] + PRIOR_MIN)

    three = (p["3PM"] + team["3PM"] / team["3PA"] * PRIOR_3PA) / (p["3PA"] + PRIOR_3PA)
    ft = (p["FTM"] + team["FTM"] / team["FTA"] * PRIOR_FTA) / (p["FTA"] + PRIOR_FTA)
    poss = p["FGA"] + 0.44 * p["FTA"] + p["TO"]
    team_tov = team["TO"] / (team["FGA"] + 0.44 * team["FTA"] + team["TO"])
    tov_pct = (p["TO"] + team_tov * PRIOR_POSS) / (poss + PRIOR_POSS)

    scores = pd.DataFrame({
        "shooting": 0.5 * z(three) + 0.3 * z(per40("3PA")) + 0.2 * z(ft),
        "creation": 0.6 * z(per40("PTS")) + 0.4 * z(per40("AST")),
        "ball_security": -z(tov_pct),
        "perimeter_d": z(per40("STL")),
        "interior_d": z(per40("BLK")),
        "rebounding": z(per40("REB")),
    })

    raw_ast40 = 40 * p["AST"] / p["MIN"]
    raw_reb40 = 40 * p["REB"] / p["MIN"]
    raw_3pa40 = 40 * p["3PA"] / p["MIN"]
    roster = pd.DataFrame({
        "player": p["player"],
        "position": p["position"],
        # roles from position + usage:  guards with >= 3 AST/40 handle the ball;
        # forwards with >= 4 3PA/40 also count as wings; C, or F with >= 7.5 REB/40, are bigs
        "handler": ((p["position"] == "G") & (raw_ast40 >= 3.0)).astype(int),
        "wing": (((p["position"] == "G") & (raw_ast40 < 3.0))
                 | ((p["position"] == "F") & (raw_3pa40 >= 4.0))).astype(int),
        "big": ((p["position"] == "C") | ((p["position"] == "F") & (raw_reb40 >= 7.5))).astype(int),
    })
    for a in ATTRS:
        roster[a] = grade(scores[a]).values
    roster["max_minutes"] = np.minimum(36, (p["MPG"] + 4).round()).astype(int)
    # coach's actual minutes per TEAM game (33 games), the "current practice" benchmark
    roster["actual_mpg"] = (p["MIN"] / TEAM_GAMES).round(1)
    return roster


def build_opponents() -> pd.DataFrame:
    t = pd.read_csv(RAW / "big12_opponents_2025_26_team_totals.csv")
    style = pd.DataFrame({
        "three_rate": t["3PA"] / t["FGA"],                       # -> our perimeter D matters
        "paint_pressure": 0.5 * z(t["FTA"] / t["FGA"]) + 0.5 * z(1 - t["3PA"] / t["FGA"]),
        "oreb_rate": t["OR"] / (t["FGA"] - t["FGM"]),            # -> our rebounding matters
        "steals_pg": t["STL"] / t["GP"],                         # -> our ball security matters
        "blocks_pg": t["BLK"] / t["GP"],                         # -> our shooting (beat rim protection)
    })

    def w(s):
        return (3 + 1.5 * z(s)).clip(1, 5).mul(2).round().div(2)

    opp = pd.DataFrame({
        "opponent": t["team"],
        "shooting": w(style["blocks_pg"]),
        "creation": 3.0,
        "ball_security": w(style["steals_pg"]),
        "perimeter_d": w(style["three_rate"]),
        "interior_d": w(style["paint_pressure"]),
        "rebounding": w(style["oreb_rate"]),
    })
    defensive = ["ball_security", "perimeter_d", "interior_d", "rebounding"]
    opp["key_attribute"] = opp[defensive].idxmax(axis=1)
    opp["key_weight"] = 3.0
    opp["description"] = [
        f"2025-26: {r.three_rate:.0%} of FGA are threes, {r.oreb_rate:.0%} OREB rate, "
        f"{r.steals_pg:.1f} steals/g, {r.blocks_pg:.1f} blocks/g"
        for r in style.itertuples()]
    avg = pd.DataFrame([{"opponent": "Big 12 average", **{a: 3.0 for a in ATTRS},
                         "key_attribute": "ball_security", "key_weight": 1.0,
                         "description": "Neutral weights; baseline for comparison"}])
    opp = pd.concat([opp, avg], ignore_index=True)
    return opp[["opponent", "description", *ATTRS, "key_attribute", "key_weight"]]


if __name__ == "__main__":
    roster, opp = build_roster(), build_opponents()
    roster.to_csv(ROOT / "data" / "roster.csv", index=False)
    opp.to_csv(ROOT / "data" / "opponents.csv", index=False)
    print(roster.to_string(index=False))
    print()
    print(opp.to_string(index=False))
