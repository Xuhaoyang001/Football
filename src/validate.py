#!/usr/bin/env python3
"""A fast integrity check for the processed StatsBomb dataset and outputs."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--processed-dir", type=Path, default=Path("data/processed"))
    parser.add_argument("--results-dir", type=Path, default=Path("results"))
    args = parser.parse_args()

    matches = pd.read_csv(args.processed_dir / "matches.csv")
    shots = pd.read_csv(args.processed_dir / "shots.csv")
    players = pd.read_csv(args.processed_dir / "player_match_stats.csv")
    shots_xg = pd.read_csv(args.processed_dir / "shots_with_xg.csv")
    comparison = pd.read_csv(args.processed_dir / "player_comparison.csv")

    require(matches["match_id"].nunique() == 110, "expected 110 unique matches")
    require(len(matches) == 110, "matches table should have one row per match")
    require(matches["scope_laliga_2015_16"].sum() == 74, "La Liga 2015/16 scope count")
    require(matches["scope_clasico"].sum() == 18, "El Clasico scope count")
    require(matches["scope_world_cup"].sum() == 20, "World Cup scope count")
    require(
        (matches[["scope_laliga_2015_16", "scope_clasico"]].sum(axis=1) > 1).sum()
        == 2,
        "expected exactly two 2015/16 Clasicos in both La Liga and Clasico scopes",
    )

    require(len(shots) == 2958, "expected 2,958 shots after excluding shootouts")
    require(int(shots["is_goal"].sum()) == 393, "expected 393 goals")
    require(int(matches["n_shots"].sum()) == len(shots), "match shot total mismatch")
    require(int(matches["n_goals"].sum()) == int(shots["is_goal"].sum()), "goal total mismatch")
    require((shots["period"] <= 4).all(), "period-5 penalty shootout events leaked in")
    require((shots["match_id"].isin(matches["match_id"])).all(), "unknown match in shots")
    require(len(shots_xg) == len(shots), "xG predictions row count mismatch")
    require(
        shots_xg["xg_best"].between(0, 1).all(), "xg_best outside [0, 1]"
    )
    require(
        np.isfinite(shots_xg["xg_best"]).all(), "xg_best contains non-finite values"
    )

    require(len(players) == 3083, "expected 3,083 player-match rows")
    require((players["minutes"] > 0).all(), "player-match row with <= 0 minutes")
    require(int(players["shots"].sum()) == len(shots), "player shot total mismatch")
    require(int(players["goals"].sum()) == int(shots["is_goal"].sum()), "player goal total mismatch")
    require((players["passes_completed"] <= players["passes"]).all(), "completed passes exceed passes")
    require(
        (players["dribbles_completed"] <= players["dribbles_attempted"]).all(),
        "completed dribbles exceed attempts",
    )

    for player_id, expected in {
        5503: {"rows": 60, "goals": 46, "assists": 25, "minutes": 5414.20},
        5207: {"rows": 61, "goals": 48, "assists": 11, "minutes": 5325.34},
    }.items():
        group = players[players["player_id"] == player_id]
        require(len(group) == expected["rows"], f"row count for player {player_id}")
        require(int(group["goals"].sum()) == expected["goals"], f"goals for player {player_id}")
        require(int(group["assists"].sum()) == expected["assists"], f"assists for player {player_id}")
        require(
            abs(float(group["minutes"].sum()) - expected["minutes"]) < 0.05,
            f"minutes for player {player_id}",
        )

    laliga = comparison[comparison["scope"] == "laliga_2015_16"].set_index("player")
    require(
        set(laliga.index) == {"Lionel Messi", "Cristiano Ronaldo"},
        "missing player comparison rows",
    )
    require(laliga.loc["Lionel Messi", "appearances"] == 33, "Messi La Liga appearances")
    require(laliga.loc["Cristiano Ronaldo", "appearances"] == 36, "Ronaldo La Liga appearances")

    selection = json.loads((args.results_dir / "model_selection.json").read_text(encoding="utf-8"))
    require(selection["best_model"] in {"logistic", "rf", "hgb"}, "bad selected model")
    metrics = pd.read_csv(args.results_dir / "model_metrics.csv")
    require(len(metrics) == 5, "model metrics should have 5 rows")
    require(
        np.isfinite(metrics.loc[metrics["model"] != "StatsBomb xG (provider)", "cv_log_loss"]).all(),
        "missing CV log loss",
    )

    print("OK: 110 matches, 2,958 shots, 393 goals, 3,083 player-match rows")
    print(
        "OK: Messi 60 matches / 46 goals / 25 assists; "
        "Ronaldo 61 / 48 / 11 in the selected sample"
    )
    print(f"OK: selected player xG model = {selection['best_model_label']}")


if __name__ == "__main__":
    main()
