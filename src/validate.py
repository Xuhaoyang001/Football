#!/usr/bin/env python3
"""Integrity checks for the processed StatsBomb dataset and outputs."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


SCOPE_KEYS = [
    "laliga_2015_16",
    "premier_league_2015_16",
    "serie_a_2015_16",
    "indian_super_league_2021_22",
    "world_cup_2018",
    "world_cup_2022",
    "euro_2020",
    "euro_2024",
    "copa_america_2024",
    "afcon_2023",
    "league",
    "champions_league",
    "world_cup",
    "national_team_other",
    "overall",
]

EXPECTED_MATCHES = 1569
EXPECTED_CATEGORY_MATCHES = {
    "league": 1255,
    "world_cup": 128,
    "national_team_other": 186,
}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--processed-dir", type=Path, default=Path("data/processed"))
    parser.add_argument("--results-dir", type=Path, default=Path("results"))
    parser.add_argument(
        "--selected", type=Path, default=Path("data/selected_matches.json")
    )
    args = parser.parse_args()

    matches = pd.read_csv(args.processed_dir / "matches.csv", low_memory=False)
    shots = pd.read_csv(args.processed_dir / "shots.csv", low_memory=False)
    players = pd.read_csv(
        args.processed_dir / "player_match_stats.csv", low_memory=False
    )
    shots_xg = pd.read_csv(
        args.processed_dir / "shots_with_xg.csv", low_memory=False
    )
    comparison = pd.read_csv(
        args.processed_dir / "player_comparison.csv", low_memory=False
    )
    comparison_common = pd.read_csv(
        args.processed_dir / "player_comparison_common.csv", low_memory=False
    )
    continuous_seasons = pd.read_csv(
        args.processed_dir / "continuous_player_seasons.csv", low_memory=False
    )
    continuous_windows = pd.read_csv(
        args.processed_dir / "continuous_player_windows.csv", low_memory=False
    )
    continuous_availability = pd.read_csv(
        args.processed_dir / "continuous_data_availability.csv", low_memory=False
    )
    strong_laliga_seasons = pd.read_csv(
        args.processed_dir / "strong_opponents_laliga_seasons.csv", low_memory=False
    )
    strong_laliga_windows = pd.read_csv(
        args.processed_dir / "strong_opponents_laliga_windows.csv", low_memory=False
    )
    strong_laliga_advanced = pd.read_csv(
        args.processed_dir / "strong_opponents_laliga_advanced_2015_16.csv",
        low_memory=False,
    )
    strong_laliga_matches = pd.read_csv(
        args.processed_dir / "strong_opponents_laliga_matches_2015_16.csv",
        low_memory=False,
    )
    strong_ucl_seasons = pd.read_csv(
        args.processed_dir / "strong_opponents_ucl_seasons.csv", low_memory=False
    )
    strong_ucl_windows = pd.read_csv(
        args.processed_dir / "strong_opponents_ucl_windows.csv", low_memory=False
    )
    career_totals = pd.read_csv(
        args.processed_dir / "career_category_totals.csv", low_memory=False
    )
    career_coverage = pd.read_csv(
        args.processed_dir / "career_category_coverage.csv", low_memory=False
    )
    scope_stats = pd.read_csv(
        args.processed_dir / "player_scope_stats.csv", low_memory=False
    )
    metadata = pd.read_csv(args.processed_dir / "scope_metadata.csv", low_memory=False)

    selection = json.loads(args.selected.read_text(encoding="utf-8"))
    audit_path = Path("data/coverage_audit.csv")
    if audit_path.exists():
        audit = pd.read_csv(audit_path)
        require(int(audit["included"].sum()) == 10, "coverage audit included count")
        ucl = audit[audit["competition"].eq("Champions League")]
        require(len(ucl) > 0, "Champions League audit rows")
        require(
            not ucl["included"].any() and not ucl["complete"].any(),
            "Champions League must not be marked complete",
        )
        require(
            int(audit.loc[audit["included"], "matches"].sum()) == EXPECTED_MATCHES,
            "included matches in coverage audit",
        )
    require(len(selection) == EXPECTED_MATCHES, "complete season selection count")
    require(len(selection) == len(matches), "selected vs matches row count")
    require(matches["match_id"].nunique() == len(matches), "duplicate match_id")
    require(matches["match_id"].is_unique, "matches table has duplicate rows")
    for category, expected in EXPECTED_CATEGORY_MATCHES.items():
        require(
            int(matches["category"].eq(category).sum()) == expected,
            f"category {category} should have {expected} matches",
        )
    require(
        set(matches["category"]) == set(EXPECTED_CATEGORY_MATCHES),
        "unexpected match category",
    )
    require(
        int(matches["scope_champions_league"].sum()) == 0,
        "Champions League has no complete season and must stay empty",
    )

    selected_scopes = [
        set(m.get("scopes", [])) | {"overall"} for m in selection
    ]
    for scope in SCOPE_KEYS:
        expected = sum(scope in scopes for scopes in selected_scopes)
        require(
            int(matches[f"scope_{scope}"].sum()) == expected,
            f"{scope} scope count should be {expected}",
        )

    require(set(metadata["scope"]) == set(SCOPE_KEYS), "missing scope metadata")
    require(len(shots) == int(matches["n_shots"].sum()), "match shot total mismatch")
    require(
        int(matches["n_goals"].sum()) == int(shots["is_goal"].sum()),
        "goal total mismatch",
    )
    require((shots["period"] <= 4).all(), "period-5 penalty shootout events leaked in")
    require((shots["match_id"].isin(matches["match_id"])).all(), "unknown match in shots")
    require(len(shots_xg) == len(shots), "xG predictions row count mismatch")
    require(shots_xg["xg_best"].between(0, 1).all(), "xg_best outside [0, 1]")
    require(np.isfinite(shots_xg["xg_best"]).all(), "xg_best contains non-finite values")

    require((players["minutes"] > 0).all(), "player-match row with <= 0 minutes")
    require(set(players["position_group"]) <= {"GK", "DF", "MF", "FW"}, "bad position_group")
    require(int(players["shots"].sum()) == len(shots), "player shot total mismatch")
    require(
        int(players["goals"].sum()) == int(shots["is_goal"].sum()),
        "player goal total mismatch",
    )
    require((players["passes_completed"] <= players["passes"]).all(), "completed passes exceed passes")
    require(
        (players["passes_completed_under_pressure"] <= players["passes_under_pressure"]).all(),
        "completed passes under pressure exceed passes under pressure",
    )
    require(
        (players["dribbles_completed"] <= players["dribbles_attempted"]).all(),
        "completed dribbles exceed attempts",
    )
    require((players["tackles_won"] <= players["tackles"]).all(), "tackles won exceed tackles")
    require(
        (players["interceptions_won"] <= players["interceptions"]).all(),
        "interceptions won exceed interceptions",
    )
    count_cols = [
        c for c in players.columns if c.endswith((
            "_under_pressure", "_completed_under_pressure", "_won", "_lost", "_pct"
        )) or c in {
            "passes", "passes_completed", "crosses", "switches", "through_balls",
            "shot_assists", "cut_backs", "dribbles_attempted", "dribbles_completed",
            "tackles", "interceptions", "blocks", "clearances", "headed_clearances",
            "dribbled_past", "yellow_cards", "red_cards", "gk_saves",
            "gk_goals_conceded", "gk_claims", "gk_punches", "gk_sweeper_actions",
            "gk_smothers", "gk_shots_faced", "counterpresses", "ball_receipts",
            "dispossessed", "miscontrols", "pressures", "progressive_passes",
            "final_third_passes", "passes_into_box", "progressive_carries",
        }
    ]
    require((players[count_cols] >= 0).all().all(), "negative count metric")

    for player_id, name in {5503: "Lionel Messi", 5207: "Cristiano Ronaldo"}.items():
        group = players[players["player_id"] == player_id]
        require(len(group) > 0, f"no player-match rows for {name}")
        require(
            name in set(comparison["player"]),
            f"{name} missing from player_comparison",
        )
    for scope in [
        "laliga_2015_16",
        "world_cup_2018",
        "world_cup_2022",
        "league",
        "world_cup",
        "national_team_other",
        "overall",
    ]:
        subset = comparison[comparison["scope"] == scope]
        require(set(subset["player"]) == {"Lionel Messi", "Cristiano Ronaldo"},
                f"missing comparison rows in {scope}")
    require(len(scope_stats) > 0, "empty player_scope_stats")
    common_counts = comparison_common.groupby("scope")["player"].nunique()
    require(
        len(common_counts) > 0 and (common_counts == 2).all(),
        "common comparison must contain both players in every scope",
    )
    for one_player_scope in ["euro_2020", "euro_2024", "copa_america_2024"]:
        require(
            one_player_scope not in set(comparison_common["scope"]),
            f"{one_player_scope} must not enter the head-to-head common table",
        )
    for name, expected_apps, expected_goals in [
        ("Lionel Messi", 33, 26),
        ("Cristiano Ronaldo", 36, 35),
    ]:
        row = scope_stats[
            (scope_stats["scope"] == "laliga_2015_16")
            & (scope_stats["player"] == name)
        ]
        require(len(row) == 1, f"missing complete-season row for {name}")
        require(
            int(row.iloc[0]["appearances"]) == expected_apps,
            f"unexpected appearances for {name}",
        )
        require(
            int(row.iloc[0]["goals"]) == expected_goals,
            f"unexpected goals for {name}",
        )

    require(len(continuous_seasons) == 22, "continuous season rows")
    require(len(continuous_windows) == 6, "continuous window rows")
    require(len(continuous_availability) == 3, "continuous availability rows")
    expected_continuous_counts = {
        ("Cristiano Ronaldo", "La Liga"): 4,
        ("Cristiano Ronaldo", "UEFA Champions League"): 4,
        ("Cristiano Ronaldo", "FIFA World Cup"): 3,
        ("Lionel Messi", "La Liga"): 4,
        ("Lionel Messi", "UEFA Champions League"): 4,
        ("Lionel Messi", "FIFA World Cup"): 3,
    }
    actual_continuous_counts = (
        continuous_seasons.groupby(["player", "competition"]).size().to_dict()
    )
    require(
        actual_continuous_counts == expected_continuous_counts,
        "continuous season coverage should be 4 La Liga + 4 UCL + 3 World Cup per player",
    )
    require(
        continuous_windows.groupby(["player", "competition"]).size().eq(1).all(),
        "continuous window must have one row per player and competition",
    )
    ucl_windows = continuous_windows[
        continuous_windows["competition"].eq("UEFA Champions League")
    ]
    require(
        ucl_windows["xg"].isna().all() and ucl_windows["xa"].isna().all(),
        "UCL per-player xG/xA is unavailable and must not be fabricated",
    )
    require(
        ucl_windows["goals_per_xg"].isna().all()
        and ucl_windows["assists_per_xa"].isna().all()
        and ucl_windows["goals_minus_xg_per_xg"].isna().all()
        and ucl_windows["assists_minus_xa_per_xa"].isna().all(),
        "UCL G/xG, A/xA and relative deviation ratios must be empty",
    )
    season_xg = continuous_seasons[
        continuous_seasons["xg"].notna() & continuous_seasons["xg"].gt(0)
    ]
    require(
        np.allclose(
            season_xg["goals"] / season_xg["xg"],
            season_xg["goals_per_xg"],
        ),
        "continuous season G/xG mismatch",
    )
    require(
        np.allclose(
            (season_xg["goals"] - season_xg["xg"]) / season_xg["xg"],
            season_xg["goals_minus_xg_per_xg"],
        ),
        "continuous season (G-xG)/xG mismatch",
    )
    season_xa = continuous_seasons[
        continuous_seasons["xa"].notna() & continuous_seasons["xa"].gt(0)
    ]
    require(
        np.allclose(
            season_xa["assists"] / season_xa["xa"],
            season_xa["assists_per_xa"],
        ),
        "continuous season A/xA mismatch",
    )
    require(
        np.allclose(
            (season_xa["assists"] - season_xa["xa"]) / season_xa["xa"],
            season_xa["assists_minus_xa_per_xa"],
        ),
        "continuous season (A-xA)/xA mismatch",
    )
    window_xg = continuous_windows[
        continuous_windows["xg"].notna() & continuous_windows["xg"].gt(0)
    ]
    require(
        np.allclose(
            window_xg["goals_in_xg_window"] / window_xg["xg"],
            window_xg["goals_per_xg"],
        ),
        "continuous window G/xG mismatch",
    )
    require(
        np.allclose(
            (window_xg["goals_in_xg_window"] - window_xg["xg"]) / window_xg["xg"],
            window_xg["goals_minus_xg_per_xg"],
        ),
        "continuous window (G-xG)/xG mismatch",
    )
    window_xa = continuous_windows[
        continuous_windows["xa"].notna() & continuous_windows["xa"].gt(0)
    ]
    require(
        np.allclose(
            window_xa["assists_in_xa_window"] / window_xa["xa"],
            window_xa["assists_per_xa"],
        ),
        "continuous window A/xA mismatch",
    )
    require(
        np.allclose(
            (window_xa["assists_in_xa_window"] - window_xa["xa"]) / window_xa["xa"],
            window_xa["assists_minus_xa_per_xa"],
        ),
        "continuous window (A-xA)/xA mismatch",
    )
    require(
        continuous_windows["key_passes_per90"].notna().all(),
        "continuous window key passes/90",
    )
    require(
        continuous_windows["dribble_success_pct"].dropna().between(0, 100).all(),
        "continuous window dribble success percentage",
    )
    la_liga_windows = continuous_windows[
        continuous_windows["competition"].eq("La Liga")
    ]
    require(
        la_liga_windows["xg_chain_per90"].notna().all()
        and la_liga_windows["xg_buildup_per90"].notna().all(),
        "La Liga window xGChain/xGBuildup per90",
    )
    expected_window_totals = {
        ("Cristiano Ronaldo", "La Liga"): (134, 38, 127.310783, 32.322901),
        ("Cristiano Ronaldo", "UEFA Champions League"): (53, 15, None, None),
        ("Cristiano Ronaldo", "FIFA World Cup"): (6, 1, 4.643989, 0.434152),
        ("Lionel Messi", "La Liga"): (140, 55, 118.825160, 62.538754),
        ("Lionel Messi", "UEFA Champions League"): (33, 10, None, None),
        ("Lionel Messi", "FIFA World Cup"): (12, 5, 7.908599, 3.434368),
    }
    for (name, competition), (goals, assists, xg, xa) in expected_window_totals.items():
        row = continuous_windows[
            continuous_windows["player"].eq(name)
            & continuous_windows["competition"].eq(competition)
        ]
        require(len(row) == 1, f"missing continuous window {name}/{competition}")
        require(int(row.iloc[0]["goals"]) == goals, "continuous window goals")
        require(int(row.iloc[0]["assists"]) == assists, "continuous window assists")
        if xg is not None:
            require(np.isclose(row.iloc[0]["xg"], xg), "continuous window xG")
            require(np.isclose(row.iloc[0]["xa"], xa), "continuous window xA")

    require(len(strong_laliga_seasons) == 16, "strong La Liga season rows")
    require(len(strong_laliga_windows) == 4, "strong La Liga window rows")
    require(len(strong_laliga_advanced) == 4, "strong La Liga advanced rows")
    require(len(strong_laliga_matches) == 11, "strong La Liga 2015/16 match rows")
    require(len(strong_ucl_seasons) == 16, "strong UCL season rows")
    require(len(strong_ucl_windows) == 4, "strong UCL window rows")
    require(
        set(strong_laliga_seasons["opponent_tier"]) == {"all", "top4"},
        "strong La Liga tiers",
    )
    require(
        set(strong_laliga_windows["opponent_tier"]) == {"all", "top4"},
        "strong La Liga window tiers",
    )
    require(
        strong_laliga_seasons[
            strong_laliga_seasons["opponent_tier"].eq("all")
        ].groupby("player").size().eq(4).all(),
        "strong La Liga all-opponent seasons per player",
    )
    require(
        strong_laliga_seasons[
            strong_laliga_seasons["opponent_tier"].eq("top4")
        ].groupby("player").size().eq(4).all(),
        "strong La Liga top4 seasons per player",
    )
    require(
        strong_laliga_seasons[
            strong_laliga_seasons["opponent_tier"].eq("top4")
        ]["team_matches_vs_tier"].eq(6).all(),
        "each La Liga season should have 6 top4 team matches",
    )
    require(
        strong_laliga_seasons[
            strong_laliga_seasons["opponent_tier"].eq("all")
        ]["team_matches_vs_tier"].eq(38).all(),
        "each complete La Liga season should have 38 team matches",
    )
    for name, expected in {
        "Lionel Messi": (140, 55, 118.825137, 62.538763),
        "Cristiano Ronaldo": (134, 38, 127.310819, 32.322920),
    }.items():
        row = strong_laliga_windows[
            strong_laliga_windows["player"].eq(name)
            & strong_laliga_windows["competition"].eq("La Liga")
            & strong_laliga_windows["opponent_tier"].eq("all")
        ]
        require(len(row) == 1, f"missing strong La Liga window {name}")
        actual = (
            int(row.iloc[0]["goals"]),
            int(row.iloc[0]["assists"]),
            float(row.iloc[0]["xg"]),
            float(row.iloc[0]["xa"]),
        )
        require(actual[0] == expected[0], "strong La Liga window goals")
        require(actual[1] == expected[1], "strong La Liga window assists")
        require(np.isclose(actual[2], expected[2]), "strong La Liga window xG")
        require(np.isclose(actual[3], expected[3]), "strong La Liga window xA")
    for _, row in strong_laliga_seasons[
        strong_laliga_seasons["opponent_tier"].eq("top4")
    ].iterrows():
        all_row = strong_laliga_seasons[
            strong_laliga_seasons["player"].eq(row["player"])
            & strong_laliga_seasons["season"].eq(row["season"])
            & strong_laliga_seasons["opponent_tier"].eq("all")
        ].iloc[0]
        require(row["goals"] <= all_row["goals"], "strong La Liga goals subset")
        require(row["xg"] <= all_row["xg"] + 1e-9, "strong La Liga xG subset")
        require(row["assists"] <= all_row["assists"], "strong La Liga assists subset")
        require(row["xa"] <= all_row["xa"] + 1e-9, "strong La Liga xA subset")
        require(
            np.isclose(
                100 * row["goals"] / all_row["goals"],
                row["share_of_goals_pct"],
            ),
            "strong La Liga goal share",
        )
    expected_advanced = {
        ("Lionel Messi", "all"): (33, 2806.30, 26, 21.263604),
        ("Lionel Messi", "top4"): (5, 348.46, 2, 0.968271),
        ("Cristiano Ronaldo", "all"): (36, 3276.89, 35, 31.968426),
        ("Cristiano Ronaldo", "top4"): (6, 553.91, 1, 1.902331),
    }
    for (name, tier), (matches_count, minutes, goals, xg) in expected_advanced.items():
        row = strong_laliga_advanced[
            strong_laliga_advanced["player"].eq(name)
            & strong_laliga_advanced["opponent_tier"].eq(tier)
        ]
        require(len(row) == 1, f"missing advanced row {name}/{tier}")
        require(int(row.iloc[0]["matches"]) == matches_count, "advanced matches")
        require(np.isclose(row.iloc[0]["minutes"], minutes), "advanced minutes")
        require(int(row.iloc[0]["goals"]) == goals, "advanced goals")
        require(np.isclose(row.iloc[0]["xg"], xg), "advanced xG")
    require(
        strong_laliga_matches["opponent_tier"].eq("top4").all(),
        "advanced match rows must all be top4",
    )
    match_counts = strong_laliga_matches.groupby("player").size().to_dict()
    require(
        match_counts == {"Cristiano Ronaldo": 6, "Lionel Messi": 5},
        "advanced top4 match counts",
    )
    require(
        strong_ucl_seasons[
            strong_ucl_seasons["season"].isin(["2014/15", "2015/16"])
            & strong_ucl_seasons["opponent_tier"].eq("top4")
        ]["goals"].isna().all(),
        "early UCL strong goals must be empty",
    )
    expected_ucl = {
        ("Lionel Messi", "2016/17", "all"): (11, 2, 17),
        ("Lionel Messi", "2016/17", "top4"): (5, 1, 6),
        ("Lionel Messi", "2017/18", "all"): (6, 2, 10),
        ("Lionel Messi", "2017/18", "top4"): (2, 0, 4),
        ("Cristiano Ronaldo", "2016/17", "all"): (12, 5, 13),
        ("Cristiano Ronaldo", "2016/17", "top4"): (11, 1, 9),
        ("Cristiano Ronaldo", "2017/18", "all"): (15, 3, 13),
        ("Cristiano Ronaldo", "2017/18", "top4"): (11, 2, 11),
    }
    for (name, season, tier), (goals, assists, team_matches) in expected_ucl.items():
        row = strong_ucl_seasons[
            strong_ucl_seasons["player"].eq(name)
            & strong_ucl_seasons["season"].eq(season)
            & strong_ucl_seasons["opponent_tier"].eq(tier)
        ]
        require(len(row) == 1, f"missing UCL row {name}/{season}/{tier}")
        require(int(row.iloc[0]["goals"]) == goals, "UCL strong goals")
        require(int(row.iloc[0]["assists"]) == assists, "UCL strong assists")
        if tier == "top4":
            require(
                int(row.iloc[0]["team_matches_vs_tier"]) == team_matches,
                "UCL strong team matches",
            )
    for name, (all_goals, all_assists, top_goals, top_assists) in {
        "Lionel Messi": (17, 4, 7, 1),
        "Cristiano Ronaldo": (27, 8, 22, 3),
    }.items():
        all_row = strong_ucl_windows[
            strong_ucl_windows["player"].eq(name)
            & strong_ucl_windows["opponent_tier"].eq("all")
        ]
        top_row = strong_ucl_windows[
            strong_ucl_windows["player"].eq(name)
            & strong_ucl_windows["opponent_tier"].eq("top4")
        ]
        require(len(all_row) == 1 and len(top_row) == 1, "UCL strong windows")
        require(int(all_row.iloc[0]["goals"]) == all_goals, "UCL window all goals")
        require(int(all_row.iloc[0]["assists"]) == all_assists, "UCL window all assists")
        require(int(top_row.iloc[0]["goals"]) == top_goals, "UCL window top goals")
        require(int(top_row.iloc[0]["assists"]) == top_assists, "UCL window top assists")
        require(
            np.isclose(
                100 * top_row.iloc[0]["goals"] / all_row.iloc[0]["goals"],
                top_row.iloc[0]["share_of_goals_pct"],
            ),
            "UCL strong goal share",
        )
    require(
        strong_ucl_seasons["xg"].isna().all()
        and strong_ucl_seasons["xa"].isna().all()
        and strong_ucl_windows["xg"].isna().all()
        and strong_ucl_windows["xa"].isna().all(),
        "UCL strong xG/xA must remain empty",
    )

    require(len(career_totals) == 6, "career totals row count")
    require(len(career_totals.columns) == 55, "career totals column count")
    require(len(career_coverage) == 6, "career coverage row count")
    require(
        set(career_totals["competition"])
        == {"League", "Champions League", "National team"},
        "career competition categories",
    )
    require(
        not career_totals.duplicated(["player", "competition"]).any(),
        "duplicate career player/competition",
    )
    career_expected = {
        ("Lionel Messi", "League"): (301, 253, 126),
        ("Lionel Messi", "Champions League"): (77, 62, 22),
        ("Lionel Messi", "National team"): (18, 12, 5),
        ("Cristiano Ronaldo", "League"): (265, 234, 57),
        ("Cristiano Ronaldo", "Champions League"): (80, 73, 19),
        ("Cristiano Ronaldo", "National team"): (16, 11, 2),
    }
    for (player, competition), (matches_n, goals_n, assists_n) in career_expected.items():
        row = career_totals[
            career_totals["player"].eq(player)
            & career_totals["competition"].eq(competition)
        ]
        require(len(row) == 1, f"career row: {player} {competition}")
        row = row.iloc[0]
        require(int(row["matches"]) == matches_n, f"career matches: {player} {competition}")
        require(int(row["goals"]) == goals_n, f"career goals: {player} {competition}")
        require(int(row["assists"]) == assists_n, f"career assists: {player} {competition}")
    ucl_career = career_totals[career_totals["competition"].eq("Champions League")]
    require(
        ucl_career["xg"].isna().all() and ucl_career["xa"].isna().all(),
        "career UCL xG/xA must remain empty",
    )
    require(
        np.isfinite(
            career_totals.loc[
                career_totals["competition"].isin(["League", "National team"]), "xg"
            ]
        ).all()
        and np.isfinite(
            career_totals.loc[
                career_totals["competition"].isin(["League", "National team"]), "xa"
            ]
        ).all(),
        "career league/national xG/xA",
    )
    for _, row in career_totals[
        career_totals["competition"].isin(["League", "National team"])
    ].iterrows():
        require(
            np.isclose(
                row["goals_per_xg"],
                row["goals_in_xg_window"] / row["xg"],
                equal_nan=True,
            ),
            "career G/xG ratio",
        )
        require(
            np.isclose(
                row["assists_per_xa"],
                row["assists_in_xa_window"] / row["xa"],
                equal_nan=True,
            ),
            "career A/xA ratio",
        )
        require(
            np.isclose(
                row["goals_minus_xg"],
                row["goals_in_xg_window"] - row["xg"],
            ),
            "career G-xG",
        )
        require(
            np.isclose(
                row["assists_minus_xa"],
                row["assists_in_xa_window"] - row["xa"],
            ),
            "career A-xA",
        )
    for _, row in career_coverage.iterrows():
        if row["competition"] == "League":
            require(row["xg_coverage"].startswith("9/9"), "league xG coverage")
            require("6/9" in row["progression_coverage"], "league progression coverage")
        if row["competition"] == "Champions League":
            require(row["xg_coverage"].startswith("0/"), "UCL xG coverage")
            require(row["progression_coverage"].startswith("0/"), "UCL progression coverage")
    require(
        "2/3" in career_coverage.loc[
            career_coverage["player"].eq("Lionel Messi")
            & career_coverage["competition"].eq("National team"),
            "xg_coverage",
        ].iloc[0],
        "Messi national xG coverage",
    )
    require(
        "3/4" in career_coverage.loc[
            career_coverage["player"].eq("Cristiano Ronaldo")
            & career_coverage["competition"].eq("National team"),
            "xg_coverage",
        ].iloc[0],
        "Ronaldo national xG coverage",
    )

    selection_metrics = json.loads((args.results_dir / "model_selection.json").read_text(encoding="utf-8"))
    require(selection_metrics["best_model"] in {"logistic", "rf", "hgb"}, "bad selected model")
    require(selection_metrics["test_matches"] == 64, "2022 World Cup holdout matches")
    require(selection_metrics["test_shots"] > 0, "2022 World Cup holdout shots")
    require(
        selection_metrics.get("holdout_scope") == "world_cup_2022",
        "2022 World Cup holdout scope",
    )
    require(
        selection_metrics["train_matches"] == EXPECTED_MATCHES - 64,
        "training-pool matches",
    )
    metrics = pd.read_csv(args.results_dir / "model_metrics.csv")
    require(len(metrics) == 5, "model metrics should have 5 rows")
    require(
        np.isfinite(metrics.loc[metrics["model"] != "StatsBomb xG (provider)", "cv_log_loss"]).all(),
        "missing CV log loss",
    )
    by_scope = pd.read_csv(args.results_dir / "model_metrics_by_scope.csv")
    require(
        set(by_scope["scope_key"]) == set(SCOPE_KEYS) - {"champions_league"},
        "missing model metrics by scope",
    )

    print(
        f"OK: {len(matches)} matches, {len(shots)} shots, "
        f"{int(shots['is_goal'].sum())} goals, {len(players)} player-match rows"
    )
    print(
        f"OK: scopes={matches[[f'scope_{s}' for s in SCOPE_KEYS]].sum().astype(int).to_dict()}"
    )
    print(f"OK: selected player xG model = {selection_metrics['best_model_label']}")
    print(
        f"OK: continuous comparison = {len(continuous_seasons)} season rows, "
        f"{len(continuous_windows)} windows; UCL xG/xA remains unavailable"
    )
    print(
        f"OK: strong opponents = {len(strong_laliga_seasons)} La Liga season rows, "
        f"{len(strong_laliga_windows)} La Liga windows, "
        f"{len(strong_ucl_seasons)} UCL season rows; "
        "UCL 2014/15-2015/16 strong split unavailable"
    )
    print(
        f"OK: career totals = {len(career_totals)} rows, "
        f"{len(career_totals.columns)} columns; UCL xG/xA remains unavailable"
    )


if __name__ == "__main__":
    main()
