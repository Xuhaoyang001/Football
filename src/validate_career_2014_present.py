#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Consistency checks for the 2014-present Messi / Ronaldo dataset."""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd

from season_scope import is_complete_season

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"

REQUIRED = {
    "career_match_log.csv": [
        "player_key", "player_zh", "match_id", "date", "season", "category",
        "category_zh", "tournament", "minutes", "goals", "assists",
        "xg_event", "xa_event",
    ],
    "career_group_totals.csv": [
        "player_key", "player_zh", "category", "tournament", "season",
        "matches", "minutes", "goals", "assists", "xg", "xa", "xg_source",
        "goals_minus_xg_per_xg", "assists_minus_xa_per_xa",
        "progressive_carries", "progressive_passes", "dribbles_completed",
    ],
    "career_totals.csv": [
        "player_key", "player_zh", "scope", "category", "matches", "goals",
        "assists", "xg", "xa", "xg_coverage", "xa_coverage",
        "goals_minus_xg_per_xg", "assists_minus_xa_per_xa",
        "goals_per90", "assists_per90", "progressive_carries", "dribbles_completed",
    ],
    "career_coverage.csv": [
        "player_key", "category", "tournament", "season", "matches",
        "event_stats_matches", "xg_source", "progressive_carries_source",
    ],
}

ADDITIVE = [
    "matches", "starts", "starts_covered_matches", "minutes",
    "minutes_covered_matches", "goals", "goals_covered_matches",
    "assists", "assists_covered_matches", "shots", "key_passes", "passes",
    "passes_completed", "big_chances_created",
    "xg", "xg_matches", "xg_minutes", "goals_xg_window",
    "xa", "xa_matches", "xa_minutes", "assists_xa_window",
    "xg_chain", "xg_chain_matches", "xg_chain_minutes",
    "xg_buildup", "xg_buildup_matches", "xg_buildup_minutes",
    "progressive_carries", "progressive_carries_matches",
    "progressive_carries_minutes", "progressive_passes",
    "progressive_passes_matches", "progressive_passes_minutes",
    "dribbles_completed", "dribbles_attempted", "dribbles_matches",
    "dribbles_minutes",
]

CATEGORIES = ["league", "champions_league", "world_cup", "national_other"]
PLAYERS = {"messi": "梅西", "ronaldo": "C罗"}


def main() -> None:
    dfs = {}
    for name, columns in REQUIRED.items():
        path = PROCESSED / name
        if not path.exists():
            raise SystemExit(f"missing file: {path}")
        df = pd.read_csv(path)
        dfs[name] = df
        missing = [c for c in columns if c not in df.columns]
        if missing:
            raise SystemExit(f"{name}: missing columns {missing}")

    matches = dfs["career_match_log.csv"]
    groups = dfs["career_group_totals.csv"]
    totals = dfs["career_totals.csv"]
    coverage = dfs["career_coverage.csv"]

    errors: list[str] = []

    def check(condition: bool, message: str) -> None:
        if not condition:
            errors.append(message)

    check(len(matches) == 1167, f"unexpected match rows: {len(matches)}")
    check(len(groups) == 93, f"unexpected group rows: {len(groups)}")
    check(len(totals) == 12, f"unexpected total rows: {len(totals)}")
    check(len(coverage) == len(groups), "coverage rows != group rows")

    check(not matches.duplicated(["player_key", "match_id"]).any(), "duplicate match rows")
    check(not groups.duplicated(["player_key", "tournament", "season"]).any(), "duplicate group rows")
    check(not totals.duplicated(["player_key", "scope", "category"]).any(), "duplicate total rows")

    check(set(matches["player_key"]) == set(PLAYERS), "unexpected players in match log")
    check(set(matches["category"]) == set(CATEGORIES), "unexpected categories in match log")
    check(set(groups["category"]) == set(CATEGORIES), "unexpected categories in groups")
    check(set(coverage["category"]) == set(CATEGORIES), "unexpected categories in coverage")
    incomplete_groups = [
        (row["category"], row["tournament"], row["season"])
        for _, row in groups.iterrows()
        if not is_complete_season(row["category"], row["tournament"], row["season"])
    ]
    check(not incomplete_groups, f"incomplete seasons in groups: {incomplete_groups[:5]}")
    check(
        set(zip(matches["player_key"], matches["category"], matches["tournament"], matches["season"]))
        == set(zip(groups["player_key"], groups["category"], groups["tournament"], groups["season"])),
        "match log contains a group absent from career_group_totals",
    )
    check(set(totals["scope"]) == {"2014_present"}, "unexpected totals scope")
    check(
        set(totals["category"]) == set(CATEGORIES + ["national_team", "overall"]),
        "unexpected categories in totals",
    )

    for key, zh in PLAYERS.items():
        check((matches.loc[matches.player_key == key, "player_zh"] == zh).all(), f"{key}: player_zh mismatch")

    dates = pd.to_datetime(matches["date"]).dt.date
    check(dates.min() >= date(2014, 1, 1), f"match before 2014: {dates.min()}")
    check(dates.max() <= date.today(), f"future match date: {dates.max()}")
    check(len(matches[matches["category"].isin(["league", "champions_league"])]) > 0, "no club matches")

    for _, row in matches.iterrows():
        if row["category"] in {"league", "champions_league"}:
            year = int(str(row["season"])[:4])
            if year < 2014:
                errors.append(f"pre-2014 club season: {row['player_key']} {row['season']}")
                break

    for group_field in ["xg", "xa", "progressive_carries", "progressive_passes",
                        "dribbles_completed", "dribbles_attempted"]:
        if group_field in groups and (groups[group_field].dropna() < 0).any():
            errors.append(f"negative values in group {group_field}")

    check(int(groups["matches"].sum()) == len(matches), "group match total != match log rows")
    # Exact comparison against groups by key.
    group_match_sum = matches.groupby(
        ["player_key", "category", "tournament", "season"]).size()
    for _, row in groups.iterrows():
        key = (row["player_key"], row["category"], row["tournament"], row["season"])
        if int(row["matches"]) != int(group_match_sum.get(key, 0)):
            errors.append(f"group/match count mismatch: {key}")
            break

    # Additive fields in totals must equal the sum of their group-level rows.
    for _, total in totals.iterrows():
        player_key, category = total["player_key"], total["category"]
        if category == "overall":
            subset = groups[groups.player_key == player_key]
        elif category == "national_team":
            subset = groups[(groups.player_key == player_key) &
                            groups.category.isin(["world_cup", "national_other"])]
        else:
            subset = groups[(groups.player_key == player_key) & (groups.category == category)]
        check(len(subset) > 0, f"empty group subset for total {player_key}/{category}")
        check(int(total["matches"]) == int(subset["matches"].sum()), f"total matches mismatch {player_key}/{category}")
        for field in ADDITIVE:
            expected_vals = pd.to_numeric(subset[field], errors="coerce").dropna()
            actual = total[field]
            if len(expected_vals):
                if pd.isna(actual) or abs(float(actual) - expected_vals.sum()) > 0.05:
                    errors.append(f"total sum mismatch {player_key}/{category}/{field}")
                    break
        for ratio_field, numerator, denominator in [
            ("xg_coverage", "xg_matches", "matches"),
            ("xa_coverage", "xa_matches", "matches"),
            ("minutes_coverage", "minutes_covered_matches", "matches"),
            ("goals_coverage", "goals_covered_matches", "matches"),
            ("assists_coverage", "assists_covered_matches", "matches"),
            ("progressive_carries_coverage", "progressive_carries_matches", "matches"),
            ("progressive_passes_coverage", "progressive_passes_matches", "matches"),
            ("dribbles_coverage", "dribbles_matches", "matches"),
        ]:
            den = total.get(denominator)
            num = total.get(numerator)
            if pd.notna(den) and float(den) > 0 and pd.notna(num):
                expected = float(num) / float(den)
                actual = total.get(ratio_field)
                if pd.isna(actual) or abs(float(actual) - expected) > 0.0002:
                    errors.append(f"coverage ratio mismatch {player_key}/{category}/{ratio_field}")
        if pd.notna(total.get("xg")) and pd.notna(total.get("goals_xg_window")) and total.get("xg"):
            expected = total["goals_xg_window"] / total["xg"]
            actual = total.get("goals_per_xg")
            if pd.isna(actual) or abs(float(actual) - expected) > 0.01:
                errors.append(f"goals/xG mismatch {player_key}/{category}")
        if pd.notna(total.get("xa")) and pd.notna(total.get("assists_xa_window")) and total.get("xa"):
            expected = total["assists_xa_window"] / total["xa"]
            actual = total.get("assists_per_xa")
            if pd.isna(actual) or abs(float(actual) - expected) > 0.01:
                errors.append(f"assists/xA mismatch {player_key}/{category}")
        for observed_field, expected_field, ratio_field in [
            ("goals_xg_window", "xg", "goals_minus_xg_per_xg"),
            ("assists_xa_window", "xa", "assists_minus_xa_per_xa"),
        ]:
            observed = total.get(observed_field)
            expected = total.get(expected_field)
            actual = total.get(ratio_field)
            if pd.notna(observed) and pd.notna(expected) and expected != 0:
                expected_ratio = (float(observed) - float(expected)) / float(expected)
                if pd.isna(actual) or abs(float(actual) - expected_ratio) > 0.01:
                    errors.append(f"overperformance ratio mismatch {player_key}/{category}/{ratio_field}")

    # Source flags must accompany values; source windows must not exceed matches.
    for name, df in [("groups", groups), ("totals", totals)]:
        for value_field, source_field, window_field in [
            ("xg", "xg_source", "xg_matches"),
            ("xa", "xa_source", "xa_matches"),
            ("progressive_carries", "progressive_carries_source", "progressive_carries_matches"),
            ("progressive_passes", "progressive_passes_source", "progressive_passes_matches"),
            ("dribbles_completed", "dribbles_source", "dribbles_matches"),
        ]:
            if value_field not in df or source_field not in df or window_field not in df:
                continue
            has_value = df[value_field].notna()
            if (has_value & df[source_field].isna()).any():
                errors.append(f"{name}: missing source for {value_field}")
            if (df[window_field].fillna(0) > df["matches"]).any():
                errors.append(f"{name}: window exceeds matches for {value_field}")
            if (has_value & (df[window_field].fillna(0) <= 0)).any():
                errors.append(f"{name}: value without coverage for {value_field}")

    # Goal/assist coverage must be coherent.
    for _, row in groups.iterrows():
        for field in ["goals_covered_matches", "assists_covered_matches",
                      "minutes_covered_matches", "starts_covered_matches"]:
            if pd.notna(row.get(field)) and row[field] > row["matches"]:
                errors.append(f"group coverage > matches: {row['player_key']} {row['season']} {field}")
                break
        if pd.notna(row.get("dribbles_completed")) and pd.notna(row.get("dribbles_attempted")):
            if row["dribbles_completed"] > row["dribbles_attempted"] + 1e-9:
                errors.append(f"dribbles completed > attempted: {row['player_key']} {row['season']}")
        for observed_field, expected_field, ratio_field in [
            ("goals_xg_window", "xg", "goals_minus_xg_per_xg"),
            ("assists_xa_window", "xa", "assists_minus_xa_per_xa"),
        ]:
            observed = row.get(observed_field)
            expected = row.get(expected_field)
            actual = row.get(ratio_field)
            if pd.notna(observed) and pd.notna(expected) and expected != 0:
                expected_ratio = (float(observed) - float(expected)) / float(expected)
                if pd.isna(actual) or abs(float(actual) - expected_ratio) > 0.01:
                    errors.append(
                        f"group overperformance ratio mismatch {row['player_key']}/{row['season']}/{ratio_field}"
                    )

    # The 2014/15 LaLiga shot feed is known unusable; it must not present fake zeros.
    for _, row in groups[(groups.category == "league") &
                         (groups.season == "2014/15") &
                         (groups.tournament == "LaLiga")].iterrows():
        if pd.notna(row.get("shots")) and row["shots"] == 0:
            errors.append("2014/15 LaLiga still reports shots=0")

    if errors:
        print("VALIDATION FAILED")
        for err in errors:
            print("-", err)
        raise SystemExit(1)

    print("VALIDATION PASSED")
    print(f"match log: {len(matches)} rows, {dates.min()} .. {dates.max()}")
    print(f"groups: {len(groups)} rows; coverage: {len(coverage)} rows")
    print(f"totals: {len(totals)} rows")
    print("\nCategory totals:")
    print(totals[["player_zh", "category_zh", "matches", "goals", "assists",
                  "xg", "xa", "xg_coverage", "xa_coverage"]].to_string(index=False))


if __name__ == "__main__":
    main()
